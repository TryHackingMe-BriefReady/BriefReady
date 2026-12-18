"""A 360px-wide phone: every main screen fits and the main journey works."""

import re

from playwright.sync_api import expect

from helpers import REQUEST, analyze, no_sideways_scroll, open_app, tab
from test_03_client_portal import share_link


def phone(make_page, **kw):
    return make_page(width=360, height=740, mobile=True, **kw)


def test_welcome_page_fits_a_phone(make_page):
    page = phone(make_page, seen_welcome=False)
    page.goto(page.stack.web)
    expect(page.get_by_role("button", name="Start a brief").first).to_be_visible()
    assert no_sideways_scroll(page)


def test_main_journey_on_a_phone_never_scrolls_sideways(make_page):
    page = phone(make_page)
    open_app(page)
    assert no_sideways_scroll(page)
    analyze(page)
    for name in ("audit", "brief", "checklist", "questions", "replies", "handoff"):
        tab(page, name)
        assert no_sideways_scroll(page), f"sideways scroll on the {name} tab"
    modes = page.get_by_role("group", name="Workspace view mode")
    modes.get_by_role("button", name=re.compile(r"Project flow")).click()
    assert no_sideways_scroll(page)
    modes.get_by_role("button", name="Review").click()
    page.get_by_role("button", name="Client’s message").click()
    expect(page.get_by_text("Original Request")).to_be_visible()
    assert no_sideways_scroll(page)


def test_dialogs_and_client_page_fit_a_phone(make_page):
    page = phone(make_page)
    open_app(page)
    page.get_by_role("button", name="Sign in to save history").click()
    expect(page.get_by_role("dialog")).to_be_visible()
    assert no_sideways_scroll(page)
    page.get_by_role("button", name="Close").click()

    analyze(page)
    page.get_by_role("button", name="Export").click()
    expect(page.get_by_role("dialog")).to_be_visible()
    assert no_sideways_scroll(page)
    page.get_by_role("button", name="Close modal").click()

    client = phone(make_page)
    client.goto(share_link(page))
    expect(client.get_by_text("Questions for you")).to_be_visible()
    assert no_sideways_scroll(client)
    client.locator("textarea").first.fill("Budget is 3000.")
    client.get_by_role("button", name="Submit answers and confirm scope").click()
    expect(client.get_by_text("Thank you.")).to_be_visible(timeout=30000)


def test_tips_work_on_a_phone(make_page):
    page = phone(make_page, seen_tour=False)
    open_app(page)
    page.fill("#client-request-input", REQUEST)  # the tips open on the client's message, so don't wait for the tabs
    page.get_by_role("button", name="Analyze Request").click()
    expect(page.get_by_text("Tip 1 of 3")).to_be_visible(timeout=30000)
    page.get_by_role("button", name="Next").click()
    page.get_by_role("button", name="Next").click()
    page.get_by_role("button", name="Got it").click()
    assert no_sideways_scroll(page)
