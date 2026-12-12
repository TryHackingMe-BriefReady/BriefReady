"""Application configuration loaded from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = Path(__file__).resolve().parents[1]

load_dotenv(PROJECT_ROOT / ".env")
load_dotenv(BACKEND_ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    app_env: str
    log_level: str
    cors_origins: list[str]
    database_url: str
    llm_provider: str
    llm_api_key: str
    llm_model: str
    llm_temperature: float
    llm_timeout_seconds: float
    max_input_chars: int
    low_confidence_threshold: float
    kb_dir: Path
    max_daily_analyses: int
    rate_limit_per_10min: int
    cache_ttl_days: int
    stale_job_minutes: int


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    raw_origins = os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
    )
    cors_origins = [o.strip() for o in raw_origins.split(",") if o.strip()]

    raw_temp = float(os.getenv("LLM_TEMPERATURE", "0.1"))
    # Enforce spec guardrail: temperature <= 0.2
    clamped_temp = min(max(raw_temp, 0.0), 0.2)

    return Settings(
        app_env=os.getenv("APP_ENV", "development"),
        log_level=os.getenv("LOG_LEVEL", "INFO"),
        cors_origins=cors_origins,
        database_url=os.getenv("DATABASE_URL", "sqlite:///./briefready.db"),
        llm_provider=os.getenv("LLM_PROVIDER", "gemini").strip().lower(),
        llm_api_key=os.getenv("LLM_API_KEY", "").strip(),
        llm_model=os.getenv("LLM_MODEL", "gemini-3.5-flash-lite").strip(),
        llm_temperature=clamped_temp,
        llm_timeout_seconds=float(os.getenv("LLM_TIMEOUT_SECONDS", "45")),
        max_input_chars=int(os.getenv("MAX_INPUT_CHARS", "5000")),
        low_confidence_threshold=float(os.getenv("LOW_CONFIDENCE_THRESHOLD", "0.6")),
        kb_dir=Path(os.getenv("KB_DIR", str(PROJECT_ROOT / "kb"))),
        # Free-tier protection (0 disables a guard)
        max_daily_analyses=int(os.getenv("MAX_DAILY_ANALYSES", "120")),
        rate_limit_per_10min=int(os.getenv("RATE_LIMIT_PER_10MIN", "10")),
        cache_ttl_days=int(os.getenv("CACHE_TTL_DAYS", "14")),
        stale_job_minutes=int(os.getenv("STALE_JOB_MINUTES", "10")),
    )
