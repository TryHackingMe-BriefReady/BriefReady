"""Deterministic derived signals (readiness, dimension coverage) and validated-only output builders."""

from __future__ import annotations

from app.core.dimensions import AREAS, DIMENSIONS
from app.core.priority_engine import PRIORITY_RANK
from app.schemas import (
    AreaCoverage,
    BriefSection,
    BriefSections,
    ClassificationSummary,
    DeliverableItem,
    DevFlowEdge,
    DevFlowGraph,
    DevFlowNode,
    DimensionCoverage,
    Finding,
    PriorityLevel,
    QuestionItem,
    ReadinessSignal,
    RecommendedItem,
)


def compute_readiness(findings: list[Finding]) -> ReadinessSignal:
    """Compute non-guarantee readiness counts and status signal from findings."""
    open_critical = 0
    open_conflicts = 0
    open_unclear = 0
    open_missing = 0
    confirmed = 0
    resolved = 0

    for f in findings:
        if f.status == "confirmed":
            confirmed += 1
        if f.resolution.state == "resolved":
            resolved += 1
            continue
        if f.resolution.state == "deferred":
            continue

        if f.status == "conflicting":
            open_conflicts += 1
        elif f.status == "unclear":
            open_unclear += 1
        elif f.status == "missing":
            open_missing += 1

        if f.status != "confirmed" and f.priority == "critical":
            open_critical += 1

    if open_conflicts > 0:
        label = (
            f"Conflicts detected ({open_conflicts}) — clarify contradictions before estimating"
        )
        signal = "clarification_needed"
    elif open_critical > 0:
        label = (
            f"Needs client clarification before estimating "
            f"({open_critical} critical open item{'s' if open_critical != 1 else ''})"
        )
        signal = "clarification_needed"
    elif open_unclear > 0 or open_missing > 0:
        label = "No critical blockers found — minor items still open for confirmation"
        signal = "review_warnings"
    else:
        label = "No critical blockers found (signal only — confirm scope with client)"
        signal = "no_critical_blockers"

    return ReadinessSignal(
        open_critical_count=open_critical,
        open_conflict_count=open_conflicts,
        open_unclear_count=open_unclear,
        open_missing_count=open_missing,
        confirmed_count=confirmed,
        resolved_count=resolved,
        status_label=label,
        ready_signal=signal,
    )


def compute_coverage(findings: list[Finding]) -> list[AreaCoverage]:
    """Compute per-area, per-dimension status breakdown for the coverage grid."""
    by_dim: dict[str, list[Finding]] = {}
    for f in findings:
        by_dim.setdefault(f.dimension, []).append(f)

    result: list[AreaCoverage] = []
    for area in AREAS:
        dim_items: list[DimensionCoverage] = []
        for dim_def in DIMENSIONS:
            if dim_def.area != area:
                continue
            items = by_dim.get(dim_def.key, [])
            confirmed = sum(1 for i in items if i.status == "confirmed")
            resolved = sum(1 for i in items if i.resolution.state == "resolved")
            open_items = [i for i in items if i.resolution.state == "open"]
            unclear = sum(1 for i in open_items if i.status == "unclear")
            conflicting = sum(1 for i in open_items if i.status == "conflicting")
            missing = sum(1 for i in open_items if i.status == "missing")

            if conflicting > 0:
                dom = "conflicting"
            elif unclear > 0:
                dom = "unclear"
            elif missing > 0:
                dom = "missing"
            elif confirmed > 0:
                dom = "confirmed"
            elif resolved > 0:
                dom = "resolved"
            else:
                dom = "none"

            dim_items.append(
                DimensionCoverage(
                    dimension=dim_def.key,
                    label=dim_def.label,
                    area=area,
                    confirmed=confirmed,
                    unclear=unclear,
                    conflicting=conflicting,
                    missing=missing,
                    resolved=resolved,
                    dominant_status=dom,
                )
            )
        result.append(AreaCoverage(area=area, dimensions=dim_items))
    return result


def _bullets(lines: list[str], fallback: str = "To be confirmed") -> str:
    cleaned = [ln.strip() for ln in lines if ln and ln.strip()]
    if not cleaned:
        return fallback
    return "\n".join(f"- {ln}" for ln in cleaned)


