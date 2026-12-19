"""Client review and sign-off portal: private, revocable share links."""

from __future__ import annotations

import secrets
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import DateTime, String, update
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.api.owner import require_owner
from app.api.routes import _orm_to_response, apply_reply
from app.config import get_settings
from app.core.guards import check_daily_reply_capacity, check_rate_limit, client_ip
from app.database import Base, get_db
from app.models import AnalysisORM, ReplyORM, ShareSubmissionORM
from app.schemas import AnalysisResponse, MAX_REPLIES_PER_ANALYSIS, MAX_REPLY_CHARS

router = APIRouter(prefix="/api", tags=["share"], dependencies=[Depends(require_owner)])

NOT_FOUND = "This link is not valid or has been turned off."

# While the answers are being saved the link is "claimed" with this marker, so a double click
# cannot apply twice, yet the developer is only told "answers are in" once they really are.
_PROCESSING = datetime(1970, 1, 1, tzinfo=timezone.utc)


def _is_submitted(share: ShareORM) -> bool:
    return share.submitted_at is not None and share.submitted_at.year > 1970


class ShareORM(Base):
    __tablename__ = "analysis_shares"

    token: Mapped[str] = mapped_column(String(64), primary_key=True)
    analysis_id: Mapped[str] = mapped_column(String(36), nullable=False, index=True)
    revoked: Mapped[bool] = mapped_column(nullable=False, default=False)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )


class ShareStatus(BaseModel):
    token: str
    submitted_at: datetime | None
    pending_count: int = 0


class ClientQuestion(BaseModel):
    id: str
    priority: str
    question: str


class ClientView(BaseModel):
    """Allow-list: only what is declared here can ever reach the client."""

    title: str
    objective: str
    confirmed: list[str]
    deliverables: list[str]
    out_of_scope: list[str]
    questions: list[ClientQuestion]
    submitted: bool


