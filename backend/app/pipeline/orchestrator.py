"""8-step BriefReady analysis orchestrator."""

from __future__ import annotations

from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from uuid import uuid4

from app.config import Settings, get_settings
from app.core.dependency_engine import compute_dependency_hints
from app.core.derived_signals import (
    build_brief_sections,
    build_deliverables_from_findings,
    build_dev_flow,
    build_questions_from_open_items,
)
from app.core.dimensions import VALID_DIMENSION_KEYS, area_for_dimension
from app.core.kb_loader import LoadedCategoryKB, get_category_kb, list_categories
from app.core.priority_engine import assign_priorities
from app.core.quote_verifier import verify_finding_quotes
from app.pipeline.prompts import (
    build_classify_prompts,
    build_extract_prompts,
    build_kb_compare_prompts,
    build_questions_prompts,
)
from app.pipeline.schemas_llm import (
    LLMClassificationOutput,
    LLMExtractionOutput,
    LLMKBComparisonOutput,
    LLMQuestionsOutput,
)
from app.providers.base import LLMProvider, LLMProviderError
from app.schemas import (
    MAX_REQUEST_CHARS,
    BriefSections,
    ClassificationSummary,
    DeliverableItem,
    DependencyHint,
    DevFlowGraph,
    Finding,
    QuestionItem,
    RecommendedItem,
    VerificationWarning,
)

ProgressCallback = Callable[[int, str], None]


@dataclass
class PipelineResult:
    classification: ClassificationSummary
    findings: list[Finding]
    recommended: list[RecommendedItem]
    dependency_hints: list[DependencyHint]
    deliverables: list[DeliverableItem]
    questions: list[QuestionItem]
    brief: BriefSections
    dev_flow: DevFlowGraph
    warnings: list[VerificationWarning]
    quotes_verified_count: int
    quotes_total_count: int
    notices: list[str] = field(default_factory=list)


def _report(cb: ProgressCallback | None, step: int, stage: str) -> None:
    if cb is not None:
        cb(step, stage)


