"""Free-tier resilience: cache, guards, stale jobs, quota fail-fast, migrations."""

from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta, timezone

import pytest
from pydantic import BaseModel
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.config import get_settings
from app.core import guards
from app.database import Base, init_db, normalize_database_url
from app.models import AnalysisORM
from app.providers.base import LLMQuotaError

TEXT = "I run a small bakery and need a website where people can order cakes online. Launch in 6 weeks."


@pytest.fixture()
def counting_client(api_client, monkeypatch):
    """api_client whose provider calls are counted; guards configurable per test."""
    import app.api.routes as routes_mod

    calls = {"n": 0}
    real_factory = routes_mod.get_llm_provider

    def counting_factory(settings):
        provider = real_factory(settings)
        original = provider.generate_json

        def wrapped(*a, **kw):
            calls["n"] += 1
            return original(*a, **kw)

        provider.generate_json = wrapped  # type: ignore[method-assign]
        return provider

    monkeypatch.setattr(routes_mod, "get_llm_provider", counting_factory)
    guards.reset_rate_limiter()
    return api_client, calls, monkeypatch


def test_identical_request_is_served_from_cache_without_llm_calls(counting_client) -> None:
    client, calls, mp = counting_client
    mp.setenv("CACHE_TTL_DAYS", "14")
    get_settings.cache_clear()

    first = client.post("/api/analyses", json={"original_text": TEXT})
    assert first.status_code == 201 and first.json()["source"] == "llm"
    calls_after_first = calls["n"]
    assert calls_after_first > 0

    second = client.post("/api/analyses", json={"original_text": TEXT})
    assert second.status_code == 201
    body = second.json()
    assert body["source"] == "cache" and body["pipeline_status"] == "completed"
    assert body["id"] != first.json()["id"]  # independent copy: edits/deletes don't collide
    assert calls["n"] == calls_after_first  # zero extra LLM calls
    assert [f["statement"] for f in body["findings"]] == [
        f["statement"] for f in first.json()["findings"]
    ]


def test_deleting_an_analysis_also_deletes_its_cache_entry(counting_client) -> None:
    client, calls, mp = counting_client
    mp.setenv("CACHE_TTL_DAYS", "14")
    get_settings.cache_clear()
    created = client.post("/api/analyses", json={"original_text": TEXT}).json()
    assert client.delete(f"/api/analyses/{created['id']}").status_code == 200
    before = calls["n"]
    again = client.post("/api/analyses", json={"original_text": TEXT}).json()
    assert again["source"] == "llm" and calls["n"] > before


def test_per_ip_rate_limit_returns_429(counting_client) -> None:
    client, _calls, mp = counting_client
    mp.setenv("RATE_LIMIT_PER_10MIN", "2")
    get_settings.cache_clear()
    guards.reset_rate_limiter()
    for i in range(2):
        assert client.post("/api/analyses", json={"original_text": f"{TEXT} v{i}"}).status_code == 201
    blocked = client.post("/api/analyses", json={"original_text": f"{TEXT} v99"})
    assert blocked.status_code == 429
    assert "sample" in blocked.json()["detail"].lower()


def test_daily_capacity_returns_429_but_cache_hits_still_work(counting_client) -> None:
    client, _calls, mp = counting_client
    mp.setenv("CACHE_TTL_DAYS", "14")
    mp.setenv("MAX_DAILY_ANALYSES", "1")
    get_settings.cache_clear()
    assert client.post("/api/analyses", json={"original_text": TEXT}).status_code == 201
    capped = client.post("/api/analyses", json={"original_text": TEXT + " Different."})
    assert capped.status_code == 429 and "capacity" in capped.json()["detail"].lower()
    cached = client.post("/api/analyses", json={"original_text": TEXT})
    assert cached.status_code == 201 and cached.json()["source"] == "cache"


def test_stale_running_job_is_marked_failed_on_read(api_client) -> None:
    import app.database as db_mod

    s = db_mod.SessionLocal()
    row = AnalysisORM(original_text=TEXT, pipeline_status="running", pipeline_stage="extracting")
    s.add(row)
    s.commit()
    row.updated_at = datetime.now(timezone.utc) - timedelta(minutes=30)
    s.commit()
    rid = row.id
    s.close()

    body = api_client.get(f"/api/analyses/{rid}").json()
    assert body["pipeline_status"] == "failed"
    assert "interrupted" in body["error_message"].lower()


def test_fresh_running_job_is_left_alone(api_client) -> None:
    import app.database as db_mod

    s = db_mod.SessionLocal()
    row = AnalysisORM(original_text=TEXT, pipeline_status="running", pipeline_stage="extracting")
    s.add(row)
    s.commit()
    rid = row.id
    s.close()
    assert api_client.get(f"/api/analyses/{rid}").json()["pipeline_status"] == "running"


def test_old_failed_rows_are_purged(api_client) -> None:
    import app.database as db_mod

    s = db_mod.SessionLocal()
    old = AnalysisORM(original_text="old failed", pipeline_status="failed")
    s.add(old)
    s.commit()
    old.updated_at = datetime.now(timezone.utc) - timedelta(hours=30)
    s.commit()
    assert guards.purge_old_failed(s, hours=24) == 1
    s.close()


def test_gemini_per_day_429_fails_fast_without_retrying(monkeypatch) -> None:
    from app.providers import gemini_provider as gp

    calls = {"n": 0}

    class _Boom(Exception):
        pass

    def boom(self, **_kw):
        calls["n"] += 1
        raise _Boom(
            "429 RESOURCE_EXHAUSTED GenerateRequestsPerDayPerProjectPerModel-FreeTier retry in 19h"
        )

    monkeypatch.setattr(gp.GeminiLLMProvider, "_invoke_once", boom)
    monkeypatch.setattr(gp.time, "sleep", lambda _s: pytest.fail("must not sleep on per-day 429"))
    provider = gp.GeminiLLMProvider(api_key="x")
    with pytest.raises(LLMQuotaError):
        provider._complete_raw(
            system_prompt="s", user_prompt="u", schema=BaseModel, temperature=0.1,
            timeout_seconds=5, step_name="t",
        )
    assert calls["n"] == 1


def test_postgres_urls_are_normalised_for_sqlalchemy2() -> None:
    assert normalize_database_url("postgres://u:p@h/db").startswith("postgresql+psycopg2://")
    assert normalize_database_url("postgresql://u:p@h/db?sslmode=require").startswith(
        "postgresql+psycopg2://"
    )
    assert normalize_database_url("sqlite:///x.db") == "sqlite:///x.db"


def test_old_database_without_new_columns_is_migrated(tmp_path) -> None:
    db_file = tmp_path / "old.db"
    con = sqlite3.connect(db_file)
    con.execute("CREATE TABLE analyses (id VARCHAR(36) PRIMARY KEY, original_text TEXT NOT NULL)")
    con.execute("INSERT INTO analyses (id, original_text) VALUES ('a', 'x')")
    con.commit()
    con.close()
    eng = create_engine(f"sqlite:///{db_file.as_posix()}", future=True)
    init_db(eng)
    with eng.connect() as conn:
        cols = {r[1] for r in conn.execute(text("PRAGMA table_info(analyses)"))}
    assert {"dev_flow", "notices", "source"} <= cols
    eng.dispose()