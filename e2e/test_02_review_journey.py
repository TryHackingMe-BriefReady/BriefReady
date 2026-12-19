"""A guest takes a request from paste to a reviewed, exported brief."""

import re

from playwright.sync_api import expect

from helpers import (
    REQUEST, analyze, finding_cards, open_app, open_history, progress, tab, toast,
)


def test_results_explain_themselves(page):
    open_app(page)
    analyze(page)

    labels = [page.locator(f"#tab-{t}").inner_text() for t in
              ("audit", "brief", "checklist", "questions", "replies", "handoff")]
    assert re.match(r"Findings \(\d+\)", labels[0]) and labels[1] == "Brief"
    assert re.match(r"To-do \(\d+\)", labels[2]) and re.match(r"Questions \(\d+\)", labels[3])
    assert re.match(r"Replies \(\d+\)", labels[4]) and labels[5] == "Build plan"

    expect(page.get_by_text("Not ready to quote yet")).to_be_visible()
    expect(page.get_by_text(re.compile(r"\d+ conflict.* to settle"))).to_be_visible()
    expect(page.get_by_text("Contradictions Detected")).to_be_visible()
    expect(page.locator("[aria-current=step]")).to_contain_text("Review")


def test_progress_path_and_next_step_button_follow_the_work(page):
    open_app(page)
    analyze(page)
    expect(page.get_by_label("Your progress").get_by_role("button")).to_have_count(0)  # shows progress only
    page.get_by_role("button", name=re.compile("Send the questions")).click()
    expect(page.locator("#tab-questions")).to_have_attribute("aria-selected", "true")
    expect(page.locator("[aria-current=step]")).to_contain_text("Ask")


def test_empty_tabs_explain_themselves_without_extra_buttons(page):
    open_app(page)
    analyze(page)
    tab(page, "replies")
    expect(page.get_by_text("No replies yet")).to_be_visible()
    expect(page.get_by_role("button", name="Open the questions")).to_have_count(0)


def test_status_help_and_why_explanations(page):
    open_app(page)
    analyze(page)
    page.get_by_role("button", name="What do these labels mean?").click()
    for text in ("The client clearly said it", "can be read more than one way",
                 "cannot be quoted", "Two statements disagree"):
        expect(page.get_by_text(re.compile(text)).first).to_be_visible()
    page.get_by_text("Why is this unclear?").first.click()
    expect(page.get_by_text("allow more than one reading")).to_be_visible()


def test_resolving_a_finding_can_be_undone(page):
    open_app(page)
    analyze(page)
    before = progress(page)
    page.get_by_role("button", name="Resolve", exact=True).first.click()
    page.get_by_placeholder(re.compile("Target launch")).fill("Launch on 15 November, budget 5000.")
    page.get_by_role("button", name="Confirm & Update Brief").click()
    expect(toast(page)).to_contain_text("Marked as answered")
    assert progress(page)[0] == before[0] + 1
    page.get_by_role("button", name="Undo").click()
    expect(page.get_by_text(f"{before[0]} of {before[1]} findings")).to_be_visible()


def test_deleting_and_editing_a_finding_can_be_undone(page):
    open_app(page)
    analyze(page)
    count = finding_cards(page).count()

    page.get_by_role("button", name=re.compile("^Delete finding")).first.click()
    expect(finding_cards(page)).to_have_count(count - 1)  # hidden at once
    page.get_by_role("button", name="Undo").click()
    expect(finding_cards(page)).to_have_count(count)

    page.get_by_role("button", name=re.compile("^Edit finding")).first.click()
    box = page.locator("input[id^=edit-stmt], textarea[id^=edit-stmt]").first
    original = box.input_value()
    box.fill("Changed by the E2E test")
    page.get_by_role("button", name="Save", exact=True).click()
    expect(page.get_by_text("Changed by the E2E test").first).to_be_visible()
    expect(toast(page)).to_contain_text("Finding updated")
    page.get_by_role("button", name="Undo").click()
    expect(page.get_by_text("Changed by the E2E test")).to_have_count(0)
    expect(page.get_by_text(original).first).to_be_visible()

    page.get_by_role("button", name=re.compile("^Delete finding")).first.click()  # and for real
    expect(finding_cards(page)).to_have_count(count - 1)
    page.wait_for_timeout(7500)
    page.reload()
    expect(page.locator("#tab-audit")).to_be_visible(timeout=20000)
    expect(finding_cards(page)).to_have_count(count - 1)  # gone for good after the undo window


