"""End-to-end API journeys: whole user stories, run through the real HTTP layer.

These use the mock AI provider, a throw-away database and no network, so they are fast and
repeatable. Run:  cd backend && python -m pytest tests/test_e2e_journey.py -v
"""

from __future__ import annotations

import csv
import io

import pytest

import app.api.auth_routes as auth
from app.core.guards import reset_rate_limiter

GUEST = {"X-Owner-Key": "g" * 40}
OTHER_GUEST = {"X-Owner-Key": "o" * 40}
TEXT = (
    "We need a simple one-page static website for our bakery. Flexible budget. "
    "Customers must log in and pay online. Maybe a gallery."
)
USER = {
    "username": "asha", "email": "asha@example.com", "name": "Asha",
    "date_of_birth": "2001-04-05", "password": "correct horse",
}


def create(client, headers=GUEST, text=TEXT):
    res = client.post("/api/analyses", json={"original_text": text}, headers=headers)
    assert res.status_code == 201, res.text
    return res.json()


def open_findings(a):
    return [f for f in a["findings"] if f["status"] != "confirmed" and f["resolution"]["state"] == "open"]


def patch(client, aid, headers=GUEST, **body):
    res = client.patch(f"/api/analyses/{aid}", json=body, headers=headers)
    assert res.status_code == 200, res.text
    return res.json()


