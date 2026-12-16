"""One complete local upload, mode change and TXT comparison. No external traffic."""

import shutil
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

base = "http://127.0.0.1:3051/"
expected = Path(__file__).with_name("reference.txt").read_text().splitlines()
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
    page.set_input_files("#image", sys.argv[1])
    page.select_option("#mode", "corner")
    with page.expect_response("**/api/scan?mode=corner") as result:
        page.click('[data-a="rescan"]')
    print("changed", result.value.json()["cornerReview"], flush=True)
    page.wait_for_function(
        'document.querySelector("#resolution")?.textContent.includes("×N")'
    )
    with page.expect_download() as downloaded:
        page.click('[data-a="download"]')
    txt = downloaded.value.path().read_text().splitlines()
    assert sorted(txt) == sorted(expected), (txt, expected)
    assert not errors, errors
    print("Exact TXT", len(txt))
    browser.close()
