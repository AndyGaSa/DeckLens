"""Run only with an isolated local server and disposable learning DB."""

import os
import shutil

from playwright.sync_api import sync_playwright

url = os.environ["BASE_URL"]
assert url.startswith("http://127.0.0.1:3027/")
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
    page = browser.new_page(viewport={"width": 375, "height": 812})
    page.set_default_timeout(95000)
    page.on("pageerror", lambda e: print(e, flush=True))
    page.on("dialog", lambda d: d.accept())

    def upload():
        page.goto(url, wait_until="networkidle")
        page.set_input_files("#image", "cache/posts/2131140144006938760-1.jpg")
        page.wait_for_selector(".step")

    upload()
    row = page.locator(".line:has(.step [data-quantity]:text-is('4'))").first
    row.locator("[data-quantity]").click()
    page.fill("#groupQty", "3")
    page.click("#confirmQty")
    page.click("#teach")
    assert not page.evaluate("localStorage.getItem('dl.learnKey')")
    page.click("#sendFix")
    page.wait_for_selector("#sendFix", state="hidden", timeout=5000)
    assert page.request.get(url + "api/stats").json()["corrections"] == 1
    upload()
    page.select_option("#language", "en")
    assert not page.locator(".learnHint").count()
    page.click("#about")
    page.click("#forget")
    page.wait_for_selector("#forget", state="hidden")
    assert page.request.get(url + "api/stats").json()["corrections"] == 0
    print("Opt-in, no personal tabletop hint, and erasure passed")
    browser.close()
