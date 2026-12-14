"""Tests for Client Reply (v2) analysis, scope diff and the locked v1 baseline."""

from __future__ import annotations

import json

import pytest

from app.core.reply_engine import (
    is_pleasantry,
    jaccard,
    numbers_in,
    tokens,
    verify_reply_quote,
)
from app.pipeline.schemas_llm import LLMReplyMatchOutput
from app.providers.mock_provider import MockLLMProvider

V1_STATIC = (
    "Hey! Need a simple one-page static website for our bakery soon. Flexible budget. "
    "Maybe a gallery and contact form. Let's make it look modern! Launch ASAP."
)
REPLY_RICH = (
    "Thanks for the questions! The budget is $3000. We want to launch by 12 March. "
    "Brand colors are navy and white. Customers need to log in to track their cake orders. "
    "We also want a blog."
)
V1_BUDGET = "We need a portfolio website with Home and Contact pages. Budget is $2000."


def _create(client, text: str) -> dict:
    res = client.post("/api/analyses", json={"original_text": text})
    assert res.status_code == 201, res.text
    return res.json()


def _reply(client, analysis_id: str, text: str):
    return client.post(f"/api/analyses/{analysis_id}/replies", json={"reply_text": text})


def _v1_signature(findings: list[dict]) -> list[tuple]:
    """Fields of a finding that must never change after a reply is applied."""
    return [
        (
            f["id"],
            f["status"],
            f["statement"],
            tuple((q["text"], q["start"], q["end"]) for q in f["quotes"]),
        )
        for f in findings
    ]


# --------------------------------------------------------------------------- engine units
def test_verify_reply_quote_exact_folded_and_missing():
    text = "The budget is $3000.  We want to launch by 12 March."
    exact = verify_reply_quote(text, "The budget is $3000.", version=2)
    assert exact is not None and exact.verified and exact.version == 2
    assert text[exact.start : exact.end] == exact.text

    folded = verify_reply_quote(text, "we WANT to launch by 12 march", version=2)
    assert folded is not None and folded.match == "folded"
    assert text[folded.start : folded.end] == folded.text

    assert verify_reply_quote(text, "the budget is $9999", version=2) is None
    assert verify_reply_quote(text, "", version=2) is None
    assert verify_reply_quote(text, None, version=2) is None


def test_similarity_helpers():
    assert jaccard(tokens("online payment with stripe"), tokens("stripe online payment")) > 0.9
    assert jaccard(tokens("blog posts"), tokens("admin dashboard")) == 0.0
    assert numbers_in("$3,000 by 12 March") == {"3000", "12"}
    assert is_pleasantry("Thanks for the questions!")
    assert not is_pleasantry("We also want a blog.")


# ------------------------------------------------------------------------ full flow
def test_reply_resolves_questions_only_with_verified_quotes(api_client):
    a = _create(api_client, V1_STATIC)
    res = _reply(api_client, a["id"], REPLY_RICH)
    assert res.status_code == 201, res.text
    body = res.json()

    assert body["current_version"] == 2
    rec = body["replies"][0]
    assert rec["version"] == 2
    assert rec["summary"]["answered_count"] >= 3

    answered = [x for x in rec["answers"] if x["status"] == "answered"]
    assert answered
    for ans in answered:
        q = ans["quote"]
        assert q["verified"] is True and q["version"] == 2
        assert rec["reply_text"][q["start"] : q["end"]] == q["text"]

    # Findings behind answered questions are resolved by the client reply, verbatim.
    by_id = {f["id"]: f for f in body["findings"]}
    resolved_ids = {a["finding_id"] for a in answered if a["finding_id"]}
    assert resolved_ids
    for fid in resolved_ids:
        res_ = by_id[fid]["resolution"]
        assert res_["state"] == "resolved"
        assert res_["source"] == "client_reply" and res_["reply_version"] == 2
        assert res_["answer"] in rec["reply_text"]