class BriefReadyPipeline:
    """Executes the 8-step evidence-backed BriefReady pipeline."""

    def __init__(self, provider: LLMProvider, settings: Settings | None = None) -> None:
        self.provider = provider
        self.settings = settings or get_settings()

    def run(
        self,
        original_text: str,
        progress_cb: ProgressCallback | None = None,
    ) -> PipelineResult:
        # Step 1: Validate input (store original unchanged)
        _report(progress_cb, 1, "validating_input")
        if not original_text or not original_text.strip():
            raise ValueError("Project request text cannot be empty.")
        if len(original_text) > MAX_REQUEST_CHARS:
            raise ValueError(
                f"Project request exceeds {MAX_REQUEST_CHARS} characters."
            )

        # Steps 2 & 4 in parallel: Classify + Extract depend only on original_text
        _report(progress_cb, 2, "classifying_and_extracting")
        categories = list_categories(self.settings.kb_dir)
        valid_cat_ids = [c.id for c in categories]
        sys_p, usr_p = build_classify_prompts(original_text, valid_cat_ids)
        ext_sys, ext_usr = build_extract_prompts(original_text)

        def _run_classify() -> LLMClassificationOutput:
            return self.provider.generate_json(
                system_prompt=sys_p,
                user_prompt=usr_p,
                schema=LLMClassificationOutput,
                step_name="classify",
                temperature=self.settings.llm_temperature,
                timeout_seconds=self.settings.llm_timeout_seconds,
            )

        def _run_extract() -> LLMExtractionOutput:
            return self.provider.generate_json(
                system_prompt=ext_sys,
                user_prompt=ext_usr,
                schema=LLMExtractionOutput,
                step_name="extract",
                temperature=self.settings.llm_temperature,
                timeout_seconds=self.settings.llm_timeout_seconds,
            )

        with ThreadPoolExecutor(max_workers=2) as pool:
            cls_future = pool.submit(_run_classify)
            ext_future = pool.submit(_run_extract)
            cls_out = cls_future.result()
            ext_out = ext_future.result()

        detected = (
            cls_out.category if cls_out.category in valid_cat_ids else "general"
        )
        active_cat = (
            detected
            if cls_out.confidence >= self.settings.low_confidence_threshold
            else "general"
        )
        classification = ClassificationSummary(
            category=active_cat,
            detected_category=detected,
            project_type=cls_out.project_type,
            objective=cls_out.objective,
            target_users=cls_out.target_users,
            confidence=cls_out.confidence,
            category_overridden=False,
        )

        # Step 3: Load KB candidates for active category
        _report(progress_cb, 3, "loading_kb")
        kb = get_category_kb(active_cat, self.settings.kb_dir)

        raw_extracted: list[dict] = []
        for item in ext_out.findings:
            dim = item.dimension if item.dimension in VALID_DIMENSION_KEYS else "features"
            raw_extracted.append(
                {
                    "id": str(uuid4()),
                    "dimension": dim,
                    "area": area_for_dimension(dim),
                    "status": item.status,
                    "statement": item.statement,
                    "quotes": [{"text": q} for q in item.quotes],
                    "note": item.note,
                }
            )

        return self._run_steps_5_to_8(
            original_text=original_text,
            classification=classification,
            kb=kb,
            base_candidates=raw_extracted,
            existing_findings=None,
            existing_brief=None,
            existing_deliverables=None,
            progress_cb=progress_cb,
        )

    def rerun_from_override(
        self,
        original_text: str,
        new_category: str,
        previous_classification: ClassificationSummary,
        existing_findings: list[Finding],
        existing_brief: BriefSections | None = None,
        existing_deliverables: list[DeliverableItem] | None = None,
        progress_cb: ProgressCallback | None = None,
    ) -> PipelineResult:
        """Re-run steps 5-8 only when user overrides the category, keeping original_text."""
        kb = get_category_kb(new_category, self.settings.kb_dir)
        classification = previous_classification.model_copy(
            update={"category": kb.info.id, "category_overridden": True}
        )

        # Preserve extracted / user-edited findings as candidates, stripping prior KB links
        preserved_candidates: list[dict] = []
        preserved_resolutions: dict[str, Finding] = {}
        for f in existing_findings:
            preserved_resolutions[f.id] = f
            preserved_candidates.append(
                {
                    "id": f.id,
                    "dimension": f.dimension,
                    "area": f.area,
                    "status": f.status,
                    "statement": f.statement,
                    "quotes": [{"text": q.text} for q in f.quotes],
                    "note": f.note,
                    "priority": f.priority if f.edited_by_user else None,
                    "kb_id": None,
                }
            )

        return self._run_steps_5_to_8(
            original_text=original_text,
            classification=classification,
            kb=kb,
            base_candidates=preserved_candidates,
            existing_findings=preserved_resolutions,
            existing_brief=existing_brief,
            existing_deliverables=existing_deliverables,
            progress_cb=progress_cb,
        )

    def _run_steps_5_to_8(
        self,
        *,
        original_text: str,
        classification: ClassificationSummary,
        kb: LoadedCategoryKB,
        base_candidates: list[dict],
        existing_findings: dict[str, Finding] | None,
        existing_brief: BriefSections | None,
        existing_deliverables: list[DeliverableItem] | None,
        progress_cb: ProgressCallback | None,
    ) -> PipelineResult:
        # Step 5: Compare each KB candidate against original_text
        _report(progress_cb, 5, "comparing_baseline")
        cmp_sys, cmp_usr = build_kb_compare_prompts(original_text, kb.entries)
        cmp_out = self.provider.generate_json(
            system_prompt=cmp_sys,
            user_prompt=cmp_usr,
            schema=LLMKBComparisonOutput,
            step_name="compare_kb",
            temperature=self.settings.llm_temperature,
            timeout_seconds=self.settings.llm_timeout_seconds,
        )
        cmp_by_id = {c.kb_id: c for c in cmp_out.comparisons}

        addressed_kb_ids: set[str] = set()
        not_addressed_kb_ids: set[str] = set()
        recommended: list[RecommendedItem] = []

        # Link addressed/partly_addressed KB items to existing dimension findings or add candidate
        candidates = [dict(c) for c in base_candidates]
        for entry in kb.entries:
            cmp = cmp_by_id.get(entry.id)
            coverage = cmp.coverage if cmp else "not_addressed"
            if coverage in ("addressed", "partly_addressed") and cmp and cmp.quote:
                addressed_kb_ids.add(entry.id)
                linked = False
                for c in candidates:
                    if c["dimension"] == entry.dimension and not c.get("kb_id"):
                        c["kb_id"] = entry.id
                        linked = True
                        break
                if not linked:
                    candidates.append(
                        {
                            "id": str(uuid4()),
                            "dimension": entry.dimension,
                            "area": area_for_dimension(entry.dimension),
                            "status": (
                                "confirmed" if coverage == "addressed" else "unclear"
                            ),
                            "statement": (
                                f"{entry.label}: addressed in request"
                                if coverage == "addressed"
                                else f"{entry.label}: partly addressed / vague"
                            ),
                            "quotes": [{"text": cmp.quote}],
                            "note": cmp.note,
                            "kb_id": entry.id,
                        }
                    )
            else:
                not_addressed_kb_ids.add(entry.id)
                recommended.append(
                    RecommendedItem(
                        kb_id=entry.id,
                        dimension=entry.dimension,
                        area=area_for_dimension(entry.dimension),
                        label=entry.label,
                        priority=entry.default_priority,
                        question=entry.question,
                    )
                )

        # Step 6: Verify quotes + enforce evidence rules in Python
        _report(progress_cb, 6, "verifying_evidence")
        verified_findings, warnings, q_verified, q_total = verify_finding_quotes(
            original_text, candidates
        )

        # Re-attach preserved user resolutions/edits on category override
        if existing_findings:
            restored: list[Finding] = []
            for vf in verified_findings:
                prev = existing_findings.get(vf.id)
                if prev:
                    restored.append(
                        vf.model_copy(
                            update={
                                "resolution": prev.resolution,
                                "edited_by_user": prev.edited_by_user,
                                "priority": (
                                    prev.priority if prev.edited_by_user else vf.priority
                                ),
                            }
                        )
                    )
                else:
                    restored.append(vf)
            verified_findings = restored

        # Step 7: Deterministic priority + KB depends_on hints
        _report(progress_cb, 7, "prioritising_and_dependencies")
        prioritised_findings = assign_priorities(verified_findings, kb)
        dependency_hints = compute_dependency_hints(
            kb, addressed_kb_ids, not_addressed_kb_ids
        )

        # Step 8: Generate plain-English questions + validated Brief + Checklist
        _report(progress_cb, 8, "generating_outputs")
        open_findings = [
            f
            for f in prioritised_findings
            if f.status != "confirmed" and f.resolution.state == "open"
        ]
        question_overrides: dict[str, str] = {}
        notices: list[str] = []
        if open_findings:
            try:
                q_sys, q_usr = build_questions_prompts(original_text, open_findings)
                q_out = self.provider.generate_json(
                    system_prompt=q_sys,
                    user_prompt=q_usr,
                    schema=LLMQuestionsOutput,
                    step_name="generate_questions",
                    temperature=self.settings.llm_temperature,
                    timeout_seconds=min(18.0, self.settings.llm_timeout_seconds),
                )
                question_overrides = {
                    q.finding_id: q.question for q in q_out.questions
                }
            except LLMProviderError:
                # Fall back to deterministic plain-English question templates so verified
                # findings from steps 1-7 are preserved even during transient 503/429 spikes.
                question_overrides = {}
                notices.append(
                    "The AI wording step was unavailable (rate limit or timeout), so "
                    "questions use built-in plain-English templates. Findings and evidence "
                    "are unaffected; review and edit the questions before sending."
                )

        deliverables = build_deliverables_from_findings(
            prioritised_findings, existing_deliverables=existing_deliverables
        )
        questions = build_questions_from_open_items(
            prioritised_findings,
            recommended,
            question_overrides=question_overrides,
        )
        brief = build_brief_sections(
            classification,
            prioritised_findings,
            deliverables,
            existing_brief=existing_brief,
        )
        dev_flow = build_dev_flow(
            classification,
            prioritised_findings,
            deliverables,
        )

        return PipelineResult(
            classification=classification,
            findings=prioritised_findings,
            recommended=recommended,
            dependency_hints=dependency_hints,
            deliverables=deliverables,
            questions=questions,
            brief=brief,
            dev_flow=dev_flow,
            warnings=warnings,
            quotes_verified_count=q_verified,
            quotes_total_count=q_total,
            notices=notices,
        )
