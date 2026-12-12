from datetime import datetime

from sqlalchemy import (
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    role: Mapped[str] = mapped_column(Enum("user", "admin", name="user_role"), default="user")
    plan_tier: Mapped[str] = mapped_column(Enum("free", "creator", "pro", name="plan_tier"), default="free")
    credits_balance: Mapped[float] = mapped_column(Numeric(10, 2), default=0)
    email_verified: Mapped[bool] = mapped_column(Boolean, default=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    voice_id: Mapped[str] = mapped_column(String(40), default="th_female")
    podcast_token: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    keys = relationship("UserApiKey", back_populates="user", cascade="all, delete-orphan")
    projects = relationship("Project", back_populates="user", cascade="all, delete-orphan")


class UserApiKey(Base):
    __tablename__ = "user_api_keys"
    __table_args__ = (UniqueConstraint("user_id", "provider", name="uq_user_provider"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    provider: Mapped[str] = mapped_column(
        Enum("gemini", "claude", "openai", "veo", "kling", "runway", "elevenlabs", name="api_provider"),
        nullable=False,
    )
    encrypted_key: Mapped[str] = mapped_column(Text, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    user = relationship("User", back_populates="keys")


class Project(Base):
    __tablename__ = "projects"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    content_type: Mapped[str] = mapped_column(
        Enum("explainer", "podcast", "coaching", "short_tip", name="content_type"),
        nullable=False,
    )
    source_type: Mapped[str] = mapped_column(
        Enum("url", "pdf", "audio", "topic_prompt", "text", name="source_type"),
        nullable=False,
    )
    source_content: Mapped[str | None] = mapped_column(Text)
    llm_provider: Mapped[str] = mapped_column(String(50), default="local")
    video_engine: Mapped[str] = mapped_column(String(50), default="hybrid_motion")
    aspect_ratio: Mapped[str] = mapped_column(Enum("16:9", "9:16", "1:1", name="aspect_ratio"), default="16:9")
    voice_id: Mapped[str] = mapped_column(String(40), default="th_female")
    subtitle_style: Mapped[str] = mapped_column(Enum("minimal", "karaoke", name="subtitle_style"), default="minimal")
    status: Mapped[str] = mapped_column(
        Enum("draft", "queued", "processing", "completed", "failed", name="project_status"),
        default="draft",
    )
    progress_percent: Mapped[int] = mapped_column(Integer, default=0)
    current_step: Mapped[str | None] = mapped_column(String(120))
    output_video_url: Mapped[str | None] = mapped_column(Text)
    estimated_cost: Mapped[float] = mapped_column(Numeric(10, 4), default=0)
    error_message: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    user = relationship("User", back_populates="projects")
    scenes = relationship(
        "ProjectScene",
        back_populates="project",
        cascade="all, delete-orphan",
        order_by="ProjectScene.scene_order",
    )
    schedules = relationship("PublishSchedule", back_populates="project", cascade="all, delete-orphan")


class ProjectScene(Base):
    __tablename__ = "project_scenes"
    __table_args__ = (UniqueConstraint("project_id", "scene_order", name="uq_scene_order"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    scene_order: Mapped[int] = mapped_column(Integer, nullable=False)
    narration_text: Mapped[str] = mapped_column(Text, nullable=False)
    on_screen_text: Mapped[str | None] = mapped_column(String(255))
    visual_prompt: Mapped[str | None] = mapped_column(Text)
    asset_url: Mapped[str | None] = mapped_column(Text)
    audio_url: Mapped[str | None] = mapped_column(Text)
    duration_sec: Mapped[float] = mapped_column(Numeric(6, 2), default=5)
    project = relationship("Project", back_populates="scenes")


class PublishSchedule(Base):
    __tablename__ = "publish_schedules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    platform: Mapped[str] = mapped_column(
        Enum("youtube", "tiktok", "facebook", "instagram", "spotify_rss", name="publish_platform"),
        nullable=False,
    )
    scheduled_time: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    post_title: Mapped[str | None] = mapped_column(String(255))
    post_description: Mapped[str | None] = mapped_column(Text)
    publish_status: Mapped[str] = mapped_column(
        Enum("scheduled", "published", "failed", name="publish_status"),
        default="scheduled",
    )
    platform_post_id: Mapped[str | None] = mapped_column(String(150))
    status_note: Mapped[str | None] = mapped_column(String(500))
    views_count: Mapped[int] = mapped_column(Integer, default=0)
    subscribers_gained: Mapped[int] = mapped_column(Integer, default=0)
    retention_rate: Mapped[float | None] = mapped_column(Numeric(5, 2))
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime)
    project = relationship("Project", back_populates="schedules")


class ProviderCost(Base):
    __tablename__ = "provider_costs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    engine_id: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    cost_per_sec_usd: Mapped[float] = mapped_column(Numeric(8, 4), default=0)
    flat_cost_usd: Mapped[float] = mapped_column(Numeric(8, 4), default=0)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class JobLog(Base):
    __tablename__ = "job_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    level: Mapped[str] = mapped_column(String(16), default="info")
    message: Mapped[str] = mapped_column(String(500), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class PasswordReset(Base):
    __tablename__ = "password_resets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime)
