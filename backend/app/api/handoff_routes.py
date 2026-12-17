"""Handoff Pack endpoints (owner only)."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.orm import Session

from app.api.owner import require_owner
from app.core import handoff
from app.database import get_db
from app.models import AnalysisORM

router = APIRouter(
    prefix="/api/analyses/{analysis_id}/handoff",
    tags=["handoff"],
    dependencies=[Depends(require_owner)],
)

Number = float | None
BOUND = {"ge": 0, "le": 1_000_000_000, "allow_inf_nan": False}


class Line(BaseModel):
    model_config = ConfigDict(extra="forbid")

    hours: Number = Field(None, **BOUND)
    rate: Number = Field(None, **BOUND)


class Risk(BaseModel):
    model_config = ConfigDict(extra="forbid")

    low: Number = Field(None, **BOUND)
    high: Number = Field(None, **BOUND)

    @model_validator(mode="after")
    def _ordered(self):
        if self.low is not None and self.high is not None and self.low > self.high:
            raise ValueError("Each low value must not exceed its high value.")
        return self


class Estimate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    currency: str = Field("", max_length=8)
    rate: Number = Field(None, **BOUND)
    lines: dict[str, Line] = Field(default_factory=dict, max_length=300)
    risks: dict[str, Risk] = Field(default_factory=dict, max_length=300)


def _row(analysis_id: str, db: Session) -> AnalysisORM:
    row = db.get(AnalysisORM, analysis_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    if row.pipeline_status != "completed":
        raise HTTPException(status_code=409, detail="The analysis is not finished yet.")
    return row


def _pack(row: AnalysisORM) -> dict:
    findings = row.findings or []
    confirmed, open_, unconfirmed = handoff.split_findings(findings)
    spikes = handoff.build_spikes(open_)
    return {
        "stories": handoff.build_stories(confirmed),
        "blocked": spikes,
        "constraints": [
            f["statement"] for f in confirmed if f["dimension"] in handoff.CONSTRAINT_DIMS
        ],
        "unconfirmed": [
            f"{f['statement']}: {f['resolution'].get('answer') or ''}" for f in unconfirmed
        ],
        "advisor": handoff.advise(findings),
        "estimate": handoff.build_estimate(
            row.deliverables or [], confirmed, spikes, row.estimate or {}
        ),
    }


@router.get("")
def get_pack(analysis_id: str, db: Session = Depends(get_db)) -> dict:
    return _pack(_row(analysis_id, db))


@router.put("/estimate")
def save_estimate(analysis_id: str, payload: Estimate, db: Session = Depends(get_db)) -> dict:
    row = _row(analysis_id, db)
    old = row.estimate or {}
    new = payload.model_dump()
    # Keep numbers for items that are temporarily off the list (e.g. reopened).
    new["lines"] = {**old.get("lines", {}), **new["lines"]}
    new["risks"] = {**old.get("risks", {}), **new["risks"]}
    row.estimate = new
    db.commit()
    return _pack(row)


@router.get("/export")
def export_pack(
    analysis_id: str, fmt: Literal["md", "csv"] = "md", db: Session = Depends(get_db)
) -> Response:
    pack = _pack(_row(analysis_id, db))
    body = handoff.to_markdown(pack) if fmt == "md" else handoff.to_csv(pack)
    return Response(
        content=body,
        media_type="text/markdown" if fmt == "md" else "text/csv",
        headers={"Content-Disposition": f'attachment; filename="handoff.{fmt}"'},
    )
