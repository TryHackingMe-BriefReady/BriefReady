"""Bad input, empty states, refreshes, double clicks and a failing server: nothing may hang or break."""

import re

from playwright.sync_api import expect

from helpers import REQUEST, analyze, finding_cards, open_app, open_history


def is_create(url: str) -> bool:
    """The request that starts an analysis (it may carry a query string)."""
    return url.split("?")[0].endswith("/api/analyses")


def test_empty_and_blank_requests_cannot_be_submitted(page):
    open_app(page)
    button = page.get_by_role("button", name="Analyze Request")
    expect(button).to_be_disabled()
    page.fill("#client-request-input", "   \n  ")
    expect(button).to_be_disabled()
    page.fill("#client-request-input", "A real request.")
    expect(button).to_be_enabled()


def test_over_long_requests_are_stopped_with_a_visible_counter(page):
    open_app(page)
    page.fill("#client-request-input", "x" * 5001)
    expect(page.get_by_role("button", name="Analyze Request")).to_be_disabled()
    expect(page.get_by_text(re.compile(r"5001 / 5000"))).to_be_visible()
    page.fill("#client-request-input", "x" * 5000)
    expect(page.get_by_role("button", name="Analyze Request")).to_be_enabled()


def test_unusual_text_is_handled(page):
    open_app(page)
    analyze(page, "ഞങ്ങൾക്ക് ഒരു വെബ്സൈറ്റ് വേണം 🎂. <script>alert(1)</script> Budget ₹50,000; launch by 12/03.")
    expect(page.locator("#tab-audit")).to_be_visible()
    assert page.locator("script", has_text="alert(1)").count() == 0  # shown as text, never run


def test_double_clicking_analyze_makes_one_brief(page):
    open_app(page)
    page.fill("#client-request-input", REQUEST)
    page.get_by_role("button", name="Analyze Request").dblclick()
    expect(page.locator("#tab-audit")).to_be_visible(timeout=30000)
    drawer = open_history(page)
    expect(drawer.locator("article, li").filter(has_text="simple one-page")).to_have_count(1)


def test_server_error_shows_a_message_and_the_app_stays_usable(page):
    open_app(page)
    page.route(is_create, lambda route: route.fulfill(
        status=500, content_type="application/json", body='{"detail":"Something went wrong on our side."}')
        if route.request.method == "POST" else route.continue_())
    page.fill("#client-request-input", REQUEST)
    page.get_by_role("button", name="Analyze Request").click()
    expect(page.get_by_role("alert").first).to_contain_text(re.compile("wrong|failed|error", re.I))
    expect(page.get_by_role("button", name="Analyze Request")).to_be_enabled()  # not stuck loading
    assert page.locator("#client-request-input").input_value() == REQUEST       # text not lost

    page.unroute(is_create)
    page.get_by_role("button", name="Analyze Request").click()
    expect(page.locator("#tab-audit")).to_be_visible(timeout=30000)  # and it recovers


def test_network_down_shows_a_message_not_a_blank_screen(page):
    open_app(page)
    page.route(is_create, lambda route: route.abort() if route.request.method == "POST" else route.continue_())
    page.fill("#client-request-input", REQUEST)
    page.get_by_role("button", name="Analyze Request").click()
    expect(page.get_by_role("alert").first).to_be_visible(timeout=20000)
    expect(page.get_by_role("button", name="Analyze Request")).to_be_enabled()


def test_a_brief_that_no_longer_exists_does_not_break_the_page(page):
    open_app(page)
    page.goto(page.stack.web + "/#a=00000000-0000-0000-0000-000000000000")
    expect(page.locator("#client-request-input")).to_be_visible(timeout=20000)


def test_refresh_during_review_and_back_to_a_new_request(page):
    open_app(page)
    analyze(page)
    page.reload()
    expect(finding_cards(page).first).to_be_visible(timeout=20000)
    page.get_by_role("button", name="New Request").click()
    expect(page.locator("#client-request-input")).to_be_visible()
    page.reload()
    expect(page.locator("#client-request-input")).to_be_visible()


def test_unknown_page_address_still_opens_the_app(page):
    page.goto(page.stack.web + "/does/not/exist")
    expect(page.locator("#client-request-input").or_(page.get_by_text("Start a brief")).first).to_be_visible()


def test_keyboard_users_can_reach_the_main_actions(page):
    open_app(page)
    page.fill("#client-request-input", REQUEST)
    page.get_by_role("button", name="Analyze Request").focus()
    page.keyboard.press("Enter")
    expect(page.locator("#tab-audit")).to_be_visible(timeout=30000)
    page.locator("#tab-audit").focus()
    page.keyboard.press("ArrowRight")
    expect(page.locator("#tab-brief")).to_have_attribute("aria-selected", "true")
    page.get_by_role("button", name="Help").focus()
    page.keyboard.press("Enter")
    expect(page.get_by_role("menu")).to_be_visible()
    page.keyboard.press("Escape")
    expect(page.get_by_role("menu")).to_have_count(0)
