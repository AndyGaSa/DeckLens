"""Run against the local server with the sample posts cached."""

import io
import os
import shutil
from pathlib import Path

from PIL import Image
from playwright.sync_api import sync_playwright

url = os.getenv("BASE_URL", "http://127.0.0.1:3000/")
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
    page = browser.new_page(viewport={"width": 1360, "height": 920})
    page.set_default_timeout(105000)
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.on(
        "response", lambda r: print("bad", r.status, r.url) if r.status >= 400 else None
    )
    page.goto(url, wait_until="networkidle")

    def act(a):
        page.locator("[data-a=" + a + "]").first.click()

    def info():
        page.locator("#list .line").first.wait_for()
        print(
            page.locator("#name").inner_text(),
            page.locator("#status").inner_text(),
            flush=True,
        )
        assert page.evaluate("document.body.scrollWidth <= window.innerWidth")

    page.locator(".tile").nth(1).click()
    info()
    act("raw")
    info()
    page.wait_for_timeout(300)
    page.screenshot(path="/tmp/editor.jpg")
    page.locator("[data-edit]").first.click()
    page.fill("#find", "OP01-001")
    page.locator('[data-id="OP01-001"]').click()
    page.click("#confirm")
    assert page.locator("#list").inner_text().find("OP01-001") >= 0
    act("transcribed")
    act("save")
    page.click('a[href="#guardados"]')
    page.locator(".tile").first.click()
    info()
    page.click('a[href="#torneos"]')
    page.locator('[data-tab="GumGum"]').click()
    assert page.locator(".tile").count() > 0
    page.locator(".tile").first.click()
    info()
    page.click('a[href="#inicio"]')
    page.set_input_files("#image", "cache/posts/2132197313728897033-0.jpg")
    info()
    with page.expect_download() as download:
        act("download")
    body = Path(download.value.path()).read_text()
    assert (
        body.startswith("1xOP09-042")
        and sum(int(row.split("x")[0]) for row in body.splitlines()) == 51
    )
    page.set_viewport_size({"width": 375, "height": 750})
    info()
    page.locator("#list .line:not(.excluded)").filter(
        has_text="OP09-042"
    ).first.locator('[data-a="exclude"]').click()
    assert "50/50" in page.locator("#status").inner_text()
    assert "0 líder" in page.locator("#status").inner_text()
    with page.expect_download() as partial:
        act("download")
    assert partial.value.suggested_filename.endswith("-parcial.txt")
    assert "OP09-042" not in Path(partial.value.path()).read_text()
    page.click('a[href="#inicio"]')
    act("link")
    page.fill("#url", "https://x.com/bangla__boi/status/2132033706021781812?s=46")
    page.click("dialog form button")
    info()
    with page.expect_download() as download:
        act("download")
    body = Path(download.value.path()).read_text()
    print(body)
    assert "6xOP18-093" in body and body.startswith("1xOP18-060")
    # Two distinct builds in one X post, including an explicit photo URL.
    page.click('a[href="#inicio"]')
    act("link")
    page.fill("#url", "https://x.com/sstorm_tcg/status/2132503403301405050/photo/1")
    page.click("dialog form button")
    info()
    assert page.locator("[data-build]").count() == 2
    for variant, code, other in [
        ("A", "4xEB02-035", "OP13-027"),
        ("B", "3xOP13-027", "EB02-035"),
    ]:
        page.locator("[data-build]").filter(has_text="Mazo " + variant).click()
        assert "50/50" in page.locator("#status").inner_text()
        assert "on" in page.locator("[data-a=raw]").get_attribute("class").split()
        with page.expect_download() as download:
            act("download")
        payload = Path(download.value.path()).read_text()
        assert (
            payload.startswith("1xOP18-021")
            and code in payload
            and other not in payload
        )
        assert download.value.suggested_filename.endswith("-" + variant + ".txt")
        if variant == "A":
            page.locator("#list [data-delta='-1']").nth(1).click()
            assert "49/50" in page.locator("#status").inner_text()
        else:
            page.screenshot(path="/tmp/variants.jpg")
    page.locator("[data-build]").filter(has_text="Mazo A").click()
    assert "49/50" in page.locator("#status").inner_text()
    page.click('a[href="#torneos"]')
    page.locator('[data-tab="X"]').click()
    page.fill("#query", "sstorm")
    assert page.locator(".tile").count() == 2
    page.fill("#query", "ittyan")
    page.locator(".tile").first.click()
    act("raw")
    assert "50/50" in page.locator("#status").inner_text()
    page.goto(url.split("#")[0] + "#mazo/2131926476916236532-2")
    page.wait_for_function(
        "document.querySelector('#name')?.textContent.includes('Jinbe')"
    )
    act("raw")
    info()
    assert "50/50" in page.locator("#status").inner_text()
    assert "OP14-046" in page.locator("#list").inner_text()
    # A small blank shot should produce a resolution warning, with a
    # working route to the source-post importer and an explicitly partial TXT.
    sample = io.BytesIO()
    Image.new("RGB", (640, 480), "white").save(sample, format="JPEG")
    page.set_input_files(
        "#image",
        {"name": "blank.jpg", "mimeType": "image/jpeg", "buffer": sample.getvalue()},
    )
    page.locator("#resolution.low").wait_for()
    assert "640 × 480 px" in page.locator("#resolution").inner_text()
    assert page.locator("#list .line").count() == 0
    assert page.evaluate("document.body.scrollWidth <= window.innerWidth")
    with page.expect_download() as dl:
        act("download")
    assert dl.value.suggested_filename.endswith("-parcial.txt")
    page.locator("#resolution [data-a=link]").click()
    page.locator("dialog #url").wait_for()
    assert not errors, errors
    browser.close()
    print("Browser checks passed")
