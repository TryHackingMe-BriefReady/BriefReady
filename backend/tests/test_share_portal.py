"""Improvement 2: share links, client submission and browser-key privacy."""

from __future__ import annotations

ME = {"X-Owner-Key": "a" * 40}
OTHER = {"X-Owner-Key": "b" * 40}
TEXT = (
    "Need a simple one-page static website for our bakery soon. Flexible budget. "
    "Maybe a gallery and contact form."
)


def _setup(client):
    a = client.post("/api/analyses", json={"original_text": TEXT}, headers=ME).json()
    token = client.post(f"/api/analyses/{a['id']}/share", headers=ME).json()["token"]
    return a, token


def test_client_view_has_no_internal_fields(api_client):
    a, token = _setup(api_client)
    res = api_client.get(f"/api/share/{token}")  # no owner key, no login
    assert res.status_code == 200
    assert set(res.json()) == {
        "title", "objective", "confirmed", "deliverables",
        "out_of_scope", "questions", "submitted",
    }
    assert all(set(q) == {"id", "priority", "question"} for q in res.json()["questions"])
    assert a["id"] not in res.text


def test_answers_reach_developer_with_badge_and_v1_is_locked(api_client):
    a, token = _setup(api_client)
    q = api_client.get(f"/api/share/{token}").json()["questions"][0]
    body = {"answers": [{"question_id": q["id"], "answer": "Our budget is $3000."}]}
    res = api_client.post(f"/api/share/{token}", json=body)
    assert res.status_code == 200, res.text
    assert res.json()["submitted"] is True

    # Stored immediately as pending — NOT auto-analysed yet.
    waiting = api_client.get(f"/api/analyses/{a['id']}", headers=ME).json()
    assert waiting["replies"] == []
    assert len(waiting["pending_replies"]) == 1
    sub = waiting["pending_replies"][0]
    assert sub["answers"][0]["question_id"] == q["id"]
    assert sub["answers"][0]["question"] == q["question"]
    assert sub["answers"][0]["answer"] == "Our budget is $3000."
    assert not any(f["client_confirmed"] for f in waiting["findings"])
    share_status = api_client.get(f"/api/analyses/{a['id']}/share", headers=ME).json()
    assert share_status["pending_count"] == 1
    assert share_status["submitted_at"] is not None

    # Other browsers cannot read or trigger analysis of the pending reply.
    analyse_url = f"/api/analyses/{a['id']}/share-replies/{sub['id']}/analyse"
    for headers in (OTHER, {}):
        assert api_client.post(analyse_url, headers=headers).status_code == 404

    # Engineer clicks Analyse -> runs reply analysis, marks client_confirmed, locks v1.
    analysed = api_client.post(analyse_url, headers=ME)
    assert analysed.status_code == 200, analysed.text
    after = analysed.json()
    assert after["pending_replies"] == []
    reply = after["replies"][0]
    answer = next(x for x in reply["answers"] if x["question_id"] == q["id"])
    assert answer["status"] == "answered"
    assert answer["quote"]["text"] == "Our budget is $3000."
    assert any(f["client_confirmed"] for f in after["findings"])
    base = api_client.get(f"/api/analyses/{a['id']}/baseline", headers=ME).json()
    assert [f["statement"] for f in base["findings"]] == [
        f["statement"] for f in a["findings"]
    ]
    # Cannot analyse the same submission twice or resubmit the same share link.
    assert api_client.post(analyse_url, headers=ME).status_code == 409
    assert api_client.post(f"/api/share/{token}", json=body).status_code == 409


def test_confirm_without_answers_adds_no_reply(api_client):
    a, token = _setup(api_client)
    assert api_client.post(f"/api/share/{token}", json={}).status_code == 200
    after = api_client.get(f"/api/analyses/{a['id']}", headers=ME).json()
    assert after["replies"] == []
    assert after["pending_replies"] == []
    assert any(f["client_confirmed"] for f in after["findings"])


