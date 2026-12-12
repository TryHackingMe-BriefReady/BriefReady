"""Unit tests for deterministic quote verification and offset calculation."""

from __future__ import annotations

from app.core.quote_verifier import locate_quote_offsets, verify_finding_quotes


def test_exact_quote_offsets() -> None:
    original = "Build a modern website quickly for our bakery."
    span = locate_quote_offsets(original, "modern website")
    assert span is not None
    start, end = span
    assert original[start:end] == "modern website"


def test_whitespace_normalized_quote_maps_back_to_original_offsets() -> None:
    original = "We need a   modern\n\twebsite   quickly.\nLaunch   ASAP."
    quote = "modern website quickly."
    span = locate_quote_offsets(original, quote)
    assert span is not None
    start, end = span
    assert original[start:end] == "modern\n\twebsite   quickly."


def test_overlapping_quotes_both_verify_with_accurate_offsets() -> None:
    original = "Customers can order custom cakes online and pay via card."
    candidates = [
        {
            "id": "f1",
            "dimension": "features",
            "area": "Scope",
            "status": "confirmed",
            "statement": "Online custom cake ordering",
            "quotes": [{"text": "order custom cakes online"}],
        },
        {
            "id": "f2",
            "dimension": "payments",
            "area": "Tech & Security",
            "status": "confirmed",
            "statement": "Online card payment",
            "quotes": [{"text": "cakes online and pay via card"}],
        },
    ]
    findings, warnings, verified_cnt, total_cnt = verify_finding_quotes(
        original, candidates
    )
    assert warnings == []
    assert verified_cnt == 2
    assert total_cnt == 2
    q1 = findings[0].quotes[0]
    q2 = findings[1].quotes[0]
    assert original[q1.start : q1.end] == "order custom cakes online"
    assert original[q2.start : q2.end] == "cakes online and pay via card"
    # Confirm they genuinely overlap in original coordinates
    assert q1.start < q2.start < q1.end < q2.end


def test_repeated_phrase_picks_distinct_occurrences() -> None:
    original = "Must be simple for users. Keep admin simple too."
    candidates = [
        {
            "id": "f1",
            "dimension": "ui_ux_style",
            "area": "Design",
            "status": "unclear",
            "statement": "User UI simplicity undefined",
            "note": "What 'simple' means for users is undefined.",
            "quotes": [{"text": "simple"}],
        },
        {
            "id": "f2",
            "dimension": "ui_ux_style",
            "area": "Design",
            "status": "unclear",
            "statement": "Admin UI simplicity undefined",
            "note": "What 'simple' means for admin is undefined.",
            "quotes": [{"text": "simple"}],
        },
    ]
    findings, warnings, verified_cnt, total_cnt = verify_finding_quotes(
        original, candidates
    )
    assert warnings == []
    assert verified_cnt == 2
    assert total_cnt == 2
    assert findings[0].quotes[0].start != findings[1].quotes[0].start


def test_failed_quote_drops_finding_when_zero_verify() -> None:
    original = "Build a portfolio site for a photographer."
    candidates = [
        {
            "id": "f_hallucinated",
            "dimension": "budget",
            "area": "Budget & Timeline",
            "status": "confirmed",
            "statement": "Budget is $10,000",
            "quotes": [{"text": "our budget is $10,000"}],
        }
    ]
    findings, warnings, verified_cnt, total_cnt = verify_finding_quotes(
        original, candidates
    )
    # The unverifiable claim is never shown as a requirement, but the topic is kept
    # as an open (Missing) item so nothing silently disappears.
    assert len(findings) == 1
    assert findings[0].status == "missing"
    assert findings[0].quotes == []
    assert findings[0].statement.startswith("Unverified:")
    assert verified_cnt == 0
    assert total_cnt == 1
    assert len(warnings) == 1
    assert warnings[0].action == "dropped"


def test_partial_quote_failure_downgrades_confirmed_to_unclear() -> None:
    original = "Build a portfolio site with a gallery and contact form."
    candidates = [
        {
            "id": "f_partial",
            "dimension": "features",
            "area": "Scope",
            "status": "confirmed",
            "statement": "Gallery and blog requested",
            "quotes": [
                {"text": "gallery and contact form"},
                {"text": "full CMS blog engine"},
            ],
        }
    ]
    findings, warnings, verified_cnt, total_cnt = verify_finding_quotes(
        original, candidates
    )
    assert len(findings) == 1
    assert findings[0].status == "unclear"
    assert len(findings[0].quotes) == 1
    assert findings[0].quotes[0].verified is True
    assert verified_cnt == 1
    assert total_cnt == 2
    assert len(warnings) == 1
    assert warnings[0].action == "downgraded_to_unclear"


def test_conflicting_with_only_one_verified_quote_downgrades_to_unclear() -> None:
    original = "Keep it to a single static landing page."
    candidates = [
        {
            "id": "f_conflict",
            "dimension": "pages_screens",
            "area": "Scope",
            "status": "conflicting",
            "statement": "Landing page vs multi-page store",
            "quotes": [
                {"text": "single static landing page"},
                {"text": "20-page marketplace"},
            ],
        }
    ]
    findings, warnings, verified_cnt, total_cnt = verify_finding_quotes(
        original, candidates
    )
    assert len(findings) == 1
    assert findings[0].status == "unclear"
    assert len(findings[0].quotes) == 1
    assert warnings[0].action == "downgraded_to_unclear"


def test_missing_finding_with_quotes_strips_quotes_and_warns() -> None:
    original = "Need an app for booking yoga classes."
    candidates = [
        {
            "id": "f_missing",
            "dimension": "budget",
            "area": "Budget & Timeline",
            "status": "missing",
            "statement": "Budget is not mentioned.",
            "quotes": [{"text": "booking yoga classes"}],
        }
    ]
    findings, warnings, _, _ = verify_finding_quotes(original, candidates)
    assert len(findings) == 1
    assert findings[0].status == "missing"
    assert findings[0].quotes == []
    assert len(warnings) == 1
    assert warnings[0].action == "stripped_missing_quotes"
