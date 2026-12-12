"""Deterministic quote substring verification and offset computation.

Enforces the core BriefReady evidence rules in code:
- Every quote for confirmed / unclear / conflicting findings MUST match an exact
  substring of the stored original text after whitespace normalization.
- The backend computes exact character start/end offsets in the original text.
- Failed quotes trigger downgrade-to-unclear (if another quote verifies) or drop
  (if zero quotes verify), and emit an explicit VerificationWarning for the user.
- Missing findings MUST NOT have quotes.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass

from app.schemas import Finding, Quote, VerificationWarning


@dataclass(frozen=True)
class NormalizedTextMap:
    """Maps folded-text indices back to exact character indices in original_text."""

    normalized: str
    orig_starts: list[int]
    orig_ends: list[int]


# Typographic variants an LLM (or a copy/paste) commonly normalises. Folding both the
# original and the quote means "don’t" matches "don't", "…" matches "...", etc.
_FOLD_MAP: dict[str, str] = {
    "\u2018": "'", "\u2019": "'", "\u201a": "'", "\u2032": "'", "\u02bc": "'",
    "\u201c": '"', "\u201d": '"', "\u201e": '"', "\u2033": '"',
    "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-", "\u2014": "-",
    "\u2015": "-", "\u2212": "-",
    "\u2026": "...",
    "\u00a0": " ", "\u202f": " ", "\u2009": " ", "\u200a": " ", "\u2002": " ",
    "\u2003": " ",
}
# Chat-markup characters (WhatsApp *bold* _italic_ ~strike~) never carry meaning here.
_DROP_CHARS = frozenset("*_~`\u200b\u200c\u200d\u2060\ufeff\ufe0f")


def _fold_char(ch: str) -> str:
    """Fold one character to its comparison form ('' = ignore this character)."""
    if ch in _DROP_CHARS:
        return ""
    mapped = _FOLD_MAP.get(ch)
    if mapped is not None:
        return mapped
    cat = unicodedata.category(ch)
    if cat in ("So", "Sk", "Cs", "Co", "Cn", "Mn", "Me"):  # emoji, symbols, combining marks
        return ""
    return ch.casefold() if len(ch.casefold()) == 1 else ch.lower()


def build_normalized_map(original_text: str) -> NormalizedTextMap:
    """Fold text for matching while remembering the original index of every folded char.

    Whitespace runs collapse to one space; typography, case, emoji and chat markup are
    folded away. Offsets always point into the *unmodified* original text.
    """
    norm_chars: list[str] = []
    orig_starts: list[int] = []
    orig_ends: list[int] = []

    i = 0
    n = len(original_text)
    while i < n:
        ch = original_text[i]
        if ch.isspace() or _FOLD_MAP.get(ch) == " ":
            ws_start = i
            while i < n and (original_text[i].isspace() or _FOLD_MAP.get(original_text[i]) == " "):
                i += 1
            if norm_chars and norm_chars[-1] != " " and i < n:
                norm_chars.append(" ")
                orig_starts.append(ws_start)
                orig_ends.append(i - 1)
            continue
        folded = _fold_char(ch)
        for fc in folded:
            norm_chars.append(fc)
            orig_starts.append(i)
            orig_ends.append(i)
        i += 1

    # Drop a trailing space if one slipped in
    while norm_chars and norm_chars[-1] == " ":
        norm_chars.pop()
        orig_starts.pop()
        orig_ends.pop()

    return NormalizedTextMap(
        normalized="".join(norm_chars),
        orig_starts=orig_starts,
        orig_ends=orig_ends,
    )


def normalize_whitespace(text: str) -> str:
    """Fold a string exactly the way the original text is folded for matching."""
    return build_normalized_map(text).normalized


def locate_quote_offsets(
    original_text: str,
    quote_text: str,
    norm_map: NormalizedTextMap | None = None,
    preferred_used_spans: set[tuple[int, int]] | None = None,
) -> tuple[int, int] | None:
    """Locate quote_text in original_text tolerating typography, case, emoji and spacing.

    Returns (start, end) offsets into the unmodified original text, or None when the
    quote does not occur. Exact substrings are preferred; folded matches are the fallback.
    """
    if not quote_text or not original_text:
        return None

    # Fast path: exact substring (unfolded)
    stripped_raw = quote_text.strip()
    if stripped_raw:
        exact_matches: list[tuple[int, int]] = []
        search_from = 0
        while True:
            idx = original_text.find(stripped_raw, search_from)
            if idx == -1:
                break
            exact_matches.append((idx, idx + len(stripped_raw)))
            search_from = idx + 1
        if exact_matches:
            if preferred_used_spans is not None:
                for span in exact_matches:
                    if span not in preferred_used_spans:
                        return span
            return exact_matches[0]

    clean_quote = normalize_whitespace(quote_text)
    if not clean_quote:
        return None

    if norm_map is None:
        norm_map = build_normalized_map(original_text)
    if not norm_map.normalized:
        return None

    matches: list[tuple[int, int]] = []
    search_from = 0
    q_len = len(clean_quote)
    while True:
        idx = norm_map.normalized.find(clean_quote, search_from)
        if idx == -1:
            break
        orig_start = norm_map.orig_starts[idx]
        orig_end = norm_map.orig_ends[idx + q_len - 1] + 1
        matches.append((orig_start, orig_end))
        search_from = idx + 1

    if not matches:
        return None
    if preferred_used_spans is not None:
        for span in matches:
            if span not in preferred_used_spans:
                return span
    return matches[0]


def verify_finding_quotes(
    original_text: str,
    candidate_findings: list[dict],
) -> tuple[list[Finding], list[VerificationWarning], int, int]:
    """Validate quotes for a list of raw candidate findings against original_text.

    Rules enforced:
    1. 'missing' findings cannot have quotes (any supplied quotes are stripped + warned).
    2. 'confirmed', 'unclear', 'conflicting' findings verify each quote as an exact
       substring (after whitespace normalization) and compute start/end offsets.
    3. Failed quote -> downgrade to 'unclear' if at least one other quote verifies
       (and for 'conflicting', if fewer than 2 quotes verify, downgrade to 'unclear'),
       else keep the topic as an open 'missing' item (never as a requirement);
       emit a VerificationWarning in all failure cases.
    4. Confirmed/conflicting statements are checked for details the quote does not
       support (numbers, dates, strong wording); flagged findings get
       evidence_strength='review'.

    Returns:
        (verified_findings, warnings, quotes_verified_count, quotes_total_count)
    """
    norm_map = build_normalized_map(original_text)
    verified_findings: list[Finding] = []
    warnings: list[VerificationWarning] = []
    used_spans: set[tuple[int, int]] = set()
    quotes_verified_count = 0
    quotes_total_count = 0

    for raw in candidate_findings:
        finding_id = str(raw.get("id") or "")
        status = raw.get("status", "unclear")
        statement = (raw.get("statement") or "").strip() or "To be confirmed"
        dimension = raw.get("dimension") or "features"
        area = raw.get("area") or "Scope"
        note = raw.get("note")
        priority = raw.get("priority")
        kb_id = raw.get("kb_id")
        raw_quotes = raw.get("quotes") or []

        if status == "missing":
            if raw_quotes:
                bad_texts = [
                    q.get("text", "") if isinstance(q, dict) else str(q)
                    for q in raw_quotes
                ]
                warnings.append(
                    VerificationWarning(
                        finding_id=finding_id or "unknown",
                        statement=statement,
                        action="stripped_missing_quotes",
                        bad_quotes=bad_texts,
                        message=(
                            "Removed quote(s) attached to a 'missing' finding because "
                            "missing decisions cannot cite original text."
                        ),
                    )
                )
            finding_kwargs = {
                "dimension": dimension,
                "area": area,
                "status": "missing",
                "statement": statement,
                "quotes": [],
                "note": note,
                "priority": priority,
                "kb_id": kb_id,
            }
            if finding_id:
                finding_kwargs["id"] = finding_id
            verified_findings.append(Finding(**finding_kwargs))
            continue

        valid_quotes: list[Quote] = []
        failed_quote_texts: list[str] = []

        for q in raw_quotes:
            q_text = q.get("text", "") if isinstance(q, dict) else str(q)
            quotes_total_count += 1
            offsets = locate_quote_offsets(
                original_text,
                q_text,
                norm_map=norm_map,
                preferred_used_spans=used_spans,
            )
            if offsets is None:
                failed_quote_texts.append(q_text)
            else:
                start, end = offsets
                used_spans.add((start, end))
                quotes_verified_count += 1
                matched = original_text[start:end]
                match_kind = (
                    "exact" if " ".join(matched.split()) == " ".join(q_text.split()) else "folded"
                )
                valid_quotes.append(
                    Quote(
                        text=matched,
                        start=start,
                        end=end,
                        verified=True,
                        match=match_kind,
                    )
                )

        if not valid_quotes:
            # Never silently lose a topic: keep it as an open (Missing) item that is
            # explicitly NOT treated as a client requirement.
            warnings.append(
                VerificationWarning(
                    finding_id=finding_id or "unknown",
                    statement=statement,
                    action="dropped",
                    bad_quotes=failed_quote_texts or ["<no quote supplied>"],
                    message=(
                        f"Could not verify '{statement}' in the request text, so it was "
                        "kept only as an open (Missing) item, not as a requirement."
                    ),
                )
            )
            kept_kwargs = {
                "dimension": dimension,
                "area": area,
                "status": "missing",
                "statement": f"Unverified: {statement}",
                "quotes": [],
                "note": (
                    "The AI cited text that does not appear in the request, so this is "
                    "treated as an open decision, not a requirement."
                ),
                "priority": priority,
                "kb_id": kb_id,
            }
            if finding_id:
                kept_kwargs["id"] = finding_id
            verified_findings.append(Finding(**kept_kwargs))
            continue

        final_status = status
        final_note = note

        if failed_quote_texts:
            if status in ("confirmed", "conflicting"):
                final_status = "unclear"
                reason = (
                    "Downgraded to Unclear because a cited quote could not be verified verbatim."
                )
                final_note = f"{note} ({reason})" if note else reason
            warnings.append(
                VerificationWarning(
                    finding_id=finding_id or "unknown",
                    statement=statement,
                    action="downgraded_to_unclear",
                    bad_quotes=failed_quote_texts,
                    message=(
                        f"Finding '{statement}' had unverified quote(s) and was "
                        "downgraded/flagged for review."
                    ),
                )
            )
        elif status == "conflicting" and len(valid_quotes) < 2:
            final_status = "unclear"
            reason = (
                "Downgraded to Unclear because a conflict requires at least two verified quotes."
            )
            final_note = f"{note} ({reason})" if note else reason
            warnings.append(
                VerificationWarning(
                    finding_id=finding_id or "unknown",
                    statement=statement,
                    action="downgraded_to_unclear",
                    bad_quotes=[],
                    message=(
                        f"Conflict finding '{statement}' had fewer than 2 verified quotes "
                        "and was downgraded to Unclear."
                    ),
                )
            )

        evidence_flags: list[str] = []
        if final_status in ("confirmed", "conflicting"):
            from app.core.evidence_check import assess_evidence  # local: avoids import cycle

            evidence_flags = assess_evidence(statement, [q.text for q in valid_quotes])

        finding_kwargs = {
            "dimension": dimension,
            "area": area,
            "status": final_status,
            "statement": statement,
            "quotes": valid_quotes,
            "note": final_note,
            "priority": priority,
            "kb_id": kb_id,
            "evidence_flags": evidence_flags,
            "evidence_strength": "review" if evidence_flags else "strong",
        }
        if finding_id:
            finding_kwargs["id"] = finding_id
        verified_findings.append(Finding(**finding_kwargs))

    return verified_findings, warnings, quotes_verified_count, quotes_total_count