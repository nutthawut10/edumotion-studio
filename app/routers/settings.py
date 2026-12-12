from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import User, UserApiKey
from app.security import encrypt_secret

router = APIRouter(prefix="/api/settings", tags=["settings"])
PROVIDERS = ["gemini", "claude", "openai", "veo", "kling", "runway", "elevenlabs"]


class KeyIn(BaseModel):
    provider: str
    api_key: str = Field(min_length=8, max_length=500)


class VoiceIn(BaseModel):
    voice_id: str


@router.get("/keys")
def list_keys(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(UserApiKey).where(UserApiKey.user_id == user.id)).all()
    saved = {row.provider: row.is_active for row in rows}
    return {
        "keys": [{"provider": provider, "saved": provider in saved, "is_active": bool(saved.get(provider))} for provider in PROVIDERS],
        "voice_id": user.voice_id,
    }


@router.put("/keys")
def save_key(body: KeyIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if body.provider not in PROVIDERS:
        raise HTTPException(status_code=400, detail="ผู้ให้บริการไม่ถูกต้อง")
    try:
        encrypted = encrypt_secret(body.api_key.strip())
    except Exception as exc:
        raise HTTPException(status_code=500, detail="ยังไม่ได้ตั้ง FERNET_KEY บนเซิร์ฟเวอร์") from exc
    row = db.scalar(
        select(UserApiKey).where(UserApiKey.user_id == user.id, UserApiKey.provider == body.provider)
    )
    if not row:
        row = UserApiKey(user_id=user.id, provider=body.provider, encrypted_key=encrypted, is_active=True)
        db.add(row)
    else:
        row.encrypted_key = encrypted
        row.is_active = True
    db.commit()
    return {"ok": True}


@router.delete("/keys/{provider}")
def delete_key(provider: str, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.scalar(select(UserApiKey).where(UserApiKey.user_id == user.id, UserApiKey.provider == provider))
    if row:
        db.delete(row)
        db.commit()
    return {"ok": True}


@router.put("/voice")
def save_voice(body: VoiceIn, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if body.voice_id not in {"th_female", "th_male", "en_female", "en_male"}:
        raise HTTPException(status_code=400, detail="เสียงไม่ถูกต้อง")
    user.voice_id = body.voice_id
    db.commit()
    return {"ok": True}
