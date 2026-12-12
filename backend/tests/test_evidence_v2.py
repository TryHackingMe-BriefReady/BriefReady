"""Evidence Engine v2: typography-tolerant matching + evidence-support flags."""

from __future__ import annotations

import pytest

from app.core.evidence_check import assess_evidence
from app.core.quote_verifier import locate_quote_offsets, verify_finding_quotes

FANCY_QUOTE = "don't want anything " + '"too fancy"'

ORIGINAL = (
    "Hi! We don’t want anything “too fancy”… just a Bakery site 🎂 with online ordering.\n"
    "Launch ASAP — budget is ₹50,000. *Please* confirm   by  Friday."
)


@pytest.mark.parametrize(
    "quote",
    [
        "We don't want anything",          # curly apostrophe -> straight
        'anything "too fancy"',            # curly double quotes -> straight
        "too fancy”... just",              # ellipsis char -> three dots
        "launch asap",                     # case change
        "ASAP - budget",                   # em dash -> hyphen
        "Bakery site with online ordering",  # emoji dropped by the model
        "*Launch ASAP*",                   # WhatsApp bold markers added
        "Please confirm by Friday",        # markers + spacing dropped
    ],
)
def test_typographic_variants_still_match(quote: str) -> None:
    offsets = locate_quote_offsets(ORIGINAL, quote)
    assert offsets is not None
    start, end = offsets
    assert 0 <= start < end <= len(ORIGINAL)


def test_unrelated_quote_still_fails() -> None:
    assert locate_quote_offsets(ORIGINAL, "Launch next week") is None


def test_match_returns_original_slice_and_marks_folded() -> None:
    cands = [
        {
            "id": "f1",
            "dimension": "ui_ux_style",
            "status": "confirmed",
            "statement": "Client does not want anything too fancy",
            "quotes": [{"text": FANCY_QUOTE}],
        }
    ]
    findings, warnings, verified, total = verify_finding_quotes(ORIGINAL, cands)
    assert verified == total == 1 and not warnings
    q = findings[0].quotes[0]
    assert q.match == "folded"
    assert q.text == ORIGINAL[q.start : q.end]  # displayed text is never altered


def test_exact_match_is_marked_exact() -> None:
    cands = [
        {
            "id": "f1",
            "dimension": "timeline",
            "status": "confirmed",
            "statement": "Launch ASAP",
            "quotes": [{"text": "Launch ASAP"}],
        }
    ]
    findings, *_ = verify_finding_quotes(ORIGINAL, cands)
    assert findings[0].quotes[0].match == "exact"


def test_embellished_statement_is_flagged_for_review() -> None:
    flags = assess_evidence("The launch timeline is strictly set to 6 weeks", ["Launch in 6 weeks"])
    assert flags == ["ungrounded_term:strictly"]


def test_invented_number_is_flagged() -> None:
    flags = assess_evidence("Budget is 80,000", ["budget is ₹50,000"])
    assert "ungrounded_number:80000" in flags


def test_number_words_and_digits_are_equivalent() -> None:
    assert assess_evidence("Launch within six weeks", ["launch in 6 weeks"]) == []


def test_irrelevant_short_quote_is_flagged() -> None:
    flags = assess_evidence("Client requires UPI and card payments with refunds", ["Hi!"])
    assert "low_overlap" in flags and "short_quote" in flags


def test_well_supported_statement_is_strong() -> None:
    cands = [
        {
            "id": "f1",
            "dimension": "payments",
            "status": "confirmed",
            "statement": "Payment methods include UPI and card",
            "quotes": [{"text": "We need UPI and card payments"}],
        }
    ]
    text = "We need UPI and card payments for the shop."
    findings, *_ = verify_finding_quotes(text, cands)
    assert findings[0].evidence_strength == "strong"
    assert findings[0].evidence_flags == []


def test_weak_evidence_marks_review_but_keeps_status() -> None:
    cands = [
        {
            "id": "f1",
            "dimension": "timeline",
            "status": "confirmed",
            "statement": "The launch timeline is strictly set to 6 weeks",
            "quotes": [{"text": "Launch in 6 weeks"}],
        }
    ]
    findings, *_ = verify_finding_quotes("Launch in 6 weeks.", cands)
    assert findings[0].status == "confirmed"
    assert findings[0].evidence_strength == "review"