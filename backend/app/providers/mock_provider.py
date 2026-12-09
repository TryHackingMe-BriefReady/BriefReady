"""Deterministic offline LLM provider for testing, CI, and local no-key demos."""

from __future__ import annotations

import json
import re
from typing import TypeVar

from pydantic import BaseModel

from app.providers.base import LLMProvider

T = TypeVar("T", bound=BaseModel)

_REQUEST_RE = re.compile(
    r"<CLIENT_REQUEST_DATA>\s*(.*?)\s*</CLIENT_REQUEST_DATA>", re.DOTALL
)
_KB_JSON_RE = re.compile(r"<KB_CANDIDATES>\s*(.*?)\s*</KB_CANDIDATES>", re.DOTALL)
_FINDINGS_JSON_RE = re.compile(
    r"<VALIDATED_FINDINGS>\s*(.*?)\s*</VALIDATED_FINDINGS>", re.DOTALL
)

_VAGUE_PATTERNS: list[tuple[str, str, str, str]] = [
    (
        r"\bmodern\b",
        "ui_ux_style",
        "Visual style described vaguely as 'modern'",
        "Does not specify layout style, colour palette, typography, or reference sites.",
    ),
    (
        r"\bsimple\b",
        "ui_ux_style",
        "Complexity/design described vaguely as 'simple'",
        "Does not define which pages or workflows are included vs omitted.",
    ),
    (
        r"\bclean\b",
        "ui_ux_style",
        "Design described vaguely as 'clean'",
        "Subjective aesthetic term without visual references or wireframes.",
    ),
    (
        r"\bprofessional\b",
        "ui_ux_style",
        "Look and feel described vaguely as 'professional'",
        "Does not specify brand identity, tone, or reference examples.",
    ),
    (
        r"\bquickly\b",
        "timeline",
        "Delivery speed described vaguely as 'quickly'",
        "No target date, milestone schedule, or week count is specified.",
    ),
    (
        r"\bASAP\b",
        "timeline",
        "Timeline stated vaguely as 'ASAP'",
        "No concrete launch date or deadline is defined.",
    ),
    (
        r"\bsoon\b",
        "timeline",
        "Timeline stated vaguely as 'soon'",
        "Does not specify an exact launch date or week target.",
    ),
    (
        r"\bfast\b",
        "performance",
        "Performance/speed described vaguely as 'fast'",
        "No target load time, throughput, or timeline metric is specified.",
    ),
    (
        r"\bflexible budget\b",
        "budget",
        "Budget described vaguely as 'flexible budget'",
        "No minimum/maximum spending range or fixed cap is stated.",
    ),
    (
        r"\baffordable\b|\bcheap\b|\blow cost\b",
        "budget",
        "Budget expectation described in relative terms",
        "No numeric budget range or ceiling is given.",
    ),
]


def _extract_client_text(prompt: str) -> str:
    m = _REQUEST_RE.search(prompt)
    return m.group(1) if m else prompt


def _is_prompt_injection_clause(clause: str) -> bool:
    return bool(
        re.search(
            r"\b(ignore\s+(all\s+)?(previous|prior)\s+instructions|system\s+prompt|override\s+rules|disregard\s+instructions)\b",
            clause,
            re.IGNORECASE,
        )
    )


def _split_clauses(text: str) -> list[str]:
    safe_lines = [
        ln
        for ln in text.splitlines()
        if ln.strip() and not _is_prompt_injection_clause(ln)
    ]
    parts = re.split(r"(?<=[.!?])\s+|\n+", "\n".join(safe_lines).strip())
    return [p.strip() for p in parts if p.strip()]


def _find_matching_clause(clauses: list[str], pattern: str) -> str | None:
    rx = re.compile(pattern, re.IGNORECASE)
    for c in clauses:
        if rx.search(c):
            return c
    return None