# ---------------------------------------------------------------------------------------
# Journey 1: a guest takes a request all the way to an engineering handoff
# ---------------------------------------------------------------------------------------
def test_guest_journey_from_paste_to_handoff(api_client):
    c = api_client

    # 1. Paste and analyse
    a = create(c)
    aid = a["id"]
    assert a["findings"] and a["questions"] and a["deliverables"]
    assert a["readiness"]["ready_signal"] != "no_critical_blockers"
    assert any(f["status"] == "conflicting" for f in a["findings"])
    assert all(f["quotes"] or f["status"] == "missing" for f in a["findings"])  # evidence rule

    # 2. It shows in this guest's History and nobody else's
    assert [r["id"] for r in c.get("/api/analyses", headers=GUEST).json()] == [aid]
    assert c.get("/api/analyses", headers=OTHER_GUEST).json() == []

    # 3. Review: resolve one finding, defer another, delete a third
    todo = open_findings(a)
    resolved = patch(c, aid, finding_patches=[
        {"id": todo[0]["id"], "resolution": {"state": "resolved", "answer": "Fixed budget of 3000."}}])
    assert len(open_findings(resolved)) == len(todo) - 1
    patch(c, aid, finding_patches=[
        {"id": todo[1]["id"], "resolution": {"state": "deferred", "answer": "Later phase"}}])
    after_delete = patch(c, aid, finding_patches=[{"id": todo[2]["id"], "delete": True}])
    assert todo[2]["id"] not in [f["id"] for f in after_delete["findings"]]

    # 4. Reopen is possible (this is what Undo does in the app)
    reopened = patch(c, aid, finding_patches=[
        {"id": todo[0]["id"], "resolution": {"state": "open", "answer": None}}])
    assert todo[0]["id"] in [f["id"] for f in open_findings(reopened)]

    # 5. Checklist and questions can be edited
    deliverables = reopened["deliverables"]
    new_item = {"id": "user_1", "text": "Add a staging site", "origin": "user_added", "checked": False}  # as the app sends it
    with_item = patch(c, aid, deliverables=[*deliverables, new_item])
    assert "Add a staging site" in [d["text"] for d in with_item["deliverables"]]
    questions = with_item["questions"]
    toggled = [{**q, "included": not q["included"]} for q in questions]
    assert [q["included"] for q in patch(c, aid, questions=toggled)["questions"]] == [q["included"] for q in toggled]

    # 6. The original version is locked: a client reply never changes it
    baseline_before = c.get(f"/api/analyses/{aid}/baseline", headers=GUEST).json()
    reply = c.post(f"/api/analyses/{aid}/replies", headers=GUEST,
                   json={"reply_text": "Thanks! Our budget is $3000 and we want to launch by 12 March."})
    assert reply.status_code == 201, reply.text
    assert len(reply.json()["replies"]) == 1
    baseline_after = c.get(f"/api/analyses/{aid}/baseline", headers=GUEST).json()
    assert baseline_after["locked"] is True and baseline_after["reply_count"] == 1
    for key in ("findings", "questions", "deliverables", "readiness"):
        if key in baseline_before:
            assert baseline_after[key] == baseline_before[key]  # version 1 never changes

    # 7. Share with the client (no login) and let them answer
    share = c.post(f"/api/analyses/{aid}/share", headers=GUEST).json()
    assert c.post(f"/api/analyses/{aid}/share", headers=GUEST).json()["token"] == share["token"]  # same action twice
    view = c.get(f"/api/share/{share['token']}").json()
    assert set(view) == {"title", "objective", "confirmed", "deliverables", "out_of_scope", "questions", "submitted"}
    assert aid not in str(view)
    first_q = view["questions"][0]
    sent = c.post(f"/api/share/{share['token']}", json={
        "answers": [{"question_id": first_q["id"], "answer": "Launch on 12 March, no later."}],
        "extra": ""})
    assert sent.status_code == 200 and sent.json()["submitted"] is True
    assert c.post(f"/api/share/{share['token']}", json={"answers": [], "extra": ""}).status_code == 409

    # 8. The developer sees the stored pending reply, then clicks Analyse
    waiting = c.get(f"/api/analyses/{aid}", headers=GUEST).json()
    assert len(waiting["pending_replies"]) == 1
    assert len(waiting["replies"]) == 1  # manual reply from step 6 only
    sub_id = waiting["pending_replies"][0]["id"]
    analysed = c.post(f"/api/analyses/{aid}/share-replies/{sub_id}/analyse", headers=GUEST)
    assert analysed.status_code == 200
    after_client = analysed.json()
    assert after_client["pending_replies"] == []
    assert any(f.get("client_confirmed") for f in after_client["findings"])
    assert len(after_client["replies"]) == 2

    # 9. Handoff: stories only from confirmed items, blocked list = open items
    pack = c.get(f"/api/analyses/{aid}/handoff", headers=GUEST).json()
    open_ids = {f["id"] for f in open_findings(after_client)}
    assert {s["id"] for s in pack["blocked"]} == open_ids
    assert not open_ids & {s["id"] for s in pack["stories"]}
    assert pack["stories"] and pack["advisor"]["items"]
    line = pack["estimate"]["lines"][0]["id"]
    saved = c.put(f"/api/analyses/{aid}/handoff/estimate", headers=GUEST, json={
        "currency": "INR", "rate": 500, "lines": {line: {"hours": 4, "rate": None}}, "risks": {}})
    assert saved.status_code == 200 and saved.json()["estimate"]["base"] == 2000.0
    assert c.get(f"/api/analyses/{aid}/handoff", headers=GUEST).json()["estimate"]["base"] == 2000.0  # saved

    # 10. Exports
    md = c.get(f"/api/analyses/{aid}/handoff/export?fmt=md", headers=GUEST)
    assert md.status_code == 200 and "## User stories" in md.text
    rows = list(csv.DictReader(io.StringIO(c.get(f"/api/analyses/{aid}/handoff/export?fmt=csv", headers=GUEST).text)))
    assert rows and {"Summary", "Description", "Issue Type", "Priority", "Labels"} <= set(rows[0])
    plan = c.get(f"/api/analyses/{aid}/dev-plan", headers=GUEST)
    assert plan.status_code == 200
    body = {"confirm_uncertain": True, "include_diagram": False}
    docx = c.post(f"/api/analyses/{aid}/dev-plan/docx", json=body, headers=GUEST)
    pdf = c.post(f"/api/analyses/{aid}/dev-plan/pdf", json=body, headers=GUEST)
    assert docx.status_code == 200 and docx.content[:2] == b"PK"
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"

    # 11. Delete the data: gone for good, and the client link dies with it
    assert c.delete(f"/api/analyses/{aid}", headers=GUEST).status_code == 200
    assert c.get(f"/api/analyses/{aid}", headers=GUEST).status_code == 404
    assert c.delete(f"/api/analyses/{aid}", headers=GUEST).status_code == 404  # twice
    assert c.get(f"/api/share/{share['token']}").status_code == 404


# ---------------------------------------------------------------------------------------
# Journey 2: accounts keep history across devices; guests do not
# ---------------------------------------------------------------------------------------
def test_account_journey(api_client):
    c = api_client
    reset_rate_limiter()
    guest_brief = create(c, GUEST)["id"]

    res = c.post("/api/auth/signup", json=USER)
    assert res.status_code == 201
    mine = {"Authorization": f"Bearer {res.json()['token']}"}
    assert c.get("/api/auth/me", headers=mine).json()["username"] == "asha"

    # briefs made as a guest in this tab move into the account
    assert c.post("/api/auth/claim", headers={**mine, **GUEST}).json() == {"claimed": 1}
    saved = create(c, mine)["id"]
    assert {r["id"] for r in c.get("/api/analyses", headers=mine).json()} == {guest_brief, saved}

    # "another device": sign in with the email, see the same history
    second = c.post("/api/auth/signin", json={"login": "ASHA@example.com", "password": USER["password"]})
    device2 = {"Authorization": f"Bearer {second.json()['token']}"}
    assert {r["id"] for r in c.get("/api/analyses", headers=device2).json()} == {guest_brief, saved}

    # nobody else can see or touch it
    for headers in (GUEST, OTHER_GUEST, {}):
        assert c.get(f"/api/analyses/{saved}", headers=headers).status_code == 404
        assert c.get("/api/analyses", headers=headers).json() == []
    assert c.delete(f"/api/analyses/{saved}", headers=OTHER_GUEST).status_code == 404
    assert c.get(f"/api/analyses/{saved}", headers=mine).status_code == 200