def test_revoked_and_wrong_tokens_are_not_found(api_client):
    a, token = _setup(api_client)
    api_client.delete(f"/api/analyses/{a['id']}/share", headers=ME)
    for t in (token, "nope"):
        assert api_client.get(f"/api/share/{t}").status_code == 404
        assert api_client.post(f"/api/share/{t}", json={}).status_code == 404


def test_other_browser_sees_nothing(api_client):
    a, _ = _setup(api_client)
    assert len(api_client.get("/api/analyses", headers=ME).json()) == 1
    for headers in (OTHER, {}):
        assert api_client.get("/api/analyses", headers=headers).json() == []
        url = f"/api/analyses/{a['id']}"
        assert api_client.get(url, headers=headers).status_code == 404
        assert api_client.delete(url, headers=headers).status_code == 404
        assert api_client.post(f"{url}/share", headers=headers).status_code == 404


def test_not_sure_keeps_the_question_open(api_client):
    a, token = _setup(api_client)
    q = api_client.get(f"/api/share/{token}").json()["questions"][0]
    body = {"answers": [{"question_id": q["id"], "answer": "Not sure yet."}]}
    assert api_client.post(f"/api/share/{token}", json=body).status_code == 200
    waiting = api_client.get(f"/api/analyses/{a['id']}", headers=ME).json()
    sub_id = waiting["pending_replies"][0]["id"]
    after = api_client.post(
        f"/api/analyses/{a['id']}/share-replies/{sub_id}/analyse", headers=ME
    ).json()
    assert q["id"] in [x["id"] for x in after["questions"]]


def test_a_reply_stuck_in_analysing_stays_visible_and_can_be_retried(api_client):
    """If the server restarts mid-analysis the client's answers must not vanish."""
    import app.database as db_mod
    from app.models import ShareSubmissionORM

    a, token = _setup(api_client)
    q = api_client.get(f"/api/share/{token}").json()["questions"][0]
    body = {"answers": [{"question_id": q["id"], "answer": "Our budget is $3000."}]}
    assert api_client.post(f"/api/share/{token}", json=body).status_code == 200
    sub_id = api_client.get(f"/api/analyses/{a['id']}", headers=ME).json()["pending_replies"][0]["id"]

    with db_mod.SessionLocal() as db:  # simulate a crash after the claim
        db.query(ShareSubmissionORM).filter(ShareSubmissionORM.id == sub_id).update(
            {"status": "analysing"}
        )
        db.commit()

    waiting = api_client.get(f"/api/analyses/{a['id']}", headers=ME).json()
    assert [p["id"] for p in waiting["pending_replies"]] == [sub_id]  # still listed
    assert api_client.get(f"/api/analyses/{a['id']}/share", headers=ME).json()["pending_count"] == 1

    url = f"/api/analyses/{a['id']}/share-replies/{sub_id}/analyse"
    retried = api_client.post(url, headers=ME)
    assert retried.status_code == 200, retried.text
    assert retried.json()["pending_replies"] == []
    assert len(retried.json()["replies"]) == 1
    assert api_client.post(url, headers=ME).status_code == 409  # now properly analysed


def test_a_cut_off_analysis_that_was_saved_is_not_run_twice(api_client):
    import app.database as db_mod
    from app.models import ShareSubmissionORM

    a, token = _setup(api_client)
    q = api_client.get(f"/api/share/{token}").json()["questions"][0]
    body = {"answers": [{"question_id": q["id"], "answer": "Our budget is $3000."}]}
    api_client.post(f"/api/share/{token}", json=body)
    sub_id = api_client.get(f"/api/analyses/{a['id']}", headers=ME).json()["pending_replies"][0]["id"]
    url = f"/api/analyses/{a['id']}/share-replies/{sub_id}/analyse"
    assert api_client.post(url, headers=ME).status_code == 200

    with db_mod.SessionLocal() as db:  # the reply was saved but the status update was lost
        db.query(ShareSubmissionORM).filter(ShareSubmissionORM.id == sub_id).update(
            {"status": "analysing"}
        )
        db.commit()
    again = api_client.post(url, headers=ME)
    assert again.status_code == 200
    assert len(again.json()["replies"]) == 1  # no duplicate version
    assert again.json()["pending_replies"] == []