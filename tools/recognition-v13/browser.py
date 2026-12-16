"""One complete local upload, mode change and TXT comparison. No external traffic."""

import shutil
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

base = "http://127.0.0.1:3051/"
expected = (
    (Path(__file__).parents[1] / "digital-v12" / "reference.txt")
    .read_text()
    .splitlines()
)
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
    page = browser.new_page(
        viewport={"width": 390, "height": 844}, accept_downloads=True
    )
    page.set_default_timeout(90000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.route(
        "**/api/feed", lambda r: r.fulfill(json={"posts": [], "prints": 1, "meta": []})
    )
    page.goto(base + "static/index.html", wait_until="networkidle")
    requests = []
    page.on("request", lambda r: requests.append(r.url))
    page.set_input_files("#image", sys.argv[1])
    page.wait_for_selector("#previewCorner")
    original = page.inner_text("#list")
    page.click('[data-a="rotate"]')
    page.click("#previewCorner")
    assert page.locator(".corner-changes b").count() == 14
    page.keyboard.press("Escape")
    assert page.inner_text("#list") == original
    page.click("#previewCorner")
    page.click("#applyCorner")
    page.click("#undoCorner")
    assert page.inner_text("#list") == original
    page.click("#previewCorner")
    page.click("#applyCorner")
    with page.expect_download() as downloaded:
        page.click('[data-a="download"]')
    txt = downloaded.value.path().read_text().splitlines()
    assert sorted(txt) == sorted(expected), (txt, expected)
    assert len([r for r in requests if "/api/scan?" in r]) == 1
    assert not any("/api/activity/edits" in r or "/api/learning" in r for r in requests)
    page.locator('[data-delta="-1"]').last.click()
    assert not page.locator("#undoCorner").count()
    assert not errors, errors
    print("Exact TXT", len(txt))
    browser.close()
