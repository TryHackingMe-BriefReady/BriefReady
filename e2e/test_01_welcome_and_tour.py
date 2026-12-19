"""First visit: welcome page once, three tips once, and both can be replayed on request."""

from playwright.sync_api import expect

from helpers import REQUEST, analyze, open_app


def test_welcome_shows_on_first_visit_only(make_page):
    page = make_page(seen_welcome=False)
    page.goto(page.stack.web)
    expect(page.get_by_role("heading", name="Know what your client really means, before you quote.")).to_be_visible()
    # the welcome page has a main call to action at the top and a closing one at the bottom
    expect(page.get_by_role("button", name="Start a brief").first).to_be_visible()

    page.get_by_role("button", name="Start a brief").first.click()
    expect(page.locator("#client-request-input")).to_be_visible()

    page.reload()  # a returning visitor goes straight to the app
    expect(page.locator("#client-request-input")).to_be_visible()
    expect(page.get_by_role("button", name="Start a brief")).to_have_count(0)


def test_welcome_can_be_reopened_from_the_home_button(page):
    open_app(page)
    page.get_by_role("button", name="Home page").click()
    expect(page.get_by_text("How it works").first).to_be_visible()
    page.get_by_role("button", name="Start a brief").first.click()
    expect(page.locator("#client-request-input")).to_be_visible()


def test_try_a_sample_request_fills_the_box(make_page):
    page = make_page(seen_welcome=False)
    page.goto(page.stack.web)
    page.get_by_role("button", name="Try a sample request").first.click()
    expect(page.locator("#client-request-input")).not_to_have_value("")


def test_three_tips_appear_once_and_can_be_replayed(make_page):
    page = make_page(seen_tour=False)
    open_app(page)
    analyze(page)

    expect(page.get_by_text("Tip 1 of 3")).to_be_visible()
    expect(page.locator(".tour-ring")).to_have_count(1)
    page.get_by_role("button", name="Next").click()
    expect(page.get_by_text("Tip 2 of 3")).to_be_visible()
    page.get_by_role("button", name="Next").click()
    expect(page.get_by_text("Tip 3 of 3")).to_be_visible()
    expect(page.locator("#tab-questions.tour-ring")).to_have_count(1)
    page.get_by_role("button", name="Got it").click()
    expect(page.get_by_text("Tip 3 of 3")).to_have_count(0)
    expect(page.locator(".tour-ring")).to_have_count(0)

    page.reload()  # never shown again on its own
    expect(page.locator("#tab-audit")).to_be_visible(timeout=20000)  # wait for the brief to restore
    expect(page.get_by_text("Tip 1 of 3")).to_have_count(0)

    page.get_by_role("button", name="Help").click()
    page.get_by_role("menuitem", name="Replay the quick tips").click()
    expect(page.get_by_text("Tip 1 of 3")).to_be_visible()
    page.get_by_role("button", name="Skip tips").click()
    expect(page.get_by_text("Tip 1 of 3")).to_have_count(0)


def test_sample_request_can_be_analysed_end_to_end(page):
    open_app(page)
    page.locator("#sample-request-select").select_option(index=1)
    expect(page.locator("#client-request-input")).not_to_have_value("")
    page.get_by_role("button", name="Analyze Request").click()
    expect(page.locator("#tab-audit")).to_be_visible(timeout=30000)


def test_replaying_tips_with_no_brief_open_explains_what_to_do(make_page):
    page = make_page(seen_tour=False)
    open_app(page)
    page.get_by_role("button", name="Help").click()
    page.get_by_role("menuitem", name="Replay the quick tips").click()
    expect(page.get_by_role("status")).to_contain_text("Analyse a request and they will start")
    analyze(page)  # and they do start with the first results
    expect(page.get_by_text("Tip 1 of 3")).to_be_visible()