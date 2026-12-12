from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.deps import get_current_user
from app.models import Project, ProjectScene, User, UserApiKey
from app.security import decrypt_secret
from app.services.hybrid_engine import preview_scene
from app.services.llm_service import generate_storyboard
from app.services.scraper_service import fetch_article, read_pdf, read_text_file
from app.services.video_router import recommend_engines
from app.tasks.worker import load_cost_overrides

router = APIRouter(prefix="/api", tags=["studio"])
PLAN_LIMITS = {"free": 8, "creator": 40, "pro": 500}
PROVIDER_FOR = {
    "gemini": "gemini",
    "openai": "openai",
    "claude": "claude",
    "local": None,
}


class ProjectIn(BaseModel):
    title: str = Field(min_length=2, max_length=255)
    content_type: str
    source_type: str = "topic_prompt"
    source_content: str = ""
    llm_provider: str = "local"
    video_engine: str = "hybrid_motion"
    aspect_ratio: str = "16:9"
    voice_id: str = "th_female"
    subtitle_style: str = "minimal"


class SceneIn(BaseModel):
    id: int | None = None
    narration_text: str
    on_screen_text: str = ""
    visual_prompt: str = ""
    duration_sec: float = 5


class ScenesIn(BaseModel):
    scenes: list[SceneIn]


class ProjectPatch(BaseModel):
    title: str | None = None
    content_type: str | None = None
    llm_provider: str | None = None
    video_engine: str | None = None
    aspect_ratio: str | None = None
    voice_id: str | None = None
    subtitle_style: str | None = None


def _scene_dict(scene: ProjectScene) -> dict:
    return {
        "id": scene.id,
        "scene_order": scene.scene_order,
        "narration_text": scene.narration_text,
        "on_screen_text": scene.on_screen_text or "",
        "visual_prompt": scene.visual_prompt or "",
        "asset_url": scene.asset_url,
        "audio_url": scene.audio_url,
        "duration_sec": float(scene.duration_sec or 0),
    }


def _project_dict(project: Project, with_scenes: bool = False) -> dict:
    data = {
        "id": project.id,
        "title": project.title,
        "content_type": project.content_type,
        "source_type": project.source_type,
        "source_content": project.source_content or "",
        "llm_provider": project.llm_provider,
        "video_engine": project.video_engine,
        "aspect_ratio": project.aspect_ratio,
        "voice_id": project.voice_id,
        "subtitle_style": project.subtitle_style,
        "status": project.status,
        "progress_percent": project.progress_percent,
        "current_step": project.current_step,
        "output_video_url": project.output_video_url,
        "estimated_cost": float(project.estimated_cost or 0),
        "error_message": project.error_message,
        "created_at": project.created_at.isoformat() if project.created_at else None,
    }
    if with_scenes:
        data["scenes"] = [_scene_dict(scene) for scene in project.scenes]
    return data


def _owned(db: Session, user: User, project_id: int) -> Project:
    project = db.get(Project, project_id)
    if not project or project.user_id != user.id:
        raise HTTPException(status_code=404, detail="ไม่พบโปรเจกต์")
    return project


def _key_for(db: Session, user: User, provider: str) -> str | None:
    slot = PROVIDER_FOR.get(provider)
    if slot is None:
        if provider.startswith("gemini"):
            slot = "gemini"
        elif provider.startswith("claude"):
            slot = "claude"
        elif provider.startswith("openai"):
            slot = "openai"
        else:
            return None
    row = db.scalar(
        select(UserApiKey).where(
            UserApiKey.user_id == user.id,
            UserApiKey.provider == slot,
            UserApiKey.is_active.is_(True),
        )
    )
    if row:
        return decrypt_secret(row.encrypted_key)
    fallback = {
        "gemini": settings.gemini_api_key,
        "claude": settings.claude_api_key,
        "openai": settings.openai_api_key,
    }.get(slot, "")
    return fallback or None