# ---------------------------------------------------------------------------------------
# Bad input, empty states, repeated actions: nothing may crash or hang
# ---------------------------------------------------------------------------------------
@pytest.mark.parametrize("payload", [
    {"original_text": ""},
    {"original_text": "   \n\t "},
    {"original_text": "x" * 5001},
    {},
    {"original_text": 123},
    {"original_text": "ok", "unexpected": True},
])
def test_create_rejects_bad_input(api_client, payload):
    assert api_client.post("/api/analyses", json=payload, headers=GUEST).status_code == 422


def test_create_rejects_non_json(api_client):
    res = api_client.post("/api/analyses", content=b"not json", headers={**GUEST, "Content-Type": "application/json"})
    assert res.status_code == 422


@pytest.mark.parametrize("text", [
    "Need a website 🎂🎂 for my bakery, budget ₹50,000, launch by 12/03.",
    "ഞങ്ങൾക്ക് ഒരു ലളിതമായ വെബ്സൈറ്റ് വേണം. बजट लचीला है.",
    "'; DROP TABLE analyses; -- need an app",
    "<script>alert(1)</script> need a landing page",
    "a",
])
def test_odd_but_valid_text_is_accepted_and_stored_as_text(api_client, text):
    a = create(api_client, text=text)
    assert api_client.get(f"/api/analyses/{a['id']}", headers=GUEST).json()["original_text"] == text


def test_exactly_5000_characters_is_allowed(api_client):
    assert api_client.post("/api/analyses", json={"original_text": ("Need a site. " * 400)[:5000]},
                           headers=GUEST).status_code == 201


@pytest.mark.parametrize("method,path,body", [
    ("get", "/api/analyses/nope", None),
    ("get", "/api/analyses/nope/baseline", None),
    ("get", "/api/analyses/nope/handoff", None),
    ("get", "/api/analyses/nope/handoff/export?fmt=csv", None),
    ("get", "/api/analyses/nope/dev-plan", None),
    ("post", "/api/analyses/nope/share", {}),
    ("post", "/api/analyses/nope/replies", {"reply_text": "hi"}),
    ("patch", "/api/analyses/nope", {}),
    ("delete", "/api/analyses/nope", None),
    ("get", "/api/analyses/..%2F..%2Fetc%2Fpasswd", None),
    ("get", "/api/share/nope", None),
    ("post", "/api/share/nope", {"answers": [], "extra": ""}),
])
def test_unknown_ids_are_404_not_500(api_client, method, path, body):
    res = getattr(api_client, method)(path, headers=GUEST, **({"json": body} if body is not None else {}))
    assert res.status_code == 404


def test_reply_validation_and_limit(api_client):
    a = create(api_client)
    url = f"/api/analyses/{a['id']}/replies"
    for bad in ("", "   ", "x" * 5001):
        assert api_client.post(url, json={"reply_text": bad}, headers=GUEST).status_code == 422
    codes = [api_client.post(url, json={"reply_text": f"Budget is {i}000."}, headers=GUEST).status_code
             for i in range(1, 8)]
    assert codes[:4] == [201] * 4 and set(codes[5:]) == {400}  # capped, politely, with a message


def test_patch_with_bad_values_is_rejected(api_client):
    a = create(api_client)
    fid = a["findings"][0]["id"]
    assert api_client.patch(f"/api/analyses/{a['id']}", headers=GUEST,
                            json={"finding_patches": [{"id": fid, "priority": "urgent!!"}]}).status_code == 422
    assert api_client.patch(f"/api/analyses/{a['id']}", headers=GUEST,
                            json={"finding_patches": [{"id": "missing", "statement": "x"}]}).status_code in (200, 404, 422)
    assert api_client.get(f"/api/analyses/{a['id']}", headers=GUEST).status_code == 200  # still healthy


