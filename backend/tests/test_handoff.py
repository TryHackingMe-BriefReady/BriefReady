"""Improvement 3: the 'delivered when' checks for the Handoff Pack."""

from __future__ import annotations

import csv
import io

from app.core import handoff

ME = {"X-Owner-Key": "h" * 40}
TEXT = (
    "We need a simple one-page static website for our bakery. Flexible budget. "
    "Customers must log in and pay online. Maybe a gallery. Launch ASAP."
)


def _create(client) -> dict:
    return client.post("/api/analyses", json={"original_text": TEXT}, headers=ME).json()


def _url(a, tail=""):
    return f"/api/analyses/{a['id']}/handoff{tail}"


def test_no_story_from_open_items_and_blocked_equals_open(api_client):
    a = _create(api_client)
    pack = api_client.get(_url(a), headers=ME).json()
    open_ids = {
        f["id"] for f in a["findings"]
        if f["status"] != "confirmed" and f["resolution"]["state"] == "open"
    }
    assert open_ids
    assert {s["id"] for s in pack["blocked"]} == open_ids
    assert not open_ids & {s["id"] for s in pack["stories"]}


def test_advisor_reads_client_words_and_respects_negation(api_client):
    def finding(text):
        return {"status": "confirmed", "statement": text, "quotes": [{"text": text}],
                "resolution": {"state": "open"}}

    hit = handoff.advise([finding("Customers must log in and pay online.")])
    assert {i["signal"] for i in hit["items"]} >= {"User accounts", "Online payments"}
    assert all(len(i["options"]) == 2 for i in hit["items"])
    assert handoff.advise([finding("No login or payments needed.")])["items"][:1] == []


def test_estimate_arithmetic_is_saved_and_never_prefilled(api_client):
    a = _create(api_client)
    est = api_client.get(_url(a), headers=ME).json()["estimate"]
    assert est["rate"] is None and all(x["hours"] is None for x in est["lines"])
    assert est["base"] == 0 and len(est["lines"]) >= 1 and len(est["risks"]) >= 2
    first = est["lines"][0]["id"]
    r1, r2 = est["risks"][0]["id"], est["risks"][1]["id"]
    body = {
        "currency": "INR", "rate": 100,
        "lines": {first: {"hours": 2.5, "rate": None}},
        "risks": {r1: {"low": 10.1, "high": 20}, r2: {"low": 0.2, "high": 5}},
    }
    assert api_client.put(_url(a, "/estimate"), json=body, headers=ME).status_code == 200
    saved = api_client.get(_url(a), headers=ME).json()["estimate"]
    assert (saved["base"], saved["low"], saved["high"]) == (250.0, 10.3, 25.0)
    assert saved["unestimated"] == len(saved["lines"]) - 1
    bad = {"risks": {r1: {"low": 9, "high": 1}}}
    assert api_client.put(_url(a, "/estimate"), json=bad, headers=ME).status_code == 422


def test_exports_and_owner_only(api_client):
    a = _create(api_client)
    text = api_client.get(_url(a, "/export?fmt=csv"), headers=ME).text
    rows = list(csv.DictReader(io.StringIO(text)))
    assert rows and {"Summary", "Description", "Issue Type"} <= set(rows[0])
    assert "## Blocked discovery spikes" in api_client.get(_url(a, "/export"), headers=ME).text
    assert api_client.get(_url(a), headers={"X-Owner-Key": "z" * 40}).status_code == 404


def test_csv_cells_cannot_be_formulas():
    pack = {"stories": [], "blocked": [{"title": "=1+1", "status": "unclear", "priority": "Low"}]}
    assert "Spike: =1+1" in handoff.to_csv(pack)
    assert handoff._cell("=cmd") == "'=cmd"
