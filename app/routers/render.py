import json
import time

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import SessionLocal, get_db
from app.deps import get_current_user
from app.models import Project, ProjectScene, User
from app.services.video_router import estimate_cost
from app.tasks.worker import charge_credits, enqueue_render, load_cost_overrides

router = APIRouter(prefix="/api", tags=["render"])


@router.post("/projects/{project_id}/render")
def start_render(project_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = db.get(Project, project_id)
    if not project or project.user_id != user.id:
        raise HTTPException(status_code=404, detail="ไม่พบโปรเจกต์")
    if project.status in {"queued", "processing"}:
        raise HTTPException(status_code=409, detail="งานนี้อยู่ในคิวแล้ว")
    scenes = list(db.scalars(select(ProjectScene).where(ProjectScene.project_id == project.id)))
    if not scenes:
        raise HTTPException(status_code=400, detail="สร้างบทก่อนเรนเดอร์")
    duration = sum(float(scene.duration_sec or 5) for scene in scenes)
    cost = estimate_cost(project.video_engine, duration, load_cost_overrides(db))
    try:
        charge_credits(user, cost)
    except ValueError as exc:
        raise HTTPException(status_code=402, detail=str(exc)) from exc
    project.estimated_cost = cost
    project.status = "queued"
    project.progress_percent = 1
    project.current_step = "อยู่ในคิว"
    project.error_message = None
    db.commit()
    enqueue_render(project.id)
    return {
        "id": project.id,
        "status": project.status,
        "estimated_cost": cost,
        "credits_balance": float(user.credits_balance or 0),
    }


@router.get("/projects/{project_id}/stream")
def stream_progress(project_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    project = db.get(Project, project_id)
    if not project or project.user_id != user.id:
        raise HTTPException(status_code=404, detail="ไม่พบโปรเจกต์")

    def events():
        while True:
            session = SessionLocal()
            try:
                row = session.get(Project, project_id)
                if not row:
                    yield "data: {\"status\": \"failed\"}\n\n"
                    break
                payload = {
                    "status": row.status,
                    "progress_percent": row.progress_percent,
                    "current_step": row.current_step,
                    "output_video_url": row.output_video_url,
                    "error_message": row.error_message,
                }
                yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
                if row.status in {"completed", "failed", "draft"}:
                    break
            finally:
                session.close()
            time.sleep(1)

    return StreamingResponse(events(), media_type="text/event-stream")
