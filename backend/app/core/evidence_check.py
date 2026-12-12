"""Deterministic evidence-support checks.

A quote that exists in the original text is not automatically *support* for a statement.
These checks flag statements that add details the quote does not contain (numbers, dates,
strong wording such as "strictly"/"must"/"only") or that barely overlap with their quote.
Flags never change a finding's status; they mark it "review" so the developer sees it.
"""

from __future__ import annotations

import re

from app.core.quote_verifier import normalize_whitespace

_NUMBER_WORDS = {
    "one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6",
    "seven": "7", "eight": "8", "nine": "9", "ten": "10", "eleven": "11",
    "twelve": "12", "twenty": "20", "thirty": "30", "fifty": "50",
    "hundred": "100", "thousand": "1000",
}
_MONTHS = (
    "january", "february", "march", "april", "june", "july", "august",
    "september", "october", "november", "december",
)
_NUM_RE = re.compile(r"\d[\d,]*(?:\.\d+)?")
_WORD_RE = re.compile(r"[a-z][a-z'-]+")
_STOPWORDS = frozenset(
    "this that with from have will would should could their there which about into "
    "also than then them they what when where must need needs want wants client "
    "customer customers users user system site website app request include includes "
    "including stated states provide provided requires required".split()
)

# statement word -> quote substrings that justify it
_STRONG_TERMS: dict[str, tuple[str, ...]] = {
    "strictly": ("strict", "exact", "fixed", "firm"),
    "exactly": ("exact",),
    "must": ("must", "need", "require", "mandatory", "have to", "has to", "should", "want"),
    "mandatory": ("must", "need", "require", "mandatory", "have to", "has to"),
    "only": ("only", "just", "solely", "exclusive"),
    "always": ("always", "every time", "each time"),
    "never": ("never", "not ", "n't", "no "),
    "all": ("all", "every", "each", "entire", "everything", "everyone", "whole"),
    "every": ("every", "each", "all", "entire"),
    "entire": ("entire", "whole", "all", "complete"),
    "unlimited": ("unlimited", "no limit", "any number", "as many"),
    "guaranteed": ("guarantee",),
    "fully": ("full", "complete", "entire"),
    "completely": ("complete", "full", "entire"),
    "immediately": ("immediate", "asap", "right away", "urgent", "now"),
    "urgent": ("urgent", "asap", "immediate", "rush", "quick", "fast", "soon"),
}


def _numbers(text: str) -> set[str]:
    folded = normalize_whitespace(text)
    found = {m.group(0).replace(",", "").rstrip(".") for m in _NUM_RE.finditer(folded)}
    for w in _WORD_RE.findall(folded):
        if w in _NUMBER_WORDS:
            found.add(_NUMBER_WORDS[w])
    return found


def _content_stems(text: str) -> set[str]:
    return {
        w[:5]
        for w in _WORD_RE.findall(normalize_whitespace(text))
        if len(w) >= 4 and w not in _STOPWORDS
    }


def assess_evidence(statement: str, quote_texts: list[str]) -> list[str]:
    """Return a list of human-readable evidence flags (empty list = well supported)."""
    flags: list[str] = []
    quotes_joined = " ".join(quote_texts)
    q_folded = normalize_whitespace(quotes_joined)
    s_folded = normalize_whitespace(statement)
    if not q_folded:
        return ["no_quote_text"]

    # 1) Numbers / dates in the statement must appear in the quotes
    q_numbers = _numbers(quotes_joined)
    for num in sorted(_numbers(statement)):
        if num not in q_numbers:
            flags.append(f"ungrounded_number:{num}")
    for month in _MONTHS:
        if re.search(rf"\b{month}\b", s_folded) and month not in q_folded:
            flags.append(f"ungrounded_term:{month}")

    # 2) Strong wording the client never used
    for term, allowed in _STRONG_TERMS.items():
        if re.search(rf"\b{term}\b", s_folded):
            if not any(a in q_folded for a in allowed):
                flags.append(f"ungrounded_term:{term}")

    # 3) Quote barely relates to the statement
    s_stems = _content_stems(statement)
    if len(s_stems) >= 3 and not (s_stems & _content_stems(quotes_joined)):
        flags.append("low_overlap")

    # 4) A one-word quote cannot support a long claim
    if len(q_folded.split()) < 2 and len(s_folded.split()) > 6:
        flags.append("short_quote")

    return flags


def flag_label(flag: str) -> str:
    """Plain-English label for a flag (used by the UI and exports)."""
    kind, _, value = flag.partition(":")
    if kind == "ungrounded_number":
        return f"“{value}” is not in the quoted text"
    if kind == "ungrounded_term":
        return f"“{value}” is not in the quoted text"
    if kind == "low_overlap":
        return "Quote shares few words with this statement"
    if kind == "short_quote":
        return "Quote is very short for this claim"
    return "Evidence needs review"