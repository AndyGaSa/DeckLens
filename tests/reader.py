"""Read-only browser checks for the seeded demo, comparison and zoom."""

import os
import shutil

from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
    page = browser.new_page(ignore_https_errors=True)
    page.set_default_timeout(12000)
    page.on("pageerror", lambda e: print(e))
    for width, lang in [(375, "es"), (1200, "en")]:
        page.set_viewport_size({"width": width, "height": 812})
        page.goto(os.getenv("BASE_URL", "http://127.0.0.1:3037/"))
        page.wait_for_selector("#community b")
        page.select_option("#language", lang)
        page.click(".demo")
        page.wait_for_selector(".pin")
        before = page.inner_text("#status")
        page.locator(".cardThumb").first.click()
        page.wait_for_function(
            "document.querySelector('.cardViewer [role=status]').innerText.includes('local') || document.querySelector('.bigCard img').naturalWidth>300"
        )
        print(
            width,
            page.inner_text(".cardViewer [role=status]"),
            page.locator(".bigCard img").evaluate("e=>e.naturalWidth"),
            flush=True,
        )
        page.click(".bigCard")
        assert page.locator(".magnified").count()
        page.click("#compareCard")
        assert page.locator(".comparing canvas").evaluate("e=>e.width>0")
        assert page.evaluate(
            "document.querySelector('dialog').scrollWidth<=document.querySelector('dialog').clientWidth"
        )
        page.keyboard.press("Escape")
        page.locator(".pin").first.click()
        page.wait_for_selector(".comparing")
        page.click("#fixCard")
        page.wait_for_selector("#find")
        page.keyboard.press("Escape")
        assert page.inner_text("#status") == before
        page.goto(os.getenv("BASE_URL", "http://127.0.0.1:3037/"))
    browser.close()
