"""Physical stack vs separate copy. Run on a disposable local DB only."""

import shutil
import sys

from playwright.sync_api import sync_playwright

base = "http://127.0.0.1:3051/"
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
    page.wait_for_selector("[data-quantity]")
    for button in page.locator("[data-quantity]").all():
        if button.inner_text() == "4":
            continue
        button.click()
        if page.locator("#separateCopy").count() and page.is_enabled("#qtyUp"):
            break
        page.keyboard.press("Escape")
    else:
        raise AssertionError("No verifiable stack")
    assert page.is_visible("#quantityContext canvas")
    page.click("#qtyUp")
    page.check("#separateCopy")
    page.click("#confirmQty")
    assert not page.locator("#teach").count()
    with page.expect_request("**/api/activity/edits") as report:
        page.click('[data-a="download"]')
    body = report.value.post_data_json
    assert body["separate"] == body["raised"] == 1 and body["mode"] == "photo", body
    button.click()
    assert page.is_checked("#separateCopy")
    page.uncheck("#separateCopy")
    page.click("#confirmQty")
    page.click("#teach")
    assert not any("/api/learning" in r for r in requests)
    page.click("#sendFix")
    page.wait_for_selector("#sendFix", state="hidden",timeout=5000)
    assert page.request.get(base+"api/stats").json()["corrections"] == 1
    page.on("dialog", lambda d: d.accept())
    page.click("#about")
    page.click("#forget")
    page.wait_for_selector("#forget",state="hidden")
    assert page.request.get(base+"api/stats").json()["corrections"] == 0
    assert not errors, errors
    page.goto(base+"static/index.html#estadisticas")
    page.get_by_text("Conteo de pilas físicas",exact=True).wait_for(timeout=5000)
    page.get_by_text("Detectadas → finales",exact=True).first.wait_for(timeout=5000)
    assert not errors, errors
    print("Physical correction, separate copy, voluntary sharing and erasure OK")
    browser.close()
