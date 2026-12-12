import logging
import shutil
import threading
import time
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from sqlalchemy import select

from app.config import settings
from app.database import SessionLocal
from app.models import JobLog, Project, ProjectScene, ProviderCost, PublishSchedule
from app.services.hybrid_engine import render_scenes
from app.services.video_router import ENGINE_INDEX

logger = logging.getLogger("edumotion.worker")
_scheduler_started = False

celery_app = None
if settings.redis_url:
    from celery import Celery

    celery_app = Celery("edumotion", broker=settings.redis_url)


def _log(db, project_id: int, message: str, level: str = "info") -> None:
    db.add(JobLog(project_id=project_id, level=level, message=message[:500]))
    db.commit()


def _set_progress(db, project: Project, percent: int, step: str) -> None:
    project.progress_percent = percent
    project.current_step = step
    project.updated_at = datetime.utcnow()
    db.commit()


def run_render(project_id: int) -> None:
    db = SessionLocal()
    try:
        project = db.get(Project, project_id)
        if not project:
            return
        scenes = list(
            db.scalars(select(ProjectScene).where(ProjectScene.project_id == project_id).order_by(ProjectScene.scene_order))
        )
        if not scenes:
            project.status = "failed"
            project.error_message = "ยังไม่มีฉากให้เรนเดอร์"
            db.commit()
            return
        engine = ENGINE_INDEX.get(project.video_engine)
        if engine and not engine.renders_locally:
            project.status = "failed"
            project.error_message = (
                f"{engine.name} ต้องใช้คีย์ของผู้ให้บริการและยังไม่ยิง API จริง "
                "เลือก Hybrid Motion เพื่อเรนเดอร์ไฟล์ MP4 บนเครื่องนี้ได้ทันที"
            )
            project.current_step = "หยุด เพราะเครื่องนี้เรนเดอร์ได้เฉพาะ Hybrid Motion"
            _log(db, project.id, project.error_message, "error")
            db.commit()
            return

        project.status = "processing"
        project.error_message = None
        _set_progress(db, project, 8, "กำลังเตรียมบทและไฟล์งาน")
        _log(db, project.id, "เริ่มเรนเดอร์ Hybrid Motion")

        payload = [
            {
                "id": scene.id,
                "narration_text": scene.narration_text,
                "on_screen_text": scene.on_screen_text or "",
            }
            for scene in scenes
        ]
        workdir = settings.media_dir / str(project.user_id) / str(project.id) / "build"
        if workdir.exists():
            shutil.rmtree(workdir, ignore_errors=True)

        def on_progress(percent: int, step: str) -> None:
            fresh = SessionLocal()
            try:
                row = fresh.get(Project, project_id)
                if row:
                    row.progress_percent = percent
                    row.current_step = step
                    row.status = "processing"
                    fresh.commit()
            finally:
                fresh.close()

        output = render_scenes(
            payload,
            project.aspect_ratio,
            project.voice_id,
            project.subtitle_style,
            workdir,
            on_progress,
        )
        final_dir = settings.media_dir / str(project.user_id) / str(project.id)
        final_dir.mkdir(parents=True, exist_ok=True)
        final_path = final_dir / "output.mp4"
        shutil.copyfile(output, final_path)
        for item in payload:
            row = db.get(ProjectScene, item["id"])
            if not row:
                continue
            row.duration_sec = item.get("duration_sec", row.duration_sec)
            audio_path = item.get("audio_path")
            slide_path = item.get("asset_path")
            if audio_path:
                target_audio = final_dir / Path(audio_path).name
                shutil.copyfile(audio_path, target_audio)
                row.audio_url = f"/media/{project.user_id}/{project.id}/{target_audio.name}"
            if slide_path:
                target_slide = final_dir / Path(slide_path).name
                shutil.copyfile(slide_path, target_slide)
                row.asset_url = f"/media/{project.user_id}/{project.id}/{target_slide.name}"
        project.output_video_url = f"/media/{project.user_id}/{project.id}/output.mp4"
        project.status = "completed"
        project.progress_percent = 100
        project.current_step = "เรนเดอร์เสร็จแล้ว"
        project.error_message = None
        _log(db, project.id, "เรนเดอร์ MP4 สำเร็จ")
        db.commit()
    except Exception as exc:
        logger.exception("render failed")
        db.rollback()
        project = db.get(Project, project_id)
        if project:
            project.status = "failed"
            project.error_message = str(exc)[:1000]
            project.current_step = "เรนเดอร์ไม่สำเร็จ"
            db.commit()
            _log(db, project.id, project.error_message or "error", "error")
    finally:
        db.close()


def enqueue_render(project_id: int) -> None:
    if celery_app is not None:
        try:
            render_task.delay(project_id)
            return
        except Exception:
            logger.exception("celery enqueue failed; rendering in-process")
    threading.Thread(target=run_render, args=(project_id,), daemon=True).start()


if celery_app is not None:

    @celery_app.task(name="edumotion.render_project")
    def render_task(project_id: int) -> None:
        run_render(project_id)

else:

    def render_task(project_id: int) -> None:
        run_render(project_id)


def process_due_schedules() -> None:
    db = SessionLocal()
    try:
        now = datetime.utcnow()
        due = list(
            db.scalars(
                select(PublishSchedule).where(
                    PublishSchedule.publish_status == "scheduled",
                    PublishSchedule.scheduled_time <= now,
                )
            )
        )
        for item in due:
            project = db.get(Project, item.project_id)
            if not project or project.status != "completed" or not project.output_video_url:
                item.publish_status = "failed"
                item.status_note = "วิดีโอยังเรนเดอร์ไม่เสร็จ จึงยังไม่เผยแพร่"
                continue
            if item.platform == "spotify_rss":
                item.publish_status = "published"
                item.platform_post_id = f"rss-{item.id}"
                item.status_note = "เพิ่มในฟีด RSS แล้ว"
                item.last_synced_at = now
            else:
                item.publish_status = "failed"
                item.status_note = (
                    "ไฟล์วิดีโอพร้อมแล้ว แต่ยังไม่ได้เชื่อมบัญชี "
                    f"{item.platform} จึงไม่ยิงโพสต์แทนผู้ใช้"
                )
                item.last_synced_at = now
        if due:
            db.commit()
    except Exception:
        logger.exception("scheduler pass failed")
        db.rollback()
    finally:
        db.close()


def _scheduler_loop() -> None:
    while True:
        time.sleep(30)
        process_due_schedules()


def start_scheduler() -> None:
    global _scheduler_started
    if _scheduler_started:
        return
    _scheduler_started = True
    threading.Thread(target=_scheduler_loop, daemon=True).start()


def load_cost_overrides(db) -> dict:
    rows = db.scalars(select(ProviderCost)).all()
    return {
        row.engine_id: {
            "cost_per_sec_usd": float(row.cost_per_sec_usd or 0),
            "flat_cost_usd": float(row.flat_cost_usd or 0),
        }
        for row in rows
    }


def charge_credits(user, amount: float) -> None:
    balance = Decimal(str(user.credits_balance or 0))
    cost = Decimal(str(amount))
    if balance < cost:
        raise ValueError("เครดิตไม่พอสำหรับงานนี้")
    user.credits_balance = balance - cost