class Answer(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question_id: str
    answer: str = Field(max_length=1000)


class Submission(BaseModel):
    model_config = ConfigDict(extra="forbid")

    answers: list[Answer] = Field(default_factory=list, max_length=60)
    extra: str = Field(default="", max_length=1500)


# ----------------------------------------------------------------- developer side
def _latest(db: Session, analysis_id: str) -> ShareORM | None:
    return (
        db.query(ShareORM)
        .filter(ShareORM.analysis_id == analysis_id, ShareORM.revoked.is_(False))
        .order_by(ShareORM.created_at.desc())
        .first()
    )


def _pending_count(db: Session, analysis_id: str) -> int:
    return (
        db.query(ShareSubmissionORM)
        .filter(
            ShareSubmissionORM.analysis_id == analysis_id,
            ShareSubmissionORM.status.in_(("pending", "analysing")),
        )
        .count()
    )


def _status(share: ShareORM, pending_count: int = 0) -> ShareStatus:
    return ShareStatus(
        token=share.token,
        submitted_at=share.submitted_at if _is_submitted(share) else None,
        pending_count=pending_count,
    )


@router.get("/analyses/{analysis_id}/share", response_model=ShareStatus | None)
def get_share(analysis_id: str, db: Session = Depends(get_db)):
    share = _latest(db, analysis_id)
    if not share:
        return None
    return _status(share, pending_count=_pending_count(db, analysis_id))


@router.post("/analyses/{analysis_id}/share", response_model=ShareStatus)
def create_share(analysis_id: str, db: Session = Depends(get_db)):
    row = db.get(AnalysisORM, analysis_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    if row.pipeline_status != "completed":
        raise HTTPException(status_code=409, detail="The analysis is not finished yet.")
    share = _latest(db, analysis_id)
    if share is None or share.submitted_at is not None:  # one submission per link
        share = ShareORM(token=secrets.token_urlsafe(32), analysis_id=analysis_id)
        db.add(share)
        db.commit()
    return _status(share, pending_count=_pending_count(db, analysis_id))


@router.delete("/analyses/{analysis_id}/share")
def revoke_share(analysis_id: str, db: Session = Depends(get_db)) -> dict:
    db.query(ShareORM).filter(ShareORM.analysis_id == analysis_id).update(
        {"revoked": True}
    )
    db.commit()
    return {"revoked": True}


# ----------------------------------------------------------------- client side
def _open_share(db: Session, token: str) -> tuple[ShareORM, AnalysisORM]:
    share = db.get(ShareORM, token)
    row = db.get(AnalysisORM, share.analysis_id) if share and not share.revoked else None
    if row is None:
        raise HTTPException(status_code=404, detail=NOT_FOUND)
    return share, row


def _client_view(share: ShareORM, row: AnalysisORM) -> ClientView:
    findings = row.findings or []
    deferred = [f["statement"] for f in findings if f["resolution"]["state"] == "deferred"]
    edited = (row.brief or {}).get("out_of_scope_deferred", {})
    if edited.get("edited_by_user"):
        deferred = [
            line.lstrip("-• ").strip()
            for line in edited["content"].splitlines()
            if line.strip()
        ]
    rank = {"critical": 0, "important": 1, "optional": 2}
    return ClientView(
        title=row.project_type or "Your project",
        objective=row.objective or "",
        confirmed=[
            f["statement"]
            for f in findings
            if f["status"] == "confirmed" and f["resolution"]["state"] != "deferred"
        ],
        deliverables=[d["text"] for d in (row.deliverables or [])],
        out_of_scope=deferred,
        questions=sorted(
            (
                ClientQuestion(id=q["id"], priority=q["priority"], question=q["question"])
                for q in (row.questions or [])
                if q.get("included")
            ),
            key=lambda q: rank[q.priority],
        ),
        submitted=_is_submitted(share),
    )


@router.get("/share/{token}", response_model=ClientView)
def view_share(token: str, db: Session = Depends(get_db)):
    return _client_view(*_open_share(db, token))


@router.post("/share/{token}", response_model=ClientView)
def submit_share(
    token: str, payload: Submission, request: Request, db: Session = Depends(get_db)
):
    share, row = _open_share(db, token)
    question_map = {
        q["id"]: q["question"] for q in (row.questions or []) if q.get("included")
    }
    asked = set(question_map)
    answers = {
        a.question_id: a.answer.strip() for a in payload.answers if a.answer.strip()
    }
    if not set(answers) <= asked:
        raise HTTPException(
            status_code=409, detail="The questions have changed. Please reload the page."
        )
    extra = payload.extra.strip()
    # The reply is only the client's own words, so every quote stays verbatim.
    text = "\n\n".join([*answers.values(), *([extra] if extra else [])])
    if len(text) > MAX_REPLY_CHARS:
        raise HTTPException(
            status_code=400,
            detail=f"Please keep your answers under {MAX_REPLY_CHARS} characters in total.",
        )
    replies = db.query(ReplyORM).filter(ReplyORM.analysis_id == row.id).count()
    settings = get_settings()
    check_rate_limit(client_ip(request), settings.rate_limit_per_10min)
    if text and replies >= MAX_REPLIES_PER_ANALYSIS:
        raise HTTPException(
            status_code=409,
            detail="No more replies can be added. Please contact your developer.",
        )

    # Claim the link before saving so a double click cannot store twice.
    claimed = db.execute(
        update(ShareORM)
        .where(ShareORM.token == token, ShareORM.submitted_at.is_(None))
        .values(submitted_at=_PROCESSING)
    ).rowcount
    db.commit()
    if not claimed:
        raise HTTPException(status_code=409, detail="These answers were already sent.")
    try:
        if text:
            # Store raw client answers immediately; the engineer chooses when to analyse.
            answer_snapshot = [
                {
                    "question_id": a.question_id,
                    "question": question_map[a.question_id],
                    "answer": a.answer.strip(),
                }
                for a in payload.answers
                if a.answer.strip()
            ]
            db.add(
                ShareSubmissionORM(
                    analysis_id=row.id,
                    share_token=token,
                    reply_text=text,
                    answers=answer_snapshot,
                    direct_answers=answers,
                    extra=extra,
                    status="pending",
                )
            )
        else:
            # Confirm-only submission (no typed text) marks confirmed scope immediately.
            _mark_client_confirmed(row)
        db.execute(
            update(ShareORM)
            .where(ShareORM.token == token)
            .values(submitted_at=datetime.now(timezone.utc))
        )
        db.commit()
    except Exception as exc:
        db.rollback()
        db.execute(
            update(ShareORM).where(ShareORM.token == token).values(submitted_at=None)
        )
        db.commit()
        raise HTTPException(
            status_code=503,
            detail="We couldn't save your answers just now. Nothing was lost on your side. Please press Send again in a moment.",
        ) from exc
    db.refresh(share)
    return _client_view(share, row)


@router.post(
    "/analyses/{analysis_id}/share-replies/{submission_id}/analyse",
    response_model=AnalysisResponse,
)
def analyse_share_reply(
    analysis_id: str,
    submission_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> AnalysisResponse:
    """Analyse a previously stored link-based client reply on engineer demand."""
    row = db.get(AnalysisORM, analysis_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    if row.pipeline_status != "completed":
        raise HTTPException(
            status_code=409,
            detail="Wait for the analysis to finish before analysing a client reply.",
        )
    sub = db.get(ShareSubmissionORM, submission_id)
    if sub is None or sub.analysis_id != analysis_id:
        raise HTTPException(status_code=404, detail="Client reply not found.")
    if sub.status == "analysed":
        raise HTTPException(status_code=409, detail="This reply has already been analysed.")
    if sub.status == "analysing":
        # An earlier attempt may have been cut off (for example by a server restart).
        # If its reply was saved, only the bookkeeping was lost: finish it. Otherwise retry.
        saved = (
            db.query(ReplyORM)
            .filter(ReplyORM.analysis_id == analysis_id, ReplyORM.reply_text == sub.reply_text)
            .first()
        )
        if saved is not None:
            _mark_client_confirmed(row)
            db.execute(
                update(ShareSubmissionORM)
                .where(ShareSubmissionORM.id == submission_id)
                .values(
                    status="analysed",
                    reply_version=saved.version,
                    analysed_at=datetime.now(timezone.utc),
                )
            )
            db.commit()
            db.refresh(row)
            return _orm_to_response(row)

    existing_replies = db.query(ReplyORM).filter(ReplyORM.analysis_id == analysis_id).count()
    if existing_replies >= MAX_REPLIES_PER_ANALYSIS:
        raise HTTPException(
            status_code=400,
            detail=(
                f"This brief already has {MAX_REPLIES_PER_ANALYSIS} client replies. "
                "Start a new analysis for further changes."
            ),
        )

    settings = get_settings()
    check_rate_limit(client_ip(request), settings.rate_limit_per_10min)
    check_daily_reply_capacity(db, settings.max_daily_analyses)

    claimed = db.execute(
        update(ShareSubmissionORM)
        .where(
            ShareSubmissionORM.id == submission_id,
            ShareSubmissionORM.status.in_(("pending", "analysing")),
        )
        .values(status="analysing")
    ).rowcount
    db.commit()
    if not claimed:
        raise HTTPException(status_code=409, detail="This reply is already being analysed.")

    try:
        version = 2 + existing_replies
        apply_reply(
            db,
            row,
            sub.reply_text,
            version,
            direct_answers=sub.direct_answers or None,
        )
        _mark_client_confirmed(row)
        db.execute(
            update(ShareSubmissionORM)
            .where(ShareSubmissionORM.id == submission_id)
            .values(
                status="analysed",
                reply_version=version,
                analysed_at=datetime.now(timezone.utc),
            )
        )
        db.commit()
    except HTTPException:
        db.rollback()
        db.execute(
            update(ShareSubmissionORM)
            .where(ShareSubmissionORM.id == submission_id)
            .values(status="pending")
        )
        db.commit()
        raise
    except Exception as exc:
        db.rollback()
        db.execute(
            update(ShareSubmissionORM)
            .where(ShareSubmissionORM.id == submission_id)
            .values(status="pending")
        )
        db.commit()
        raise HTTPException(
            status_code=503,
            detail="Could not analyse this client reply right now. Please try again in a moment.",
        ) from exc

    db.refresh(row)
    return _orm_to_response(row)


def _mark_client_confirmed(row: AnalysisORM) -> None:
    row.findings = [
        {**f, "client_confirmed": True}
        if f["resolution"]["state"] != "deferred"
        and (
            f["status"] == "confirmed"
            or (
                f["resolution"]["state"] == "resolved"
                and f["resolution"].get("source") == "client_reply"
            )
        )
        else f
        for f in (row.findings or [])
    ]