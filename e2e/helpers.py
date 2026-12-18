from __future__ import annotations

import re
import uuid

from playwright.sync_api import Page, expect

REQUEST = (
    "We need a simple one-page static website for our bakery. Flexible budget. "
    "Customers must log in and pay online. Maybe a gallery."
)

def new_user() -> dict:
    """A brand-new account every time (the test database lasts for the whole run)."""
    tag = uuid.uuid4().hex[:8]
    return {
        "username": f"asha_{tag}", "email": f"asha.{tag}@example.com", "name": "Asha E2E",
        "date_of_birth": "2001-04-05", "password": "correct horse battery",
    }


def open_app(page: Page) -> Page:
    page.goto(page.stack.web)
    expect(page.locator("#client-request-input")).to_be_visible()
    return page


def analyze(page: Page, text: str = REQUEST) -> Page:
    """Paste a request and wait for the results screen."""
    if page.locator("#client-request-input").count() == 0:
        page.goto(page.stack.web)
    page.fill("#client-request-input", text)
    page.get_by_role("button", name="Analyze Request").click()
    expect(page.locator("#tab-audit")).to_be_visible(timeout=30000)
    return page


def tab(page: Page, name: str) -> None:
    page.locator(f"#tab-{name}").click()
    expect(page.locator(f"#tab-{name}")).to_have_attribute("aria-selected", "true")


def toast(page: Page):
    return page.locator("[role=status]").filter(has_text=re.compile(".+"))


def progress(page: Page) -> tuple[int, int]:
    """(confirmed or answered, total) from the readiness block."""
    text = page.get_by_text(re.compile(r"\d+ of \d+ findings confirmed or answered")).inner_text()
    done, total = re.findall(r"\d+", text)[:2]
    return int(done), int(total)


def finding_cards(page: Page):
    return page.locator("article[id^=finding-card]")


def sign_up(page: Page, user: dict) -> None:
    page.get_by_role("button", name="Sign in to save history").click()
    dialog = page.get_by_role("dialog")
    dialog.get_by_role("button", name="New here? Create an account").click()
    for label in ("Username", "Email", "Name", "Date of birth", "Password"):
        key = {"Date of birth": "date_of_birth"}.get(label, label.lower())
        dialog.get_by_label(label, exact=True).fill(user[key])
    dialog.locator("button[type=submit]").click()
    expect(page.get_by_role("button", name="Sign out")).to_be_visible(timeout=15000)


def sign_in(page: Page, login: str, password: str) -> None:
    page.get_by_role("button", name="Sign in to save history").click()
    dialog = page.get_by_role("dialog")
    dialog.get_by_label("Username or email").fill(login)
    dialog.get_by_label("Password").fill(password)
    dialog.locator("button[type=submit]").click()


def open_history(page: Page):
    page.locator('button:has-text("Recent Briefs"), button[title="Open saved recent briefs"]').first.click()
    drawer = page.get_by_role("dialog", name="Recent Briefs")
    expect(drawer).to_be_visible()
    return drawer


def no_sideways_scroll(page: Page) -> bool:
    return page.evaluate("document.documentElement.scrollWidth <= window.innerWidth + 1")
