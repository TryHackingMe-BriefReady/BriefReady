"""Accounts, per-user history, guest isolation and OAuth safety."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

import app.api.auth_routes as auth
import app.database as db_mod
from app.core.guards import purge_guest_analyses, reset_rate_limiter
from app.models import AnalysisORM

GUEST = {"X-Owner-Key": "g" * 40}
TEXT = "Need a simple one-page static website for our bakery soon."
USER = {
    "username": "asha", "email": "asha@example.com", "name": "Asha",
    "date_of_birth": "2001-04-05", "password": "correct horse",
}


def _signup(client, **extra) -> dict:
    reset_rate_limiter()
    res = client.post("/api/auth/signup", json={**USER, **extra})
    assert res.status_code == 201, res.text
    return {"Authorization": f"Bearer {res.json()['token']}"}


def _create(client, headers) -> str:
    return client.post("/api/analyses", json={"original_text": TEXT}, headers=headers).json()["id"]


def test_signup_signin_and_duplicates(api_client):
    _signup(api_client)
    assert api_client.post("/api/auth/signup", json=USER).status_code == 409
    for login in ("asha", "ASHA@example.com"):
        res = api_client.post("/api/auth/signin", json={"login": login, "password": USER["password"]})
        assert res.status_code == 200
    bad = api_client.post("/api/auth/signin", json={"login": "asha", "password": "nope"})
    assert bad.status_code == 401


def test_history_is_per_account(api_client):
    mine = _signup(api_client)
    other = _signup(api_client, username="ben", email="ben@example.com")
    brief = _create(api_client, mine)
    assert [r["id"] for r in api_client.get("/api/analyses", headers=mine).json()] == [brief]
    for headers in (other, GUEST):
        assert api_client.get("/api/analyses", headers=headers).json() == []
        assert api_client.get(f"/api/analyses/{brief}", headers=headers).status_code == 404


def test_guest_briefs_move_to_account_on_claim(api_client):
    brief = _create(api_client, GUEST)
    mine = _signup(api_client)
    res = api_client.post("/api/auth/claim", headers={**mine, **GUEST})
    assert res.json() == {"claimed": 1}
    assert api_client.get(f"/api/analyses/{brief}", headers=mine).status_code == 200
    assert api_client.get(f"/api/analyses/{brief}", headers=GUEST).status_code == 404


def test_bad_token_is_rejected(api_client):
    res = api_client.get("/api/analyses", headers={"Authorization": "Bearer x.y"})
    assert res.status_code == 401


def test_only_old_guest_briefs_are_purged(api_client):
    mine = _signup(api_client)
    guest, saved = _create(api_client, GUEST), _create(api_client, mine)
    with db_mod.SessionLocal() as db:
        old = datetime.now(timezone.utc) - timedelta(hours=30)
        db.query(AnalysisORM).update({"updated_at": old})
        db.commit()
        purge_guest_analyses(db)
        assert db.get(AnalysisORM, guest) is None
        assert db.get(AnalysisORM, saved) is not None


def _oauth(api_client, monkeypatch, email, nonce="n" * 32, state_nonce=None):
    monkeypatch.setenv("GOOGLE_CLIENT_ID", "id")
    monkeypatch.setenv("GOOGLE_CLIENT_SECRET", "secret")
    monkeypatch.setattr(
        auth, "fetch_profile",
        lambda p, c: {"id": "g-1", "email": email, "name": "Asha", "username": "asha"},
    )
    start = api_client.get(
        f"/api/auth/google/start?nonce={state_nonce or nonce}", follow_redirects=False
    )
    state = parse_qs(urlparse(start.headers["location"]).query)["state"][0]
    api_client.cookies.clear()
    api_client.cookies.set(auth.STATE_COOKIE, nonce)
    res = api_client.get(
        f"/api/auth/google/callback?code=c&state={state}", follow_redirects=False
    )
    return parse_qs(urlparse(res.headers["location"]).fragment)


def test_oauth_creates_account(api_client, monkeypatch):
    token = _oauth(api_client, monkeypatch, "new@example.com")["auth"][0]
    me = api_client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.json()["email"] == "new@example.com"


def test_oauth_refuses_wrong_browser_and_password_accounts(api_client, monkeypatch):
    other = _oauth(api_client, monkeypatch, "a@example.com", state_nonce="z" * 32)
    assert other["auth_error"] == ["failed"]
    _signup(api_client)
    assert _oauth(api_client, monkeypatch, USER["email"])["auth_error"] == ["use_password"]
