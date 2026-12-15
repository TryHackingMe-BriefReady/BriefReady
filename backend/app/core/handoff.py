"""Engineering Handoff Pack: rule-based stories, spikes, advisor and estimate maths.

No model calls: nothing here can invent a requirement, price or hour figure.
"""

from __future__ import annotations

import csv
import io
import re
from decimal import Decimal

# Confirmed items in these dimensions are project constraints, not buildable stories.
CONSTRAINT_DIMS = {"budget", "timeline", "business_goal", "responsibilities", "content_ownership"}

# dimension -> (role, when)
STORY_SHAPES = {
    "payments": ("customer", "a customer makes a payment"),
    "users_roles": ("user", "a user of that role uses the product"),
    "security_privacy": ("user", "personal or restricted data is accessed"),
    "platform_devices": ("user", "the product is opened on the stated devices"),
    "integrations": ("user", "the connected service is used"),
    "pages_screens": ("visitor", "the visitor opens that page or screen"),
}
DEFAULT_SHAPE = ("user", "the user uses this part of the product")

PRIORITY = {"critical": "High", "important": "Medium", "optional": "Low", None: "Medium"}


def _client_resolved(f: dict) -> bool:
    res = f["resolution"]
    return res["state"] == "resolved" and (
        res.get("source") == "client_reply" or bool(f.get("client_confirmed"))
    )


def _text(f: dict) -> str:
    res = f["resolution"]
    if res["state"] == "resolved" and res.get("answer"):
        return f"{f['dimension'].replace('_', ' ').capitalize()}: {res['answer']}"
    return _label(f["statement"], f["quotes"])


def _label(statement: str, quotes: list) -> str:
    """Checklist hits read "X: addressed in request"; show the client's words instead."""
    head, sep, _ = statement.partition(": addressed in request")
    return f"{head}: “{quotes[0]['text']}”" if sep and quotes else statement


def split_findings(findings: list[dict]) -> tuple[list, list, list]:
    """(confirmed, open, answered by developer only)."""
    confirmed, open_, unconfirmed = [], [], []
    for f in findings:
        state = f["resolution"]["state"]
        if state == "deferred":
            continue
        if f.get("client_confirmed") or _client_resolved(f) or (
            state == "open" and f["status"] == "confirmed"
        ):
            confirmed.append(f)
        elif state == "open":
            open_.append(f)
        elif f["status"] == "confirmed":
            confirmed.append(f)
        else:
            unconfirmed.append(f)
    return confirmed, open_, unconfirmed


def build_stories(confirmed: list[dict]) -> list[dict]:
    stories = []
    for f in confirmed:
        if f["dimension"] in CONSTRAINT_DIMS:
            continue
        role, when = STORY_SHAPES.get(f["dimension"], DEFAULT_SHAPE)
        need = _text(f)
        answer = f["resolution"].get("answer") if _client_resolved(f) else None
        quote = answer or (f["quotes"][0]["text"] if f["quotes"] else need)
        stories.append(
            {
                "id": f["id"],
                "title": need,
                "story": f"As a {role}, I need this so the product does what was agreed: {need}",
                "given": f"the client's stated requirement “{quote}”",
                "when": when,
                "then": "the behaviour matches that statement and the client can verify it",
                "priority": PRIORITY[f.get("priority")],
                "client_confirmed": bool(f.get("client_confirmed")),
            }
        )
    return stories


def build_spikes(open_: list[dict]) -> list[dict]:
    return [
        {
            "id": f["id"],
            "title": f["statement"],
            "status": f["status"],
            "priority": PRIORITY[f.get("priority")],
        }
        for f in open_
    ]


# ---------------------------------------------------------------- architecture advisor
# (key, pattern, components, two options as (name, trade-off))
SIGNALS = [
    ("User accounts", r"log ?in|sign ?in|sign ?up|register|accounts?\b|password",
     ["Authentication", "User database", "Password reset or social sign-in"],
     [("Hosted sign-in service", "Fast and safer by default; adds a vendor and possible fees."),
      ("Own authentication", "Full control of data; you carry security and maintenance.")]),
    ("Online payments", r"pay(ments?|ing)?\b|checkout|buy online|subscription|\bupi\b|stripe|razorpay",
     ["Payment gateway", "Payment webhooks", "Orders database", "Refund handling"],
     [("Gateway-hosted checkout", "Least compliance work; limited control of the page."),
      ("Embedded payment form", "Matches the brand; more code and testing.")]),
    ("Admin and roles", r"admin|dashboard|\bstaff\b|manage (orders|users|products|bookings|content)",
     ["Role-based access control", "Admin screens", "Audit log"],
     [("Off-the-shelf admin or CMS", "Quick to deliver; harder to customise."),
      ("Custom admin panel", "Fits the workflow exactly; noticeably more build work.")]),
    ("Stored records", r"database|booking|order(s|ing)?\b|inventory|catalog|track",
     ["Database", "Backend API", "Backups"],
     [("Backend-as-a-service", "Little server code; tied to the provider."),
      ("Own API and SQL database", "Portable and flexible; more to host and secure.")]),
    ("Notifications and connections", r"notif|remind|webhook|integrat|whatsapp|sms\b|sync\b",
     ["Third-party API access", "Webhook or background jobs", "Retry handling"],
     [("Automation platform", "Quick to set up; usage limits and fees."),
      ("Direct integration", "Reliable and tailored; you handle API changes.")]),
]
NEGATION = re.compile(r"\b(no|not|without|don't|don’t)\b[^.,;!?]{0,25}$", re.IGNORECASE)


