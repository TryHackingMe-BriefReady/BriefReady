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
_OPEN_Q_JSON_RE = re.compile(r"<OPEN_QUESTIONS>\s*(.*?)\s*</OPEN_QUESTIONS>", re.DOTALL)
_EARLIER_JSON_RE = re.compile(
    r"<EARLIER_CONFIRMED>\s*(.*?)\s*</EARLIER_CONFIRMED>", re.DOTALL
)

# Concrete-answer detectors per dimension, used to decide whether a reply clause really
# answers a question (answered) or only mentions the topic vaguely (partial).
_ANSWER_PATTERNS: dict[str, str] = {
    "budget": r"\$\s?\d|\b(?:usd|inr|eur)\s?\d|\u20b9\s?\d|\bbudget\b[^.]*\d",
    "timeline": (
        r"\b\d+\s+(?:weeks?|days?|months?)\b"
        r"|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{1,2}\b"
        r"|\b\d{1,2}(?:st|nd|rd|th)?\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b"
        r"|\b\d{4}-\d{2}-\d{2}\b"
    ),
    "payments": (
        r"\b(stripe|paypal|upi|razorpay|credit card|debit card|apple pay|"
        r"cash on delivery|bank transfer)\b"
    ),
    "ui_ux_style": (
        r"#[0-9a-f]{3,6}\b|\b(navy|blue|red|green|black|white|teal|orange|yellow|purple|"
        r"pink|grey|gray)\b|\blogo\b|\bbrand\b|\bfont\b|\breference\b|https?://"
    ),
    "content_ownership": (
        r"\b(we will provide|we'll provide|will supply|we have (?:all )?the|i have|"
        r"our team will|you write|you create)\b"
    ),
    "hosting_domain": r"\b(domain|hosting|aws|vercel|render|godaddy|namecheap)\b",
    "users_roles": r"\b(admin|staff|customers?|students?|instructors?|managers?|owner)\b",
    "platform_devices": r"\b(ios|android|desktop|mobile|tablet|responsive|web)\b",
    "integrations": r"\b(whatsapp|email|sms|csv|excel|pdf|api|webhook|google|calendar)\b",
    "security_privacy": r"\b(gdpr|ssl|2fa|two-factor|privacy policy|backup|encrypt)\b",
    "performance": r"\b\d+\s*(?:ms|seconds?|users|visitors|orders)\b",
    "legal": r"\b(terms|privacy policy|gdpr|license|copyright)\b",
    "features": (
        r"\b(blog|gallery|booking|cart|search|chat|newsletter|reviews?|wishlist|"
        r"notifications?|forum|comments?|feature)\b"
    ),
    "pages_screens": (
        r"\b(pages?|screens?|landing|home|about|contact|gallery|menu|footer|pricing)\b"
    ),
    "definition_of_done": r"\b(done|complete[d]?|accept(?:ed|ance)?|sign.?off|approved?)\b",
    "accessibility": r"\b(wcag|accessib\w*|screen reader|contrast)\b",
    "maintenance_support": r"\b(maintenance|retainer|warranty|ongoing support|post-launch)\b",
    "tech_constraints": (
        r"\b(react|python|django|wordpress|shopify|next\.js|postgres|node|laravel|php)\b"
    ),
    "responsibilities": r"\b(we will|you will|client will|we'll handle|you'll handle)\b",
    "business_goal": r"\b(goal|sell|increase|grow|more customers|sales)\b",
}
_OPEN_ENDED_DIMS: frozenset[str] = frozenset(
    {"features", "pages_screens", "business_goal", "responsibilities", "integrations"}
)
_STATIC_RE = re.compile(
    r"\b(static|simple 1-page|simple one-page|one-page|1-page|single page|"
    r"just a landing page|no login|no backend)\b",
    re.IGNORECASE,
)
_DYNAMIC_RE = re.compile(
    r"\b(login|log in|account|dashboard|admin panel|checkout|database|pay online|"
    r"multi-vendor)\b",
    re.IGNORECASE,
)
_WEB_ONLY_RE = re.compile(r"\b(web only|desktop only|no mobile app)\b", re.IGNORECASE)
_MOBILE_APP_RE = re.compile(
    r"\b(ios and android|native mobile app|mobile apps)\b", re.IGNORECASE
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
        r"\bflexible(?:\s+budget)?\b|\bbudget\s+is\s+flexible\b",
        "budget",
        "Budget described vaguely as 'flexible'",
        "No minimum/maximum spending range or fixed cap is stated.",
    ),
    (
        r"\baffordable\b|\bcheap\b|\blow cost\b|\bnot too costly\b",
        "budget",
        "Budget expectation described in relative terms",
        "No numeric budget range or ceiling is given.",
    ),
    (
        r"\bnice\b|\bgood\b|\bgreat\b|\battractive\b|\buser[- ]friendly\b|\bintuitive\b",
        "ui_ux_style",
        "Quality or design goal stated subjectively",
        "No measurable UX criteria, brand guidelines, or visual references are provided.",
    ),
    (
        r"\bscalable\b|\brobust\b|\bhigh[- ]performing\b",
        "performance",
        "Non-functional expectation stated without target metrics",
        "No expected user concurrency, latency target, or uptime SLA is specified.",
    ),
    (
        r"\bmaybe\b|\bprobably\b|\bpossibly\b|\bmight\b|\bsomething like\b|\betc\.?\b|\bnot sure\b|\btbd\b",
        "features",
        "Requirement stated tentatively or left open-ended",
        "Confirm whether this item is in v1 scope or deferred.",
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
    parts = re.split(r"(?<=[.!?])\s+|\s*;\s+|\n+", "\n".join(safe_lines).strip())
    return [p.strip() for p in parts if p.strip()]


_GREETING_RE = re.compile(
    r"^(?:hi|hello|hey|dear\s+\w+|thanks|thank you|regards)[!.,\s]*$",
    re.IGNORECASE,
)

_TENTATIVE_OR_VAGUE_CLAUSE_RE = re.compile(
    r"\b(maybe|probably|possibly|might|perhaps|not sure|tbd|to be decided|something like|etc\.?|flexible|asap|soon|quickly|around|roughly|approximately)\b",
    re.IGNORECASE,
)


def _is_vague_only_clause(clause: str) -> bool:
    """Return True when a clause only expresses tentative/subjective intent without concrete specs."""
    if _TENTATIVE_OR_VAGUE_CLAUSE_RE.search(clause):
        return True
    has_vague_word = any(
        re.search(pat, clause, re.IGNORECASE) for pat, _, _, _ in _VAGUE_PATTERNS
    )
    if not has_vague_word:
        return False
    # If it contains concrete numbers or explicit nouns/actions beyond a short style/speed wish, treat as confirmed + word-level unclear
    has_concrete_entity = bool(
        re.search(
            r"\d|\b(page|screen|dashboard|portal|cart|checkout|stripe|upi|paypal|csv|pdf|api|login|admin|customer|user|booking|calendar|quiz|inventory|barcode|database|form|gallery|blog|menu|tracking|notification|alert|report|email|sms|whatsapp)\b",
            clause,
            re.IGNORECASE,
        )
    )
    return not has_concrete_entity


def _infer_dimension_for_clause(clause: str) -> tuple[str, str]:
    low = clause.lower()
    checks: list[tuple[tuple[str, ...], str, str]] = [
        (("integrat", "api", "webhook", "whatsapp", "email", "sms", "sync", "export", "import", "csv", "excel", "pdf"), "integrations", "Integration or data exchange requirement stated"),
        (("page", "screen", "tab", "modal", "landing", "section", "footer", "header", "nav"), "pages_screens", "Page or screen requirement stated"),
        (("theme", "dark", "light", "color", "colour", "font", "brand", "logo", "style", "design", "layout", "ui", "ux"), "ui_ux_style", "UI/UX or visual style preference stated"),
        (("user", "role", "admin", "customer", "client", "staff", "manager", "member", "permission", "account", "profile"), "users_roles", "User role or permission requirement stated"),
        (("pay", "stripe", "upi", "invoice", "billing", "subscription", "pricing", "checkout", "refund"), "payments", "Payment or billing requirement stated"),
        (("budget", "cost", "price", "$", "usd", "inr", "eur", "₹"), "budget", "Budget note stated in request"),
        (("deadline", "launch", "week", "month", "day", "date", "timeline", "schedule", "deliver"), "timeline", "Timeline note stated in request"),
        (("security", "auth", "encrypt", "gdpr", "privacy", "backup", "compliance", "audit"), "security_privacy", "Security or privacy requirement stated"),
        (("mobile", "ios", "android", "desktop", "browser", "tablet", "responsive", "web"), "platform_devices", "Platform or device requirement stated"),
        (("speed", "fast", "performance", "load", "latency", "scale", "traffic", "concurrent"), "performance", "Performance or scalability note stated"),
        (("content", "photo", "image", "copy", "text", "video", "asset"), "content_ownership", "Content or media note stated"),
        (("hosting", "domain", "server", "cloud", "deploy", "aws", "vercel", "render"), "hosting_domain", "Hosting or deployment note stated"),
    ]
    for keywords, dim, label in checks:
        if any(k in low for k in keywords):
            return dim, label
    return "features", "Functional requirement stated in request"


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
        if name == "LLMReplyMatchOutput":
            q_match = _OPEN_Q_JSON_RE.search(user_prompt)
            e_match = _EARLIER_JSON_RE.search(user_prompt)
            questions = json.loads(q_match.group(1)) if q_match else []
            earlier = json.loads(e_match.group(1)) if e_match else []
            return json.dumps(self._match_reply(client_text, questions, earlier))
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

        # Ensure every non-greeting, non-injection clause in the user request is classified
        # as confirmed or unclear with a verbatim quote so the entire request is reviewable.
        covered_clauses: set[str] = set()
        for f in findings:
            for q in f.get("quotes") or []:
                covered_clauses.add(q.strip())

        for idx, clause in enumerate(clauses):
            if _GREETING_RE.match(clause):
                continue
            if clause in covered_clauses:
                continue

            if idx == 0 and not any(f["dimension"] == "business_goal" for f in findings):
                findings.append(
                    {
                        "dimension": "business_goal",
                        "status": "confirmed",
                        "statement": f"Primary request objective: {clause[:120]}",
                        "quotes": [clause],
                        "note": None,
                    }
                )
                covered_clauses.add(clause)
                continue

            dim, stmt_prefix = _infer_dimension_for_clause(clause)
            is_tentative = _is_vague_only_clause(clause)
            if is_tentative:
                findings.append(
                    {
                        "dimension": dim,
                        "status": "unclear",
                        "statement": f"Tentative or under-specified statement: {clause[:120]}",
                        "quotes": [clause],
                        "note": "Clarify exact scope, concrete numbers, or whether this is confirmed for v1.",
                    }
                )
            else:
                findings.append(
                    {
                        "dimension": dim,
                        "status": "confirmed",
                        "statement": f"{stmt_prefix}: {clause[:120]}",
                        "quotes": [clause],
                        "note": None,
                    }
                )
            covered_clauses.add(clause)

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

    def _match_reply(
        self, reply_text: str, questions: list[dict], earlier: list[dict]
    ) -> dict:
        """Deterministic reply matcher: always quotes a verbatim clause of the reply."""
        clauses = _split_clauses(reply_text)
        answers: list[dict] = []
        for q in questions:
            dim = q.get("dimension", "features")
            pattern = _ANSWER_PATTERNS.get(dim)
            rx = re.compile(pattern, re.IGNORECASE) if pattern else None
            concrete: str | None = None
            vague: str | None = None
            for c in clauses:
                # Topical only when a word-boundary pattern for this dimension matches;
                # greetings and unrelated sentences never answer a question.
                if rx is not None:
                    topical = bool(rx.search(c))
                else:
                    topical = _infer_dimension_for_clause(c)[0] == dim and dim != "features"
                if not topical:
                    continue
                if _is_vague_only_clause(c):
                    vague = vague or c
                else:
                    concrete = c
                    break
            if concrete and dim in _OPEN_ENDED_DIMS:
                # One mentioned feature/page does not settle an open-ended scope question.
                answers.append(
                    {
                        "question_id": q["id"],
                        "status": "partial",
                        "answer_summary": "The reply adds a detail but the topic is still open.",
                        "quote": concrete,
                    }
                )
            elif concrete:
                answers.append(
                    {
                        "question_id": q["id"],
                        "status": "answered",
                        "answer_summary": f"Client states: {concrete.rstrip('.')}.",
                        "quote": concrete,
                    }
                )
            elif vague:
                answers.append(
                    {
                        "question_id": q["id"],
                        "status": "partial",
                        "answer_summary": "The reply mentions this but is still vague.",
                        "quote": vague,
                    }
                )
            else:
                answers.append(
                    {"question_id": q["id"], "status": "unanswered", "quote": None}
                )

        contradictions: list[dict] = []
        for e in earlier:
            joined = " ".join(e.get("quotes") or [])
            hit: str | None = None
            if _STATIC_RE.search(joined):
                hit = next((c for c in clauses if _DYNAMIC_RE.search(c)), None)
            if hit is None and _WEB_ONLY_RE.search(joined):
                hit = next((c for c in clauses if _MOBILE_APP_RE.search(c)), None)
            if hit:
                contradictions.append(
                    {
                        "finding_id": e["id"],
                        "explanation": "The reply asks for something the earlier request ruled out.",
                        "quote": hit,
                    }
                )
        return {"answers": answers, "contradictions": contradictions}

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