def _replace_scenes(db: Session, project: Project, scenes: list[dict]) -> None:
    for existing in list(project.scenes):
        db.delete(existing)
    db.flush()
    for index, scene in enumerate(scenes, start=1):
        db.add(
            ProjectScene(
                project_id=project.id,
                scene_order=index,
                narration_text=scene["narration_text"].strip(),
                on_screen_text=(scene.get("on_screen_text") or "")[:255],
                visual_prompt=scene.get("visual_prompt") or "",
                duration_sec=scene.get("duration_sec") or 5,
            )
        )


@router.get("/engines")
def engines(
    content_type: str = "explainer",
    duration: int = 60,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return {"engines": recommend_engines(content_type, max(duration, 1), load_cost_overrides(db))}


@router.get("/projects")
def list_projects(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Project).where(Project.user_id == user.id).order_by(Project.updated_at.desc())).all()
    return {"projects": [_project_dict(row) for row in rows]}


@router.post("/projects")
def create_project(body: ProjectIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    count = db.scalar(select(func.count()).select_from(Project).where(Project.user_id == user.id)) or 0
    if count >= PLAN_LIMITS.get(user.plan_tier, 8):
        raise HTTPException(status_code=403, detail="ถึงเพดานจำนวนโปรเจกต์ของแพ็กเกจนี้แล้ว")
    if body.content_type not in {"explainer", "podcast", "coaching", "short_tip"}:
        raise HTTPException(status_code=400, detail="ประเภทเนื้อหาไม่ถูกต้อง")
    if body.aspect_ratio not in {"16:9", "9:16", "1:1"}:
        raise HTTPException(status_code=400, detail="สัดส่วนภาพไม่ถูกต้อง")
    project = Project(
        user_id=user.id,
        title=body.title.strip(),
        content_type=body.content_type,
        source_type=body.source_type if body.source_type in {"url", "pdf", "audio", "topic_prompt", "text"} else "topic_prompt",
        source_content=body.source_content[:20000],
        llm_provider=body.llm_provider,
        video_engine=body.video_engine,
        aspect_ratio=body.aspect_ratio,
        voice_id=body.voice_id or user.voice_id,
        subtitle_style=body.subtitle_style if body.subtitle_style in {"minimal", "karaoke"} else "minimal",
        status="draft",
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return _project_dict(project, with_scenes=True)


@router.post("/projects/import")
async def import_source(
    title: str = Form(...),
    content_type: str = Form("explainer"),
    source_type: str = Form("text"),
    source_url: str = Form(""),
    source_text: str = Form(""),
    upload: UploadFile | None = File(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    text = source_text.strip()
    kind = source_type
    if source_type == "url":
        try:
            text = fetch_article(source_url)
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)[:300]) from exc
    elif upload is not None:
        payload = await upload.read()
        if len(payload) > 25 * 1024 * 1024:
            raise HTTPException(status_code=400, detail="ไฟล์ใหญ่เกิน 25 MB")
        name = (upload.filename or "").lower()
        try:
            if name.endswith(".pdf") or source_type == "pdf":
                text = read_pdf(payload)
                kind = "pdf"
            elif name.endswith((".mp3", ".wav", ".m4a")) or source_type == "audio":
                stored = settings.media_dir / str(user.id) / "inbox"
                stored.mkdir(parents=True, exist_ok=True)
                target = stored / (upload.filename or "audio.bin")
                target.write_bytes(payload)
                text = source_text.strip() or f"ถอดความจากไฟล์เสียง {upload.filename}"
                kind = "audio"
                try:
                    from faster_whisper import WhisperModel

                    model = WhisperModel("tiny", device="cpu", compute_type="int8")
                    segments, _info = model.transcribe(str(target), language=None)
                    heard = " ".join(segment.text.strip() for segment in segments)
                    if heard.strip():
                        text = heard
                except Exception:
                    text = text + "\n\nยังไม่ได้ติดตั้ง faster-whisper บนเครื่องนี้ จึงใช้ข้อความที่พิมพ์ประกอบแทนการถอดเสียง"
            else:
                text = read_text_file(payload)
                kind = "text"
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=400, detail=str(exc)[:300]) from exc
    if len(text.strip()) < 8:
        raise HTTPException(status_code=400, detail="ยังไม่มีเนื้อหาพอสำหรับทำบท")
    body = ProjectIn(
        title=title,
        content_type=content_type,
        source_type=kind if kind in {"url", "pdf", "audio", "topic_prompt", "text"} else "text",
        source_content=text,
    )
    return create_project(body, user, db)


@router.get("/projects/{project_id}")
def get_project(project_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _project_dict(_owned(db, user, project_id), with_scenes=True)


@router.patch("/projects/{project_id}")
def patch_project(
    project_id: int,
    body: ProjectPatch,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = _owned(db, user, project_id)
    for field in ("title", "content_type", "llm_provider", "video_engine", "aspect_ratio", "voice_id", "subtitle_style"):
        value = getattr(body, field)
        if value:
            setattr(project, field, value)
    db.commit()
    return _project_dict(project, with_scenes=True)


@router.delete("/projects/{project_id}")
def delete_project(project_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = _owned(db, user, project_id)
    db.delete(project)
    db.commit()
    return {"ok": True}


@router.post("/projects/{project_id}/script")
def build_script(project_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = _owned(db, user, project_id)
    if project.status in {"queued", "processing"}:
        raise HTTPException(status_code=409, detail="งานนี้กำลังเรนเดอร์อยู่")
    source = (project.source_content or project.title).strip()
    api_key = _key_for(db, user, project.llm_provider)
    board = generate_storyboard(source, project.content_type, project.title, project.llm_provider, api_key)
    _replace_scenes(db, project, board["scenes"])
    project.llm_provider = board["provider"] if board["provider"] else project.llm_provider
    project.status = "draft"
    project.progress_percent = 0
    project.current_step = "จัดบทแล้ว"
    db.commit()
    db.refresh(project)
    payload = _project_dict(project, with_scenes=True)
    payload["warning"] = board.get("warning")
    return payload


@router.put("/projects/{project_id}/scenes")
def save_scenes(
    project_id: int,
    body: ScenesIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = _owned(db, user, project_id)
    if not body.scenes:
        raise HTTPException(status_code=400, detail="ต้องมีอย่างน้อย 1 ฉาก")
    cleaned = []
    for scene in body.scenes:
        text = scene.narration_text.strip()
        if not text:
            continue
        cleaned.append(
            {
                "narration_text": text,
                "on_screen_text": scene.on_screen_text,
                "visual_prompt": scene.visual_prompt,
                "duration_sec": scene.duration_sec,
            }
        )
    if not cleaned:
        raise HTTPException(status_code=400, detail="ฉากยังไม่มีบทพูด")
    _replace_scenes(db, project, cleaned)
    project.status = "draft"
    db.commit()
    db.refresh(project)
    return _project_dict(project, with_scenes=True)


@router.post("/projects/{project_id}/scenes/{scene_id}/preview")
def preview(
    project_id: int,
    scene_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = _owned(db, user, project_id)
    scene = db.get(ProjectScene, scene_id)
    if not scene or scene.project_id != project.id:
        raise HTTPException(status_code=404, detail="ไม่พบฉาก")
    workdir = settings.media_dir / str(user.id) / str(project.id)
    workdir.mkdir(parents=True, exist_ok=True)
    try:
        made = preview_scene(
            {"narration_text": scene.narration_text, "on_screen_text": scene.on_screen_text or ""},
            project.aspect_ratio,
            project.voice_id,
            workdir / "preview-work",
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)[:400]) from exc
    slide_target = workdir / f"preview-{scene.id}.png"
    audio_target = workdir / f"preview-{scene.id}.mp3"
    slide_target.write_bytes(made["slide"].read_bytes())
    audio_target.write_bytes(made["audio"].read_bytes())
    scene.asset_url = f"/media/{user.id}/{project.id}/{slide_target.name}"
    scene.audio_url = f"/media/{user.id}/{project.id}/{audio_target.name}"
    scene.duration_sec = made["duration"]
    db.commit()
    return {"asset_url": scene.asset_url, "audio_url": scene.audio_url, "duration_sec": float(scene.duration_sec)}