def advise(findings: list[dict]) -> dict:
    """Signals are read from the client's own quotes and answers only."""
    said = []
    for f in findings:
        if f["status"] == "missing" and f["resolution"]["state"] != "resolved":
            continue
        if f["resolution"]["state"] == "deferred":
            continue
        said += [q["text"] for q in f["quotes"]]
        if f["resolution"].get("answer"):
            said.append(f["resolution"]["answer"])
    items = []
    for name, pattern, components, options in SIGNALS:
        for text in said:
            hit = next(
                (m for m in re.finditer(rf"\b(?:{pattern})", text, re.IGNORECASE)
                 if not NEGATION.search(text[: m.start()])),
                None,
            )
            if hit:
                items.append(
                    {
                        "signal": name,
                        "evidence": text,
                        "components": components,
                        "options": [{"name": n, "tradeoff": t} for n, t in options],
                    }
                )
                break
    conflicts = [
        f["statement"]
        for f in findings
        if f["status"] == "conflicting" and f["resolution"]["state"] == "open"
    ]
    return {"items": items, "conflicts": conflicts}


# ---------------------------------------------------------------- estimate
def _money(value: Decimal) -> float:
    return float(value.quantize(Decimal("0.01")))


def _d(value: float) -> Decimal:
    return Decimal(str(value))


def build_estimate(deliverables: list[dict], confirmed: list, spikes: list, saved: dict) -> dict:
    """Only developer-entered numbers are used; anything blank is counted, not guessed."""
    titles = {f["id"]: _text(f) for f in confirmed if f["dimension"] not in CONSTRAINT_DIMS}
    lines, base, unestimated = [], Decimal(0), 0
    for d in deliverables:
        if d["origin"] != "user_added" and d.get("source_finding_id") not in titles:
            continue
        v = saved.get("lines", {}).get(d["id"], {})
        hours, rate = v.get("hours"), v.get("rate")
        if rate is None:
            rate = saved.get("rate")
        if hours is None or rate is None:
            unestimated += 1
        else:
            base += _d(hours) * _d(rate)
        text = titles[d["source_finding_id"]] if "addressed in request" in d["text"] else d["text"]
        lines.append({"id": d["id"], "text": text, "hours": hours, "rate": v.get("rate")})
    risks, low, high, unranged = [], Decimal(0), Decimal(0), 0
    for s in spikes:
        v = saved.get("risks", {}).get(s["id"], {})
        if v.get("low") is None or v.get("high") is None:
            unranged += 1
        else:
            low += _d(v["low"])
            high += _d(v["high"])
        risks.append({"id": s["id"], "text": s["title"], "low": v.get("low"), "high": v.get("high")})
    return {
        "currency": saved.get("currency", ""),
        "rate": saved.get("rate"),
        "lines": lines,
        "risks": risks,
        "base": _money(base),
        "low": _money(low),
        "high": _money(high),
        "unestimated": unestimated,
        "unranged": unranged,
    }


# ---------------------------------------------------------------- exports
def to_markdown(pack: dict) -> str:
    out = ["# Engineering handoff", "", "## User stories"]
    for s in pack["stories"]:
        out += ["", f"### {s['title']}", s["story"], "", f"- Priority: {s['priority']}",
                f"- Given {s['given']}", f"- When {s['when']}", f"- Then {s['then']}"]
    out += ["", "## Blocked discovery spikes", ""]
    out += [f"- [ ] ({s['status']}) {s['title']}" for s in pack["blocked"]] or ["None."]
    for title, rows in (("Constraints", pack["constraints"]),
                        ("Answered by developer, awaiting client", pack["unconfirmed"])):
        if rows:
            out += ["", f"## {title}", ""] + [f"- {r}" for r in rows]
    advisor = pack["advisor"]
    if advisor["items"]:
        out += ["", "## Advisor suggestions (not client requirements)"]
        for i in advisor["items"]:
            out += ["", f"### {i['signal']}", f"Components: {', '.join(i['components'])}"]
            out += [f"- {o['name']}: {o['tradeoff']}" for o in i["options"]]
    return "\n".join(out) + "\n"


def _cell(value: str) -> str:
    """Client text must not run as a spreadsheet formula."""
    return "'" + value if value.startswith(("=", "+", "-", "@", "\t", "\r")) else value


def to_csv(pack: dict) -> str:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["Summary", "Description", "Issue Type", "Priority", "Labels"])
    rows = [
        (s["title"], f"{s['story']}\n\nGiven {s['given']}\nWhen {s['when']}\nThen {s['then']}",
         "Story", s["priority"], "briefready")
        for s in pack["stories"]
    ] + [
        (f"Spike: {s['title']}", f"Blocked: this item is {s['status']}. Confirm it with the client.",
         "Task", s["priority"], "blocked-discovery")
        for s in pack["blocked"]
    ]
    for summary, *rest in rows:
        w.writerow([_cell(" ".join(summary.split())[:250]), *map(_cell, rest)])
    return buf.getvalue()
