"""Free-tier protection: per-IP rate limit, daily LLM capacity, stale-job expiry."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import AnalysisORM, ReplyORM, ShareSubmissionORM

_WINDOW_SECONDS = 600
_hits: dict[str, deque[float]] = defaultdict(deque)
_lock = threading.Lock()

CAPACITY_MESSAGE = (
    "This demo has reached its daily AI capacity. Sample requests still load instantly - "
    "try one, or come back tomorrow."
)
STALE_MESSAGE = (
    "This analysis was interrupted (the server restarted or timed out). "
    "Your request text is safe - press Retry to run it again."
)


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def reset_rate_limiter() -> None:
    with _lock:
        _hits.clear()


def check_rate_limit(ip: str, limit: int) -> None:
    if limit <= 0:
        return
    now = time.monotonic()
    with _lock:
        dq = _hits[ip]
        while dq and now - dq[0] > _WINDOW_SECONDS:
            dq.popleft()
        if len(dq) >= limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many analyses from your connection in the last few minutes. "
                "Please wait a bit, or open a sample request (samples are instant).",
            )
        dq.append(now)


def check_daily_capacity(db: Session, max_daily: int) -> None:
    if max_daily <= 0:
        return
    since = datetime.now(timezone.utc) - timedelta(hours=24)
    used = [
        r
        for r in db.execute(
            select(AnalysisORM.created_at).where(AnalysisORM.source == "llm")
        ).scalars()
        if _aware(r) >= since
    ]
    if len(used) >= max_daily:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=CAPACITY_MESSAGE
        )


def check_daily_reply_capacity(db: Session, max_daily: int) -> None:
    """Client replies spend AI quota too, so they count against the same daily cap."""
    if max_daily <= 0:
        return
    since = datetime.now(timezone.utc) - timedelta(hours=24)
    analyses = sum(
        1
        for r in db.execute(
            select(AnalysisORM.created_at).where(AnalysisORM.source == "llm")
        ).scalars()
        if _aware(r) >= since
    )
    replies = sum(
        1
        for r in db.execute(select(ReplyORM.created_at)).scalars()
        if _aware(r) >= since
    )
    if analyses + replies >= max_daily:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=CAPACITY_MESSAGE
        )


def purge_guest_analyses(db: Session, hours: int = 24) -> None:
    """Guests keep no history: drop their briefs after a day without changes.

    Rows with no owner at all (created before owner keys) are left alone.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    rows = db.execute(
        select(AnalysisORM).where(
            AnalysisORM.owner_hash.is_not(None),
            ~AnalysisORM.owner_hash.startswith("user:"),
            AnalysisORM.updated_at < cutoff,
        )
    ).scalars().all()
    for row in rows:
        db.query(ReplyORM).filter(ReplyORM.analysis_id == row.id).delete()
        db.query(ShareSubmissionORM).filter(ShareSubmissionORM.analysis_id == row.id).delete()
        db.delete(row)
    if rows:
        db.commit()


def _aware(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def expire_if_stale(row: AnalysisORM, minutes: int) -> bool:
    """Mark a long-silent running/pending job as failed. Returns True if changed."""
    if row.pipeline_status not in ("running", "pending") or minutes <= 0:
        return False
    if datetime.now(timezone.utc) - _aware(row.updated_at) < timedelta(minutes=minutes):
        return False
    row.pipeline_status = "failed"
    row.pipeline_stage = "interrupted"
    row.error_message = STALE_MESSAGE
    return True


def sweep_stale_jobs(db: Session, minutes: int) -> int:
    """Startup/lazy sweep so interrupted jobs never stay 'running' forever."""
    rows = db.execute(
        select(AnalysisORM).where(AnalysisORM.pipeline_status.in_(["running", "pending"]))
    ).scalars()
    changed = sum(1 for r in rows if expire_if_stale(r, minutes))
    if changed:
        db.commit()
    return changed


def purge_old_failed(db: Session, hours: int = 24) -> int:
    """Delete failed analyses (they still hold the pasted text) after `hours`."""
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    rows = [
        r
        for r in db.execute(
            select(AnalysisORM).where(AnalysisORM.pipeline_status == "failed")
        ).scalars()
        if _aware(r.updated_at) < cutoff
    ]
    for r in rows:
        db.delete(r)
    if rows:
        db.commit()
    return len(rows)