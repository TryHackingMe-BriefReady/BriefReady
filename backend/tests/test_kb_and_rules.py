"""Tests for KB loading, priority engine, dependency hints, readiness, and resolution logic."""

from __future__ import annotations

import pytest

from app.core.dependency_engine import compute_dependency_hints
from app.core.derived_signals import (
    build_brief_sections,
    build_deliverables_from_findings,
    compute_coverage,
    compute_readiness,
)
from app.core.kb_loader import (
    KBCatalogFile,
    KBValidationError,
    get_category_kb,
    list_categories,
    load_all_kbs,
    validate_catalog,
)
from app.core.priority_engine import assign_priorities
from app.schemas import ClassificationSummary, Finding, KBEntry, Quote, Resolution


def test_all_six_kb_categories_load_and_meet_minimum_size() -> None:
    load_all_kbs.cache_clear()
    cats = list_categories()
    ids = {c.id for c in cats}
    assert ids == {
        "ecommerce",
        "booking_reservation",
        "education_learning",
        "inventory_management",
        "business_portfolio_website",
        "general",
    }
    for cat in cats:
        assert 10 <= cat.entry_count <= 20


def test_kb_validator_rejects_broken_dependency_and_cycle() -> None:
    broken = KBCatalogFile(
        id="test",
        name="Test",
        description="Test",
        entries=[
            KBEntry(
                id="a",
                dimension="features",
                label="A",
                default_priority="critical",
                applies_when="always",
                depends_on=["missing_id"],
                question="Q?",
            )
        ],
    )
    with pytest.raises(KBValidationError, match="unknown id"):
        validate_catalog(broken)

    cyclic = KBCatalogFile(
        id="test",
        name="Test",
        description="Test",
        entries=[
            KBEntry(
                id="a",
                dimension="features",
                label="A",
                default_priority="critical",
                applies_when="always",
                depends_on=["b"],
                question="QA?",
            ),
            KBEntry(
                id="b",
                dimension="payments",
                label="B",
                default_priority="important",
                applies_when="always",
                depends_on=["a"],
                question="QB?",
            ),
        ],
    )
    with pytest.raises(KBValidationError, match="cycle"):
        validate_catalog(cyclic)


def test_priority_rules_escalate_when_budget_missing_and_on_conflict() -> None:
    kb = get_category_kb("ecommerce")
    findings = [
        Finding(
            id="f_conflict",
            dimension="pages_screens",
            area="Scope",
            status="conflicting",
            statement="Static vs dynamic",
            quotes=[
                Quote(text="static", start=0, end=6, verified=True),
                Quote(text="login", start=10, end=15, verified=True),
            ],
        ),
        Finding(
            id="f_pay",
            dimension="payments",
            area="Tech & Security",
            status="unclear",
            statement="Payments unclear",
            quotes=[Quote(text="pay", start=20, end=23, verified=True)],
            kb_id="ecom_refunds_cancellations",
        ),
        Finding(
            id="f_budget",
            dimension="budget",
            area="Budget & Timeline",
            status="missing",
            statement="Budget missing",
            quotes=[],
            kb_id="ecom_budget",
        ),
    ]
    ranked = assign_priorities(findings, kb)
    by_id = {f.id: f for f in ranked}
    assert by_id["f_conflict"].priority == "critical"
    assert by_id["f_budget"].priority == "critical"
    assert by_id["f_pay"].priority == "critical"


def test_dependency_hints_come_strictly_from_kb_depends_on() -> None:
    kb = get_category_kb("ecommerce")
    hints = compute_dependency_hints(
        kb,
        addressed_kb_ids={"ecom_payments"},
        not_addressed_kb_ids={"ecom_refunds_cancellations", "ecom_tax_shipping"},
    )
    assert len(hints) == 1
    assert hints[0].trigger_kb_id == "ecom_payments"
    assert "Mentioning Payment methods & gateways usually requires deciding" in hints[0].message
    assert set(hints[0].missing_kb_ids) == {
        "ecom_refunds_cancellations",
        "ecom_tax_shipping",
    }


def test_readiness_coverage_and_resolution_preserve_ai_status() -> None:
    f_conf = Finding(
        id="f1",
        dimension="features",
        area="Scope",
        status="confirmed",
        statement="Product catalog",
        quotes=[Quote(text="product catalog", start=0, end=15, verified=True)],
        priority="critical",
    )
    f_unclear = Finding(
        id="f2",
        dimension="budget",
        area="Budget & Timeline",
        status="unclear",
        statement="Budget vague",
        quotes=[Quote(text="flexible budget", start=20, end=35, verified=True)],
        priority="critical",
        resolution=Resolution(state="resolved", answer="Client confirmed $4,500 cap."),
    )
    f_deferred = Finding(
        id="f3",
        dimension="integrations",
        area="Scope",
        status="missing",
        statement="CRM sync",
        quotes=[],
        priority="optional",
        resolution=Resolution(state="deferred", answer="Phase 2"),
    )

    findings = [f_conf, f_unclear, f_deferred]
    readiness = compute_readiness(findings)
    assert readiness.open_critical_count == 0
    assert readiness.resolved_count == 1
    assert readiness.confirmed_count == 1
    assert readiness.ready_signal == "no_critical_blockers"

    coverage = compute_coverage(findings)
    assert len(coverage) == 6

    cls = ClassificationSummary(
        category="ecommerce",
        detected_category="ecommerce",
        project_type="E-Commerce",
        objective="Sell online",
        target_users=["Customers"],
        confidence=0.9,
    )
    deliverables = build_deliverables_from_findings(findings)
    brief = build_brief_sections(cls, findings, deliverables)
    assert "$4,500 cap" in brief.budget.content
    assert brief.budget.provenance == "developer_confirmed"
    assert brief.timeline.content == "To be confirmed"
    assert "CRM sync" in brief.out_of_scope_deferred.content
    # AI status was never overwritten
    assert f_unclear.status == "unclear"
