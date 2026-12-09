"""Smoke tests for FastAPI health endpoint and SQLite persistence setup."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app


def test_health_endpoint_returns_ok() -> None:
    with TestClient(app) as client:
        resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["database"] in {"sqlite", "postgresql"}
    assert isinstance(data["provider"], str)
