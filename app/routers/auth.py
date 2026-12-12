import re
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.deps import get_current_user
from app.models import PasswordReset, User
from app.security import (
    COOKIE_NAME,
    create_token,
    hash_password,
    hash_token,
    new_podcast_token,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PLAN_CREDITS = {"free": 30, "creator": 200, "pro": 800}


class RegisterIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=150)
    email: str
    password: str = Field(min_length=8, max_length=72)


class LoginIn(BaseModel):
    email: str
    password: str


class PasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=72)


class ForgotIn(BaseModel):
    email: str


def _cookie(response: Response, token: str) -> None:
    response.set_cookie(
        COOKIE_NAME,
        token,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=14 * 24 * 3600,
        path="/",
    )


def user_payload(user: User) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "plan_tier": user.plan_tier,
        "credits_balance": float(user.credits_balance or 0),
        "voice_id": user.voice_id,
        "podcast_feed": f"{settings.public_base_url}/feed/{user.podcast_token}.xml",
    }


@router.post("/register")
def register(body: RegisterIn, response: Response, db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    if not EMAIL_RE.match(email):
        raise HTTPException(status_code=400, detail="อีเมลไม่ถูกต้อง")
    exists = db.scalar(select(User).where(func.lower(User.email) == email))
    if exists:
        raise HTTPException(status_code=409, detail="อีเมลนี้ถูกใช้แล้ว")
    user = User(
        email=email,
        password_hash=hash_password(body.password),
        full_name=body.full_name.strip(),
        role="user",
        plan_tier="free",
        credits_balance=PLAN_CREDITS["free"],
        email_verified=True,
        is_active=True,
        podcast_token=new_podcast_token(),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    _cookie(response, create_token(user.id, user.role))
    return user_payload(user)


@router.post("/login")
def login(body: LoginIn, response: Response, db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    user = db.scalar(select(User).where(func.lower(User.email) == email))
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="อีเมลหรือรหัสผ่านไม่ถูกต้อง")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="บัญชีนี้ถูกปิดใช้งาน")
    _cookie(response, create_token(user.id, user.role))
    return user_payload(user)


@router.post("/logout")
def logout(response: Response):
    response.delete_cookie(COOKIE_NAME, path="/")
    return {"ok": True}


@router.get("/me")
def me(user: User = Depends(get_current_user)):
    return user_payload(user)


@router.post("/password")
def change_password(body: PasswordIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(status_code=400, detail="รหัสผ่านเดิมไม่ถูกต้อง")
    user.password_hash = hash_password(body.new_password)
    db.commit()
    return {"ok": True}


@router.post("/forgot")
def forgot(body: ForgotIn, db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    user = db.scalar(select(User).where(func.lower(User.email) == email))
    if user:
        import secrets

        token = secrets.token_urlsafe(24)
        db.add(
            PasswordReset(
                user_id=user.id,
                token_hash=hash_token(token),
                expires_at=datetime.utcnow() + timedelta(hours=2),
            )
        )
        db.commit()
    return {
        "ok": True,
        "detail": "ถ้าอีเมลนี้มีบัญชีอยู่ ลิงก์รีเซ็ตจะถูกส่งเมื่อตั้งค่าเซิร์ฟเวอร์อีเมลแล้ว ระหว่างนี้ให้ผู้ดูแลระบบตั้งรหัสใหม่ให้ได้",
    }
