import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent


def _flag(name: str, default: str = "0") -> bool:
    return os.getenv(name, default).strip().lower() in {"1", "true", "yes", "on"}


class Settings:
    app_name = os.getenv("APP_NAME", "EduMotion Studio")
    secret_key = os.getenv("SECRET_KEY", "dev-only-secret-change-in-production")
    fernet_key = os.getenv("FERNET_KEY", "")
    database_url = os.getenv(
        "DATABASE_URL",
        "mysql+pymysql://nutthawut10:changeme@127.0.0.1:3306/edumotion?charset=utf8mb4",
    )
    redis_url = os.getenv("REDIS_URL", "").strip()
    public_base_url = os.getenv("PUBLIC_BASE_URL", "http://127.0.0.1:8012").rstrip("/")
    cookie_secure = _flag("COOKIE_SECURE", "0")
    admin_email = os.getenv("ADMIN_EMAIL", "admin@nutthawut.dev").strip().lower()
    admin_password = os.getenv("ADMIN_PASSWORD", "")
    admin_name = os.getenv("ADMIN_NAME", "ผู้ดูแลระบบ")
    gemini_model = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
    gemini_api_key = os.getenv("GEMINI_API_KEY", "").strip()
    claude_api_key = os.getenv("CLAUDE_API_KEY", "").strip()
    openai_api_key = os.getenv("OPENAI_API_KEY", "").strip()
    media_dir = BASE_DIR / "static" / "media"
    font_path = BASE_DIR / "static" / "fonts" / "NotoSansThai.ttf"
    ffmpeg_bin = os.getenv("FFMPEG_BIN", "ffmpeg")
    ffprobe_bin = os.getenv("FFPROBE_BIN", "ffprobe")


settings = Settings()
settings.media_dir.mkdir(parents=True, exist_ok=True)
