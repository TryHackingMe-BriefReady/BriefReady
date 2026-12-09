"""Canonical dimensions (~20) and UI areas (~6) for BriefReady."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class DimensionDef:
    key: str
    label: str
    area: str


AREAS: tuple[str, ...] = (
    "Scope",
    "Users & Roles",
    "Design",
    "Budget & Timeline",
    "Tech & Security",
    "Delivery",
)

DIMENSIONS: tuple[DimensionDef, ...] = (
    DimensionDef("business_goal", "Business Goal", "Scope"),
    DimensionDef("features", "Core Features", "Scope"),
    DimensionDef("pages_screens", "Pages & Screens", "Scope"),
    DimensionDef("integrations", "Integrations", "Scope"),
    DimensionDef("users_roles", "Users & Roles", "Users & Roles"),
    DimensionDef("content_ownership", "Content Ownership", "Users & Roles"),
    DimensionDef("ui_ux_style", "UI / UX & Style", "Design"),
    DimensionDef("accessibility", "Accessibility", "Design"),
    DimensionDef("platform_devices", "Platform & Devices", "Design"),
    DimensionDef("budget", "Budget", "Budget & Timeline"),
    DimensionDef("timeline", "Timeline", "Budget & Timeline"),
    DimensionDef("tech_constraints", "Tech Constraints", "Tech & Security"),
    DimensionDef("payments", "Payments", "Tech & Security"),
    DimensionDef("security_privacy", "Security & Privacy", "Tech & Security"),
    DimensionDef("performance", "Performance", "Tech & Security"),
    DimensionDef("hosting_domain", "Hosting & Domain", "Tech & Security"),
    DimensionDef("legal", "Legal & Compliance", "Delivery"),
    DimensionDef("maintenance_support", "Maintenance & Support", "Delivery"),
    DimensionDef("definition_of_done", "Definition of Done", "Delivery"),
    DimensionDef("responsibilities", "Responsibilities", "Delivery"),
)

DIMENSION_BY_KEY: dict[str, DimensionDef] = {d.key: d for d in DIMENSIONS}
VALID_DIMENSION_KEYS: frozenset[str] = frozenset(DIMENSION_BY_KEY.keys())


def area_for_dimension(dimension_key: str) -> str:
    """Return the canonical UI area for a dimension key, defaulting to 'Scope'."""
    defn = DIMENSION_BY_KEY.get(dimension_key)
    return defn.area if defn else "Scope"
