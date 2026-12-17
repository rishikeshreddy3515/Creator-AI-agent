from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.time import utcnow
from app.db.session import Base

JsonType = JSON().with_variant(JSONB, "postgresql")


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    password_hash: Mapped[str] = mapped_column(String(512), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    creator: Mapped["Creator | None"] = relationship(back_populates="user", uselist=False, cascade="all, delete-orphan")
    refresh_tokens: Mapped[list["RefreshToken"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    password_reset_tokens: Mapped[list["PasswordResetToken"]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="refresh_tokens")


class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    user: Mapped["User"] = relationship(back_populates="password_reset_tokens")


class Creator(Base):
    __tablename__ = "creators"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(120), default="Creator", nullable=False)
    niche: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    audience: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    tone: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    goal: Mapped[str] = mapped_column(String(32), default="growth", nullable=False)  # money|fame|growth|other
    languages: Mapped[list[str]] = mapped_column(JsonType, default=list, nullable=False)
    platforms: Mapped[list[str]] = mapped_column(JsonType, default=list, nullable=False)
    topics_to_avoid: Mapped[list[str]] = mapped_column(JsonType, default=list, nullable=False)
    persona_json: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict, nullable=False)
    persona_embedding: Mapped[list[float]] = mapped_column(JsonType, default=list, nullable=False)
    feedback_weights_json: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict, nullable=False)
    agent_status: Mapped[str] = mapped_column(String(24), default="running", nullable=False)  # running|paused
    email_digest_timing: Mapped[str] = mapped_column(String(32), default="daily_morning", nullable=False)
    email_alerts_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    last_agent_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    onboarded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    user: Mapped["User"] = relationship(back_populates="creator")
    persona_answers: Mapped[list["PersonaAnswer"]] = relationship(back_populates="creator", cascade="all, delete-orphan")
    topic_ideas: Mapped[list["TopicIdea"]] = relationship(back_populates="creator", cascade="all, delete-orphan")
    drafts: Mapped[list["Draft"]] = relationship(back_populates="creator", cascade="all, delete-orphan")
    brands: Mapped[list["Brand"]] = relationship(back_populates="creator", cascade="all, delete-orphan")
    deals: Mapped[list["Deal"]] = relationship(back_populates="creator", cascade="all, delete-orphan")
    notifications: Mapped[list["Notification"]] = relationship(back_populates="creator", cascade="all, delete-orphan")


class PersonaAnswer(Base):
    __tablename__ = "persona_answers"
    __table_args__ = (UniqueConstraint("creator_id", "question_key", name="uq_creator_question"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    creator_id: Mapped[int] = mapped_column(ForeignKey("creators.id", ondelete="CASCADE"), nullable=False, index=True)
    question_key: Mapped[str] = mapped_column(String(64), nullable=False)
    answer_text: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    creator: Mapped["Creator"] = relationship(back_populates="persona_answers")


class PlatformSource(Base):
    __tablename__ = "platform_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    platform: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    collector_class: Mapped[str] = mapped_column(String(120), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    quota_used_today: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    quota_daily_limit: Mapped[int] = mapped_column(Integer, default=10000, nullable=False)
    quota_reset_date: Mapped[date] = mapped_column(Date, default=lambda: utcnow().date(), nullable=False)
    last_run_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ScrapedItem(Base):
    __tablename__ = "scraped_items"
    __table_args__ = (UniqueConstraint("platform", "external_id", name="uq_platform_external_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    platform: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    external_id: Mapped[str] = mapped_column(String(128), nullable=False)
    url: Mapped[str] = mapped_column(String(512), nullable=False)
    title: Mapped[str] = mapped_column(String(400), nullable=False)
    creator_handle: Mapped[str] = mapped_column(String(120), nullable=False)
    niche: Mapped[str] = mapped_column(String(120), default="General", nullable=False, index=True)
    views: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    likes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    comments: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    shares: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    velocity: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    scraped_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    region: Mapped[str] = mapped_column(String(16), default="US", nullable=False)
    raw: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(JsonType, default=list, nullable=False)


class TopicIdea(Base):
    __tablename__ = "topic_ideas"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    creator_id: Mapped[int] = mapped_column(ForeignKey("creators.id", ondelete="CASCADE"), nullable=False, index=True)
    source_item_ids: Mapped[list[int]] = mapped_column(JsonType, default=list, nullable=False)
    platforms: Mapped[list[str]] = mapped_column(JsonType, default=list, nullable=False)
    title: Mapped[str] = mapped_column(String(280), nullable=False)
    angle: Mapped[str] = mapped_column(Text, nullable=False)
    hook: Mapped[str] = mapped_column(Text, nullable=False)
    outline: Mapped[list[str]] = mapped_column(JsonType, default=list, nullable=False)
    format: Mapped[str] = mapped_column(String(64), default="Short", nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    creator: Mapped["Creator"] = relationship(back_populates="topic_ideas")
    score: Mapped["IdeaScore | None"] = relationship(back_populates="idea", uselist=False, cascade="all, delete-orphan")
    drafts: Mapped[list["Draft"]] = relationship(back_populates="idea", cascade="all, delete-orphan")


class IdeaScore(Base):
    __tablename__ = "idea_scores"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    idea_id: Mapped[int] = mapped_column(ForeignKey("topic_ideas.id", ondelete="CASCADE"), unique=True, nullable=False)
    relevance: Mapped[float] = mapped_column(Float, nullable=False)
    virality: Mapped[float] = mapped_column(Float, nullable=False)
    goal_fit: Mapped[float] = mapped_column(Float, nullable=False)
    novelty: Mapped[float] = mapped_column(Float, nullable=False)
    feasibility: Mapped[float] = mapped_column(Float, nullable=False)
    total: Mapped[float] = mapped_column(Float, nullable=False, index=True)
    validated: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    noul_checks: Mapped[dict[str, float]] = mapped_column(JsonType, default=dict, nullable=False)
    jev_choice_prob: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    jev_confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    low_confidence_fallback: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    rule_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    scored_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    idea: Mapped["TopicIdea"] = relationship(back_populates="score")


class Draft(Base):
    __tablename__ = "drafts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    creator_id: Mapped[int] = mapped_column(ForeignKey("creators.id", ondelete="CASCADE"), nullable=False, index=True)
    idea_id: Mapped[int] = mapped_column(ForeignKey("topic_ideas.id", ondelete="CASCADE"), nullable=False, index=True)
    rank: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(24), default="suggested", nullable=False)  # suggested|accepted|rejected|saved|posted
    is_jev_top5: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_final_pick: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    rule_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    why_picked: Mapped[str] = mapped_column(Text, default="", nullable=False)
    batch_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    generated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    creator: Mapped["Creator"] = relationship(back_populates="drafts")
    idea: Mapped["TopicIdea"] = relationship(back_populates="drafts")
    feedbacks: Mapped[list["PostFeedback"]] = relationship(back_populates="draft", cascade="all, delete-orphan")


class PostFeedback(Base):
    __tablename__ = "post_feedback"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    draft_id: Mapped[int] = mapped_column(ForeignKey("drafts.id", ondelete="CASCADE"), nullable=False, index=True)
    posted_url: Mapped[str] = mapped_column(String(512), nullable=False)
    views: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    likes: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    comments: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    shares: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    watch_time_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    reported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    draft: Mapped["Draft"] = relationship(back_populates="feedbacks")


class Brand(Base):
    __tablename__ = "brands"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    creator_id: Mapped[int] = mapped_column(ForeignKey("creators.id", ondelete="CASCADE"), nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    contact_name: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    contact_email: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    agency_name: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    agency_number: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    category: Mapped[str] = mapped_column(String(80), default="General", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    creator: Mapped["Creator"] = relationship(back_populates="brands")
    deals: Mapped[list["Deal"]] = relationship(back_populates="brand", cascade="all, delete-orphan")


class Deal(Base):
    __tablename__ = "deals"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    creator_id: Mapped[int] = mapped_column(ForeignKey("creators.id", ondelete="CASCADE"), nullable=False, index=True)
    brand_id: Mapped[int] = mapped_column(ForeignKey("brands.id", ondelete="CASCADE"), nullable=False, index=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    agency_name: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    agency_number: Mapped[str] = mapped_column(String(64), default="", nullable=False)
    price_amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="INR", nullable=False)
    gst_percent: Mapped[float] = mapped_column(Float, default=18.0, nullable=False)
    gst_amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    total_amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    payment_terms_days: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    invoice_date: Mapped[date] = mapped_column(Date, nullable=False)
    due_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    status: Mapped[str] = mapped_column(
        String(24), default="invoiced", nullable=False
    )  # negotiating|active|invoiced|paid|overdue|cancelled
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    creator: Mapped["Creator"] = relationship(back_populates="deals")
    brand: Mapped["Brand"] = relationship(back_populates="deals")
    reminders: Mapped[list["DealReminder"]] = relationship(back_populates="deal", cascade="all, delete-orphan")
    payments: Mapped[list["Payment"]] = relationship(back_populates="deal", cascade="all, delete-orphan")


class DealReminder(Base):
    __tablename__ = "deal_reminders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    deal_id: Mapped[int] = mapped_column(ForeignKey("deals.id", ondelete="CASCADE"), nullable=False, index=True)
    audience: Mapped[str] = mapped_column(String(24), nullable=False)  # creator|brand
    kind: Mapped[str] = mapped_column(String(48), nullable=False)  # due_7d|due_1d|due_today|overdue_3d|custom
    remind_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    channel: Mapped[str] = mapped_column(String(24), default="email", nullable=False)

    deal: Mapped["Deal"] = relationship(back_populates="reminders")


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    deal_id: Mapped[int] = mapped_column(ForeignKey("deals.id", ondelete="CASCADE"), nullable=False, index=True)
    amount: Mapped[float] = mapped_column(Numeric(12, 2), nullable=False)
    received_at: Mapped[date] = mapped_column(Date, nullable=False)
    method: Mapped[str] = mapped_column(String(64), default="Bank Transfer", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)

    deal: Mapped["Deal"] = relationship(back_populates="payments")


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    creator_id: Mapped[int] = mapped_column(ForeignKey("creators.id", ondelete="CASCADE"), nullable=False, index=True)
    kind: Mapped[str] = mapped_column(String(48), nullable=False)  # new_drafts|payment_due_soon|payment_overdue|budget_alert|agent_event
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    link: Mapped[str] = mapped_column(String(200), default="/topics", nullable=False)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    creator: Mapped["Creator"] = relationship(back_populates="notifications")


class JobLog(Base):
    __tablename__ = "jobs_log"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    job_name: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default="running", nullable=False)  # running|success|failed|skipped
    stats: Mapped[dict[str, Any]] = mapped_column(JsonType, default=dict, nullable=False)


class TokenUsage(Base):
    __tablename__ = "token_usage"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    creator_id: Mapped[int | None] = mapped_column(ForeignKey("creators.id", ondelete="SET NULL"), nullable=True, index=True)
    job_name: Mapped[str] = mapped_column(String(80), nullable=False)
    model: Mapped[str] = mapped_column(String(80), nullable=False)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    cost_est: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    cached: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class JevRule(Base):
    __tablename__ = "jev_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    version: Mapped[int] = mapped_column(Integer, unique=True, nullable=False)
    yaml_text: Mapped[str] = mapped_column(Text, nullable=False)
    active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
