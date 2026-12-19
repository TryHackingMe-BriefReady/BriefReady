"""FastAPI routes for BriefReady analyses, categories, progress, and health."""

from __future__ import annotations

import asyncio
import copy
import json
import logging
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, status
from fastapi.responses import Response, StreamingResponse
from sqlalchemy import text
from sqlalchemy.orm import Session, object_session

from app.api.owner import owner_hash, require_owner
from app.config import get_settings
from app.core.derived_signals import (
    build_brief_sections,
    build_deliverables_from_findings,
    build_dev_flow,
    build_questions_from_open_items,
    compute_coverage,
    compute_readiness,
)
from app.core.evidence_check import assess_evidence
from app.core.file_extractor import extract_text_from_upload
from app.core.guards import (
    check_daily_capacity,
    check_daily_reply_capacity,
    check_rate_limit,
    purge_guest_analyses,
    client_ip,
    expire_if_stale,
)
from app.core.kb_loader import get_category_kb, list_categories
from app.core.pdf_builder import (
    assess_dev_plan,
    decode_base64_image,
    render_dev_plan_docx,
    render_dev_plan_pdf,
    render_diagram_only_pdf,
)
from app.core.priority_engine import assign_priorities
from app.core.result_cache import delete_cached, get_cached_result, store_result
from app.database import SessionLocal, get_db
from app.core.reply_engine import readiness_snapshot
from app.models import AnalysisORM, ReplyORM, ShareSubmissionORM
from app.pipeline.orchestrator import BriefReadyPipeline, PipelineResult
from app.pipeline.reply_pipeline import ReplyPipeline, recompute_outputs
from app.providers.base import LLMProviderError, LLMQuotaError, LLMTimeoutError
from app.providers.factory import get_llm_provider
from app.schemas import (
    MAX_REPLIES_PER_ANALYSIS,
    AnalysisCreateRequest,
    AnalysisListItem,
    AnalysisPatchRequest,
    AnalysisResponse,
    BaselineResponse,
    BriefSections,
    CategoryInfo,
    ClassificationSummary,
    DeliverableItem,
    DependencyHint,
    DevFlowGraph,
    DevPlanAssessment,
    DevPlanExportRequest,
    DiagramPdfExportRequest,
    Finding,
    HealthResponse,
    PendingReplyAnswer,
    PendingShareReply,
    ProgressResponse,
    QuestionItem,
    RecommendedItem,
    ReplyCreateRequest,
    ReplyRecord,
    ScopeDiffSummary,
    TextExtractRequest,
    TextExtractResponse,
    VerificationWarning,
)

router = APIRouter(
    prefix="/api", tags=["briefready"], dependencies=[Depends(require_owner)]
)
logger = logging.getLogger(__name__)


def _decode_diagram_or_400(raw_b64: str | None) -> bytes | None:
    try:
        return decode_base64_image(raw_b64)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _empty_brief() -> dict:
    empty = {
        "overview": {"title": "Overview", "content": "To be confirmed", "provenance": "to_be_confirmed", "edited_by_user": False},
        "objective": {"title": "Objective", "content": "To be confirmed", "provenance": "to_be_confirmed", "edited_by_user": False},
        "users_roles": {"title": "Users & Roles", "content": "To be confirmed", "provenance": "to_be_confirmed", "edited_by_user": False},
        "confirmed_requirements": {"title": "Confirmed Requirements", "content": "To be confirmed", "provenance": "to_be_confirmed", "edited_by_user": False},
        "unclear_items": {"title": "Unclear & Conflicting Items", "content": "To be confirmed", "provenance": "to_be_confirmed", "edited_by_user": False},
        "missing_decisions": {"title": "Missing Decisions", "content": "To be confirmed", "provenance": "to_be_confirmed", "edited_by_user": False},
        "developer_confirmed_answers": {"title": "Developer-Confirmed Answers", "content": "To be confirmed", "provenance": "to_be_confirmed", "edited_by_user": False},
        "deliverables": {"title": "Deliverables", "content": "To be confirmed", "provenance": "to_be_confirmed", "edited_by_user": False},
        "timeline": {"title": "Timeline", "content": "To be confirmed", "provenance": "to_be_confirmed", "edited_by_user": False},
        "budget": {"title": "Budget", "content": "To be confirmed", "provenance": "to_be_confirmed", "edited_by_user": False},
        "definition_of_done": {"title": "Definition of Done", "content": "To be confirmed", "provenance": "to_be_confirmed", "edited_by_user": False},
        "out_of_scope_deferred": {"title": "Out of Scope / Deferred", "content": "None recorded.", "provenance": "to_be_confirmed", "edited_by_user": False},
    }
    return empty


