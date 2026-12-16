"""Validate optional suggestions in both languages, without submitting user data."""

import shutil

from playwright.sync_api import sync_playwright

base = "http://127.0.0.1:3041/"
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
    for lang, width in [("es", 375), ("en", 1120)]:
        page = browser.new_page(viewport={"width": width, "height": 812})
        errors = []
        page.on("pageerror", lambda e, errors=errors: errors.append(str(e)))
        page.set_default_timeout(5000)
        page.route(
            "**/api/feed",
            lambda r: r.fulfill(json={"posts": [], "prints": 3, "meta": []}),
        )
        page.route(
            "**/api/scan?*",
            lambda r: r.fulfill(
                json={
                    "items": [
                        {
                            "id": "OP09-089",
                            "key": "OP09-089",
                            "qty": 1,
                            "excluded": False,
                            "review": False,
                        }
                    ],
                    "rotation": 0,
                    "mode": "photo",
                    "missingFronts": [
                        {
                            "id": "OP09-056",
                            "quad": [[0.1, 0.1], [0.9, 0.1], [0.9, 0.9], [0.1, 0.9]],
                            "ticket": "b" * 32,
                            "qty": 1,
                            "verifyQuantity": True,
                        }
                    ],
                }
            ),
        )
        with page.expect_response("**/api/catalog") as catalog:
            page.goto(base + "static/index.html")
        assert catalog.value.json()["EB01-001"]
        page.wait_for_selector("#image", state="attached")
        page.select_option("#language", lang)
        page.set_input_files("#image", "cache/cards/EB01-001.jpg")
        page.wait_for_selector("#canvas canvas")
        original = page.inner_text("#list")
        sent = []

        def consent(route, *, sent=sent):
            sent.append(route.request.post_data_json)
            route.fulfill(json={"accepted": 1})

        page.route("**/api/learning", consent)
        assert "OP09-056" not in original
        page.click('[data-a="rotate"]')
        page.click("#missingFronts .smallbtn")
        page.keyboard.press("Escape")
        assert page.inner_text("#list") == original
        page.click("#missingFronts .smallbtn")
        assert page.input_value("#qty") == ""
        page.click('#results [data-id="OP09-056"]')
        assert page.is_disabled("#confirm")
        page.fill("#qty", "2")
        if lang == "es":
            page.check("#verifiedFront")
        page.click("#confirm")
        assert "OP09-056" in page.inner_text("#list")
        assert not page.locator("#missingFronts button").count()
        changes = []

        def collect(route, *, changes=changes):
            changes.append(route.request.post_data_json)
            route.continue_()

        page.route("**/api/activity/edits", collect)
        with page.expect_download() as dl:
            page.click('[data-a="download"]')
        assert "2xOP09-056" in dl.value.path().read_text()
        page.click('[data-a="save"]')
        assert changes == [
            {"mode": "photo", "added": 1, "removed": 0, "raised": 0, "lowered": 0}
        ], changes
        assert not sent
        if lang == "es":
            page.click("#teach")
            assert not sent
            page.click("#sendFix")
            page.wait_for_selector("#sendFix", state="hidden")
            assert sent == [
                {
                    "consent": True,
                    "corrections": [
                        {
                            "ticket": "b" * 32,
                            "code": "OP09-056",
                            "qty": 2,
                            "verified": True,
                        }
                    ],
                }
            ]
        else:
            assert not page.locator("#teach").count()
        assert not errors, errors
        print(lang, width, "OK")
        page.close()
    browser.close()
