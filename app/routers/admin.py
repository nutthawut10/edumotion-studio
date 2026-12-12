from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import require_admin
from app.models import JobLog, Project, ProviderCost, User
from app.security import hash_password
from app.services.video_router import VIDEO_ENGINES

router = APIRouter(prefix="/api/admin", tags=["admin"])


class CreditIn(BaseModel):
    credits_balance: float = Field(ge=0, le=100000)


class MemberIn(BaseModel):
    plan_tier: str | None = None
    role: str | None = None
    is_active: bool | None = None
    new_password: str | None = Field(default=None, min_length=8, max_length=72)


class PriceIn(BaseModel):
    cost_per_sec_usd: float = Field(ge=0)
    flat_cost_usd: float = Field(ge=0)


@router.get("/users")
def users(_admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    rows = db.scalars(select(User).order_by(User.id.desc())).all()
    return {
        "users": [
            {
                "id": row.id,
                "email": row.email,
                "full_name": row.full_name,
                "role": row.role,
                "plan_tier": row.plan_tier,
                "credits_balance": float(row.credits_balance or 0),
                "is_active": row.is_active,
                "created_at": row.created_at.isoformat() if row.created_at else None,
            }
            for row in rows
        ]
    }


@router.post("/users/{user_id}/credits")
def set_credits(user_id: int, body: CreditIn, _admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="ไม่พบสมาชิก")
    user.credits_balance = Decimal(str(body.credits_balance))
    db.commit()
    return {"ok": True, "credits_balance": float(user.credits_balance)}


@router.patch("/users/{user_id}")
def update_user(user_id: int, body: MemberIn, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    user = db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=404, detail="ไม่พบสมาชิก")
    if body.plan_tier:
        if body.plan_tier not in {"free", "creator", "pro"}:
            raise HTTPException(status_code=400, detail="แพ็กเกจไม่ถูกต้อง")
        user.plan_tier = body.plan_tier
    if body.role:
        if body.role not in {"user", "admin"}:
            raise HTTPException(status_code=400, detail="สิทธิ์ไม่ถูกต้อง")
        if user.id == admin.id and body.role != "admin":
            raise HTTPException(status_code=400, detail="ถอดสิทธิ์ผู้ดูแลของตัวเองไม่ได้")
        user.role = body.role
    if body.is_active is not None:
        if user.id == admin.id and not body.is_active:
            raise HTTPException(status_code=400, detail="ปิดบัญชีตัวเองไม่ได้")
        user.is_active = body.is_active
    if body.new_password:
        user.password_hash = hash_password(body.new_password)
    db.commit()
    return {"ok": True}


@router.get("/jobs")
def jobs(_admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    rows = db.scalars(select(Project).order_by(Project.updated_at.desc()).limit(40)).all()
    payload = []
    for project in rows:
        logs = db.scalars(
            select(JobLog).where(JobLog.project_id == project.id).order_by(JobLog.id.desc()).limit(5)
        ).all()
        owner = db.get(User, project.user_id)
        payload.append(
            {
                "id": project.id,
                "title": project.title,
                "owner": owner.email if owner else "",
                "status": project.status,
                "progress_percent": project.progress_percent,
                "current_step": project.current_step,
                "error_message": project.error_message,
                "engine": project.video_engine,
                "logs": [{"level": log.level, "message": log.message} for log in logs],
            }
        )
    return {"jobs": payload}


@router.get("/pricing")
def pricing(_admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    rows = {row.engine_id: row for row in db.scalars(select(ProviderCost)).all()}
    items = []
    for engine in VIDEO_ENGINES:
        row = rows.get(engine.id)
        items.append(
            {
                "engine_id": engine.id,
                "name": engine.name,
                "cost_per_sec_usd": float(row.cost_per_sec_usd) if row else engine.cost_per_sec_usd,
                "flat_cost_usd": float(row.flat_cost_usd) if row else engine.flat_cost_per_video_usd,
            }
        )
    return {"pricing": items}


@router.put("/pricing/{engine_id}")
def update_price(engine_id: str, body: PriceIn, _admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    if engine_id not in {engine.id for engine in VIDEO_ENGINES}:
        raise HTTPException(status_code=404, detail="ไม่พบเอนจิน")
    row = db.scalar(select(ProviderCost).where(ProviderCost.engine_id == engine_id))
    if not row:
        row = ProviderCost(engine_id=engine_id)
        db.add(row)
    row.cost_per_sec_usd = body.cost_per_sec_usd
    row.flat_cost_usd = body.flat_cost_usd
    db.commit()
    return {"ok": True}
