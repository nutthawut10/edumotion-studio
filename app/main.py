from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import select

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.models import ProviderCost, User
from app.routers import admin, analytics, auth, render, scheduler, settings as settings_router, studio
from app.security import hash_password, new_podcast_token
from app.services.video_router import VIDEO_ENGINES
from app.tasks.worker import start_scheduler

BASE_DIR = Path(__file__).resolve().parent.parent
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))

app = FastAPI(title=settings.app_name, docs_url=None, redoc_url=None)
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
app.mount("/media", StaticFiles(directory=str(settings.media_dir)), name="media")
app.include_router(auth.router)
app.include_router(studio.router)
app.include_router(render.router)
app.include_router(scheduler.router)
app.include_router(analytics.router)
app.include_router(admin.router)
app.include_router(settings_router.router)


def _seed() -> None:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        if settings.admin_password:
            admin_user = db.scalar(select(User).where(User.email == settings.admin_email))
            if not admin_user:
                db.add(
                    User(
                        email=settings.admin_email,
                        password_hash=hash_password(settings.admin_password),
                        full_name=settings.admin_name,
                        role="admin",
                        plan_tier="pro",
                        credits_balance=500,
                        email_verified=True,
                        is_active=True,
                        podcast_token=new_podcast_token(),
                    )
                )
        existing = {row.engine_id for row in db.scalars(select(ProviderCost)).all()}
        for engine_spec in VIDEO_ENGINES:
            if engine_spec.id not in existing:
                db.add(
                    ProviderCost(
                        engine_id=engine_spec.id,
                        cost_per_sec_usd=engine_spec.cost_per_sec_usd,
                        flat_cost_usd=engine_spec.flat_cost_per_video_usd,
                    )
                )
        db.commit()
    finally:
        db.close()


@app.on_event("startup")
def startup() -> None:
    _seed()
    start_scheduler()


@app.get("/api/health")
def health():
    return {"ok": True, "app": settings.app_name}


def _page(request: Request, name: str, public: bool = False):
    return templates.TemplateResponse(request, name, {"public_base": settings.public_base_url, "app_name": settings.app_name})


@app.get("/")
def landing(request: Request):
    return _page(request, "landing.html", public=True)


@app.get("/dashboard")
def dashboard(request: Request):
    return _page(request, "dashboard.html")


@app.get("/studio")
def studio_page(request: Request):
    return _page(request, "studio.html")


@app.get("/scheduler")
def scheduler_page(request: Request):
    return _page(request, "scheduler.html")


@app.get("/settings")
def settings_page(request: Request):
    return _page(request, "settings.html")


@app.get("/admin")
def admin_page(request: Request):
    return _page(request, "admin.html")