def test_version_one_is_locked(api_client):
    a = _create(api_client, V1_STATIC)
    before_sig = _v1_signature(a["findings"])

    body = _reply(api_client, a["id"], REPLY_RICH).json()

    # The original text is untouched and every v1 finding keeps its statement and quotes.
    assert body["original_text"] == V1_STATIC
    v1_after = [f for f in body["findings"] if f["origin_version"] == 1]
    assert _v1_signature(v1_after) == before_sig

    # The baseline endpoint returns v1 exactly as analysed, even after the reply.
    baseline = api_client.get(f"/api/analyses/{a['id']}/baseline").json()
    assert baseline["locked"] is True and baseline["reply_count"] == 1
    assert baseline["original_text"] == V1_STATIC
    assert _v1_signature(baseline["findings"]) == before_sig
    # The snapshot predates every resolution, so nothing in it came from a client reply.
    assert not any(f["resolution"]["source"] == "client_reply" for f in baseline["findings"])
    assert all(f["origin_version"] == 1 for f in baseline["findings"])


def test_scope_diff_counts_added_and_contradiction(api_client):
    a = _create(api_client, V1_STATIC)
    rec = _reply(api_client, a["id"], REPLY_RICH).json()["replies"][0]
    s = rec["summary"]

    assert s["added_count"] >= 1
    assert s["contradiction_count"] >= 1
    assert s["scope_growth_count"] >= 1
    assert s["open_questions_after"] < s["open_questions_before"]
    assert s["readiness_after"]["open_conflict_count"] >= 1

    added = [c for c in rec["changes"] if c["kind"] == "added"]
    assert any("blog" in c["quote"]["text"].lower() for c in added)
    assert all(c["quote"]["verified"] and c["quote"]["version"] == 2 for c in rec["changes"])

    contra = rec["contradictions"][0]
    assert contra["earlier_quotes"], "must show the earlier quote side by side"
    assert contra["quotes"][0]["version"] == 2


def test_changed_budget_becomes_conflict_with_both_quotes(api_client):
    a = _create(api_client, V1_BUDGET)
    body = _reply(api_client, a["id"], "Update: our budget is $5000 now.").json()
    rec = body["replies"][0]

    assert rec["summary"]["changed_count"] == 1
    change = next(c for c in rec["changes"] if c["kind"] == "changed")
    assert change["dimension"] == "budget"
    assert "2000" in " ".join(change["before_quotes"])
    assert change["before_version"] == 1
    assert "5000" in change["quote"]["text"]

    conflict = next(f for f in body["findings"] if f["id"] == change["finding_id"])
    assert conflict["status"] == "conflicting" and conflict["origin_version"] == 2
    assert {q["version"] for q in conflict["quotes"]} == {1, 2}


def test_value_settled_in_one_reply_and_changed_in_the_next(api_client):
    a = _create(api_client, "We need a portfolio website with Home and Contact pages. Flexible budget.")
    first = _reply(api_client, a["id"], "The budget is $3000.").json()["replies"][0]
    assert first["summary"]["answered_count"] >= 1  # v2 settles the vague budget

    body = _reply(api_client, a["id"], "Correction: the budget is $5000.").json()
    rec = body["replies"][1]
    assert rec["version"] == 3 and rec["summary"]["changed_count"] == 1
    change = next(c for c in rec["changes"] if c["kind"] == "changed")
    assert "3000" in change["before_quotes"][0] and "5000" in change["quote"]["text"]
    assert change["before_version"] == 2  # the earlier value came from reply v2, not v1
    conflict = next(f for f in body["findings"] if f["id"] == change["finding_id"])
    assert {q["version"] for q in conflict["quotes"]} == {2, 3}


def test_repeating_the_same_budget_is_not_a_change(api_client):
    a = _create(api_client, V1_BUDGET)
    rec = _reply(api_client, a["id"], "To confirm, the budget is $2000.").json()["replies"][0]
    assert rec["summary"]["changed_count"] == 0
    assert rec["summary"]["added_count"] == 0


def test_greeting_only_reply_changes_nothing(api_client):
    a = _create(api_client, V1_STATIC)
    body = _reply(api_client, a["id"], "Thanks for the questions!").json()
    s = body["replies"][0]["summary"]
    assert (s["added_count"], s["answered_count"], s["contradiction_count"]) == (0, 0, 0)
    assert len(body["findings"]) == len(a["findings"])


