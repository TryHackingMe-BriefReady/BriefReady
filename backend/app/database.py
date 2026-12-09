"""SQLAlchemy engine and session management (SQLite default, Postgres-swappable)."""

from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""


def build_engine(database_url: str | None = None):
    url = database_url or get_settings().database_url
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_engine(url, connect_args=connect_args, future=True)


engine = build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


def init_db(target_engine=None) -> None:
    """Create database tables if they do not exist and apply safe additive migrations."""
    from sqlalchemy import inspect, text
    from app import models  # noqa: F401

    eng = target_engine or engine
    Base.metadata.create_all(bind=eng)

    inspector = inspect(eng)
    if "analyses" in inspector.get_table_names():
        cols = {c["name"] for c in inspector.get_columns("analyses")}
        if "dev_flow" not in cols:
            with eng.begin() as conn:
                conn.execute(
                    text("ALTER TABLE analyses ADD COLUMN dev_flow JSON NOT NULL DEFAULT '{}'")
                )


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
