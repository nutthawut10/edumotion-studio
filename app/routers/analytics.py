import psutil
from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.deps import get_current_user
from app.models import Project, PublishSchedule, User
from app.services.video_router import ENGINE_INDEX

router = APIRouter(prefix="/api/analytics", tags=["analytics"])


@router.get("/overview")
def overview(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    by_type_rows = db.execute(
        select(Project.content_type, func.count())
        .where(Project.user_id == user.id)
        .group_by(Project.content_type)
    ).all()
    by_status_rows = db.execute(
        select(Project.status, func.count()).where(Project.user_id == user.id).group_by(Project.status)
    ).all()
    cost_rows = db.execute(
        select(
            Project.title,
            Project.estimated_cost,
            func.coalesce(func.sum(PublishSchedule.views_count), 0),
            func.coalesce(func.sum(PublishSchedule.subscribers_gained), 0),
            func.avg(PublishSchedule.retention_rate),
        )
        .outerjoin(PublishSchedule, PublishSchedule.project_id == Project.id)
        .where(Project.user_id == user.id)
        .group_by(Project.id)
        .order_by(Project.id.desc())
        .limit(12)
    ).all()
    completed = db.scalar(
        select(func.count()).select_from(Project).where(Project.user_id == user.id, Project.status == "completed")
    )
    disk = psutil.disk_usage(str(settings.media_dir))
    memory = psutil.virtual_memory()
    apis = []
    for engine_id, engine in ENGINE_INDEX.items():
        apis.append(
            {
                "id": engine_id,
                "name": engine.name,
                "ready": engine.renders_locally or engine_id in {"runway_turbo", "kling_api", "google_veo_lite", "google_veo_standard"},
                "mode": "เรนเดอร์ในเครื่อง" if engine.renders_locally else "รอคีย์ผู้ให้บริการ",
            }
        )
    return {
        "credits_balance": float(user.credits_balance or 0),
        "plan_tier": user.plan_tier,
        "completed": int(completed or 0),
        "by_type": [{"type": row[0], "count": int(row[1])} for row in by_type_rows],
        "by_status": [{"status": row[0], "count": int(row[1])} for row in by_status_rows],
        "cost_vs_views": [
            {
                "label": row[0],
                "cost": float(row[1] or 0),
                "views": int(row[2] or 0),
                "subscribers": int(row[3] or 0),
                "retention": float(row[4]) if row[4] is not None else None,
            }
            for row in cost_rows
        ],
        "health": {
            "cpu_percent": psutil.cpu_percent(interval=0.1),
            "ram_percent": memory.percent,
            "disk_percent": disk.percent,
            "disk_free_gb": round(disk.free / (1024 ** 3), 2),
            "apis": apis,
        },
    }