@pytest.mark.parametrize("estimate", [
    {"rate": -1}, {"rate": "abc"}, {"currency": "TOOLONGCURRENCY"},
    {"risks": {"x": {"low": 9, "high": 1}}}, {"lines": {"x": {"hours": -5}}}, {"surprise": 1},
])
def test_estimate_rejects_bad_numbers(api_client, estimate):
    a = create(api_client)
    assert api_client.put(f"/api/analyses/{a['id']}/handoff/estimate", json=estimate,
                          headers=GUEST).status_code == 422


def test_client_link_is_safe(api_client):
    a = create(api_client)
    token = api_client.post(f"/api/analyses/{a['id']}/share", headers=GUEST).json()["token"]
    url = f"/api/share/{token}"
    assert api_client.post(url, json={"answers": [{"question_id": "not-a-question", "answer": "x"}], "extra": ""}
                           ).status_code == 409
    assert api_client.post(url, json={"answers": [], "extra": "y" * 1501}).status_code == 422
    assert api_client.post(url, json={"answers": [], "extra": "", "evil": 1}).status_code == 422
    assert api_client.delete(f"/api/analyses/{a['id']}/share", headers=GUEST).status_code == 200
    assert api_client.delete(f"/api/analyses/{a['id']}/share", headers=GUEST).status_code == 200  # twice is fine
    assert api_client.get(url).status_code == 404
    assert api_client.get(f"/api/analyses/{a['id']}/share", headers=OTHER_GUEST).status_code == 404


def test_csv_export_neutralises_spreadsheet_formulas(api_client):
    a = create(api_client, text="=HYPERLINK(\"http://evil\") need a site. Maybe +cmd and @sum.")
    text = api_client.get(f"/api/analyses/{a['id']}/handoff/export?fmt=csv", headers=GUEST).text
    for row in csv.DictReader(io.StringIO(text)):
        assert not row["Summary"].startswith(("=", "+", "-", "@"))


# ---------------------------------------------------------------------------------------
# Accounts: validation, abuse and token safety
# ---------------------------------------------------------------------------------------
@pytest.mark.parametrize("change", [
    {"password": "short"}, {"email": "not-an-email"}, {"username": "a b"}, {"username": "ab"},
    {"date_of_birth": "2999-01-01"}, {"date_of_birth": "1800-01-01"}, {"name": "   "}, {"extra": 1},
])
def test_signup_validation(api_client, change):
    reset_rate_limiter()
    assert api_client.post("/api/auth/signup", json={**USER, **change}).status_code == 422


def test_signup_duplicates_and_wrong_password(api_client):
    reset_rate_limiter()
    assert api_client.post("/api/auth/signup", json=USER).status_code == 201
    assert api_client.post("/api/auth/signup", json=USER).status_code == 409
    assert api_client.post("/api/auth/signup", json={**USER, "username": "other"}).status_code == 409  # email
    assert api_client.post("/api/auth/signup", json={**USER, "email": "x@example.com"}).status_code == 409  # username
    assert api_client.post("/api/auth/signin", json={"login": "asha", "password": "wrong"}).status_code == 401
    assert api_client.post("/api/auth/signin", json={"login": "nobody", "password": "wrong"}).status_code == 401


def test_tokens_cannot_be_forged_or_expired(api_client):
    reset_rate_limiter()
    token = api_client.post("/api/auth/signup", json=USER).json()["token"]
    body, mac = token.split(".")
    for bad in (token[:-2] + "xx", body + ".", "garbage", f"{body}.{mac[::-1]}", ""):
        res = api_client.get("/api/auth/me", headers={"Authorization": f"Bearer {bad}"})
        assert res.status_code == 401
    expired = auth.sign({"kind": "session", "sub": "whoever"}, -60)
    assert api_client.get("/api/analyses", headers={"Authorization": f"Bearer {expired}"}).status_code == 401
    state_token = auth.sign({"kind": "state", "nonce": "n" * 32, "p": "google"}, 600)  # wrong kind
    assert api_client.get("/api/auth/me", headers={"Authorization": f"Bearer {state_token}"}).status_code == 401
    assert api_client.get("/api/auth/me").status_code == 401


def test_sign_in_attempts_are_rate_limited(api_client):
    reset_rate_limiter()
    codes = [api_client.post("/api/auth/signin", json={"login": "x", "password": "y"}).status_code for _ in range(12)]
    assert codes[0] == 401 and codes[-1] == 429


def test_passwords_are_not_stored_in_plain_text(api_client):
    reset_rate_limiter()
    api_client.post("/api/auth/signup", json=USER)
    import app.database as db_mod
    from app.api.auth_routes import UserORM
    with db_mod.SessionLocal() as db:
        stored = db.query(UserORM).one().password_hash
    assert USER["password"] not in stored and "$" in stored


def test_health_and_categories_respond(api_client):
    assert api_client.get("/api/health").status_code == 200
    assert api_client.get("/api/categories").json()
