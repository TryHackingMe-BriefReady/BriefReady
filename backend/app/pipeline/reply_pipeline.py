"""Client Reply (v2+) pipeline: analyse a follow-up message against the locked baseline.

Flow (two parallel model calls, everything else is code):
  1. extract   - the same extraction step used for the original request, run on the reply
  2. match     - which open questions does the reply answer? does it contradict anything?
  3. verify    - every quote must be found verbatim in the reply or it is discarded
  4. classify  - restated / added / changed / contradicting, using deterministic rules
  5. apply     - resolve answered findings, add new ones, rebuild brief/checklist/questions
"""

from __future__ import annotations

import re
import logging
from concurrent.futures import ThreadPoolExecutor, wait
from dataclasses import dataclass, field
from datetime import datetime, timezone
from uuid import uuid4

from app.config import Settings, get_settings
from app.core.derived_signals import (
    build_brief_sections,
    build_deliverables_from_findings,
    build_dev_flow,
    build_questions_from_open_items,
)
from app.core.dimensions import DIMENSION_BY_KEY, VALID_DIMENSION_KEYS, area_for_dimension
from app.core.kb_loader import LoadedCategoryKB
from app.core.priority_engine import assign_priorities
from app.core.quote_verifier import build_normalized_map, verify_finding_quotes
from app.core.reply_engine import (
    RESTATEMENT_THRESHOLD,
    SCOPE_GROWTH_DIMS,
    SINGLE_VALUED_DIMS,
    best_earlier_match,
    is_pleasantry,
    numbers_in,
    quote_spans,
    spans_overlap,
    verify_reply_quote,
)
from app.pipeline.prompts import build_extract_prompts, build_reply_match_prompts
from app.pipeline.schemas_llm import LLMExtractionOutput, LLMReplyMatchOutput
from app.providers.base import LLMProvider
from app.schemas import (
    BriefSections,
    ClassificationSummary,
    DeliverableItem,
    DevFlowGraph,
    Finding,
    QuestionItem,
    Quote,
    RecommendedItem,
    ReplyAnswerMatch,
    ReplyChange,
    ReplyContradiction,
    Resolution,
)

MAX_QUESTIONS_SENT_TO_MODEL = 30
MAX_EARLIER_SENT_TO_MODEL = 40
# A portal answer like this must leave the question open.
NON_ANSWER = re.compile(
    r"^\W*(i('|\u2019)?m |i am |we('|\u2019)?re |we are )?(not sure|unsure|no idea|tbd|tbc|"
    r"(i |we )?(do not|don('|\u2019)?t) know|(i|we)('|\u2019)?ll (confirm|decide|check))\b",
    re.IGNORECASE,
)


@dataclass
class ReplyOutcome:
    findings: list[Finding]
    recommended: list[RecommendedItem]
    answers: list[ReplyAnswerMatch] = field(default_factory=list)
    changes: list[ReplyChange] = field(default_factory=list)
    contradictions: list[ReplyContradiction] = field(default_factory=list)
    notices: list[str] = field(default_factory=list)


@dataclass
class _EarlierValue:
    """The latest agreed value for a single-valued dimension (budget, timeline)."""

    statement: str
    text: str
    quote: Quote
    version: int


logger = logging.getLogger(__name__)

# A client answering through the link should never wait long or lose their answers because
# the AI is busy: the typed answers are saved either way, the AI only adds extras.
PORTAL_AI_BUDGET_SECONDS = 20.0


