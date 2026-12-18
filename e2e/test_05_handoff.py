"""Build plan: stories, blocked spikes, estimate arithmetic, advisor and exports."""

import csv
import re
import io

from playwright.sync_api import expect

from helpers import analyze, open_app, tab


def test_build_plan_estimate_is_saved_and_exports_download(page):
    open_app(page)
    analyze(page)
    tab(page, "handoff")
    expect(page.get_by_role("heading", name=re.compile(r"User stories \(\d+\)"))).to_be_visible()
    expect(page.get_by_text("Blocked discovery spikes")).to_be_visible()
    expect(page.get_by_text("Architecture advisor")).to_be_visible()
    expect(page.get_by_text("Advisor suggestions, not client requirements.")).to_be_visible()
    expect(page.get_by_text("Hosted sign-in service")).to_be_visible()  # the client said "log in"

    page.get_by_label("Currency").fill("INR")
    page.get_by_label("Hourly rate").fill("500")
    page.get_by_label("Hours").first.fill("3")
    page.get_by_role("button", name="Save estimate").click()
    expect(page.get_by_text("Confirmed base quote: INR 1,500")).to_be_visible()
    expect(page.get_by_role("button", name="Saved")).to_be_disabled()

    page.reload()
    tab(page, "handoff")
    expect(page.get_by_text("Confirmed base quote: INR 1,500")).to_be_visible()  # it was saved

    with page.expect_download() as md:
        page.get_by_role("button", name="Export Markdown").click()
    assert md.value.suggested_filename == "handoff.md"
    assert "## User stories" in open(md.value.path(), encoding="utf-8").read()

    with page.expect_download() as csv_dl:
        page.get_by_role("button", name="Export CSV").click()
    rows = list(csv.DictReader(io.StringIO(open(csv_dl.value.path(), encoding="utf-8").read())))
    assert rows and "Summary" in rows[0]


def test_empty_build_plan_says_what_to_do(page):
    open_app(page)
    analyze(page, "Maybe something with an app, not sure yet.")
    tab(page, "handoff")
    # Whatever the AI found, the tab must never be blank or broken.
    expect(page.get_by_text("Blocked discovery spikes")).to_be_visible()
    expect(page.get_by_text("Estimate", exact=True)).to_be_visible()