def _section_for_dimension(
    title: str,
    findings: list[Finding],
    dimensions: set[str],
    default_fallback: str = "To be confirmed",
) -> BriefSection:
    confirmed_lines: list[str] = []
    resolved_lines: list[str] = []
    for f in findings:
        if f.dimension not in dimensions:
            continue
        if f.resolution.state == "deferred":
            continue
        if f.status == "confirmed":
            quote_txt = f.quotes[0].text if f.quotes else ""
            suffix = f' (Quote: "{quote_txt}")' if quote_txt else ""
            confirmed_lines.append(f"{f.statement}{suffix}")
        elif f.resolution.state == "resolved" and f.resolution.answer:
            resolved_lines.append(f"{f.statement}: {f.resolution.answer}")

    all_lines = [*confirmed_lines, *resolved_lines]
    if not all_lines:
        return BriefSection(
            title=title, content=default_fallback, provenance="to_be_confirmed"
        )

    provenance = (
        "developer_confirmed"
        if resolved_lines and not confirmed_lines
        else "quote_backed"
        if confirmed_lines and not resolved_lines
        else "developer_confirmed"
    )
    return BriefSection(
        title=title,
        content=_bullets(all_lines),
        provenance=provenance,
    )


def build_brief_sections(
    classification: ClassificationSummary,
    findings: list[Finding],
    deliverables: list[DeliverableItem],
    existing_brief: BriefSections | None = None,
) -> BriefSections:
    """Build all 12 Brief sections strictly from verified findings & developer resolutions.

    Preserves user-edited brief sections if existing_brief is supplied.
    """
    confirmed_reqs = [
        f
        for f in findings
        if f.status == "confirmed" and f.resolution.state != "deferred"
    ]
    unclear_open = [
        f
        for f in findings
        if f.status in ("unclear", "conflicting") and f.resolution.state == "open"
    ]
    missing_open = [
        f
        for f in findings
        if f.status == "missing" and f.resolution.state == "open"
    ]
    resolved_items = [
        f
        for f in findings
        if f.resolution.state == "resolved" and f.resolution.answer
    ]
    deferred_items = [
        f for f in findings if f.resolution.state == "deferred"
    ]

    overview_text = (
        f"Category: {classification.category.replace('_', ' ').title()}"
        + (f" — {classification.project_type}" if classification.project_type else "")
        + f" (Confidence: {int(round(classification.confidence * 100))}%)."
    )
    overview_sec = BriefSection(
        title="Overview",
        content=overview_text,
        provenance="quote_backed" if confirmed_reqs else "to_be_confirmed",
    )

    objective_sec = _section_for_dimension(
        "Objective",
        findings,
        {"business_goal"},
        default_fallback=(
            classification.objective.strip()
            if classification.objective and confirmed_reqs
            else "To be confirmed"
        ),
    )

    users_sec = _section_for_dimension("Users & Roles", findings, {"users_roles"})

    confirmed_sec = (
        BriefSection(
            title="Confirmed Requirements",
            content=_bullets(
                [
                    f'{f.statement} (Quote: "{f.quotes[0].text}")'
                    for f in confirmed_reqs
                    if f.quotes
                ]
            ),
            provenance="quote_backed",
        )
        if confirmed_reqs
        else BriefSection(
            title="Confirmed Requirements",
            content="To be confirmed",
            provenance="to_be_confirmed",
        )
    )

    unclear_sec = (
        BriefSection(
            title="Unclear & Conflicting Items",
            content=_bullets(
                [
                    f"[{f.status.upper()}] {f.statement}"
                    + (f" — {f.note}" if f.note else "")
                    for f in unclear_open
                ]
            ),
            provenance="quote_backed",
        )
        if unclear_open
        else BriefSection(
            title="Unclear & Conflicting Items",
            content="None flagged.",
            provenance="quote_backed",
        )
    )

    missing_sec = (
        BriefSection(
            title="Missing Decisions",
            content=_bullets([f.statement for f in missing_open]),
            provenance="to_be_confirmed",
        )
        if missing_open
        else BriefSection(
            title="Missing Decisions",
            content="None flagged.",
            provenance="quote_backed",
        )
    )

    dev_confirmed_sec = (
        BriefSection(
            title="Developer-Confirmed Answers",
            content=_bullets(
                [f"{f.statement}: {f.resolution.answer}" for f in resolved_items]
            ),
            provenance="developer_confirmed",
        )
        if resolved_items
        else BriefSection(
            title="Developer-Confirmed Answers",
            content="To be confirmed",
            provenance="to_be_confirmed",
        )
    )

    deliverables_sec = (
        BriefSection(
            title="Deliverables",
            content=_bullets([d.text for d in deliverables]),
            provenance=(
                "developer_confirmed"
                if any(d.origin == "developer_confirmed" for d in deliverables)
                and not any(d.origin == "confirmed_quote" for d in deliverables)
                else "quote_backed"
            ),
        )
        if deliverables
        else BriefSection(
            title="Deliverables",
            content="To be confirmed",
            provenance="to_be_confirmed",
        )
    )

    timeline_sec = _section_for_dimension("Timeline", findings, {"timeline"})
    budget_sec = _section_for_dimension("Budget", findings, {"budget"})
    dod_sec = _section_for_dimension(
        "Definition of Done", findings, {"definition_of_done"}
    )

    deferred_sec = (
        BriefSection(
            title="Out of Scope / Deferred",
            content=_bullets(
                [
                    f"{f.statement}"
                    + (f" ({f.resolution.answer})" if f.resolution.answer else "")
                    for f in deferred_items
                ]
            ),
            provenance="developer_confirmed",
        )
        if deferred_items
        else BriefSection(
            title="Out of Scope / Deferred",
            content="None recorded.",
            provenance="to_be_confirmed",
        )
    )

    fresh = BriefSections(
        overview=overview_sec,
        objective=objective_sec,
        users_roles=users_sec,
        confirmed_requirements=confirmed_sec,
        unclear_items=unclear_sec,
        missing_decisions=missing_sec,
        developer_confirmed_answers=dev_confirmed_sec,
        deliverables=deliverables_sec,
        timeline=timeline_sec,
        budget=budget_sec,
        definition_of_done=dod_sec,
        out_of_scope_deferred=deferred_sec,
    )

    if existing_brief is not None:
        for field_name in BriefSections.model_fields:
            prev_sec: BriefSection = getattr(existing_brief, field_name)
            if prev_sec.edited_by_user:
                setattr(fresh, field_name, prev_sec)

    return fresh


def build_deliverables_from_findings(
    findings: list[Finding],
    existing_deliverables: list[DeliverableItem] | None = None,
) -> list[DeliverableItem]:
    """Generate checklist strictly from confirmed + developer-confirmed findings."""
    existing_by_finding = {
        d.source_finding_id: d
        for d in (existing_deliverables or [])
        if d.source_finding_id
    }
    user_added = [
        d for d in (existing_deliverables or []) if d.origin == "user_added"
    ]

    deliverable_dims = {
        "features",
        "pages_screens",
        "integrations",
        "payments",
        "ui_ux_style",
        "hosting_domain",
        "security_privacy",
        "definition_of_done",
        "users_roles",
    }

    items: list[DeliverableItem] = []
    for f in findings:
        if f.resolution.state == "deferred":
            continue
        is_confirmed_quote = f.status == "confirmed" and f.dimension in deliverable_dims
        is_dev_confirmed = (
            f.resolution.state == "resolved"
            and bool(f.resolution.answer)
            and f.dimension in deliverable_dims
        )
        if not (is_confirmed_quote or is_dev_confirmed):
            continue

        prev = existing_by_finding.get(f.id)
        origin = "developer_confirmed" if is_dev_confirmed else "confirmed_quote"
        text = (
            f"{f.statement}: {f.resolution.answer}"
            if is_dev_confirmed
            else f.statement
        )
        items.append(
            DeliverableItem(
                id=prev.id if prev else f"deliv_{f.id}",
                text=prev.text if prev and prev.origin == "user_added" else text,
                source_finding_id=f.id,
                origin=origin,
                checked=prev.checked if prev else False,
            )
        )

    items.extend(user_added)
    return items

# --- Ask-5-first question engine -------------------------------------------------------

FIRST_ROUND_QUESTION_LIMIT = 5

# Plain-English fallbacks (used when the AI wording step is unavailable or skipped a finding).
DIMENSION_QUESTIONS: dict[str, str] = {
    "business_goal": "What is the main goal you want this project to achieve for your business?",
    "features": "Which features are essential for the first version, and which can wait?",
    "pages_screens": "Roughly how many pages or screens do you expect, and what should each one show?",
    "integrations": "Does this need to connect with any other tools or services you already use?",
    "users_roles": "Who will use this, and do different people need different levels of access?",
    "content_ownership": "Who will provide the text, photos and other content, and by when?",
    "ui_ux_style": "Do you have a logo, brand colours or example websites whose look you like?",
    "accessibility": "Do any of your users have accessibility needs we should plan for?",
    "platform_devices": "Which devices should it work on: phones, tablets, desktop, or all of them?",
    "budget": "What budget range do you have in mind for this project?",
    "timeline": "When do you need this ready, and is that date fixed?",
    "tech_constraints": "Is there any technology you must (or must not) use?",
    "payments": "How should customers pay: card, UPI, cash on delivery, or something else?",
    "security_privacy": "Will you collect personal or sensitive data that needs extra protection?",
    "performance": "Do you expect heavy traffic or have any speed requirements?",
    "hosting_domain": "Do you already have a domain name and hosting, or should we arrange them?",
    "legal": "Are there legal or compliance requirements we should know about (for example privacy policy, tax rules)?",
    "maintenance_support": "Who will maintain it after launch, and do you want ongoing support?",
    "definition_of_done": "How will you decide the project is finished and ready to accept?",
    "responsibilities": "Who is responsible for what, such as approvals, content and feedback?",
}

# Questions whose answers change scope/price the most go first within a priority tier.
_DIMENSION_IMPACT: tuple[str, ...] = (
    "budget", "timeline", "features", "payments", "pages_screens", "users_roles",
    "integrations", "platform_devices", "content_ownership", "hosting_domain",
    "business_goal", "tech_constraints", "definition_of_done", "responsibilities",
    "ui_ux_style", "security_privacy", "performance", "legal", "accessibility",
    "maintenance_support",
)
_IMPACT_RANK = {d: i for i, d in enumerate(_DIMENSION_IMPACT)}


def _clean(text: str) -> str:
    return text.strip().rstrip(".?! ")


def _fallback_question(f: Finding) -> str:
    """Deterministic, client-safe question text for a finding."""
    if f.status == "conflicting":
        return (
            f"We noticed two statements that seem to conflict ({_clean(f.statement)}). "
            "Which one should we follow?"
        )
    if f.status == "unclear":
        detail = f" ({_clean(f.note)})" if f.note else ""
        return f"Could you tell us more about \u201c{f.quotes[0].text}\u201d{detail}?"
    return DIMENSION_QUESTIONS.get(
        f.dimension, f"Could you share your preference on this: {_clean(f.statement)}?"
    )

# --- Ask-5-first question engine -------------------------------------------------------

FIRST_ROUND_QUESTION_LIMIT = 5

# Plain-English fallbacks (used when the AI wording step is unavailable or skipped a finding).
DIMENSION_QUESTIONS: dict[str, str] = {
    "business_goal": "What is the main goal you want this project to achieve for your business?",
    "features": "Which features are essential for the first version, and which can wait?",
    "pages_screens": "Roughly how many pages or screens do you expect, and what should each one show?",
    "integrations": "Does this need to connect with any other tools or services you already use?",
    "users_roles": "Who will use this, and do different people need different levels of access?",
    "content_ownership": "Who will provide the text, photos and other content, and by when?",
    "ui_ux_style": "Do you have a logo, brand colours or example websites whose look you like?",
    "accessibility": "Do any of your users have accessibility needs we should plan for?",
    "platform_devices": "Which devices should it work on: phones, tablets, desktop, or all of them?",
    "budget": "What budget range do you have in mind for this project?",
    "timeline": "When do you need this ready, and is that date fixed?",
    "tech_constraints": "Is there any technology you must (or must not) use?",
    "payments": "How should customers pay: card, UPI, cash on delivery, or something else?",
    "security_privacy": "Will you collect personal or sensitive data that needs extra protection?",
    "performance": "Do you expect heavy traffic or have any speed requirements?",
    "hosting_domain": "Do you already have a domain name and hosting, or should we arrange them?",
    "legal": "Are there legal or compliance requirements we should know about (for example privacy policy, tax rules)?",
    "maintenance_support": "Who will maintain it after launch, and do you want ongoing support?",
    "definition_of_done": "How will you decide the project is finished and ready to accept?",
    "responsibilities": "Who is responsible for what, such as approvals, content and feedback?",
}

# Questions whose answers change scope/price the most go first within a priority tier.
_DIMENSION_IMPACT: tuple[str, ...] = (
    "budget", "timeline", "features", "payments", "pages_screens", "users_roles",
    "integrations", "platform_devices", "content_ownership", "hosting_domain",
    "business_goal", "tech_constraints", "definition_of_done", "responsibilities",
    "ui_ux_style", "security_privacy", "performance", "legal", "accessibility",
    "maintenance_support",
)
_IMPACT_RANK = {d: i for i, d in enumerate(_DIMENSION_IMPACT)}


def _clean(text: str) -> str:
    return text.strip().rstrip(".?! ")


def _fallback_question(f: Finding) -> str:
    """Deterministic, client-safe question text for a finding."""
    if f.status == "conflicting":
        return (
            f"We noticed two statements that seem to conflict ({_clean(f.statement)}). "
            "Which one should we follow?"
        )
    if f.status == "unclear":
        detail = f" ({_clean(f.note)})" if f.note else ""
        return f"Could you tell us more about \u201c{f.quotes[0].text}\u201d{detail}?"
    return DIMENSION_QUESTIONS.get(
        f.dimension, f"Could you share your preference on this: {_clean(f.statement)}?"
    )


def build_questions_from_open_items(
    findings: list[Finding],
    recommended: list[RecommendedItem],
    question_overrides: dict[str, str] | None = None,
    existing_questions: list[QuestionItem] | None = None,
) -> list[QuestionItem]:
    """Build a de-duplicated, impact-ranked question list.

    - One question per topic: a baseline (KB) question replaces an unspecific "missing"
      finding question in the same dimension, keeping the higher priority.
    - Only the top FIRST_ROUND_QUESTION_LIMIT *new* questions are pre-selected so the first
      message to the client is short; the rest stay available to tick.
    - Questions already present (user-edited or user-toggled) are carried over untouched.
    """
    prev_by_finding = {
        q.source_finding_id: q for q in (existing_questions or []) if q.source_finding_id
    }
    prev_by_kb = {q.source_kb_id: q for q in (existing_questions or []) if q.source_kb_id}
    overrides = question_overrides or {}

    open_findings = [
        f for f in findings if f.status != "confirmed" and f.resolution.state == "open"
    ]
    finding_kb_ids = {f.kb_id for f in open_findings if f.kb_id}
    baseline_recs = [
        r
        for r in recommended
        if not r.dismissed and r.included_in_questions and r.kb_id not in finding_kb_ids
    ]
    baseline_dims = {r.dimension for r in baseline_recs}

    questions: list[QuestionItem] = []
    carried_ids: set[str] = set()
    dropped_priority_by_dim: dict[str, PriorityLevel] = {}
    seen_missing_dims: set[str] = set()

    for f in open_findings:
        prev = prev_by_finding.get(f.id)
        if prev is not None:
            carried = prev.model_copy(
                update={
                    "priority": f.priority or prev.priority,
                    "quotes": [q.text for q in f.quotes],
                }
            )
            questions.append(carried)
            carried_ids.add(carried.id)
            continue

        prio: PriorityLevel = f.priority or "important"
        if f.status == "missing":
            # Same-topic duplicates: the baseline question (or an earlier missing item) wins.
            if f.kb_id is None and (
                f.dimension in baseline_dims or f.dimension in seen_missing_dims
            ):
                best = dropped_priority_by_dim.get(f.dimension)
                if best is None or PRIORITY_RANK[prio] < PRIORITY_RANK[best]:
                    dropped_priority_by_dim[f.dimension] = prio
                continue
            seen_missing_dims.add(f.dimension)

        q_text = overrides.get(f.id) or _fallback_question(f)

        questions.append(
            QuestionItem(
                id=f"q_{f.id}",
                priority=prio,
                dimension=f.dimension,
                area=f.area,
                question=q_text,
                source_finding_id=f.id,
                source_kb_id=f.kb_id,
                quotes=[q.text for q in f.quotes],
                included=False,
                from_baseline=False,
            )
        )

    for rec in baseline_recs:
        prev = prev_by_kb.get(rec.kb_id)
        if prev is not None:
            questions.append(prev)
            carried_ids.add(prev.id)
            continue
        prio = rec.priority
        inherited = dropped_priority_by_dim.get(rec.dimension)
        if inherited is not None and PRIORITY_RANK[inherited] < PRIORITY_RANK[prio]:
            prio = inherited
        questions.append(
            QuestionItem(
                id=f"q_kb_{rec.kb_id}",
                priority=prio,
                dimension=rec.dimension,
                area=rec.area,
                question=rec.question,
                source_kb_id=rec.kb_id,
                quotes=[],
                included=False,
                from_baseline=True,
            )
        )

    questions.sort(
        key=lambda q: (
            PRIORITY_RANK[q.priority],
            _IMPACT_RANK.get(q.dimension, len(_IMPACT_RANK)),
            q.from_baseline,
            q.area,
        )
    )

    included_so_far = sum(1 for q in questions if q.id in carried_ids and q.included)
    result: list[QuestionItem] = []
    for q in questions:
        if q.id in carried_ids:
            result.append(q)
            continue
        select = included_so_far < FIRST_ROUND_QUESTION_LIMIT
        if select:
            included_so_far += 1
        result.append(q.model_copy(update={"included": select}))
    return result

def build_dev_flow(
    classification: ClassificationSummary,
    findings: list[Finding],
    deliverables: list[DeliverableItem],
) -> DevFlowGraph:
    """Generate an evidence-grounded project development sequence diagram from current findings."""
    nodes: list[DevFlowNode] = []
    edges: list[DevFlowEdge] = []

    open_blockers = [
        f
        for f in findings
        if f.status != "confirmed" and f.resolution.state == "open"
    ]
    conflicts = [f for f in open_blockers if f.status == "conflicting"]

    def is_dim_settled(dims: set[str]) -> bool:
        matched = [f for f in findings if f.dimension in dims]
        if not matched:
            return False
        return all(
            f.status == "confirmed" or f.resolution.state in ("resolved", "deferred")
            for f in matched
        )

    def summarize_dims(dims: set[str], fallback: str) -> tuple[str, list[str]]:
        relevant = [
            f
            for f in findings
            if f.dimension in dims and f.resolution.state != "deferred"
        ]
        if not relevant:
            return fallback, []
        lines = []
        for f in relevant[:3]:
            if f.resolution.state == "resolved" and f.resolution.answer:
                lines.append(f"• {f.resolution.answer}")
            elif f.status == "confirmed":
                short = f.statement[:85].rstrip(".")
                lines.append(f"• {short}")
            else:
                short = f.statement[:80].rstrip(".")
                lines.append(f"? {short} (TBC)")
        return "\n".join(lines), [f.id for f in relevant]

    raw_nodes: list[DevFlowNode] = []

    # Step 1: Client Clarification Gate
    if open_blockers:
        top_open = [f.dimension.replace("_", " ") for f in open_blockers[:3]]
        more = f" (+{len(open_blockers) - 3} more)" if len(open_blockers) > 3 else ""
        clarify_desc = (
            f"Clarify {len(open_blockers)} open item(s): {', '.join(top_open)}{more}."
            + (f"\n! {len(conflicts)} conflict(s) must be settled first." if conflicts else "")
        )
        clarify_status = "tbc"
    else:
        clarify_desc = "• All initial discovery items are confirmed."
        clarify_status = "confirmed"

    raw_nodes.append(
        DevFlowNode(
            id="flow_clarify",
            title="1. Client Clarification Gate",
            description=clarify_desc,
            actor="Client & Developer",
            kind="clarify",
            status=clarify_status,
            source_finding_ids=[f.id for f in open_blockers[:5]],
        )
    )

    # Step 2: Design, Pages & Content Alignment
    design_dims = {"ui_ux_style", "pages_screens", "content_ownership"}
    design_desc, design_ids = summarize_dims(
        design_dims, "• Page list, style & content ownership: To be confirmed."
    )
    raw_nodes.append(
        DevFlowNode(
            id="flow_design",
            title="2. UX, Pages & Content",
            description=design_desc,
            actor="Client & Developer",
            kind="design",
            status="confirmed" if is_dim_settled(design_dims) else "tbc",
            source_finding_ids=design_ids,
        )
    )

    # Step 3..N: Build Modules grouped from confirmed deliverables / features
    build_groups: list[tuple[str, str, set[str]]] = [
        ("flow_build_users", "3a. Users, Roles & Auth", {"users_roles", "security_privacy"}),
        ("flow_build_core", "3b. Core Product Features", {"features", "business_goal"}),
        ("flow_build_payments", "3c. Payments & Integrations", {"payments", "integrations", "tech_constraints"}),
    ]

    build_node_ids: list[str] = []
    for bid, btitle, bdims in build_groups:
        relevant = [
            f
            for f in findings
            if f.dimension in bdims and f.resolution.state != "deferred"
        ]
        if not relevant and bid != "flow_build_core":
            continue
        desc, ids = summarize_dims(
            bdims, f"• Core {classification.category.replace('_', ' ')} scope: To be confirmed."
        )
        settled = is_dim_settled(bdims) and any(
            f.status == "confirmed" or f.resolution.state == "resolved" for f in relevant
        )
        raw_nodes.append(
            DevFlowNode(
                id=bid,
                title=btitle,
                description=desc,
                actor="Developer",
                kind="build",
                status="confirmed" if settled else "tbc",
                source_finding_ids=ids,
            )
        )
        build_node_ids.append(bid)

    # Verification / QA Gate
    qa_dims = {"definition_of_done", "performance", "accessibility"}
    qa_desc, qa_ids = summarize_dims(
        qa_dims, "• Acceptance criteria & QA checklist: To be confirmed."
    )
    raw_nodes.append(
        DevFlowNode(
            id="flow_verify",
            title="4. QA & Acceptance Review",
            description=qa_desc,
            actor="System / QA",
            kind="verify",
            status="confirmed" if is_dim_settled({"definition_of_done"}) else "tbc",
            source_finding_ids=qa_ids,
        )
    )

    # Launch / Handoff
    launch_dims = {"hosting_domain", "timeline", "maintenance_support"}
    launch_desc, launch_ids = summarize_dims(
        launch_dims, "• Hosting, domain & target launch date: To be confirmed."
    )
    raw_nodes.append(
        DevFlowNode(
            id="flow_launch",
            title="5. Deployment & Handoff",
            description=launch_desc,
            actor="Client & Developer",
            kind="launch",
            status="confirmed" if is_dim_settled({"hosting_domain", "timeline"}) else "tbc",
            source_finding_ids=launch_ids,
        )
    )

    # Position in clean 3-column clockwise snake layout (offset x=84 leaves space for left tool dock)
    col_x = (84.0, 464.0, 844.0)
    row_step = 236.0
    for idx, node in enumerate(raw_nodes):
        row = idx // 3
        pos_in_row = idx % 3
        col = pos_in_row if row % 2 == 0 else (2 - pos_in_row)
        nodes.append(
            node.model_copy(
                update={"x": col_x[col], "y": 40.0 + row * row_step}
            )
        )

    # Sequential Edges
    edges.append(
        DevFlowEdge(
            id="edge_clarify_design",
            source="flow_clarify",
            target="flow_design",
            label="Answers confirmed" if not open_blockers else "Pending answers",
        )
    )
    if build_node_ids:
        edges.append(
            DevFlowEdge(
                id="edge_design_first_build",
                source="flow_design",
                target=build_node_ids[0],
                label="Design approved",
            )
        )
        for i in range(len(build_node_ids) - 1):
            edges.append(
                DevFlowEdge(
                    id=f"edge_build_{i}",
                    source=build_node_ids[i],
                    target=build_node_ids[i + 1],
                    label="Next module",
                )
            )
        edges.append(
            DevFlowEdge(
                id="edge_last_build_qa",
                source=build_node_ids[-1],
                target="flow_verify",
                label="Ready for QA",
            )
        )
    else:
        edges.append(
            DevFlowEdge(
                id="edge_design_qa",
                source="flow_design",
                target="flow_verify",
                label="Ready for QA",
            )
        )

    edges.append(
        DevFlowEdge(
            id="edge_qa_launch",
            source="flow_verify",
            target="flow_launch",
            label="Client sign-off",
        )
    )

    return DevFlowGraph(nodes=nodes, edges=edges)