def _latest_agreed_value(findings: list[Finding], dim: str) -> _EarlierValue | None:
    """Most recent confirmed statement, or client-reply answer, for ``dim``.

    A value settled by an earlier reply (v2) counts as agreed, so a later reply (v3) that
    states a different number is recognised as a change.
    """
    best: _EarlierValue | None = None
    for e in findings:
        if e.dimension != dim:
            continue
        candidate: _EarlierValue | None = None
        if e.status == "confirmed" and e.quotes:
            version = max((q.version for q in e.quotes), default=e.origin_version)
            candidate = _EarlierValue(
                statement=e.statement,
                text=" ".join(q.text for q in e.quotes),
                quote=e.quotes[0],
                version=version,
            )
        elif (
            e.resolution.state == "resolved"
            and e.resolution.source == "client_reply"
            and e.resolution.answer
        ):
            version = e.resolution.reply_version or 2
            candidate = _EarlierValue(
                statement=e.statement,
                text=e.resolution.answer,
                quote=Quote(text=e.resolution.answer, verified=False, version=version),
                version=version,
            )
        if candidate and (best is None or candidate.version >= best.version):
            best = candidate
    return best


def _dim_label(dim: str) -> str:
    d = DIMENSION_BY_KEY.get(dim)
    return d.label if d else dim


