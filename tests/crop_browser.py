"""Local end-to-end search with the real index. Mock only initial deck and feed."""
import shutil
from playwright.sync_api import sync_playwright

base = "http://127.0.0.1:3041/"
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
    for lang, width in [("es", 375), ("en", 1120), ("ja",390)]:
        page = browser.new_page(viewport={"width": width, "height": 812})
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.set_default_timeout(20000)
        page.route("**/api/feed", lambda r: r.fulfill(json={"posts":[],"prints":3,"meta":[]}))
        page.route("**/api/scan?*", lambda r: r.fulfill(json={"items":[dict(
            id="OP09-089",key="OP09-089",qty=1,excluded=False,review=False)],
            "rotation":0,"mode":"photo"}))
        with page.expect_response("**/api/catalog") as catalog:
            page.goto(base + "static/index.html")
        assert catalog.value.json()["EB01-001"]
        page.wait_for_selector("#image",state="attached")
        page.select_option("#language", lang)
        page.set_input_files("#image", "cache/cards/EB01-001.jpg")
        page.wait_for_selector("#canvas canvas")
        original = page.inner_text("#list")
        for attempt in range(2):
            page.click("[data-a=pick-front]")
            assert {"es":"Arrastra","en":"Drag","ja":"四隅"}[lang] in page.inner_text("#pickStep")
            front=page.locator("#pickFront")
            box=front.bounding_box()
            for u,v in [(0,0),(1,0),(1,1),(0,1)]:
                x,y=box["x"]+box["width"]*(.01+.98*u),box["y"]+box["height"]*(.01+.98*v)
                page.mouse.move(x,y)
                page.mouse.down()
                page.mouse.move(x+(1-2*u)*7,y+(1-2*v)*8,steps=4)
                page.mouse.up()
            page.click("#pickReset")
            if not attempt:
                page.route("**/api/card-crop", lambda r: (page.keyboard.press("Escape"), r.continue_()), times=1)
            with page.expect_response("**/api/card-crop") as resp:
                page.click("#pickGo")
            assert resp.value.json()["choices"][0] == "EB01-001"
            assert page.inner_text("#list") == original
            if not attempt:
                assert not page.locator("dialog").is_visible()
        assert page.is_disabled("#confirm")
        page.click('#results [data-id="EB01-001"]')
        page.click("#confirm")
        assert "EB01-001" in page.inner_text("#list")
        page.wait_for_selector(".pin.marked + .pinLabel")
        assert "1×" in page.inner_text(".pinLabel") and "EB01-001" in page.inner_text(".pinLabel")
        assert not errors, errors
        print(lang, width, "OK")
        page.close()
    browser.close()
