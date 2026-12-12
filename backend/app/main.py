"""FastAPI application entrypoint for BriefReady."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router as api_router
from app.config import get_settings
from app.database import init_db
from app.core.guards import purge_old_failed, sweep_stale_jobs
from app import database


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    # Free hosts restart instances at will: never leave interrupted jobs stuck in "running",
    # and don't keep failed analyses (and their pasted text) around.
    db = database.SessionLocal()  # resolved at call time (test/engine swaps)
    try:
        sweep_stale_jobs(db, get_settings().stale_job_minutes)
        purge_old_failed(db)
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
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router)
    return app


app = create_app()
