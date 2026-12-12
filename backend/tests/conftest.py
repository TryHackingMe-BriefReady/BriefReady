"""Shared pytest fixtures for isolated DB and mock LLM testing."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.database import Base, build_engine
from app.main import app


@pytest.fixture()
def api_client(tmp_path, monkeypatch):
    db_file = tmp_path / "test_briefready.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_file.as_posix()}")
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    monkeypatch.setenv("MAX_DAILY_ANALYSES", "0")
    monkeypatch.setenv("RATE_LIMIT_PER_10MIN", "0")
    monkeypatch.setenv("CACHE_TTL_DAYS", "0")   
    get_settings.cache_clear()

    import app.database as db_mod
    import app.api.routes as routes_mod
    from sqlalchemy.orm import sessionmaker

    test_engine = build_engine(f"sqlite:///{db_file.as_posix()}")
    TestSession = sessionmaker(
        bind=test_engine, autoflush=False, autocommit=False, future=True
    )
    Base.metadata.create_all(bind=test_engine)

    monkeypatch.setattr(db_mod, "engine", test_engine)
    monkeypatch.setattr(db_mod, "SessionLocal", TestSession)
    monkeypatch.setattr(routes_mod, "SessionLocal", TestSession)

    def override_get_db():
        s = TestSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[db_mod.get_db] = override_get_db
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()
    test_engine.dispose()
    get_settings.cache_clear()
