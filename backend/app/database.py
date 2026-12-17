"""SQLAlchemy engine and session management (SQLite default, Postgres-swappable)."""

from __future__ import annotations

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""


def normalize_database_url(url: str) -> str:
    """Accept provider-style Postgres URLs (postgres://, postgresql://) for SQLAlchemy 2."""
    if url.startswith("postgres://"):
        return "postgresql+psycopg2://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg2://" + url[len("postgresql://") :]
    return url


def build_engine(database_url: str | None = None):
    url = normalize_database_url(database_url or get_settings().database_url)
    if url.startswith("sqlite"):
        return create_engine(url, connect_args={"check_same_thread": False}, future=True)
    # Free-tier Postgres (e.g. Neon) suspends idle compute and drops idle connections:
    # pre-ping + recycle avoids "SSL connection has been closed unexpectedly" on wake-up.
    return create_engine(
        url,
        future=True,
        pool_pre_ping=True,
        pool_recycle=300,
        pool_size=3,
        max_overflow=2,
    )


engine = build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)


# Safe additive migrations (no Alembic needed): column -> DDL.
_ADDITIVE_COLUMNS: dict[str, str] = {
    "owner_hash": "VARCHAR(64)",
    "estimate": "JSON",
    "dev_flow": "JSON NOT NULL DEFAULT '{}'",
    "notices": "JSON NOT NULL DEFAULT '[]'",
    "source": "VARCHAR(16) NOT NULL DEFAULT 'llm'",
}


def init_db(target_engine=None) -> None:
    """Create database tables if they do not exist and apply safe additive migrations."""
    from sqlalchemy import inspect, text
    from app import models  # noqa: F401

    eng = target_engine or engine
    Base.metadata.create_all(bind=eng)

    inspector = inspect(eng)
    if "analyses" in inspector.get_table_names():
        cols = {c["name"] for c in inspector.get_columns("analyses")}
        for name, ddl in _ADDITIVE_COLUMNS.items():
            if name not in cols:
                with eng.begin() as conn:
                    conn.execute(text(f"ALTER TABLE analyses ADD COLUMN {name} {ddl}"))


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
