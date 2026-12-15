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
        page.set_input_files("#image", "cache/posts/2132490803960504468-0.jpg")
        page.wait_for_selector(".step")

    upload()
    row = page.locator(".line:has(.step b:text-is('4'))").first
    row.locator('[data-delta="-1"]').click()
    page.click("#teach")
    assert not page.evaluate("localStorage.getItem('dl.learnKey')")
    page.click("#sendFix")
    page.wait_for_selector("#sendFix", state="hidden", timeout=5000)
    upload()
    page.select_option("#language", "en")
    hint = page.locator(".learnHint").first
    assert "Your correction" in hint.inner_text()
    hint.click()
    page.click("#applyHint")
    assert page.input_value("#qty") == "3"
    page.click("#confirm")
    page.click("#about")
    page.click("#forget")
    page.wait_for_selector("#forget", state="hidden")
    upload()
    assert not page.locator(".learnHint").count()
    print("Opt-in, personal suggestion, confirmation, erasure passed")
    browser.close()