def test_second_reply_uses_next_version(api_client):
    a = _create(api_client, V1_STATIC)
    _reply(api_client, a["id"], "The budget is $3000.")
    body = _reply(api_client, a["id"], "We want to launch by 12 March.").json()
    assert body["current_version"] == 3
    assert [r["version"] for r in body["replies"]] == [2, 3]
    # The locked baseline is still the very first state.
    baseline = api_client.get(f"/api/analyses/{a['id']}/baseline").json()
    assert _v1_signature(baseline["findings"]) == _v1_signature(a["findings"])


# ------------------------------------------------------------- evidence cannot be faked
class _TamperingProvider(MockLLMProvider):
    """Claims every question is answered, with a quote that is NOT in the reply."""

    def _complete_raw(self, *, schema, **kwargs):  # type: ignore[override]
        raw = super()._complete_raw(schema=schema, **kwargs)
        if schema is LLMReplyMatchOutput:
            data = json.loads(raw)
            for ans in data["answers"]:
                ans["status"] = "answered"
                ans["quote"] = "this sentence was invented and is not in the reply"
            for c in data["contradictions"]:
                c["quote"] = "another invented sentence"
            return json.dumps(data)
        return raw


def test_invented_quotes_never_resolve_anything(api_client, monkeypatch):
    import app.api.routes as routes_mod

    a = _create(api_client, V1_STATIC)
    monkeypatch.setattr(routes_mod, "get_llm_provider", lambda settings: _TamperingProvider())

    body = _reply(api_client, a["id"], "Hello, we will get back to you soon.").json()
    rec = body["replies"][0]
    assert rec["summary"]["answered_count"] == 0
    assert all(x["status"] == "unanswered" and x["quote"] is None for x in rec["answers"])
    assert not any(f["resolution"]["source"] == "client_reply" for f in body["findings"])
    assert any("not found in the reply" in n for n in rec["notices"])
    assert len(body["questions"]) == len(a["questions"])


# ---------------------------------------------------------------------- validation
def test_reply_validation_and_errors(api_client):
    a = _create(api_client, V1_STATIC)
    assert api_client.post(f"/api/analyses/{a['id']}/replies", json={"reply_text": "   "}).status_code == 422
    assert api_client.post(
        f"/api/analyses/{a['id']}/replies", json={"reply_text": "x" * 5001}
    ).status_code == 422
    assert api_client.post(
        "/api/analyses/does-not-exist/replies", json={"reply_text": "hello"}
    ).status_code == 404
    assert api_client.get("/api/analyses/does-not-exist/baseline").status_code == 404


def test_reply_rejected_while_analysis_is_running(api_client):
    import app.api.routes as routes_mod
    from app.models import AnalysisORM

    db = routes_mod.SessionLocal()
    row = AnalysisORM(original_text="x", pipeline_status="running", brief={})
    db.add(row)
    db.commit()
    rid = row.id
    db.close()
    assert api_client.post(f"/api/analyses/{rid}/replies", json={"reply_text": "hi"}).status_code == 409


def test_reply_limit_per_analysis(api_client):
    a = _create(api_client, V1_STATIC)
    for i in range(5):
        assert _reply(api_client, a["id"], f"Note {i}: the budget is ${3000 + i}.").status_code == 201
    assert _reply(api_client, a["id"], "One more message.").status_code == 400


def test_delete_removes_replies(api_client):
    import app.api.routes as routes_mod
    from app.models import ReplyORM

    a = _create(api_client, V1_STATIC)
    _reply(api_client, a["id"], REPLY_RICH)
    assert api_client.delete(f"/api/analyses/{a['id']}").status_code == 200
    db = routes_mod.SessionLocal()
    try:
        assert db.query(ReplyORM).filter(ReplyORM.analysis_id == a["id"]).count() == 0
    finally:
        db.close()


def test_analysis_without_replies_has_empty_reply_fields(api_client):
    a = _create(api_client, V1_STATIC)
    assert a["replies"] == [] and a["current_version"] == 1
    got = api_client.get(f"/api/analyses/{a['id']}").json()
    assert got["replies"] == []
    baseline = api_client.get(f"/api/analyses/{a['id']}/baseline").json()
    assert baseline["locked"] is False and baseline["reply_count"] == 0
