"""Deterministic hidden-dependency hint generator strictly from KB depends_on."""

from __future__ import annotations

from app.core.kb_loader import LoadedCategoryKB
from app.schemas import DependencyHint


def compute_dependency_hints(
    kb: LoadedCategoryKB,
    addressed_kb_ids: set[str],
    not_addressed_kb_ids: set[str],
) -> list[DependencyHint]:
    """Emit hints ONLY from KB depends_on links when X is addressed and Y/Z are unmentioned."""
    hints: list[DependencyHint] = []

    for entry in kb.entries:
        if entry.id not in addressed_kb_ids or not entry.depends_on:
            continue

        missing_deps = [
            kb.by_id[dep_id]
            for dep_id in entry.depends_on
            if dep_id in not_addressed_kb_ids and dep_id in kb.by_id
        ]
        if not missing_deps:
            continue

        missing_labels = [d.label for d in missing_deps]
        if len(missing_labels) == 1:
            joined = missing_labels[0]
        elif len(missing_labels) == 2:
            joined = f"{missing_labels[0]} and {missing_labels[1]}"
        else:
            joined = ", ".join(missing_labels[:-1]) + f", and {missing_labels[-1]}"

        hints.append(
            DependencyHint(
                trigger_kb_id=entry.id,
                trigger_label=entry.label,
                missing_kb_ids=[d.id for d in missing_deps],
                missing_labels=missing_labels,
                message=f"Mentioning {entry.label} usually requires deciding {joined}.",
            )
        )

    return hints