def test_questions_tab_lets_you_choose_who_it_is_for_and_shows_the_result_at_once(page):
    open_app(page)
    analyze(page)
    tab(page, "questions")
    preview = page.get_by_label("Preview of the text you will copy")

    # To the client (default): a friendly message, and the link controls are right here
    expect(page.get_by_role("radio", name=re.compile("To the client"))).to_have_attribute("aria-checked", "true")
    expect(preview).to_contain_text("Hi! Thanks for sharing the project details")
    expect(preview).to_be_in_viewport()  # visible without scrolling
    expect(page.get_by_role("button", name=re.compile(r"Copy message \(\d+\)"))).to_be_visible()
    expect(page.get_by_role("link", name="WhatsApp")).to_be_visible()
    expect(page.get_by_role("button", name="Email")).to_be_visible()  # a menu: Gmail, Outlook, default mail app
    expect(page.get_by_role("button", name="Create client link")).to_be_visible()

    # For my team: the preview changes in place, and the client-only controls go away
    page.get_by_role("radio", name=re.compile("For my team")).click()
    expect(preview).to_contain_text("INTERNAL SCOPING QUESTIONS")
    expect(preview).to_be_in_viewport()
    expect(page.get_by_role("button", name=re.compile(r"Copy team notes \(\d+\)"))).to_be_visible()
    expect(page.get_by_role("button", name="Create client link")).to_have_count(0)
    expect(page.get_by_role("link", name="WhatsApp")).to_have_count(0)
    expect(page.get_by_text("never shown to the client")).to_be_visible()

    page.get_by_role("radio", name=re.compile("To the client")).click()
    expect(page.get_by_role("button", name="Create client link")).to_be_visible()


def test_client_link_needs_at_least_one_ticked_question(page):
    open_app(page)
    analyze(page)
    tab(page, "questions")
    ticked = page.locator("input[id^=q-include-]:checked")
    while ticked.count():
        left = ticked.count()
        ticked.first.click()
        expect(ticked).to_have_count(left - 1)  # the tick updates a moment after the click
    expect(page.get_by_role("button", name="Create client link")).to_be_disabled()
    expect(page.get_by_role("button", name=re.compile(r"Copy message \(0\)"))).to_be_disabled()
    expect(page.get_by_text("Tick at least one question below")).to_have_count(2)  # in the preview and by the link


def test_client_reply_adds_a_version_and_leaves_the_original_locked(page):
    open_app(page)
    analyze(page)
    tab(page, "replies")
    expect(page.get_by_text("No replies yet")).to_be_visible()
    expect(page.get_by_text("Original request · locked")).to_be_visible()
    page.get_by_role("button", name="Use sample reply").click()
    page.get_by_role("button", name="Analyse client reply").click()
    expect(page.locator("#tab-replies")).to_contain_text("Replies (1)", timeout=30000)
    expect(page.get_by_text("No replies yet")).to_have_count(0)
    expect(page.get_by_text("Original request · locked")).to_be_visible()  # version 1 stays locked


def test_checklist_add_rename_and_delete_with_undo(page):
    open_app(page)
    analyze(page)
    tab(page, "checklist")
    items = page.locator("#tabpanel-checklist li")
    start = items.count()
    page.get_by_placeholder("Add a confirmed deliverable...").fill("Set up the staging site")
    page.get_by_role("button", name="Add", exact=True).click()
    expect(items).to_have_count(start + 1)
    page.get_by_role("button", name=re.compile("^Delete Set up the staging site")).click()
    expect(items).to_have_count(start)
    page.get_by_role("button", name="Undo").click()
    expect(items).to_have_count(start + 1)


def test_export_dialog_and_project_flow_view(page):
    open_app(page)
    analyze(page)
    page.get_by_role("button", name="Export").click()
    dialog = page.get_by_role("dialog")
    expect(dialog).to_contain_text("Project Development Document")
    page.get_by_role("button", name="Close modal").click()
    expect(dialog).to_have_count(0)

    page.get_by_role("button", name=re.compile(r"Project flow \(\d+\)")).click()
    expect(page.get_by_role("button", name="Auto-Arrange")).to_be_visible()
    page.get_by_role("button", name="Review", exact=True).click()
    expect(page.locator("#tab-audit")).to_be_visible()


def test_history_lists_the_brief_and_delete_my_data_cleans_up(page):
    open_app(page)
    analyze(page)
    drawer = open_history(page)
    expect(drawer).to_contain_text("simple one-page static website")
    page.get_by_role("button", name="Close recent briefs drawer").click()

    page.get_by_role("button", name="Delete My Data").click()
    page.get_by_role("button", name="Cancel").click()  # changed my mind
    expect(page.locator("#tab-audit")).to_be_visible()

    page.get_by_role("button", name="Delete My Data").click()
    page.get_by_role("button", name="Delete Permanently").click()
    expect(page.locator("#client-request-input")).to_be_visible()
    drawer = open_history(page)
    expect(drawer).to_contain_text("No saved briefs yet")


def test_refresh_keeps_the_brief_open(page):
    open_app(page)
    analyze(page)
    page.reload()
    expect(page.locator("#tab-audit")).to_be_visible(timeout=20000)