"""Browser integration for the real UI on localhost, with synthetic scan responses."""

import io
import os
import shutil

from PIL import Image
from playwright.sync_api import sync_playwright

base = os.environ.get("BASE_URL", "http://127.0.0.1:3027/")
assert base == "http://127.0.0.1:3027/", "Never submit test feedback to production"
img = io.BytesIO()
Image.new("RGB", (380, 420), "#bfa47b").save(img, "PNG")
photo = img.getvalue()
stussy, galdino, mohji = "OP09-113", "OP09-089", "OP09-053"
entries = {code: {"name": name, "kind": "Character", "key": code, "color": "Purple"}
           for code, name in [(stussy,"Stussy"),(galdino,"Galdino"),(mohji,"Mohji and Cabaji")]}
prisoner = "OP16-042"
entries[prisoner] = {"name":"Prisoner of Impel Down", "kind":"Character", "key":prisoner,
                     "color":"Blue", "copyLimit":50}
rows = []
for i, (code, qty) in enumerate([(stussy, 1), (stussy, 1), (galdino, 3), (mohji, 3)]):
    x = 0.07 + 0.21 * i
    rows.append({"id": code, "qty": qty, "excluded": False, "verifyQuantity": True,
                 "quad": [[x, .2], [x+.13, .2], [x+.13, .48], [x, .48]],
                 "ticket": str(i+1) * 32})
sent = []
errors = []
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=os.getenv("BROWSER_BIN") or shutil.which("chromium"))
    for lang, width in [("es", 375), ("en", 1120)]:
        page = browser.new_page(viewport={"width": width, "height": 812}, accept_downloads=True)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.set_default_timeout(10000)
        page.route("**/api/catalog", lambda route: route.fulfill(json=entries))
        page.route("**/api/feed", lambda route: route.fulfill(json={"posts":[],"prints":3,"meta":[]}))
        page.route("**/api/stats", lambda route: route.fulfill(json={"scans":0,"corrections":0}))
        page.route("**/api/scan?*", lambda route: route.fulfill(json={"items":rows,"rotation":0,"mode":"photo"}))
        page.route("**/card/*", lambda route: route.fulfill(body=photo, content_type="image/png"))
        page.route("**/art/*", lambda route: route.fulfill(body=photo, content_type="image/png"))

        def submit(route):
            sent.append(route.request.post_data_json)
            route.fulfill(json={"accepted":3})
        page.route("**/api/learning", submit)

        page.goto(base + "static/index.html")
        page.select_option("#language", lang)
        page.set_input_files("#image", {"name":"synthetic.png","mimeType":"image/png","buffer":photo})
        page.locator(".pin").first.click()
        page.click("#fixQuantity")
        assert ("este grupo" if lang == "es" else "this group") in page.inner_text("dialog")
        assert ("toda la lista" if lang == "es" else "whole deck") + ": 2" in page.inner_text("dialog")
        assert page.locator("#qtyDown").is_disabled()
        page.click("#qtyUp")
        assert page.input_value("#groupQty") == "2"
        assert page.inner_text("#groupTotal") == "3"
        assert not page.locator("#groupQty").evaluate("(el) => el === document.activeElement")
        page.click("#qtyDown")
        assert page.input_value("#groupQty") == "1"
        page.click("#confirmQty")  # Verified baseline also contributes, if explicitly shared.
        page.click('[data-quantity="2"]')
        page.click("#qtyUp")
        assert page.input_value("#groupQty") == "4"
        assert page.locator("#qtyUp").is_disabled()
        page.fill("#groupQty", "5")
        assert page.locator("#confirmQty").is_disabled()
        page.fill("#groupQty", "4")
        page.click("#confirmQty")
        page.locator('[data-delta="1"][data-index="2"]').click()
        assert page.locator('[data-quantity="2"]').inner_text().endswith("4")
        page.click('[data-edit="3"]')
        page.locator('[data-id="' + galdino + '"]').click()
        assert page.locator("#confirm").is_disabled()
        page.keyboard.press("Escape")
        page.click('[data-quantity="3"]')
        page.click("#qtyDown")
        assert page.input_value("#groupQty") == "2"
        page.click("#confirmQty")
        assert not sent or len(sent) == 1
        with page.expect_download() as downloading:
            page.click('[data-a="download"]')
        file = downloading.value.path()
        assert file.read_text().splitlines() == [f"2x{stussy}", f"4x{galdino}", f"2x{mohji}"]
        assert page.evaluate("!localStorage.getItem('dl.learnKey')")
        page.click("#teach")
        page.click("#sendFix")
        page.wait_for_selector("#sendFix", state="hidden")
        assert sent[-1]["consent"]
        assert [(r["qty"], r["verified"]) for r in sent[-1]["corrections"]] == [(1, True), (4, True), (2, True)]
        page.click('[data-a="add"]')
        page.fill("#find", prisoner)
        page.click('[data-id="' + prisoner + '"]')
        page.fill("#qty", "7")
        page.click("#confirm")
        assert "7" in page.locator('#list .line').last.inner_text()
        with page.expect_download() as downloading:
            page.click('[data-a="download"]')
        assert f"7x{prisoner}" in downloading.value.path().read_text().splitlines()
        page.close()
    assert len(sent) == 2 and not errors, errors
    browser.close()
    print("Mobile ES and desktop EN: group vs total, edits, TXT, opt-in and verified labels")
