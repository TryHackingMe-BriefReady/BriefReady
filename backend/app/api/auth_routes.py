"""Accounts: password, Google and GitHub sign-in with signed bearer tokens."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import time
from datetime import date, datetime, timezone
from urllib.parse import urlencode
from uuid import uuid4

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import Date, DateTime, String, func, or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.core.guards import check_rate_limit, client_ip
from app.database import Base, get_db
from app.models import AnalysisORM

router = APIRouter(prefix="/api/auth", tags=["auth"])
logger = logging.getLogger(__name__)

TOKEN_DAYS = 7
STATE_COOKIE = "br_oauth_nonce"
_SECRET = os.getenv("AUTH_SECRET", "").strip()
if not _SECRET:
    _SECRET = secrets.token_hex(32)
    logger.warning("AUTH_SECRET is not set: sign-ins end when the server restarts.")


DEMO_USERNAME = "demo"
DEMO_EMAIL = "demo@briefready.app"


class UserORM(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    username: Mapped[str] = mapped_column(String(30), unique=True, nullable=False)
    email: Mapped[str] = mapped_column(String(254), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    password_hash: Mapped[str | None] = mapped_column(String(200))
    google_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    github_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


# ----------------------------------------------------------------- tokens & passwords
def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def sign(data: dict, seconds: int) -> str:
    body = _b64(json.dumps({**data, "exp": int(time.time()) + seconds}).encode())
    mac = _b64(hmac.new(_SECRET.encode(), body.encode(), hashlib.sha256).digest())
    return f"{body}.{mac}"


def unsign(token: str, kind: str) -> dict | None:
    try:
        body, mac = token.split(".")
        good = _b64(hmac.new(_SECRET.encode(), body.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(mac.encode(), good.encode()):
            return None
        data = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    except (ValueError, TypeError):
        return None
    return data if data.get("kind") == kind and data["exp"] > time.time() else None


def _session_token(user: UserORM) -> str:
    return sign({"kind": "session", "sub": user.id}, TOKEN_DAYS * 86400)


def hash_password(password: str, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"{salt.hex()}${digest.hex()}"


def _password_ok(password: str, stored: str | None) -> bool:
    # Hash even for unknown users so timing does not reveal which accounts exist.
    salt = bytes.fromhex(stored.split("$")[0]) if stored else b"0" * 16
    return hmac.compare_digest(hash_password(password, salt), stored or "")


def current_user_id(request: Request) -> str | None:
    """User id from the bearer token; None for guests; 401 for a bad or expired token."""
    header = request.headers.get("authorization", "")
    if not header.lower().startswith("bearer "):
        return None
    data = unsign(header[7:].strip(), "session")
    if not data:
        raise HTTPException(status_code=401, detail="Your session has ended. Please sign in again.")
    return data["sub"]


# ----------------------------------------------------------------- password accounts
class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    username: str
    email: str
    name: str
    date_of_birth: date | None


class AuthOut(BaseModel):
    token: str
    user: UserOut


class SignUp(BaseModel):
    model_config = ConfigDict(extra="forbid")

    username: str
    email: str = Field(max_length=254)
    name: str = Field(max_length=80)
    date_of_birth: date
    password: str = Field(min_length=8, max_length=128)

    @field_validator("username")
    @classmethod
    def _username(cls, v: str) -> str:
        v = v.strip().lower()
        if not re.fullmatch(r"[a-z0-9_]{3,30}", v):
            raise ValueError("Username: 3-30 letters, numbers or underscores.")
        return v

    @field_validator("email")
    @classmethod
    def _email(cls, v: str) -> str:
        v = v.strip().lower()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", v):
            raise ValueError("Enter a valid email address.")
        return v

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Enter your name.")
        return v.strip()

    @field_validator("date_of_birth")
    @classmethod
    def _dob(cls, v: date) -> date:
        if not date(1900, 1, 1) <= v < date.today():
            raise ValueError("Enter a valid date of birth.")
        return v


class SignIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    login: str = Field(max_length=254)
    password: str = Field(max_length=128)


def _limit(request: Request) -> None:
    try:
        check_rate_limit("auth:" + client_ip(request), 10)
    except HTTPException as exc:
        raise HTTPException(429, "Too many attempts. Please wait a few minutes.") from exc


@router.post("/signup", response_model=AuthOut, status_code=201)
def sign_up(payload: SignUp, request: Request, db: Session = Depends(get_db)):
    _limit(request)
    if payload.username == DEMO_USERNAME or payload.email == DEMO_EMAIL:
        raise HTTPException(409, "That username or email is already registered.")
    user = UserORM(
        **payload.model_dump(exclude={"password"}),
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(409, "That username or email is already registered.") from exc
    return AuthOut(token=_session_token(user), user=UserOut.model_validate(user))


@router.post("/signin", response_model=AuthOut)
def sign_in(payload: SignIn, request: Request, db: Session = Depends(get_db)):
    _limit(request)
    login = payload.login.strip().lower()
    user = db.query(UserORM).filter(or_(UserORM.username == login, UserORM.email == login)).first()
    if user and user.username == DEMO_USERNAME and not demo_enabled():
        user = None
    if not _password_ok(payload.password, user.password_hash if user else None):
        raise HTTPException(401, "Wrong username, email or password.")
    return AuthOut(token=_session_token(user), user=UserOut.model_validate(user))


# ----------------------------------------------------------------- demo account (for judges)
def demo_enabled() -> bool:
    """On by default. Set DEMO_ENABLED=false to switch the demo account off."""
    return os.getenv("DEMO_ENABLED", "true").strip().lower() not in {"0", "false", "no", "off"}


def _demo_password() -> str:
    return os.getenv("DEMO_PASSWORD", "").strip() or "BriefReady-Demo-2026"


def _ensure_demo_user(db: Session) -> UserORM:
    """Create the demo user on first use and keep its password in step with DEMO_PASSWORD."""
    password = _demo_password()
    user = db.query(UserORM).filter(UserORM.username == DEMO_USERNAME).first()
    if user is None:
        user = UserORM(
            username=DEMO_USERNAME,
            email=DEMO_EMAIL,
            name="Demo Judge",
            date_of_birth=date(2000, 1, 1),
            password_hash=hash_password(password),
        )
        db.add(user)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            user = db.query(UserORM).filter(UserORM.username == DEMO_USERNAME).first()
    elif not _password_ok(password, user.password_hash):
        user.password_hash = hash_password(password)
        db.commit()
    if user is None:
        raise HTTPException(503, "The demo account is not available right now.")
    return user


@router.get("/demo")
def demo_status() -> dict:
    """Lets the sign-in dialog know whether to offer the one-click demo button."""
    return {"enabled": demo_enabled()}


@router.post("/demo", response_model=AuthOut)
def demo_sign_in(request: Request, db: Session = Depends(get_db)):
    """One-click sign-in to the shared demo account."""
    if not demo_enabled():
        raise HTTPException(404, "The demo account is not available.")
    _limit(request)
    user = _ensure_demo_user(db)
    return AuthOut(token=_session_token(user), user=UserOut.model_validate(user))


@router.get("/me", response_model=UserOut)
def me(request: Request, db: Session = Depends(get_db)):
    user_id = current_user_id(request)
    user = db.get(UserORM, user_id) if user_id else None
    if user is None:
        raise HTTPException(401, "Not signed in.")
    return user


@router.post("/claim")
def claim_guest_briefs(request: Request, db: Session = Depends(get_db)) -> dict:
    """Move briefs made as a guest in this tab into the signed-in account."""
    user_id = current_user_id(request)
    key = request.headers.get("x-owner-key", "").strip()
    if not user_id or len(key) < 32:
        return {"claimed": 0}
    count = (
        db.query(AnalysisORM)
        .filter(AnalysisORM.owner_hash == hashlib.sha256(key.encode()).hexdigest())
        .update({"owner_hash": f"user:{user_id}"})
    )
    db.commit()
    return {"claimed": count}


# ----------------------------------------------------------------- Google & GitHub
PROVIDERS = {
    "google": {
        "authorize": "https://accounts.google.com/o/oauth2/v2/auth",
        "token": "https://oauth2.googleapis.com/token",
        "scope": "openid email profile",
    },
    "github": {
        "authorize": "https://github.com/login/oauth/authorize",
        "token": "https://github.com/login/oauth/access_token",
        "scope": "read:user user:email",
    },
}


def _credentials(provider: str) -> tuple[str, str]:
    prefix = provider.upper()
    return (
        os.getenv(f"{prefix}_CLIENT_ID", "").strip(),
        os.getenv(f"{prefix}_CLIENT_SECRET", "").strip(),
    )


def _backend_url() -> str:
    return os.getenv("BACKEND_URL", "http://localhost:8000").rstrip("/")


def _frontend(fragment: dict) -> RedirectResponse:
    base = os.getenv("FRONTEND_URL", "http://localhost:5173").rstrip("/")
    return RedirectResponse(f"{base}/#{urlencode(fragment)}", status_code=302)


def _redirect_uri(provider: str) -> str:
    return f"{_backend_url()}/api/auth/{provider}/callback"


@router.get("/providers")
def enabled_providers() -> list[str]:
    return [p for p in PROVIDERS if all(_credentials(p))]


@router.get("/{provider}/start")
def oauth_start(provider: str, nonce: str = ""):
    if provider not in enabled_providers() or not re.fullmatch(r"[\w-]{16,64}", nonce):
        raise HTTPException(404, "Sign-in method not available.")
    state = sign({"kind": "state", "nonce": nonce, "p": provider}, 600)
    query = urlencode(
        {
            "client_id": _credentials(provider)[0],
            "redirect_uri": _redirect_uri(provider),
            "response_type": "code",
            "scope": PROVIDERS[provider]["scope"],
            "state": state,
        }
    )
    response = RedirectResponse(f"{PROVIDERS[provider]['authorize']}?{query}", status_code=302)
    response.set_cookie(
        STATE_COOKIE, nonce, max_age=600, httponly=True, samesite="lax",
        secure=_backend_url().startswith("https"),
    )
    return response


def fetch_profile(provider: str, code: str) -> dict:
    """Exchange the code and return {id, email, name, username} with a verified email."""
    client_id, client_secret = _credentials(provider)
    with httpx.Client(timeout=15, headers={"Accept": "application/json"}) as http:
        res = http.post(
            PROVIDERS[provider]["token"],
            data={
                "client_id": client_id,
                "client_secret": client_secret,
                "code": code,
                "redirect_uri": _redirect_uri(provider),
                "grant_type": "authorization_code",
            },
        )
        res.raise_for_status()
        auth = {"Authorization": f"Bearer {res.json()['access_token']}"}

        def get(url: str):
            r = http.get(url, headers=auth)
            r.raise_for_status()
            return r.json()

        if provider == "google":
            me_ = get("https://openidconnect.googleapis.com/v1/userinfo")
            email = me_["email"] if me_.get("email_verified") else None
            return {"id": me_["sub"], "email": email, "name": me_.get("name"),
                    "username": (email or "user").split("@")[0]}
        me_ = get("https://api.github.com/user")
        emails = get("https://api.github.com/user/emails")
        email = next((e["email"] for e in emails if e["primary"] and e["verified"]), None)
        return {"id": str(me_["id"]), "email": email, "name": me_.get("name"),
                "username": me_["login"]}


def _find_or_create(db: Session, provider: str, profile: dict) -> UserORM | str:
    column = f"{provider}_id"
    user = db.query(UserORM).filter(getattr(UserORM, column) == profile["id"]).first()
    if user:
        return user
    if not profile["email"]:
        return "no_verified_email"
    email = profile["email"].lower()
    user = db.query(UserORM).filter(func.lower(UserORM.email) == email).first()
    if user:
        # Password sign-up does not verify email, so never auto-link to such an account:
        # someone could have registered this address before its real owner arrived.
        if user.password_hash:
            return "use_password"
        setattr(user, column, profile["id"])
    else:
        base = re.sub(r"[^a-z0-9_]", "", profile["username"].lower())[:20] or "user"
        username = base
        while len(username) < 3 or db.query(UserORM).filter(UserORM.username == username).first():
            username = f"{base}_{secrets.token_hex(3)}"
        user = UserORM(
            username=username,
            email=email,
            name=(profile["name"] or username)[:80],
            **{column: profile["id"]},
        )
        db.add(user)
    db.commit()
    return user


@router.get("/{provider}/callback")
def oauth_callback(
    provider: str,
    request: Request,
    code: str = "",
    state: str = "",
    db: Session = Depends(get_db),
):
    data = unsign(state, "state")
    nonce = request.cookies.get(STATE_COOKIE, "")
    if not code or not data or data["p"] != provider or data["nonce"] != nonce:
        return _frontend({"auth_error": "failed"})
    try:
        result = _find_or_create(db, provider, fetch_profile(provider, code))
    except (httpx.HTTPError, KeyError, ValueError, IntegrityError):
        db.rollback()
        logger.exception("OAuth sign-in failed for %s", provider)
        return _frontend({"auth_error": "failed"})
    if isinstance(result, str):
        response = _frontend({"auth_error": result})
    else:
        response = _frontend({"auth": _session_token(result), "nonce": nonce})
    response.delete_cookie(STATE_COOKIE)
    return response