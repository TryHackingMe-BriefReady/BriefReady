"""Ask-5-first question engine: de-duplication, clean wording, first-round selection."""

from __future__ import annotations

from app.core.derived_signals import (
    FIRST_ROUND_QUESTION_LIMIT,
    build_questions_from_open_items,
)
from app.schemas import Finding, Quote, RecommendedItem


def _missing(fid: str, dim: str, prio: str = "important", stmt: str = "Budget is missing.") -> Finding:
    return Finding(
        id=fid, dimension=dim, area="Scope", status="missing", statement=stmt, priority=prio
    )


def _rec(kb: str, dim: str, prio: str = "important", q: str = "Baseline question?") -> RecommendedItem:
    return RecommendedItem(
        kb_id=kb, dimension=dim, area="Scope", label=kb, priority=prio, question=q
    )


def test_baseline_question_replaces_duplicate_missing_question_and_keeps_higher_priority() -> None:
    findings = [_missing("f1", "budget", prio="critical")]
    recs = [_rec("ecom_budget", "budget", prio="important", q="What budget range do you have?")]
    qs = build_questions_from_open_items(findings, recs)
    assert [q.dimension for q in qs] == ["budget"]  # one budget question, not two
    assert qs[0].from_baseline is True
    assert qs[0].question == "What budget range do you have?"
    assert qs[0].priority == "critical"  # inherited from the dropped finding question


def test_fallback_questions_are_plain_english_not_templates() -> None:
    qs = build_questions_from_open_items([_missing("f1", "hosting_domain")], [])
    assert "requirement regarding" not in qs[0].question
    assert "?" in qs[0].question and ".?" not in qs[0].question
    assert "domain" in qs[0].question.lower()


def test_unclear_fallback_quotes_client_wording_without_double_punctuation() -> None:
    f = Finding(
        id="f1", dimension="ui_ux_style", area="Design", status="unclear",
        statement="Style is vague", note="No colours or references given.",
        quotes=[Quote(text="modern and clean", start=0, end=16, verified=True)],
    )
    q = build_questions_from_open_items([f], [])[0].question
    assert "modern and clean" in q and ".)" not in q and ".?" not in q


def test_only_top_five_new_questions_are_preselected_critical_first() -> None:
    dims = ["budget", "timeline", "features", "payments", "pages_screens", "legal", "hosting_domain"]
    findings = [_missing(f"f{i}", d, prio="important") for i, d in enumerate(dims)]
    findings[5] = _missing("f5", "legal", prio="critical")
    qs = build_questions_from_open_items(findings, [])
    selected = [q for q in qs if q.included]
    assert len(selected) == FIRST_ROUND_QUESTION_LIMIT
    assert qs[0].dimension == "legal"  # critical outranks everything
    assert qs[0].included is True
    assert all(not q.included for q in qs[FIRST_ROUND_QUESTION_LIMIT:])


def test_existing_user_choices_are_preserved_and_new_questions_respect_the_budget() -> None:
    findings = [_missing("f1", "budget"), _missing("f2", "timeline")]
    first = build_questions_from_open_items(findings, [])
    edited = [q.model_copy(update={"question": "My own wording?", "included": False}) for q in first]
    again = build_questions_from_open_items(findings, [], existing_questions=edited)
    assert all(q.question == "My own wording?" and q.included is False for q in again)


def test_only_one_missing_question_per_dimension() -> None:
    findings = [_missing("f1", "security_privacy"), _missing("f2", "security_privacy")]
    qs = build_questions_from_open_items(findings, [])
    assert len(qs) == 1