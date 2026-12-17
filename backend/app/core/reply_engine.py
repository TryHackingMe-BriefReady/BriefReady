"""Deterministic helpers for Client Reply (v2+) analysis.

Everything here is plain Python: quote verification against the reply text, similarity
between statements, and the rules that decide whether a statement in the reply is a
restatement, an addition or a change. The language model only proposes quotes; code
decides what counts.
"""

from __future__ import annotations

import re

from app.core.derived_signals import compute_readiness
from app.core.quote_verifier import (
    NormalizedTextMap,
    build_normalized_map,
    locate_quote_offsets,
)
from app.schemas import Finding, Quote, ReadinessSnapshot

# Dimensions that hold ONE value (a different value later means the client changed it).
SINGLE_VALUED_DIMS: frozenset[str] = frozenset({"budget", "timeline"})

# Dimensions where a new confirmed requirement usually means more work (scope growth).
SCOPE_GROWTH_DIMS: frozenset[str] = frozenset(
    {
        "features",
        "pages_screens",
        "integrations",
        "payments",
        "users_roles",
        "security_privacy",
        "hosting_domain",
        "maintenance_support",
        "platform_devices",
    }
)

# A reply statement this similar to an earlier one is treated as a restatement.
RESTATEMENT_THRESHOLD = 0.5

_STOPWORDS: frozenset[str] = frozenset(
    "the and for with that this from have has had are was were will would should could "
    "can our your their you your its it's not but also need needs want wants please "
    "client request requested stated states provide provided into onto about over under "
    "more most some any all each per via then than too very just only like make made "
    "site website app page pages".split()
)

_WORD_RE = re.compile(r"[a-z0-9$%#]+")


def tokens(text: str) -> set[str]:
    """Lowercased significant words of a statement (stop-words and tiny words removed)."""
    return {
        w for w in _WORD_RE.findall(text.lower()) if len(w) >= 3 and w not in _STOPWORDS
    }


def jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


_PLEASANTRY_WORDS: frozenset[str] = frozenset(
    "thanks thank hello hey dear regards cheers sorry great sure okay yes yeah noted "
    "questions question answers answer reply following follow update updates "
    "sending sent below attached details team morning afternoon evening best wishes "
    "looking forward".split()
)


def is_pleasantry(text: str) -> bool:
    """True for greetings and sign-offs that carry no requirement ("Thanks for the questions!")."""
    words = tokens(text)
    return not words or words <= _PLEASANTRY_WORDS


_NUMBER_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")


def numbers_in(text: str) -> set[str]:
    """Numeric tokens in a quote ("$3,000" -> {"3000"}), used to spot changed values."""
    return {m.group(0).replace(",", "") for m in _NUMBER_RE.finditer(text)}


def finding_tokens(f: Finding) -> set[str]:
    return tokens(f.statement + " " + " ".join(q.text for q in f.quotes))


def spans_overlap(a: tuple[int, int], b: tuple[int, int]) -> bool:
    return a[0] < b[1] and b[0] < a[1]


def verify_reply_quote(
    reply_text: str,
    quote_text: str | None,
    version: int,
    norm_map: NormalizedTextMap | None = None,
) -> Quote | None:
    """Return a verified Quote located in ``reply_text`` or None.

    The stored text is the actual span of the reply (never the model's wording), so a
    verified quote is verbatim by construction.
    """
    if not quote_text or not quote_text.strip():
        return None
    if norm_map is None:
        norm_map = build_normalized_map(reply_text)
    offsets = locate_quote_offsets(reply_text, quote_text, norm_map)
    if offsets is None:
        return None
    start, end = offsets
    span = reply_text[start:end]
    if not span.strip():
        return None
    exact = span.strip() == quote_text.strip()
    return Quote(
        text=span,
        start=start,
        end=end,
        verified=True,
        match="exact" if exact else "folded",
        version=version,
    )


def readiness_snapshot(findings: list[Finding]) -> ReadinessSnapshot:
    r = compute_readiness(findings)
    return ReadinessSnapshot(
        status_label=r.status_label,
        ready_signal=r.ready_signal,
        confirmed_count=r.confirmed_count,
        open_critical_count=r.open_critical_count,
        open_conflict_count=r.open_conflict_count,
        open_unclear_count=r.open_unclear_count,
        open_missing_count=r.open_missing_count,
    )


def best_earlier_match(
    new_finding: Finding, earlier: list[Finding]
) -> tuple[Finding | None, float]:
    """Most similar earlier finding in the same dimension and its similarity score."""
    new_tokens = finding_tokens(new_finding)
    best: Finding | None = None
    best_score = 0.0
    for e in earlier:
        if e.dimension != new_finding.dimension or e.status == "missing":
            continue
        score = jaccard(new_tokens, finding_tokens(e))
        if score > best_score:
            best, best_score = e, score
    return best, best_score


def quote_spans(f: Finding) -> list[tuple[int, int]]:
    return [(q.start, q.end) for q in f.quotes if q.verified and q.end > q.start]
