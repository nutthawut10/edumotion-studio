from datetime import datetime
from xml.sax.saxutils import escape

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.deps import get_current_user
from app.models import Project, PublishSchedule, User

router = APIRouter(tags=["scheduler"])
PLATFORMS = {"youtube", "tiktok", "facebook", "instagram", "spotify_rss"}


class ScheduleIn(BaseModel):
    project_id: int
    platform: str
    scheduled_time: datetime
    post_title: str = Field(default="", max_length=255)
    post_description: str = ""


class StatsIn(BaseModel):
    views_count: int = 0
    subscribers_gained: int = 0
    retention_rate: float | None = None


def _item(row: PublishSchedule, project: Project | None) -> dict:
    return {
        "id": row.id,
        "project_id": row.project_id,
        "project_title": project.title if project else "",
        "platform": row.platform,
        "scheduled_time": row.scheduled_time.isoformat(sep=" ", timespec="minutes"),
        "post_title": row.post_title or "",
        "post_description": row.post_description or "",
        "publish_status": row.publish_status,
        "status_note": row.status_note,
        "platform_post_id": row.platform_post_id,
        "views_count": row.views_count,
        "subscribers_gained": row.subscribers_gained,
        "retention_rate": float(row.retention_rate) if row.retention_rate is not None else None,
        "video_ready": bool(project and project.output_video_url),
    }


@router.get("/api/schedules")
def list_schedules(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(
        select(PublishSchedule)
        .join(Project, Project.id == PublishSchedule.project_id)
        .where(Project.user_id == user.id)
        .order_by(PublishSchedule.scheduled_time.desc())
    ).all()
    payload = []
    for row in rows:
        payload.append(_item(row, db.get(Project, row.project_id)))
    return {"schedules": payload, "podcast_feed": f"{settings.public_base_url}/feed/{user.podcast_token}.xml"}


@router.post("/api/schedules")
def create_schedule(body: ScheduleIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if body.platform not in PLATFORMS:
        raise HTTPException(status_code=400, detail="แพลตฟอร์มไม่ถูกต้อง")
    project = db.get(Project, body.project_id)
    if not project or project.user_id != user.id:
        raise HTTPException(status_code=404, detail="ไม่พบโปรเจกต์")
    row = PublishSchedule(
        project_id=project.id,
        platform=body.platform,
        scheduled_time=body.scheduled_time,
        post_title=body.post_title.strip() or project.title,
        post_description=body.post_description.strip(),
        publish_status="scheduled",
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _item(row, project)


@router.delete("/api/schedules/{schedule_id}")
def delete_schedule(schedule_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.get(PublishSchedule, schedule_id)
    project = db.get(Project, row.project_id) if row else None
    if not row or not project or project.user_id != user.id:
        raise HTTPException(status_code=404, detail="ไม่พบรายการ")
    db.delete(row)
    db.commit()
    return {"ok": True}


@router.post("/api/schedules/{schedule_id}/stats")
def update_stats(
    schedule_id: int,
    body: StatsIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.get(PublishSchedule, schedule_id)
    project = db.get(Project, row.project_id) if row else None
    if not row or not project or project.user_id != user.id:
        raise HTTPException(status_code=404, detail="ไม่พบรายการ")
    row.views_count = max(body.views_count, 0)
    row.subscribers_gained = body.subscribers_gained
    row.retention_rate = body.retention_rate
    row.last_synced_at = datetime.utcnow()
    db.commit()
    return _item(row, project)


@router.get("/feed/{token}.xml")
def podcast_feed(token: str, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.podcast_token == token))
    if not user:
        raise HTTPException(status_code=404, detail="ไม่พบฟีด")
    rows = db.scalars(
        select(PublishSchedule)
        .join(Project, Project.id == PublishSchedule.project_id)
        .where(
            Project.user_id == user.id,
            PublishSchedule.platform == "spotify_rss",
            PublishSchedule.publish_status == "published",
        )
        .order_by(PublishSchedule.scheduled_time.desc())
    ).all()
    items = []
    for row in rows:
        project = db.get(Project, row.project_id)
        if not project or not project.output_video_url:
            continue
        media = f"{settings.public_base_url}{project.output_video_url}"
        items.append(
            "<item>"
            f"<title>{escape(row.post_title or project.title)}</title>"
            f"<description>{escape(row.post_description or '')}</description>"
            f"<enclosure url=\"{escape(media)}\" type=\"video/mp4\" />"
            f"<guid isPermaLink=\"false\">edumotion-{row.id}</guid>"
            "</item>"
        )
    xml = (
        "<?xml version=\"1.0\" encoding=\"UTF-8\"?>"
        "<rss version=\"2.0\"><channel>"
        f"<title>{escape(user.full_name)} · EduMotion</title>"
        f"<link>{settings.public_base_url}</link>"
        "<description>ฟีดความรู้จาก EduMotion Studio</description>"
        + "".join(items)
        + "</channel></rss>"
    )
    return Response(content=xml, media_type="application/rss+xml")