class ReplyPipeline:
    def __init__(self, provider: LLMProvider, settings: Settings | None = None) -> None:
        self.provider = provider
        self.settings = settings or get_settings()

    # ------------------------------------------------------------------ model calls
    def _call_models(
        self,
        reply_text: str,
        q_payload: list[dict],
        earlier_payload: list[dict],
        best_effort: bool = False,
    ) -> tuple[LLMExtractionOutput, LLMReplyMatchOutput, bool]:
        ext_sys, ext_usr = build_extract_prompts(reply_text)

        def _extract() -> LLMExtractionOutput:
            return self.provider.generate_json(
                system_prompt=ext_sys,
                user_prompt=ext_usr,
                schema=LLMExtractionOutput,
                step_name="reply_extract",
                temperature=self.settings.llm_temperature,
                timeout_seconds=self.settings.llm_timeout_seconds,
            )

        def _match() -> LLMReplyMatchOutput:
            if not q_payload and not earlier_payload:
                return LLMReplyMatchOutput()
            m_sys, m_usr = build_reply_match_prompts(reply_text, q_payload, earlier_payload)
            return self.provider.generate_json(
                system_prompt=m_sys,
                user_prompt=m_usr,
                schema=LLMReplyMatchOutput,
                step_name="reply_match",
                temperature=self.settings.llm_temperature,
                timeout_seconds=self.settings.llm_timeout_seconds,
            )

        if not best_effort:
            with ThreadPoolExecutor(max_workers=2) as pool:
                f_ext = pool.submit(_extract)
                f_match = pool.submit(_match)
                return f_ext.result(), f_match.result(), False

        # Best effort: wait a limited time, and fall back to "nothing extra found" on failure.
        pool = ThreadPoolExecutor(max_workers=2)
        try:
            f_ext = pool.submit(_extract)
            f_match = pool.submit(_match)
            wait([f_ext, f_match], timeout=PORTAL_AI_BUDGET_SECONDS)
            degraded = False
            outputs = []
            for fut, empty in ((f_ext, LLMExtractionOutput), (f_match, LLMReplyMatchOutput)):
                try:
                    if not fut.done():
                        raise TimeoutError("AI step did not finish in time")
                    outputs.append(fut.result())
                except Exception as exc:  # noqa: BLE001 - never lose the client's answers
                    logger.warning("Portal reply continued without an AI step: %s", exc)
                    degraded = True
                    outputs.append(empty())
            return outputs[0], outputs[1], degraded
        finally:
            pool.shutdown(wait=False)

    # ------------------------------------------------------------------ main entry
    def run(
        self,
        *,
        reply_text: str,
        version: int,
        findings: list[Finding],
        recommended: list[RecommendedItem],
        questions: list[QuestionItem],
        direct_answers: dict[str, str] | None = None,
    ) -> ReplyOutcome:
        findings_by_id = {f.id: f for f in findings}
        rec_by_kb = {r.kb_id: r for r in recommended}
        notices: list[str] = []

        # What the model is asked about -------------------------------------------------
        asked = questions[:MAX_QUESTIONS_SENT_TO_MODEL]
        direct = direct_answers or {}
        # A portal answer may belong to a question beyond the model's limit.
        asked += [q for q in questions[len(asked) :] if q.id in direct]
        q_payload: list[dict] = []
        for q in asked:
            ctx = ""
            if q.source_finding_id and q.source_finding_id in findings_by_id:
                ctx = findings_by_id[q.source_finding_id].statement
            elif q.source_kb_id and q.source_kb_id in rec_by_kb:
                ctx = rec_by_kb[q.source_kb_id].label
            q_payload.append(
                {
                    "id": q.id,
                    "dimension": q.dimension,
                    "question": q.question,
                    "context": ctx[:200],
                    "earlier_quotes": [t[:160] for t in q.quotes[:2]],
                }
            )
        earlier_confirmed = [
            f
            for f in findings
            if f.status == "confirmed" and f.resolution.state != "deferred"
        ][:MAX_EARLIER_SENT_TO_MODEL]
        earlier_payload = [
            {
                "id": f.id,
                "dimension": f.dimension,
                "statement": f.statement[:200],
                "quotes": [q.text[:160] for q in f.quotes[:2]],
            }
            for f in earlier_confirmed
        ]

        ext_out, match_out, degraded = self._call_models(
            reply_text,
            q_payload,
            earlier_payload,
            best_effort=direct_answers is not None,
        )
        if degraded:
            notices.append(
                "The AI was busy, so the client's answers were saved exactly as they typed them. "
                "Extra requirements hidden in their free text may not have been picked up."
            )
        norm_map = build_normalized_map(reply_text)

        updated_findings = list(findings)
        updated_recommended = list(recommended)
        new_findings: list[Finding] = []
        answers: list[ReplyAnswerMatch] = []
        changes: list[ReplyChange] = []
        contradictions: list[ReplyContradiction] = []
        consumed: list[tuple[int, int]] = []
        now = datetime.now(timezone.utc)

        # 1) Answers to open questions ---------------------------------------------------
        by_qid = {a.question_id: a for a in match_out.answers}
        unverified = 0
        for q in asked:
            raw = by_qid.get(q.id)
            vq: Quote | None = None
            status = "unanswered"
            summary: str | None = None
            note: str | None = None
            if q.id in direct:
                # The client typed this into this question's box: no AI matching needed.
                vq = verify_reply_quote(reply_text, direct[q.id], version, norm_map)
                if vq is not None:
                    status = "partial" if NON_ANSWER.match(direct[q.id]) else "answered"
                    summary = direct[q.id][:200]
            elif direct_answers is None and raw is not None and raw.status in ("answered", "partial"):
                vq = verify_reply_quote(reply_text, raw.quote, version, norm_map)
                if vq is None:
                    unverified += 1
                    note = (
                        "The AI pointed to wording that does not appear in the reply, "
                        "so this question stays open."
                    )
                else:
                    status = raw.status
                    summary = (raw.answer_summary or "").strip() or None

            if vq is not None and status == "answered":
                span = (vq.start, vq.end)
                consumed.append(span)
                if q.source_finding_id and q.source_finding_id in findings_by_id:
                    target = findings_by_id[q.source_finding_id]
                    if target.resolution.state == "open":
                        resolved = target.model_copy(
                            update={
                                "resolution": Resolution(
                                    state="resolved",
                                    answer=vq.text.strip(),
                                    resolved_at=now,
                                    source="client_reply",
                                    reply_version=version,
                                )
                            }
                        )
                        updated_findings = [
                            resolved if f.id == target.id else f for f in updated_findings
                        ]
                        findings_by_id[target.id] = resolved
                elif q.source_kb_id and q.source_kb_id in rec_by_kb:
                    rec = rec_by_kb[q.source_kb_id]
                    snippet = vq.text.strip()
                    confirmed = Finding(
                        dimension=rec.dimension,
                        area=rec.area,
                        status="confirmed",
                        statement=f"{rec.label}: \u201c{snippet[:180]}\u201d",
                        quotes=[vq],
                        kb_id=rec.kb_id,
                        origin_version=version,
                    )
                    new_findings.append(confirmed)
                    updated_recommended = [
                        r.model_copy(update={"dismissed": True})
                        if r.kb_id == rec.kb_id
                        else r
                        for r in updated_recommended
                    ]
            # A partial answer resolves nothing, so its wording stays available to be
            # recognised as a new requirement below.

            answers.append(
                ReplyAnswerMatch(
                    question_id=q.id,
                    question=q.question,
                    dimension=q.dimension,
                    priority=q.priority,
                    finding_id=q.source_finding_id,
                    kb_id=q.source_kb_id,
                    status=status,  # type: ignore[arg-type]
                    answer_summary=summary,
                    quote=vq if status in ("answered", "partial") else None,
                    earlier_quotes=list(q.quotes[:2]),
                    note=note,
                )
            )

        # 2) Contradictions with earlier confirmed requirements --------------------------
        earlier_by_id = {f.id: f for f in earlier_confirmed}
        seen_earlier: set[str] = set()
        for c in match_out.contradictions:
            earlier = earlier_by_id.get(c.finding_id)
            if earlier is None or earlier.id in seen_earlier:
                continue
            vq = verify_reply_quote(reply_text, c.quote, version, norm_map)
            if vq is None:
                unverified += 1
                continue
            seen_earlier.add(earlier.id)
            consumed.append((vq.start, vq.end))
            before_quote = earlier.quotes[0] if earlier.quotes else None
            conflict = Finding(
                dimension=earlier.dimension,
                area=earlier.area,
                status="conflicting",
                statement=(
                    f"Client reply v{version} conflicts with an earlier requirement "
                    f"({earlier.statement.rstrip('.')})"
                ),
                quotes=[before_quote, vq] if before_quote else [vq],
                note=(c.explanation or None),
                origin_version=version,
            )
            new_findings.append(conflict)
            contradictions.append(
                ReplyContradiction(
                    finding_id=conflict.id,
                    kind="against_earlier",
                    statement=conflict.statement,
                    quotes=[vq],
                    earlier_finding_id=earlier.id,
                    earlier_statement=earlier.statement,
                    earlier_quotes=[q.text for q in earlier.quotes[:2]],
                )
            )

        # 3) New statements in the reply: restated / added / changed / conflicting -------
        candidates: list[dict] = []
        for item in ext_out.findings:
            if item.status == "missing":
                continue  # absent-decision noise; the baseline questions already cover it
            dim = item.dimension if item.dimension in VALID_DIMENSION_KEYS else "features"
            candidates.append(
                {
                    "id": str(uuid4()),
                    "dimension": dim,
                    "area": area_for_dimension(dim),
                    "status": item.status,
                    "statement": item.statement,
                    "quotes": [{"text": t} for t in item.quotes],
                    "note": item.note,
                }
            )
        v2_findings, v2_warnings, _, _ = verify_finding_quotes(reply_text, candidates)
        if v2_warnings:
            notices.append(
                f"{len(v2_warnings)} statement(s) from the reply had quotes that could not "
                "be verified and were not trusted."
            )

        changed_dims: set[str] = set()
        for f2 in v2_findings:
            if f2.status == "missing":
                continue
            f2 = f2.model_copy(
                update={
                    "origin_version": version,
                    "quotes": [q.model_copy(update={"version": version}) for q in f2.quotes],
                }
            )
            spans = quote_spans(f2)
            if all(is_pleasantry(q.text) for q in f2.quotes):
                continue  # greeting or sign-off, not a requirement
            if any(spans_overlap(s, c) for s in spans for c in consumed):
                continue  # this wording already answered a question or was a contradiction
            if f2.status == "conflicting":
                new_findings.append(f2)
                contradictions.append(
                    ReplyContradiction(
                        finding_id=f2.id,
                        kind="within_reply",
                        statement=f2.statement,
                        quotes=list(f2.quotes),
                    )
                )
                consumed.extend(spans)
                continue

            first_quote = f2.quotes[0]
            single_valued = f2.dimension in SINGLE_VALUED_DIMS and f2.status == "confirmed"
            before = None
            if single_valued:
                before = _latest_agreed_value(findings, f2.dimension)

            # Budget / timeline hold ONE value: compare the numbers they contain. The same
            # numbers mean a restatement, different numbers mean the client changed it.
            value_changed = False
            if before is not None:
                new_nums = numbers_in(" ".join(q.text for q in f2.quotes))
                old_nums = numbers_in(before.text)
                if new_nums and old_nums:
                    if new_nums == old_nums:
                        continue  # same value repeated
                    value_changed = True

            if not value_changed:
                best, score = best_earlier_match(f2, findings)
                if best is not None and score >= RESTATEMENT_THRESHOLD:
                    continue  # the client just repeated something we already had

            if single_valued and f2.dimension not in changed_dims:
                if before is not None:
                    changed_dims.add(f2.dimension)
                    conflict = Finding(
                        dimension=f2.dimension,
                        area=f2.area,
                        status="conflicting",
                        statement=(
                            f"{_dim_label(f2.dimension)} changed in client reply "
                            f"v{version}; confirm which value applies"
                        ),
                        quotes=[before.quote, first_quote],
                        origin_version=version,
                    )
                    new_findings.append(conflict)
                    changes.append(
                        ReplyChange(
                            finding_id=conflict.id,
                            kind="changed",
                            dimension=f2.dimension,
                            area=f2.area,
                            status="confirmed",
                            statement=f2.statement,
                            quote=first_quote,
                            scope_growth=False,
                            before_statement=before.statement,
                            before_quotes=[before.text[:240]],
                            before_version=before.version,
                        )
                    )
                    consumed.extend(spans)
                    continue

            new_findings.append(f2)
            changes.append(
                ReplyChange(
                    finding_id=f2.id,
                    kind="added",
                    dimension=f2.dimension,
                    area=f2.area,
                    status=f2.status,
                    statement=f2.statement,
                    quote=first_quote,
                    scope_growth=(
                        f2.status == "confirmed" and f2.dimension in SCOPE_GROWTH_DIMS
                    ),
                )
            )
            consumed.extend(spans)

        if unverified:
            notices.append(
                f"{unverified} AI-suggested quote(s) were not found in the reply and were "
                "ignored. Only verified quotes change the analysis."
            )

        return ReplyOutcome(
            findings=[*updated_findings, *new_findings],
            recommended=updated_recommended,
            answers=answers,
            changes=changes,
            contradictions=contradictions,
            notices=notices,
        )


