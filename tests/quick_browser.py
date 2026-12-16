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
entries = {
    code: {"name": name, "kind": "Character", "key": code, "color": "Purple"}
    for code, name in [
        (stussy, "Stussy"),
        (galdino, "Galdino"),
        (mohji, "Mohji and Cabaji"),
    ]
}
prisoner = "OP16-042"
entries[prisoner] = {
    "name": "Prisoner of Impel Down",
    "kind": "Character",
    "key": prisoner,
    "color": "Blue",
    "copyLimit": 50,
}
rows = []
for i, (code, qty) in enumerate([(stussy, 1), (stussy, 1), (galdino, 3), (mohji, 3)]):
    x = 0.07 + 0.21 * i
    rows.append(
        {
            "id": code,
            "qty": qty,
            "excluded": False,
            "verifyQuantity": True,
            "quad": [[x, 0.2], [x + 0.13, 0.2], [x + 0.13, 0.48], [x, 0.48]],
            "ticket": str(i + 1) * 32,
        }
    )
lead = "OP09-001"
entries[lead] = {"name": "Test", "kind": "Leader", "key": lead, "color": "Purple"}
rows += [
    dict(id=lead, qty=1, excluded=False),
    dict(id=prisoner, qty=40, excluded=False),
]
meta = [
    dict(
        id=str(n),
        leader_id=lead,
        deck={lead: 1, stussy: 4, galdino: 3, mohji: 3, prisoner: 40},
    )
    for n in range(3)
]
sent = []
errors = []
with sync_playwright() as pw:
    browser = pw.chromium.launch(
        executable_path=os.getenv("BROWSER_BIN") or shutil.which("chromium")
    )
    for lang, width in [("es", 375), ("en", 1120), ("ja", 390)]:
        page = browser.new_page(
            viewport={"width": width, "height": 812}, accept_downloads=True
        )
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.set_default_timeout(10000)
        page.route("**/api/catalog", lambda route: route.fulfill(json=entries))
        page.route(
            "**/api/feed",
            lambda route: route.fulfill(json={"posts": [], "prints": 3, "meta": meta}),
        )
        page.route(
            "**/api/stats",
            lambda route: route.fulfill(json={"scans": 0, "corrections": 0}),
        )
        page.route(
            "**/api/scan?*",
            lambda route: route.fulfill(
                json={"items": rows, "rotation": 0, "mode": "photo"}
            ),
        )
        page.route(
            "**/card/*",
            lambda route: route.fulfill(body=photo, content_type="image/png"),
        )
        page.route(
            "**/art/*",
            lambda route: route.fulfill(body=photo, content_type="image/png"),
        )

        def submit(route):
            sent.append(route.request.post_data_json)
            route.fulfill(json={"accepted": 3})

        page.route("**/api/learning", submit)

        page.goto(base + "static/index.html")
        page.select_option("#language", lang)
        page.set_input_files(
            "#image",
            {"name": "synthetic.png", "mimeType": "image/png", "buffer": photo},
        )
        page.wait_for_selector(".commonCount")
        assert page.locator(".commonCount").count() == 1
        assert page.locator('[data-set-total][data-index="1"]').count() == 0
        assert page.locator('[data-set-total][data-index="4"]').count() == 0
        assert page.locator('[data-set-total][data-index="5"]').count() == 0
        page.click('[data-set-total="3"][data-index="0"]')
        assert page.inner_text('[data-quantity="0"]') == "2"
        assert page.inner_text('[data-quantity="1"]') == "1"
        page.click(".commonCount")
        assert page.locator(".quickCounts").count() == 0
        with page.expect_download() as downloading:
            page.click('[data-a="download"]')
        assert f"4x{stussy}" in downloading.value.path().read_text().splitlines()
        assert not errors, errors
        print(lang, width, "OK")
        page.close()
    browser.close()
