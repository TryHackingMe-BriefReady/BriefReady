"""Persistent cache of fresh pipeline results (saves free-tier LLM quota).

Key = SHA-256 of the exact request text, so quote offsets always stay valid. Only
non-degraded results are stored, and deleting an analysis also deletes its cache entry.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.models import PipelineCacheORM
from app.pipeline.orchestrator import PipelineResult
from app.schemas import (
    BriefSections,
    ClassificationSummary,
    DeliverableItem,
    DependencyHint,
    DevFlowGraph,
    Finding,
    QuestionItem,
    RecommendedItem,
    VerificationWarning,
)


def hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def result_to_payload(r: PipelineResult) -> dict:
    dump = lambda items: [i.model_dump(mode="json") for i in items]  # noqa: E731
    return {
        "classification": r.classification.model_dump(mode="json"),
        "findings": dump(r.findings),
        "recommended": dump(r.recommended),
        "dependency_hints": dump(r.dependency_hints),
        "deliverables": dump(r.deliverables),
        "questions": dump(r.questions),
        "brief": r.brief.model_dump(mode="json"),
        "dev_flow": r.dev_flow.model_dump(mode="json"),
        "warnings": dump(r.warnings),
        "quotes_verified_count": r.quotes_verified_count,
        "quotes_total_count": r.quotes_total_count,
        "notices": list(r.notices),
    }


def payload_to_result(p: dict) -> PipelineResult:
    return PipelineResult(
        classification=ClassificationSummary.model_validate(p["classification"]),
        findings=[Finding.model_validate(x) for x in p["findings"]],
        recommended=[RecommendedItem.model_validate(x) for x in p["recommended"]],
        dependency_hints=[DependencyHint.model_validate(x) for x in p["dependency_hints"]],
        deliverables=[DeliverableItem.model_validate(x) for x in p["deliverables"]],
        questions=[QuestionItem.model_validate(x) for x in p["questions"]],
        brief=BriefSections.model_validate(p["brief"]),
        dev_flow=DevFlowGraph.model_validate(p["dev_flow"]),
        warnings=[VerificationWarning.model_validate(x) for x in p["warnings"]],
        quotes_verified_count=int(p["quotes_verified_count"]),
        quotes_total_count=int(p["quotes_total_count"]),
        notices=list(p.get("notices") or []),
    )


def get_cached_result(db: Session, text: str, ttl_days: int) -> PipelineResult | None:
    if ttl_days <= 0:
        return None
    row = db.get(PipelineCacheORM, hash_text(text))
    if row is None:
        return None
    created = row.created_at
    if created.tzinfo is None:
        created = created.replace(tzinfo=timezone.utc)
    if datetime.now(timezone.utc) - created > timedelta(days=ttl_days):
        db.delete(row)
        db.commit()
        return None
    try:
        return payload_to_result(row.payload)
    except Exception:  # corrupt / outdated schema: ignore and recompute
        db.delete(row)
        db.commit()
        return None


def store_result(db: Session, text: str, result: PipelineResult, ttl_days: int) -> None:
    """Best-effort store; never raises. Degraded results (notices) are not cached."""
    if ttl_days <= 0 or result.notices:
        return
    try:
        key = hash_text(text)
        payload = result_to_payload(result)
        row = db.get(PipelineCacheORM, key)
        if row is None:
            db.add(PipelineCacheORM(text_hash=key, payload=payload))
        else:
            row.payload = payload
            row.created_at = datetime.now(timezone.utc)
        db.commit()
    except Exception:
        db.rollback()


def delete_cached(db: Session, text: str) -> None:
    row = db.get(PipelineCacheORM, hash_text(text))
    if row is not None:
        db.delete(row)
        db.commit()