def recompute_outputs(
    *,
    classification: ClassificationSummary,
    kb: LoadedCategoryKB,
    findings: list[Finding],
    recommended: list[RecommendedItem],
    deliverables: list[DeliverableItem],
    questions: list[QuestionItem],
    brief: BriefSections,
    dev_flow: DevFlowGraph | None,
) -> tuple[
    list[Finding],
    list[DeliverableItem],
    list[QuestionItem],
    BriefSections,
    DevFlowGraph,
]:
    """Rebuild priorities, checklist, questions, brief and flow after findings changed.

    Mirrors the recompute step of PATCH /analyses/{id}; user edits are carried over.
    """
    findings = assign_priorities(findings, kb)
    deliverables = build_deliverables_from_findings(
        findings, existing_deliverables=deliverables
    )
    questions = build_questions_from_open_items(
        findings, recommended, existing_questions=questions
    )
    brief = build_brief_sections(
        classification, findings, deliverables, existing_brief=brief
    )
    has_user_edits = bool(
        dev_flow
        and any(n.edited_by_user or n.status == "user_added" for n in dev_flow.nodes)
    )
    flow = (
        dev_flow
        if has_user_edits and dev_flow is not None
        else build_dev_flow(classification, findings, deliverables)
    )
    return findings, deliverables, questions, brief, flow


__all__ = ["ReplyOutcome", "ReplyPipeline", "recompute_outputs"]