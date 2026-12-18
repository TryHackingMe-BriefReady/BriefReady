"""Accounts: sign up, sign in on another device, guest briefs move over, sign out."""

import re

from playwright.sync_api import expect

from helpers import analyze, new_user, open_app, open_history, sign_in, sign_up


def test_provider_buttons_show_their_logos(page):
    open_app(page)
    page.get_by_role("button", name="Sign in to save history").click()
    dialog = page.get_by_role("dialog")
    for provider in ("Google", "GitHub"):
        button = dialog.get_by_role("button", name=f"Continue with {provider}")
        expect(button).to_be_visible()
        expect(button.locator("svg")).to_have_count(1)


def test_sign_up_keeps_history_across_devices_and_sign_out_returns_to_guest(make_page):
    user = new_user()
    laptop = make_page()
    open_app(laptop)
    analyze(laptop)  # made as a guest, before signing up
    sign_up(laptop, user)
    expect(laptop.get_by_text(user["name"])).to_be_visible()
    expect(open_history(laptop)).to_contain_text("simple one-page static website")  # moved into the account
    laptop.get_by_role("button", name="Close recent briefs drawer").click()
    laptop.reload()  # still signed in after a refresh
    expect(laptop.get_by_role("button", name="Sign out")).to_be_visible()

    phone = make_page()  # another device, nothing stored
    open_app(phone)
    sign_in(phone, user["email"], user["password"])
    expect(phone.get_by_role("button", name="Sign out")).to_be_visible(timeout=15000)
    expect(open_history(phone)).to_contain_text("simple one-page static website")

    laptop.get_by_role("button", name="Sign out").click()
    expect(laptop.get_by_role("button", name="Sign in to save history")).to_be_visible()
    expect(open_history(laptop)).to_contain_text("No saved briefs yet")  # guests do not see account history


def test_wrong_password_and_duplicate_sign_up_show_clear_errors(make_page):
    user = new_user()
    first = make_page()
    open_app(first)
    sign_up(first, user)

    second = make_page()
    open_app(second)
    sign_in(second, user["username"], "definitely wrong")
    expect(second.get_by_role("dialog").get_by_role("alert")).to_contain_text("Wrong username, email or password")

    third = make_page()
    open_app(third)
    third.get_by_role("button", name="Sign in to save history").click()
    dialog = third.get_by_role("dialog")
    dialog.get_by_role("button", name="New here? Create an account").click()
    for label, key in (("Username", "username"), ("Email", "email"), ("Name", "name"),
                       ("Date of birth", "date_of_birth"), ("Password", "password")):
        dialog.get_by_label(label, exact=True).fill(user[key])
    dialog.locator("button[type=submit]").click()
    expect(dialog.get_by_role("alert")).to_contain_text("already registered")


def test_guest_history_is_private_to_the_open_tab(make_page):
    one = make_page()
    open_app(one)
    analyze(one)
    two = make_page()
    open_app(two)
    expect(open_history(two)).to_contain_text("No saved briefs yet")


def test_signed_in_users_skip_the_welcome_page(make_page):
    page = make_page()
    open_app(page)
    sign_up(page, new_user())
    page.evaluate("localStorage.removeItem('briefready:welcomeSeen')")
    page.context.clear_cookies()
    page.goto(page.stack.web)
    expect(page.get_by_role("button", name="Start a brief")).to_have_count(0)