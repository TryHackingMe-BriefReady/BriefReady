"""The developer shares a link; the client answers in a separate browser with no login."""

import re

from playwright.sync_api import expect

from helpers import analyze, open_app, tab


def share_link(page) -> str:
    """The client link lives in the Questions tab (client view)."""
    tab(page, "questions")
    page.get_by_role("button", name="Create client link").click()
    link = page.get_by_label("Client link")
    expect(link).to_be_visible()
    return link.input_value()


def test_client_answers_and_developer_sees_the_confirmation(make_page):
    dev = make_page()
    open_app(dev)
    analyze(dev)
    url = share_link(dev)
    assert "/share/" in url

    client = make_page()  # a different person: empty storage, never signed in
    client.goto(url)
    expect(client.get_by_text("Questions for you")).to_be_visible()
    expect(client.get_by_text("What we understood you need")).to_be_visible()
    body = client.locator("body").inner_text()
    for internal in ("Contradictions Detected", "evidence", "Conflicting", "CRITICAL", "diagnostic"):
        assert internal not in body, f"client page leaks: {internal}"

    client.locator("textarea").first.fill("Our budget is 3000 and that is fixed.")
    client.get_by_role("button", name="Submit answers and confirm scope").click()
    expect(client.get_by_text("Thank you. Your response has been sent to your developer.")).to_be_visible(timeout=30000)
    client.reload()  # the same action twice, or a refresh: still just "thank you"
    expect(client.get_by_text("Thank you. Your response has been sent to your developer.")).to_be_visible()
    expect(client.get_by_role("button", name="Submit answers and confirm scope")).to_have_count(0)

    dev.get_by_role("button", name="Check for answers").click()
    expect(dev.get_by_text("The client has sent their answers.")).to_be_visible()
    expect(dev.get_by_text("1 waiting to analyse")).to_be_visible()
    # Not auto-analysed yet: engineer reads it in Replies and clicks Analyse.
    expect(dev.locator("#tab-replies")).to_contain_text("Replies (0)")
    tab(dev, "replies")
    expect(dev.get_by_text("Reply from client link")).to_be_visible()
    expect(dev.get_by_text("Waiting to analyse")).to_be_visible()
    # Click to expand and read the submitted answers before analysing.
    dev.get_by_role("button", name=re.compile(r"Reply from client link")).click()
    expect(dev.get_by_text("Our budget is 3000 and that is fixed.").first).to_be_visible()
    # Click Analyse associated with this pending reply.
    dev.get_by_role("button", name="Analyse", exact=True).click()
    expect(dev.locator("#tab-replies")).to_contain_text("Replies (1)", timeout=15000)
    expect(dev.get_by_text("Waiting to analyse")).to_have_count(0)
    expect(dev.get_by_text("Our budget is 3000 and that is fixed.").first).to_be_visible()
    tab(dev, "audit")
    expect(dev.get_by_text("Client-confirmed").first).to_be_visible(timeout=15000)


def test_confirming_without_typing_anything_is_allowed(make_page):
    dev = make_page()
    open_app(dev)
    analyze(dev)
    client = make_page()
    client.goto(share_link(dev))
    client.get_by_role("button", name="Submit answers and confirm scope").click()
    expect(client.get_by_text("Thank you.")).to_be_visible(timeout=30000)


def test_turning_the_link_off_stops_it_working(make_page):
    dev = make_page()
    open_app(dev)
    analyze(dev)
    url = share_link(dev)
    dev.get_by_role("button", name="Turn off link").click()
    expect(dev.get_by_role("button", name="Create client link")).to_be_visible()

    client = make_page()
    client.goto(url)
    expect(client.get_by_text("This link is not valid or has been turned off.")).to_be_visible()
    expect(client.get_by_text("Questions for you")).to_have_count(0)


def test_a_made_up_link_shows_a_friendly_message(page):
    page.goto(page.stack.web + "/share/this-token-does-not-exist")
    expect(page.get_by_text("This link is not valid or has been turned off.")).to_be_visible()


def test_a_new_link_can_be_made_after_an_answer(make_page):
    dev = make_page()
    open_app(dev)
    analyze(dev)
    first = share_link(dev)
    client = make_page()
    client.goto(first)
    client.get_by_role("button", name="Submit answers and confirm scope").click()
    expect(client.get_by_text("Thank you.")).to_be_visible(timeout=30000)
    dev.get_by_role("button", name="Check for answers").click()
    expect(dev.get_by_text("The client has sent their answers.")).to_be_visible()  # CHANGED
    dev.get_by_role("button", name="Create a new client link").click()
    expect(dev.get_by_label("Client link")).not_to_have_value(first)  # a fresh link replaces the used one
    expect(dev.get_by_label("Client link")).to_have_value(re.compile(r".*/share/.+"))