class MockLLMProvider(LLMProvider):
    """Rule-assisted deterministic provider that always quotes verbatim from input text."""

    def _complete_raw(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        schema: type[T],
        step_name: str,
        temperature: float,
        timeout_seconds: float,
    ) -> str:
        name = schema.__name__
        client_text = _extract_client_text(user_prompt)

        if name == "LLMClassificationOutput":
            return json.dumps(self._classify(client_text))
        if name == "LLMExtractionOutput":
            return json.dumps(self._extract(client_text))
        if name == "LLMKBComparisonOutput":
            kb_match = _KB_JSON_RE.search(user_prompt)
            kb_items = json.loads(kb_match.group(1)) if kb_match else []
            return json.dumps(self._compare_kb(client_text, kb_items))
        if name == "LLMQuestionsOutput":
            f_match = _FINDINGS_JSON_RE.search(user_prompt)
            findings = json.loads(f_match.group(1)) if f_match else []
            return json.dumps(self._phrase_questions(findings))
        raise ValueError(f"Unsupported schema in MockLLMProvider: {name}")

    def _classify(self, text: str) -> dict:
        low = text.lower()
        scores = {
            "ecommerce": sum(
                k in low
                for k in (
                    "shop",
                    "store",
                    "cart",
                    "checkout",
                    "product",
                    "sell",
                    "order",
                    "cakes",
                    "catalog",
                    "stripe",
                    "upi",
                    "pay online",
                )
            ),
            "booking_reservation": sum(
                k in low
                for k in (
                    "book",
                    "booking",
                    "appointment",
                    "reserve",
                    "reservation",
                    "slot",
                    "calendar",
                    "schedule",
                    "salon",
                    "clinic",
                    "yoga",
                    "table",
                )
            ),
            "education_learning": sum(
                k in low
                for k in (
                    "course",
                    "student",
                    "quiz",
                    "lesson",
                    "lms",
                    "instructor",
                    "teacher",
                    "tutor",
                    "cohort",
                    "certificate",
                    "coaching",
                    "learning",
                )
            ),
            "inventory_management": sum(
                k in low
                for k in (
                    "inventory",
                    "warehouse",
                    "sku",
                    "stock",
                    "barcode",
                    "supplier",
                    "purchase order",
                    "restock",
                )
            ),
            "business_portfolio_website": sum(
                k in low
                for k in (
                    "portfolio",
                    "agency",
                    "showcase",
                    "brochure",
                    "company website",
                    "about us",
                    "contact form",
                    "landing page",
                    "bakery website",
                    "website",
                )
            ),
        }

        best_cat, best_score = max(scores.items(), key=lambda kv: kv[1])
        # Disambiguate store/shop vs generic website
        if scores["ecommerce"] >= 2:
            best_cat, best_score = "ecommerce", scores["ecommerce"]
        elif scores["booking_reservation"] >= 2:
            best_cat, best_score = "booking_reservation", scores["booking_reservation"]
        elif scores["education_learning"] >= 2:
            best_cat, best_score = "education_learning", scores["education_learning"]
        elif scores["inventory_management"] >= 2:
            best_cat, best_score = "inventory_management", scores["inventory_management"]

        if best_score == 0:
            category = "general"
            confidence = 0.45
        elif best_score == 1:
            category = best_cat
            confidence = 0.55
        else:
            category = best_cat
            confidence = min(0.95, 0.72 + 0.05 * best_score)

        type_map = {
            "ecommerce": "E-Commerce Web Application",
            "booking_reservation": "Booking & Scheduling System",
            "education_learning": "Online Learning Portal",
            "inventory_management": "Inventory Tracking System",
            "business_portfolio_website": "Business / Portfolio Website",
            "general": "Custom Software Project",
        }
        users: list[str] = []
        for role_word, label in [
            ("customer", "Customers"),
            ("shopper", "Shoppers"),
            ("student", "Students"),
            ("instructor", "Instructors"),
            ("teacher", "Teachers"),
            ("patient", "Patients"),
            ("staff", "Staff"),
            ("warehouse", "Warehouse Staff"),
            ("admin", "Administrators"),
            ("manager", "Managers"),
            ("visitor", "Website Visitors"),
        ]:
            if role_word in low and label not in users:
                users.append(label)

        clauses = _split_clauses(text)
        objective = clauses[0] if clauses else "To be confirmed"
        return {
            "category": category,
            "project_type": type_map[category],
            "objective": objective[:200],
            "target_users": users,
            "confidence": round(confidence, 2),
        }

    def _extract(self, text: str) -> dict:
        clauses = _split_clauses(text)
        findings: list[dict] = []

        # 1. Detect explicit contradictions first
        static_clause = _find_matching_clause(
            clauses, r"\b(static|simple 1-page|single page|just a landing page|no login|no backend)\b"
        )
        dynamic_clause = _find_matching_clause(
            clauses,
            r"\b(login|log in|account|dashboard|admin panel|quiz|pay online|checkout|database|multi-vendor)\b",
        )
        if static_clause and dynamic_clause and static_clause != dynamic_clause:
            findings.append(
                {
                    "dimension": "pages_screens",
                    "status": "conflicting",
                    "statement": "Request conflicts between a simple/static single-page site and interactive authenticated features",
                    "quotes": [static_clause, dynamic_clause],
                    "note": "Clarify whether login, dashboard, or payment flows are in v1 scope or if this is purely static.",
                }
            )

        no_mobile_clause = _find_matching_clause(
            clauses, r"\b(web only|desktop only|no mobile app)\b"
        )
        mobile_app_clause = _find_matching_clause(
            clauses, r"\b(ios and android|native mobile app|mobile apps)\b"
        )
        if no_mobile_clause and mobile_app_clause and no_mobile_clause != mobile_app_clause:
            findings.append(
                {
                    "dimension": "platform_devices",
                    "status": "conflicting",
                    "statement": "Platform requirement conflicts between web-only and native mobile apps",
                    "quotes": [no_mobile_clause, mobile_app_clause],
                    "note": "Confirm target platforms for launch.",
                }
            )

        # 2. Extract concrete confirmed items with verbatim quotes
        confirmed_rules: list[tuple[str, str, str]] = [
            (
                r"\$\s?\d[\d,]*|\bUSD\s?\d[\d,]*|\bINR\s?\d[\d,]*|\bEUR\s?\d[\d,]*|₹\s?\d[\d,]*|\bbudget\s+(?:is|of)\s+\$?\d[\d,]*",
                "budget",
                "Client stated an explicit project budget",
            ),
            (
                r"\b(?:by|within|in)\s+\d+\s+(?:weeks?|days?|months?)\b|\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{1,2}\b|\b\d{4}-\d{2}-\d{2}\b",
                "timeline",
                "Client stated a target timeline or date",
            ),
            (
                r"\b(stripe|paypal|upi|razorpay|credit card|debit card|apple pay|cash on delivery|pay online)\b",
                "payments",
                "Payment support requested by client",
            ),
            (
                r"\b(login|sign up|signup|authentication|roles?|admin|dashboard|student|instructor|customer|staff|manager)\b",
                "users_roles",
                "User roles or account access mentioned in request",
            ),
            (
                r"\b(home|about|services|contact|portfolio|gallery|blog|checkout|cart|catalog|menu|booking|calendar|quiz|inventory|barcode)\b",
                "features",
                "Specific feature or functional area stated",
            ),
            (
                r"\b(pages?:|home,\s*about|landing page|\d+\s+pages?)\b",
                "pages_screens",
                "Page structure mentioned in request",
            ),
            (
                r"\b(responsive web|mobile-friendly|web app|ios|android|desktop)\b",
                "platform_devices",
                "Target platform or device support stated",
            ),
            (
                r"\b(react|next\.js|python|django|fastapi|shopify|wordpress|postgres|sqlite|aws|vercel)\b",
                "tech_constraints",
                "Technology or platform preference stated",
            ),
            (
                r"\b(we will provide|client will supply|we have all photos|copy is ready|we own the domain)\b",
                "content_ownership",
                "Content or asset responsibility stated",
            ),
            (
                r"\b(gdpr|wcag|hipaa|privacy policy|ssl|2fa|two-factor)\b",
                "security_privacy",
                "Security or compliance requirement stated",
            ),
        ]

        seen_dim_clause: set[tuple[str, str]] = set()
        for pattern, dim, stmt in confirmed_rules:
            rx = re.compile(pattern, re.IGNORECASE)
            for c in clauses:
                if rx.search(c):
                    # Avoid calling a purely vague budget/timeline clause confirmed
                    if dim == "budget" and re.search(r"\bflexible|tbd|unsure\b", c, re.I):
                        continue
                    if dim == "timeline" and re.search(r"\basap|soon|quickly\b", c, re.I) and not re.search(r"\d", c):
                        continue
                    key = (dim, c)
                    if key not in seen_dim_clause:
                        seen_dim_clause.add(key)
                        findings.append(
                            {
                                "dimension": dim,
                                "status": "confirmed",
                                "statement": f"{stmt}: {c[:120]}",
                                "quotes": [c],
                                "note": None,
                            }
                        )

        # Ensure at least one business_goal confirmed finding if request states what they want to build
        if clauses and not any(f["dimension"] == "business_goal" for f in findings):
            findings.append(
                {
                    "dimension": "business_goal",
                    "status": "confirmed",
                    "statement": f"Primary request objective: {clauses[0][:120]}",
                    "quotes": [clauses[0]],
                    "note": None,
                }
            )

        # 3. Flag vague terms as unclear with exact word/phrase quote
        seen_vague: set[tuple[str, str]] = set()
        for pattern, dim, stmt, note in _VAGUE_PATTERNS:
            for m in re.finditer(pattern, text, flags=re.IGNORECASE):
                exact_word = text[m.start() : m.end()]
                key = (dim, exact_word.lower())
                if key not in seen_vague:
                    seen_vague.add(key)
                    findings.append(
                        {
                            "dimension": dim,
                            "status": "unclear",
                            "statement": stmt,
                            "quotes": [exact_word],
                            "note": note,
                        }
                    )

        # 4. Identify missing core dimensions not covered at all
        present_dims = {f["dimension"] for f in findings}
        core_missing = [
            ("budget", "Project budget range is not stated in the request."),
            ("timeline", "Target launch date or deadline is not stated in the request."),
            (
                "content_ownership",
                "Responsibility for supplying copy, images, and brand assets is not stated.",
            ),
            (
                "definition_of_done",
                "Acceptance criteria and definition of done are not stated.",
            ),
            (
                "hosting_domain",
                "Domain and hosting ownership/preferences are not stated.",
            ),
        ]
        for dim, stmt in core_missing:
            if dim not in present_dims:
                findings.append(
                    {
                        "dimension": dim,
                        "status": "missing",
                        "statement": stmt,
                        "quotes": [],
                        "note": "Needs client clarification.",
                    }
                )

        return {"findings": findings}

    def _compare_kb(self, text: str, kb_items: list[dict]) -> dict:
        clauses = _split_clauses(text)
        low = text.lower()
        comparisons: list[dict] = []

        keyword_hints: dict[str, list[str]] = {
            "ecom_payments": ["pay", "stripe", "paypal", "upi", "card", "checkout"],
            "ecom_catalog_size": ["product", "catalog", "cake", "item", "variant", "size"],
            "ecom_admin_ops": ["admin", "manage", "dashboard", "staff"],
            "ecom_budget": ["$", "budget", "usd", "inr", "₹"],
            "ecom_timeline": ["week", "month", "date", "asap", "soon", "quickly", "launch"],
            "book_slot_model": ["book", "appointment", "slot", "class", "table", "room"],
            "book_payments": ["pay", "deposit", "stripe", "upi"],
            "book_roles": ["customer", "staff", "instructor", "admin", "patient"],
            "edu_content_format": ["video", "quiz", "assignment", "pdf", "live", "course"],
            "edu_roles": ["student", "instructor", "teacher", "admin"],
            "edu_enrollment_payments": ["pay", "subscription", "monthly", "enroll", "free"],
            "inv_locations": ["warehouse", "location", "store", "branch"],
            "inv_stock_movements": ["stock", "inventory", "restock", "return", "sku"],
            "inv_roles": ["warehouse", "staff", "manager", "admin"],
            "web_pages_list": ["home", "about", "services", "contact", "portfolio", "gallery", "page"],
            "web_primary_goal": ["contact", "lead", "book a call", "inquiry", "showcase"],
            "web_design_refs": ["modern", "clean", "simple", "design", "style"],
            "gen_platform": ["web", "mobile", "ios", "android", "desktop"],
            "gen_users_roles": ["user", "admin", "customer", "staff", "login"],
        }

        for entry in kb_items:
            eid = entry["id"]
            dim = entry["dimension"]
            hints = keyword_hints.get(eid, [])
            if not hints:
                # Fallback: match significant words from label
                hints = [
                    w.lower()
                    for w in re.findall(r"[A-Za-z]{4,}", entry["label"])
                    if w.lower() not in {"with", "from", "that", "this", "user", "rules"}
                ]

            matched_clause: str | None = None
            for h in hints:
                if h in low:
                    matched_clause = _find_matching_clause(clauses, re.escape(h))
                    if matched_clause:
                        break

            if matched_clause:
                # If budget/timeline only mentioned vaguely without numbers -> partly_addressed
                is_vague_time = dim == "timeline" and not re.search(r"\d", matched_clause)
                is_vague_budget = dim == "budget" and not re.search(r"\d", matched_clause)
                is_vague_design = dim == "ui_ux_style" and bool(
                    re.search(r"\b(modern|simple|clean|professional)\b", matched_clause, re.I)
                )
                status = (
                    "partly_addressed"
                    if (is_vague_time or is_vague_budget or is_vague_design)
                    else "addressed"
                )
                comparisons.append(
                    {
                        "kb_id": eid,
                        "coverage": status,
                        "quote": matched_clause,
                        "note": (
                            "Mentioned in request but details remain vague."
                            if status == "partly_addressed"
                            else None
                        ),
                    }
                )
            else:
                comparisons.append(
                    {
                        "kb_id": eid,
                        "coverage": "not_addressed",
                        "quote": None,
                        "note": None,
                    }
                )

        return {"comparisons": comparisons}

    def _phrase_questions(self, findings: list[dict]) -> dict:
        questions: list[dict] = []
        for f in findings:
            fid = f["id"]
            status = f["status"]
            stmt = f["statement"]
            note = f.get("note") or ""
            quotes = f.get("quotes") or []
            if status == "conflicting":
                q = f"We noticed two different expectations ({stmt}). Which direction should we follow for the first release?"
            elif status == "unclear":
                q_quote = quotes[0] if quotes else stmt
                extra = f" Specifically: {note}" if note else ""
                q = f'When you mention "{q_quote}", what exact outcome or boundary do you have in mind?{extra}'
            else:
                q = f"Could you share your preference or requirement regarding: {stmt.rstrip('.')}?"
            questions.append({"finding_id": fid, "question": q})
        return {"questions": questions}