def _apply_result_to_orm(row: AnalysisORM, result: PipelineResult) -> None:
    cls = result.classification
    row.category = cls.category
    row.detected_category = cls.detected_category
    row.project_type = cls.project_type
    row.objective = cls.objective
    row.target_users = cls.target_users
    row.confidence = cls.confidence
    row.category_overridden = cls.category_overridden

    row.findings = [f.model_dump(mode="json") for f in result.findings]
    row.recommended = [r.model_dump(mode="json") for r in result.recommended]
    row.dependency_hints = [h.model_dump(mode="json") for h in result.dependency_hints]
    row.deliverables = [d.model_dump(mode="json") for d in result.deliverables]
    row.questions = [q.model_dump(mode="json") for q in result.questions]
    row.brief = result.brief.model_dump(mode="json")
    row.dev_flow = result.dev_flow.model_dump(mode="json")
    row.warnings = [w.model_dump(mode="json") for w in result.warnings]
    row.notices = list(result.notices)
    row.quotes_verified_count = result.quotes_verified_count
    row.quotes_total_count = result.quotes_total_count
    row.pipeline_status = "completed"
    row.pipeline_stage = "completed"
    row.pipeline_step = 8
    row.error_message = None


def _orm_to_response(row: AnalysisORM) -> AnalysisResponse:
    findings = [Finding.model_validate(f) for f in (row.findings or [])]
    recommended = [RecommendedItem.model_validate(r) for r in (row.recommended or [])]
    dependency_hints = [
        DependencyHint.model_validate(h) for h in (row.dependency_hints or [])
    ]
    deliverables = [DeliverableItem.model_validate(d) for d in (row.deliverables or [])]
    questions = [QuestionItem.model_validate(q) for q in (row.questions or [])]
    brief_dict = row.brief if row.brief else _empty_brief()
    brief = BriefSections.model_validate(brief_dict)
    dev_flow = (
        DevFlowGraph.model_validate(row.dev_flow)
        if row.dev_flow and row.dev_flow.get("nodes") is not None
        else build_dev_flow(
            ClassificationSummary(
                category=row.category,
                detected_category=row.detected_category,
                project_type=row.project_type,
                objective=row.objective,
                target_users=row.target_users or [],
                confidence=row.confidence,
                category_overridden=row.category_overridden,
            ),
            findings,
            deliverables,
        )
    )
    warnings = [VerificationWarning.model_validate(w) for w in (row.warnings or [])]
    replies = _load_reply_records(row)
    pending_replies = _load_pending_replies(row)

    return AnalysisResponse(
        id=row.id,
        original_text=row.original_text,
        classification=ClassificationSummary(
            category=row.category,
            detected_category=row.detected_category,
            project_type=row.project_type,
            objective=row.objective,
            target_users=row.target_users or [],
            confidence=row.confidence,
            category_overridden=row.category_overridden,
        ),
        pipeline_status=row.pipeline_status,
        pipeline_stage=row.pipeline_stage,
        pipeline_step=row.pipeline_step,
        pipeline_total_steps=row.pipeline_total_steps,
        error_message=row.error_message,
        findings=findings,
        recommended=recommended,
        dependency_hints=dependency_hints,
        deliverables=deliverables,
        questions=questions,
        brief=brief,
        warnings=warnings,
        readiness=compute_readiness(findings),
        coverage=compute_coverage(findings),
        dev_flow=dev_flow,
        notices=list(row.notices or []),
        source=row.source or "llm",
        quotes_verified_count=row.quotes_verified_count,
        quotes_total_count=row.quotes_total_count,
        replies=replies,
        pending_replies=pending_replies,
        current_version=1 + len(replies),
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _load_reply_rows(row: AnalysisORM) -> list[ReplyORM]:
    session = object_session(row)
    if session is None:
        return []
    return (
        session.query(ReplyORM)
        .filter(ReplyORM.analysis_id == row.id)
        .order_by(ReplyORM.version.asc())
        .all()
    )


def _load_reply_records(row: AnalysisORM) -> list[ReplyRecord]:
    records: list[ReplyRecord] = []
    for r in _load_reply_rows(row):
        records.append(
            ReplyRecord.model_validate(
                {
                    "id": r.id,
                    "version": r.version,
                    "reply_text": r.reply_text,
                    "created_at": r.created_at,
                    **(r.result or {}),
                }
            )
        )
    return records


def _load_pending_replies(row: AnalysisORM) -> list[PendingShareReply]:
    session = object_session(row)
    if session is None:
        return []
    rows = (
        session.query(ShareSubmissionORM)
        .filter(
            ShareSubmissionORM.analysis_id == row.id,
            ShareSubmissionORM.status.in_(("pending", "analysing")),
        )
        .order_by(ShareSubmissionORM.created_at.asc())
        .all()
    )
    return [
        PendingShareReply(
            id=sub.id,
            share_token=sub.share_token,
            answers=[PendingReplyAnswer.model_validate(a) for a in (sub.answers or [])],
            extra=sub.extra or "",
            reply_text=sub.reply_text,
            created_at=sub.created_at,
        )
        for sub in rows
    ]


def _fail_job(db: Session, analysis_id: str, stage: str, message: str) -> None:
    db.rollback()
    row = db.get(AnalysisORM, analysis_id)
    if row:
        row.pipeline_status = "failed"
        row.pipeline_stage = stage
        row.error_message = message
        db.commit()


def _execute_pipeline_job(analysis_id: str) -> None:
    """Background execution helper updating real stage progress in SQLite."""
    db = SessionLocal()
    try:
        row = db.get(AnalysisORM, analysis_id)
        if row is None:
            return
        settings = get_settings()
        provider = get_llm_provider(settings)
        pipeline = BriefReadyPipeline(provider=provider, settings=settings)

        def on_progress(step: int, stage: str) -> None:
            row.pipeline_status = "running"
            row.pipeline_step = step
            row.pipeline_stage = stage
            db.commit()

        result = pipeline.run(row.original_text, progress_cb=on_progress)
        _apply_result_to_orm(row, result)
        db.commit()
        store_result(db, row.original_text, result, settings.cache_ttl_days)
    except LLMTimeoutError as exc:
        _fail_job(db, analysis_id, "timeout", str(exc))
    except LLMQuotaError as exc:
        _fail_job(db, analysis_id, "quota", str(exc))
    except LLMProviderError as exc:
        _fail_job(db, analysis_id, "error", str(exc))
    except ValueError:
        logger.exception("Pipeline produced unreadable output for job %s", analysis_id)
        _fail_job(
            db,
            analysis_id,
            "error",
            "The AI's answer could not be read this time. Please try again.",
        )
    except Exception:
        logger.exception("Unexpected error in pipeline job %s", analysis_id)
        _fail_job(
            db,
            analysis_id,
            "error",
            "Unexpected error while running the analysis pipeline. Please retry.",
        )
    finally:
        db.close()


@router.get("/health", response_model=HealthResponse)
def health_check(db: Session = Depends(get_db)) -> HealthResponse:
    settings = get_settings()
    db.execute(text("SELECT 1"))
    db_kind = "postgresql" if "postgres" in settings.database_url else "sqlite"
    return HealthResponse(
        status="ok",
        provider=settings.llm_provider,
        database=db_kind,
    )


@router.get("/categories", response_model=list[CategoryInfo])
def get_categories() -> list[CategoryInfo]:
    settings = get_settings()
    return list_categories(settings.kb_dir)


@router.post("/extract-text", response_model=TextExtractResponse)
def extract_uploaded_text(payload: TextExtractRequest) -> TextExtractResponse:
    try:
        text, truncated = extract_text_from_upload(
            payload.filename, payload.content_base64
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return TextExtractResponse(
        filename=payload.filename,
        text=text,
        char_count=len(text),
        truncated=truncated,
    )


@router.get("/analyses", response_model=list[AnalysisListItem])
def list_analyses(
    request: Request,
    limit: int = Query(default=20, ge=1, le=50),
    q: str = Query(default="", max_length=120),
    db: Session = Depends(get_db),
) -> list[AnalysisListItem]:
    owner = owner_hash(request)
    if owner is None:
        return []
    rows = (
        db.query(AnalysisORM)
        .filter(AnalysisORM.owner_hash == owner)
        .order_by(AnalysisORM.updated_at.desc())
        .limit(100 if q.strip() else limit)
        .all()
    )
    query_lower = q.strip().lower()
    items: list[AnalysisListItem] = []
    for row in rows:
        if query_lower:
            haystack = (
                f"{row.original_text} {row.project_type} {row.category}"
            ).lower()
            if query_lower not in haystack:
                continue
        findings = [Finding.model_validate(f) for f in (row.findings or [])]
        readiness = compute_readiness(findings)
        preview = " ".join(row.original_text.split())
        if len(preview) > 140:
            preview = preview[:137] + "..."
        items.append(
            AnalysisListItem(
                id=row.id,
                original_text_preview=preview,
                category=row.category,
                project_type=row.project_type,
                confidence=row.confidence,
                pipeline_status=row.pipeline_status,
                ready_signal=readiness.ready_signal,
                status_label=readiness.status_label,
                quotes_verified_count=row.quotes_verified_count,
                quotes_total_count=row.quotes_total_count,
                open_critical_count=readiness.open_critical_count,
                open_conflict_count=readiness.open_conflict_count,
                created_at=row.created_at,
                updated_at=row.updated_at,
            )
        )
        if len(items) >= limit:
            break
    return items


@router.post(
    "/analyses",
    response_model=AnalysisResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_analysis(
    payload: AnalysisCreateRequest,
    background_tasks: BackgroundTasks,
    request: Request,
    background: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> AnalysisResponse:
    settings = get_settings()
    purge_guest_analyses(db)  # always-on hosts rarely restart

    # 1) Identical request already analysed: answer instantly, spending no LLM quota.
    cached = get_cached_result(db, payload.original_text, settings.cache_ttl_days)
    if cached is not None:
        cached_row = AnalysisORM(
            id=str(uuid4()),
            original_text=payload.original_text,
            source="cache",
            owner_hash=owner_hash(request),
            brief=_empty_brief(),
        )
        _apply_result_to_orm(cached_row, cached)
        db.add(cached_row)
        db.commit()
        db.refresh(cached_row)
        return _orm_to_response(cached_row)

    # 2) Free-tier protection before any LLM call is made
    check_rate_limit(client_ip(request), settings.rate_limit_per_10min)
    check_daily_capacity(db, settings.max_daily_analyses)

    analysis_id = str(uuid4())
    row = AnalysisORM(
        id=analysis_id,
        original_text=payload.original_text,
        owner_hash=owner_hash(request),
        pipeline_status="running",
        pipeline_stage="validating_input",
        pipeline_step=1,
        pipeline_total_steps=8,
        brief=_empty_brief(),
    )
    db.add(row)
    db.commit()
    db.refresh(row)

    if background:
        background_tasks.add_task(_execute_pipeline_job, analysis_id)
        return _orm_to_response(row)

    try:
        provider = get_llm_provider(settings)
        pipeline = BriefReadyPipeline(provider=provider, settings=settings)

        def on_progress(step: int, stage: str) -> None:
            row.pipeline_step = step
            row.pipeline_stage = stage
            db.commit()

        result = pipeline.run(row.original_text, progress_cb=on_progress)
        _apply_result_to_orm(row, result)
        db.commit()
        store_result(db, row.original_text, result, settings.cache_ttl_days)
        db.refresh(row)
        return _orm_to_response(row)
    except LLMQuotaError as exc:
        row.pipeline_status = "failed"
        row.pipeline_stage = "quota"
        row.error_message = str(exc)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc)
        ) from exc
    except LLMTimeoutError as exc:
        row.pipeline_status = "failed"
        row.pipeline_stage = "timeout"
        row.error_message = str(exc)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail=str(exc),
        ) from exc
    except LLMProviderError as exc:
        row.pipeline_status = "failed"
        row.pipeline_stage = "error"
        row.error_message = str(exc)
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=str(exc),
        ) from exc


