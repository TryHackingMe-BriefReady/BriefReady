"""Unit tests for Pydantic v2 schemas and evidence invariants."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.schemas import (
    MAX_REQUEST_CHARS,
    AnalysisCreateRequest,
    Finding,
    KBEntry,
    Quote,
    Resolution,
)


def test_analysis_create_rejects_empty_and_whitespace() -> None:
    with pytest.raises(ValidationError):
        AnalysisCreateRequest(original_text="")
    with pytest.raises(ValidationError):
        AnalysisCreateRequest(original_text="   \n\t  ")


def test_analysis_create_preserves_exact_text_up_to_limit() -> None:
    raw = "  Build a modern website quickly.\n  Budget TBD.  "
    req = AnalysisCreateRequest(original_text=raw)
    assert req.original_text == raw

    at_limit = "a" * MAX_REQUEST_CHARS
    assert len(AnalysisCreateRequest(original_text=at_limit).original_text) == MAX_REQUEST_CHARS


def test_analysis_create_rejects_over_limit() -> None:
    too_long = "a" * (MAX_REQUEST_CHARS + 1)
    with pytest.raises(ValidationError):
        AnalysisCreateRequest(original_text=too_long)


def test_missing_finding_rejects_quotes() -> None:
    with pytest.raises(ValidationError):
        Finding(
            dimension="budget",
            area="Budget & Timeline",
            status="missing",
            statement="Budget is not stated.",
            quotes=[Quote(text="budget", start=0, end=6, verified=True)],
        )

    ok = Finding(
        dimension="budget",
        area="Budget & Timeline",
        status="missing",
        statement="Budget is not stated.",
        quotes=[],
    )
    assert ok.quotes == []


@pytest.mark.parametrize("status", ["confirmed", "unclear", "conflicting"])
def test_non_missing_finding_requires_at_least_one_quote(status: str) -> None:
    with pytest.raises(ValidationError):
        Finding(
            dimension="features",
            area="Scope",
            status=status,
            statement="Needs user accounts.",
            quotes=[],
        )


def test_verified_quote_requires_valid_offsets() -> None:
    with pytest.raises(ValidationError):
        Quote(text="modern", start=-1, end=5, verified=True)
    with pytest.raises(ValidationError):
        Quote(text="modern", start=5, end=5, verified=True)

    q = Quote(text="modern", start=8, end=14, verified=True)
    assert q.verified is True


def test_resolution_requires_answer_when_resolved() -> None:
    with pytest.raises(ValidationError):
        Resolution(state="resolved", answer="   ")

    res = Resolution(state="resolved", answer="Client confirmed $5,000 cap.")
    assert res.state == "resolved"


def test_kb_entry_schema() -> None:
    entry = KBEntry(
        id="ecom_payments",
        dimension="payments",
        label="Payment gateway",
        default_priority="critical",
        applies_when="Client mentions checkout or online sales",
        depends_on=["ecom_refunds", "ecom_tax"],
        question="Which payment methods and gateways do you need supported?",
    )
    assert entry.depends_on == ["ecom_refunds", "ecom_tax"]
