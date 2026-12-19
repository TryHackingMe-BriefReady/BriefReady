"""SQLAlchemy ORM models for BriefReady."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import JSON, DateTime, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class AnalysisORM(Base):
    """Persisted client request analysis, verified findings, and editable outputs."""

    __tablename__ = "analyses"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid4())
    )
    original_text: Mapped[str] = mapped_column(Text, nullable=False)
    owner_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)

    # Classification metadata
    category: Mapped[str] = mapped_column(String(64), nullable=False, default="general")
    detected_category: Mapped[str] = mapped_column(
        String(64), nullable=False, default="general"
    )
    project_type: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    objective: Mapped[str] = mapped_column(Text, nullable=False, default="")
    target_users: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    confidence: Mapped[float] = mapped_column(Float, nullable=False, default=0.0)
    category_overridden: Mapped[bool] = mapped_column(
        nullable=False, default=False
    )

    # Pipeline state / progress
    pipeline_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default="pending"
    )
    pipeline_stage: Mapped[str] = mapped_column(
        String(64), nullable=False, default="queued"
    )
    pipeline_step: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    pipeline_total_steps: Mapped[int] = mapped_column(
        Integer, nullable=False, default=8
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Structured analysis payload (stored as JSON for SQLite/Postgres portability)
    findings: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    recommended: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    dependency_hints: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    deliverables: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    questions: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    brief: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    warnings: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    dev_flow: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    # Developer-entered effort, rates and risk ranges (Handoff Pack)
    estimate: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    # Degraded-mode notices (e.g. AI wording step unavailable) and result provenance
    notices: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    source: Mapped[str] = mapped_column(String(16), nullable=False, default="llm")

    # Quote verification summary counters
    quotes_verified_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )
    quotes_total_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )


class ReplyORM(Base):
    """A client follow-up message (v2, v3, ...) analysed against a locked baseline.

    ``baseline`` is a snapshot of the analysis state taken immediately BEFORE this reply
    was applied. The first reply's snapshot is therefore the untouched version 1.
    """

    __tablename__ = "analysis_replies"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid4())
    )
    analysis_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=2)
    reply_text: Mapped[str] = mapped_column(Text, nullable=False)
    baseline: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    result: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class PipelineCacheORM(Base):
    """Cache of fresh pipeline results keyed by the exact request text (saves LLM quota)."""

    __tablename__ = "pipeline_cache"

    text_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    payload: Mapped[dict] = mapped_column(JSON, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )


class ShareSubmissionORM(Base):
    """Raw client answers submitted via a share link, awaiting engineer analysis."""

    __tablename__ = "analysis_share_submissions"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid4())
    )
    analysis_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    share_token: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    reply_text: Mapped[str] = mapped_column(Text, nullable=False)
    answers: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    direct_answers: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    extra: Mapped[str] = mapped_column(Text, nullable=False, default="")
    # "pending" | "analysing" | "analysed"
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="pending")
    reply_version: Mapped[int | None] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=_utcnow
    )
    analysed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