@router.get("/analyses/{analysis_id}", response_model=AnalysisResponse)
def get_analysis(analysis_id: str, db: Session = Depends(get_db)) -> AnalysisResponse:
    row = db.get(AnalysisORM, analysis_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    if expire_if_stale(row, get_settings().stale_job_minutes):
        db.commit()
    return _orm_to_response(row)


@router.get("/analyses/{analysis_id}/progress")
async def get_analysis_progress(
    analysis_id: str,
    request: Request,
    stream: bool = Query(default=False),
    db: Session = Depends(get_db),
):
    row = db.get(AnalysisORM, analysis_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    if expire_if_stale(row, get_settings().stale_job_minutes):
        db.commit()

    wants_sse = stream or "text/event-stream" in request.headers.get("accept", "")
    if not wants_sse:
        return ProgressResponse(
            id=row.id,
            pipeline_status=row.pipeline_status,
            pipeline_stage=row.pipeline_stage,
            pipeline_step=row.pipeline_step,
            pipeline_total_steps=row.pipeline_total_steps,
            error_message=row.error_message,
        )

    async def event_stream():
        for _ in range(120):
            s = SessionLocal()
            try:
                cur = s.get(AnalysisORM, analysis_id)
                if cur is None:
                    yield f"data: {json.dumps({'error': 'not_found'})}\n\n"
                    return
                payload = ProgressResponse(
                    id=cur.id,
                    pipeline_status=cur.pipeline_status,
                    pipeline_stage=cur.pipeline_stage,
                    pipeline_step=cur.pipeline_step,
                    pipeline_total_steps=cur.pipeline_total_steps,
                    error_message=cur.error_message,
                ).model_dump(mode="json")
                yield f"data: {json.dumps(payload)}\n\n"
                if cur.pipeline_status in ("completed", "failed"):
                    return
            finally:
                s.close()
            await asyncio.sleep(0.25)

    return StreamingResponse(event_stream(), media_type="text/event-stream")


@router.patch("/analyses/{analysis_id}", response_model=AnalysisResponse)
def patch_analysis(
    analysis_id: str,
    payload: AnalysisPatchRequest,
    db: Session = Depends(get_db),
) -> AnalysisResponse:
    row = db.get(AnalysisORM, analysis_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Analysis not found.")

    findings = [Finding.model_validate(f) for f in (row.findings or [])]
    recommended = [RecommendedItem.model_validate(r) for r in (row.recommended or [])]
    deliverables = [DeliverableItem.model_validate(d) for d in (row.deliverables or [])]
    questions = [QuestionItem.model_validate(q) for q in (row.questions or [])]
    brief = BriefSections.model_validate(row.brief or _empty_brief())
    classification = ClassificationSummary(
        category=row.category,
        detected_category=row.detected_category,
        project_type=row.project_type,
        objective=row.objective,
        target_users=row.target_users or [],
        confidence=row.confidence,
        category_overridden=row.category_overridden,
    )

    settings = get_settings()

    # 1. Apply finding patches (status is NEVER overwritten by user actions)
    if payload.finding_patches:
        patches_by_id = {p.id: p for p in payload.finding_patches}
        updated_findings: list[Finding] = []
        for f in findings:
            p = patches_by_id.get(f.id)
            if p is None:
                updated_findings.append(f)
                continue
            if p.delete:
                continue
            updates: dict = {}
            if p.statement is not None and p.statement.strip():
                new_statement = p.statement.strip()
                updates["statement"] = new_statement
                updates["edited_by_user"] = True
                updates["client_confirmed"] = False  # the client saw the old wording
                if f.status in ("confirmed", "conflicting"):
                    # Re-check support so fixing flagged wording clears the review badge.
                    flags = assess_evidence(new_statement, [q.text for q in f.quotes])
                    updates["evidence_flags"] = flags
                    updates["evidence_strength"] = "review" if flags else "strong"
            if p.note is not None:
                updates["note"] = p.note
                updates["edited_by_user"] = True
            if p.priority is not None:
                updates["priority"] = p.priority
                updates["edited_by_user"] = True
            if p.resolution is not None:
                res = p.resolution
                if res.state == "resolved" and res.resolved_at is None:
                    res = res.model_copy(
                        update={"resolved_at": datetime.now(timezone.utc)}
                    )
                updates["resolution"] = res
            updated_findings.append(f.model_copy(update=updates))
        findings = updated_findings

    # 2. Apply explicit brief section edits
    if payload.brief_patches:
        for sec_key, sec_patch in payload.brief_patches.items():
            if hasattr(brief, sec_key):
                cur_sec = getattr(brief, sec_key)
                setattr(
                    brief,
                    sec_key,
                    cur_sec.model_copy(
                        update={
                            "content": sec_patch.content,
                            "provenance": "edited_by_user",
                            "edited_by_user": True,
                        }
                    ),
                )

    if payload.deliverables is not None:
        deliverables = payload.deliverables
    if payload.questions is not None:
        questions = payload.questions
    if payload.recommended is not None:
        recommended = payload.recommended
    if payload.dev_flow is not None:
        row.dev_flow = payload.dev_flow.model_dump(mode="json")

    # 3. Handle category override: re-run steps 5-8 only, preserving original_text
    if payload.category_override and payload.category_override != row.category:
        valid_ids = {c.id for c in list_categories(settings.kb_dir)}
        if payload.category_override not in valid_ids:
            raise HTTPException(
                status_code=400,
                detail=f"Unknown category '{payload.category_override}'.",
            )
        try:
            provider = get_llm_provider(settings)
            pipeline = BriefReadyPipeline(provider=provider, settings=settings)

            def on_progress(step: int, stage: str) -> None:
                row.pipeline_step = step
                row.pipeline_stage = stage
                db.commit()

            result = pipeline.rerun_from_override(
                original_text=row.original_text,
                new_category=payload.category_override,
                previous_classification=classification,
                existing_findings=findings,
                existing_brief=brief,
                existing_deliverables=deliverables,
                progress_cb=on_progress,
            )
            _apply_result_to_orm(row, result)
            db.commit()
            db.refresh(row)
            return _orm_to_response(row)
        except LLMTimeoutError as exc:
            raise HTTPException(status_code=504, detail=str(exc)) from exc
        except LLMProviderError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

    # 4. Recompute deterministic priority/brief/checklist/questions after edits
    kb = get_category_kb(row.category, settings.kb_dir)
    findings = assign_priorities(findings, kb)
    if payload.deliverables is None:
        deliverables = build_deliverables_from_findings(
            findings, existing_deliverables=deliverables
        )
    if payload.questions is None:
        questions = build_questions_from_open_items(
            findings, recommended, existing_questions=questions
        )
    brief = build_brief_sections(
        classification, findings, deliverables, existing_brief=brief
    )
    if payload.dev_flow is None:
        existing_flow = (
            DevFlowGraph.model_validate(row.dev_flow)
            if row.dev_flow and row.dev_flow.get("nodes") is not None
            else None
        )
        has_user_edits = bool(
            existing_flow
            and any(n.edited_by_user or n.status == "user_added" for n in existing_flow.nodes)
        )
        if not has_user_edits:
            row.dev_flow = build_dev_flow(
                classification, findings, deliverables
            ).model_dump(mode="json")

    row.findings = [f.model_dump(mode="json") for f in findings]
    row.recommended = [r.model_dump(mode="json") for r in recommended]
    row.deliverables = [d.model_dump(mode="json") for d in deliverables]
    row.questions = [q.model_dump(mode="json") for q in questions]
    row.brief = brief.model_dump(mode="json")
    db.commit()
    db.refresh(row)
    return _orm_to_response(row)


@router.post(
    "/analyses/{analysis_id}/replies",
    response_model=AnalysisResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_client_reply(
    analysis_id: str,
    payload: ReplyCreateRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> AnalysisResponse:
    """Analyse a client's follow-up message (v2, v3, ...) against the locked baseline.

    Version 1 (the original text and its findings) is never modified. Answered questions
    are resolved only when the AI's quote is found verbatim in the reply.
    """
    settings = get_settings()
    row = db.get(AnalysisORM, analysis_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    if row.pipeline_status != "completed":
        raise HTTPException(
            status_code=409,
            detail="Wait for the analysis to finish before adding a client reply.",
        )
    existing_replies = _load_reply_rows(row)
    if len(existing_replies) >= MAX_REPLIES_PER_ANALYSIS:
        raise HTTPException(
            status_code=400,
            detail=(
                f"This brief already has {MAX_REPLIES_PER_ANALYSIS} client replies. "
                "Start a new analysis for further changes."
            ),
        )
    check_rate_limit(client_ip(request), settings.rate_limit_per_10min)
    check_daily_reply_capacity(db, settings.max_daily_analyses)
    return apply_reply(db, row, payload.reply_text, 2 + len(existing_replies))


def apply_reply(
    db: Session,
    row: AnalysisORM,
    reply_text: str,
    version: int,
    direct_answers: dict[str, str] | None = None,
) -> AnalysisResponse:
    """Run a client's message through the reply engine and save the outcome."""
    settings = get_settings()
    findings = [Finding.model_validate(f) for f in (row.findings or [])]
    recommended = [RecommendedItem.model_validate(r) for r in (row.recommended or [])]
    deliverables = [DeliverableItem.model_validate(d) for d in (row.deliverables or [])]
    questions = [QuestionItem.model_validate(q) for q in (row.questions or [])]
    brief = BriefSections.model_validate(row.brief or _empty_brief())
    classification = ClassificationSummary(
        category=row.category,
        detected_category=row.detected_category,
        project_type=row.project_type,
        objective=row.objective,
        target_users=row.target_users or [],
        confidence=row.confidence,
        category_overridden=row.category_overridden,
    )
    existing_flow = (
        DevFlowGraph.model_validate(row.dev_flow)
        if row.dev_flow and row.dev_flow.get("nodes") is not None
        else None
    )

    readiness_before = readiness_snapshot(findings)
    baseline_snapshot = {
        "findings": copy.deepcopy(row.findings or []),
        "questions": copy.deepcopy(row.questions or []),
        "recommended": copy.deepcopy(row.recommended or []),
        "readiness": readiness_before.model_dump(mode="json"),
    }

    try:
        provider = get_llm_provider(settings)
        outcome = ReplyPipeline(provider=provider, settings=settings).run(
            reply_text=reply_text,
            version=version,
            findings=findings,
            recommended=recommended,
            questions=questions,
            direct_answers=direct_answers,
        )
    except LLMQuotaError as exc:
        raise HTTPException(status_code=429, detail=str(exc)) from exc
    except LLMTimeoutError as exc:
        raise HTTPException(status_code=504, detail=str(exc)) from exc
    except LLMProviderError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    kb = get_category_kb(row.category, settings.kb_dir)
    new_findings, new_deliverables, new_questions, new_brief, new_flow = recompute_outputs(
        classification=classification,
        kb=kb,
        findings=outcome.findings,
        recommended=outcome.recommended,
        deliverables=deliverables,
        questions=questions,
        brief=brief,
        dev_flow=existing_flow,
    )

    summary = ScopeDiffSummary(
        added_count=sum(1 for c in outcome.changes if c.kind == "added"),
        changed_count=sum(1 for c in outcome.changes if c.kind == "changed"),
        answered_count=sum(1 for a in outcome.answers if a.status == "answered"),
        partial_count=sum(1 for a in outcome.answers if a.status == "partial"),
        contradiction_count=len(outcome.contradictions),
        scope_growth_count=sum(1 for c in outcome.changes if c.scope_growth),
        open_questions_before=len(questions),
        open_questions_after=len(new_questions),
        readiness_before=readiness_before,
        readiness_after=readiness_snapshot(new_findings),
    )
    result = {
        "summary": summary.model_dump(mode="json"),
        "answers": [a.model_dump(mode="json") for a in outcome.answers],
        "changes": [c.model_dump(mode="json") for c in outcome.changes],
        "contradictions": [c.model_dump(mode="json") for c in outcome.contradictions],
        "notices": list(outcome.notices),
    }

    row.findings = [f.model_dump(mode="json") for f in new_findings]
    row.recommended = [r.model_dump(mode="json") for r in outcome.recommended]
    row.deliverables = [d.model_dump(mode="json") for d in new_deliverables]
    row.questions = [q.model_dump(mode="json") for q in new_questions]
    row.brief = new_brief.model_dump(mode="json")
    row.dev_flow = new_flow.model_dump(mode="json")
    db.add(
        ReplyORM(
            analysis_id=row.id,
            version=version,
            reply_text=reply_text,
            baseline=baseline_snapshot,
            result=result,
        )
    )
    db.commit()
    db.refresh(row)
    return _orm_to_response(row)


@router.get("/analyses/{analysis_id}/baseline", response_model=BaselineResponse)
def get_locked_baseline(
    analysis_id: str, db: Session = Depends(get_db)
) -> BaselineResponse:
    """Version 1 exactly as it was before any client reply was applied."""
    row = db.get(AnalysisORM, analysis_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    replies = _load_reply_rows(row)
    if replies:
        snap = replies[0].baseline or {}
        findings = [Finding.model_validate(f) for f in snap.get("findings", [])]
        questions = [QuestionItem.model_validate(q) for q in snap.get("questions", [])]
    else:
        findings = [Finding.model_validate(f) for f in (row.findings or [])]
        questions = [QuestionItem.model_validate(q) for q in (row.questions or [])]
    return BaselineResponse(
        analysis_id=row.id,
        original_text=row.original_text,
        findings=findings,
        questions=questions,
        readiness=readiness_snapshot(findings),
        locked=bool(replies),
        reply_count=len(replies),
    )


@router.delete("/analyses/{analysis_id}")
def delete_analysis(analysis_id: str, db: Session = Depends(get_db)) -> dict:
    row = db.get(AnalysisORM, analysis_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    original_text = row.original_text
    db.query(ReplyORM).filter(ReplyORM.analysis_id == analysis_id).delete()
    db.query(ShareSubmissionORM).filter(ShareSubmissionORM.analysis_id == analysis_id).delete()
    db.delete(row)
    db.commit()
    delete_cached(db, original_text)  # privacy: no derived copy survives deletion
    return {"deleted": True, "id": analysis_id}


@router.get("/analyses/{analysis_id}/dev-plan", response_model=DevPlanAssessment)
def get_dev_plan_assessment(
    analysis_id: str, db: Session = Depends(get_db)
) -> DevPlanAssessment:
    row = db.get(AnalysisORM, analysis_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    return assess_dev_plan(_orm_to_response(row))


@router.get("/analyses/{analysis_id}/dev-plan/pdf")
def download_dev_plan_pdf(
    analysis_id: str,
    confirm_uncertain: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> Response:
    row = db.get(AnalysisORM, analysis_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    analysis = _orm_to_response(row)
    assessment = assess_dev_plan(analysis)
    if assessment.is_uncertain and not confirm_uncertain:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": "Requirements have high uncertainty. Confirm to generate PDF anyway.",
                "reasons": assessment.reasons,
            },
        )
    pdf_bytes = render_dev_plan_pdf(analysis)
    filename = f"briefready-{analysis.classification.category}-dev-plan.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/analyses/{analysis_id}/dev-plan/docx")
def download_dev_plan_docx(
    analysis_id: str,
    confirm_uncertain: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> Response:
    row = db.get(AnalysisORM, analysis_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    analysis = _orm_to_response(row)
    assessment = assess_dev_plan(analysis)
    if assessment.is_uncertain and not confirm_uncertain:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": "Requirements have high uncertainty. Confirm to generate Document anyway.",
                "reasons": assessment.reasons,
            },
        )
    docx_bytes = render_dev_plan_docx(analysis)
    filename = f"briefready-{analysis.classification.category}-dev-plan.docx"
    return Response(
        content=docx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/analyses/{analysis_id}/dev-plan/pdf")
def export_dev_plan_pdf(
    analysis_id: str,
    payload: DevPlanExportRequest,
    db: Session = Depends(get_db),
) -> Response:
    row = db.get(AnalysisORM, analysis_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    analysis = _orm_to_response(row)
    assessment = assess_dev_plan(analysis)
    if assessment.is_uncertain and not payload.confirm_uncertain:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": "Requirements have high uncertainty. Confirm to generate PDF anyway.",
                "reasons": assessment.reasons,
            },
        )
    img_bytes = (
        _decode_diagram_or_400(payload.diagram_png_base64)
        if payload.include_diagram
        else None
    )
    pdf_bytes = render_dev_plan_pdf(analysis, diagram_png_bytes=img_bytes)
    filename = f"briefready-{analysis.classification.category}-dev-plan.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/analyses/{analysis_id}/dev-plan/docx")
def export_dev_plan_docx(
    analysis_id: str,
    payload: DevPlanExportRequest,
    db: Session = Depends(get_db),
) -> Response:
    row = db.get(AnalysisORM, analysis_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    analysis = _orm_to_response(row)
    assessment = assess_dev_plan(analysis)
    if assessment.is_uncertain and not payload.confirm_uncertain:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": "Requirements have high uncertainty. Confirm to generate Document anyway.",
                "reasons": assessment.reasons,
            },
        )
    img_bytes = (
        _decode_diagram_or_400(payload.diagram_png_base64)
        if payload.include_diagram
        else None
    )
    docx_bytes = render_dev_plan_docx(analysis, diagram_png_bytes=img_bytes)
    filename = f"briefready-{analysis.classification.category}-dev-plan.docx"
    return Response(
        content=docx_bytes,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/analyses/{analysis_id}/dev-diagram/pdf")
def export_dev_diagram_pdf(
    analysis_id: str,
    payload: DiagramPdfExportRequest,
    db: Session = Depends(get_db),
) -> Response:
    row = db.get(AnalysisORM, analysis_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    img_bytes = _decode_diagram_or_400(payload.diagram_png_base64)
    if not img_bytes:
        raise HTTPException(status_code=400, detail="Diagram image payload is empty.")
    pdf_bytes = render_diagram_only_pdf(img_bytes, category=row.category)
    filename = f"briefready-{row.category}-dev-diagram.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )