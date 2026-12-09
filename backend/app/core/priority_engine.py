"""Rule-based priority assignment (deterministic, no LLM)."""

from __future__ import annotations

from app.core.kb_loader import LoadedCategoryKB
from app.schemas import Finding, PriorityLevel

PRIORITY_RANK: dict[PriorityLevel, int] = {
    "critical": 0,
    "important": 1,
    "optional": 2,
}

CRITICAL_DIMENSIONS_WHEN_OPEN = frozenset(
    {"budget", "timeline", "business_goal", "features", "users_roles"}
)


def max_priority(a: PriorityLevel, b: PriorityLevel) -> PriorityLevel:
    return a if PRIORITY_RANK[a] <= PRIORITY_RANK[b] else b


def assign_priorities(
    findings: list[Finding],
    kb: LoadedCategoryKB,
) -> list[Finding]:
    """Compute deterministic priorities from KB default_priority, depends_on, and budget/timeline state."""
    budget_confirmed = any(
        f.dimension == "budget"
        and (f.status == "confirmed" or f.resolution.state == "resolved")
        for f in findings
    )
    timeline_confirmed = any(
        f.dimension == "timeline"
        and (f.status == "confirmed" or f.resolution.state == "resolved")
        for f in findings
    )

    # Identify KB entries whose upstream trigger is confirmed/addressed in findings
    confirmed_kb_ids = {
        f.kb_id
        for f in findings
        if f.kb_id and (f.status == "confirmed" or f.resolution.state == "resolved")
    }
    needed_dependent_ids: set[str] = set()
    for cid in confirmed_kb_ids:
        entry = kb.by_id.get(cid)
        if entry:
            needed_dependent_ids.update(entry.depends_on)

    updated: list[Finding] = []
    for f in findings:
        # Preserve explicit user priority edits if already resolved/edited
        if f.edited_by_user and f.priority is not None:
            updated.append(f)
            continue

        if f.status == "confirmed":
            # Confirmed items don't drive open questions, keep optional/None or KB baseline
            kb_entry = kb.by_id.get(f.kb_id) if f.kb_id else None
            prio = kb_entry.default_priority if kb_entry else f.priority
            updated.append(f.model_copy(update={"priority": prio}))
            continue

        # Conflicts are always critical until resolved
        if f.status == "conflicting":
            updated.append(f.model_copy(update={"priority": "critical"}))
            continue

        # Unclear or missing findings: start from KB default or dimension baseline
        kb_entry = kb.by_id.get(f.kb_id) if f.kb_id else None
        base_prio: PriorityLevel = (
            kb_entry.default_priority
            if kb_entry
            else (
                "critical"
                if f.dimension in CRITICAL_DIMENSIONS_WHEN_OPEN
                else "important"
                if f.dimension in {"pages_screens", "platform_devices", "payments", "security_privacy", "content_ownership"}
                else "optional"
            )
        )

        # Escalate if this finding corresponds to a KB dependency of a confirmed feature
        if f.kb_id and f.kb_id in needed_dependent_ids:
            base_prio = max_priority(base_prio, "important")

        # Escalate budget/timeline if unconfirmed
        if f.dimension == "budget" and not budget_confirmed:
            base_prio = "critical"
        if f.dimension == "timeline" and not timeline_confirmed:
            base_prio = "critical"

        # If budget or timeline are missing/unclear, scope/payment uncertainties become critical
        if (not budget_confirmed or not timeline_confirmed) and f.dimension in {
            "features",
            "pages_screens",
            "payments",
        }:
            base_prio = max_priority(base_prio, "critical")

        updated.append(f.model_copy(update={"priority": base_prio}))

    return updated
