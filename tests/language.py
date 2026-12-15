"""Regression checks for the language switch on a running, seeded instance."""

import os
import shutil
from pathlib import Path

from playwright.sync_api import sync_playwright

url = os.getenv("BASE_URL", "http://127.0.0.1:3000/")
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
    page = browser.new_page()
    page.set_default_timeout(12000)
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.on("response", lambda r: errors.append(r.url) if r.status >= 400 else None)
    page.goto(url, wait_until="networkidle")
    assert page.locator("html").get_attribute("lang") == "es"

    def switch(lang):
        page.select_option("#language", lang)
        assert page.locator("html").get_attribute("lang") == lang

    for w in (320, 375, 620, 640, 768, 1024, 1440):
        page.set_viewport_size({"width": w, "height": 820})
        for lang in ("es", "en"):
            switch(lang)
            assert page.evaluate("document.body.scrollWidth <= window.innerWidth"), (
                w,
                lang,
            )
    page.reload(wait_until="networkidle")
    assert page.locator("html").get_attribute("lang") == "en"
    assert "Upload image" in page.locator(".hero").inner_text()
    page.set_viewport_size({"width": 375, "height": 780})
    page.click("#help")
    assert "Check the counts" in page.locator("dialog").inner_text()
    page.keyboard.press("Escape")
    page.click('a[href="#torneos"]')
    page.fill("#query", "mint_wnw")
    page.select_option("#rank", label="Winner")
    page.select_option("#kind", label="Photos")
    for lang in ("es", "en"):
        switch(lang)
        assert page.locator("#query").input_value() == "mint_wnw"
        assert page.locator("#rank").input_value() == "Ganador"
        assert page.locator("#kind").evaluate("el=>el.selectedIndex") == 1
        assert page.locator(".tile").count() == 1
    page.click(".tile")
    page.click("[data-a=raw]")
    assert "50/50 cards" in page.locator("#status").inner_text()
    page.locator("#list [data-delta='-1']").nth(1).click()
    exports = []
    for lang in ("es", "en"):
        switch(lang)
        assert "49/50" in page.locator("#status").inner_text()
        with page.expect_download() as dl:
            page.click("[data-a=download]")
        exports.append(Path(dl.value.path()).read_text())
    assert exports[0] == exports[1] and exports[0].startswith("1xOP12-061")
    assert not errors, errors
    browser.close()
    print("Language checks passed")
