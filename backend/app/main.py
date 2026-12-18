"""FastAPI application entrypoint for BriefReady."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware

from app import database
from app.api.auth_routes import router as auth_router
from app.api.handoff_routes import router as handoff_router
from app.api.routes import router as api_router
from app.api.share_routes import router as share_router
from app.config import get_settings
from app.core.guards import purge_guest_analyses, purge_old_failed, sweep_stale_jobs
from app.database import init_db


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    # Free hosts restart instances at will: never leave interrupted jobs stuck in "running",
    # and don't keep failed analyses (and their pasted text) around.
    db = database.SessionLocal()  # resolved at call time (test/engine swaps)
    try:
        sweep_stale_jobs(db, get_settings().stale_job_minutes)
        purge_old_failed(db)
        purge_guest_analyses(db)
    finally:
        db.close()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="BriefReady API",
        version="0.1.0",
        description="Evidence-backed client request analyzer and draft brief generator.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_origin_regex=r"https://brief-ready-.*\.vercel\.app",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault(
            "Referrer-Policy", "strict-origin-when-cross-origin"
        )
        return response

    app.include_router(api_router)
    app.include_router(share_router)
    app.include_router(auth_router)
    app.include_router(handoff_router)
    return app


app = create_app()
