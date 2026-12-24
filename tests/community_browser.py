"""Public sharing end to end using a disposable gallery and synthetic X scan."""

import os
import shutil
import tempfile
import threading
from contextlib import ExitStack
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from playwright.sync_api import sync_playwright
import uvicorn

import app
import community
from test_community import build, CARDS, PID

BASE = "http://127.0.0.1:3028"
url = "https://x.com/Fixture/status/" + PID
scan = build()
scan["post"]["photos"] = scan["post"]["photos"][:1]
catalog = {code:{**d,"name":code,"key":code,"color":"Blue","cost":"3"} for code,d in CARDS.items()}

with tempfile.TemporaryDirectory() as folder, ExitStack() as stack:
    root = Path(folder)
    Image.new("RGB",(300,420),"navy").save(root / (PID + "-0.jpg"))
    for target, name, value in [
        (community,"DB",root/"public.sqlite"), (app.learning,"DB",root/"learning.sqlite"),
        (app.metrics,"DB",root/"activity.sqlite"), (app.idle_training,"DB",root/"idle.sqlite"),
        (app.src,"POSTS",root), (app.v,"catalog",lambda:catalog),
        (app.v,"library",lambda:(None, [])),
        (app,"post",lambda link:scan["post"]),
        (app,"scan_public_photo",lambda path:{k:scan[k] for k in ("items","rotation","mode")}),
    ]:
        stack.enter_context(patch.object(target,name,value))
    server = uvicorn.Server(uvicorn.Config(app.app, host="127.0.0.1", port=3028, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    try:
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=os.getenv("BROWSER_BIN") or shutil.which("chromium"))
            assert server.started
            page = browser.new_page(viewport={"width":375,"height":812})
            page.goto(BASE)
            page.click('[data-a="link"]')
            page.fill("#url", url)
            page.uncheck("#sharePublic")
            page.get_by_role("button", name="Solo analizar").click()
            page.wait_for_selector("#list .line")
            page.set_viewport_size({"width":1440,"height":920})
            assert page.locator('.scan-sources [data-a="upload"]').is_visible()
            page.click('.scan-sources [data-a="link"]')
            page.fill("#url", url)
            page.uncheck("#sharePublic")
            page.click("#analyzePost")
            page.wait_for_selector("#list .line")
            page.set_viewport_size({"width":375,"height":812})
            page.click('[data-a="new-scan"]')
            assert page.locator("#newImage").is_visible()
            link = page.locator("#newLink")
            assert link.evaluate("""button => {
                const style = getComputedStyle(button);
                const dialog = button.closest("dialog");
                return style.color === getComputedStyle(dialog).color &&
                    dialog.scrollWidth <= dialog.clientWidth;
            }""")
            link.click()
            assert page.locator("#url").is_visible()
            second = "https://twitter.com/Fixture/status/2134948646349381723"
            page.fill("#url", second)
            page.uncheck("#sharePublic")
            with page.expect_response(BASE + "/api/read") as response:
                page.click("#analyzePost")
            assert response.value.request.post_data_json == {"url": second, "share_public": False}
            page.wait_for_selector("#list .line")
            assert not page.request.get(BASE+"/api/feed").json()["posts"]
            with page.expect_download():
                page.click('[data-a="download"]')
            page.wait_for_function("document.querySelector('#toast').innerText.length > 0")
            page.goto(BASE+"/#estadisticas")
            page.get_by_role("heading",name="Dónde se atascan").wait_for()
            day = page.request.get(BASE+"/api/activity").json()["days"][-1]
            assert all(day[k] >= 1 for k in ("opens","attempts","results","exports","partial"))
            assert day["scans"] == 3 and day["shared"] == 0
            other = browser.new_page()
            other.goto(BASE)
            other.click('[data-a="link"]')
            other.fill("#url", url + "?s=20")
            assert other.is_checked("#sharePublic")
            other.get_by_role("button", name="Analizar y compartir").click()
            other.wait_for_selector("#list .line")
            other.wait_for_function("document.querySelector('#toast').innerText.includes('añadido')")
            assert "automáticamente" in other.locator("#publicReview").inner_text()
            assert not other.locator("#publicReview button").count()
            watching = browser.new_page()
            watching.goto(BASE+"/#torneos")
            watching.locator("#gallery .tile").first.click()
            watching.wait_for_selector("#list .line")
            assert "52/50" in watching.locator("#status").inner_text()
            other.locator("[data-quantity]").first.click()
            other.click("#qtyDown")
            other.click("#qtyDown")
            other.click("#confirmQty")
            other.wait_for_function("document.querySelector('#publicReview').innerText.includes('guardada para todos')")
            saved = other.request.get(BASE+"/api/feed").json()["posts"][0]["manual"]
            assert saved["version"] == 1
            watching.wait_for_function("document.querySelector('#status').innerText.includes('50/50')",timeout=12000)
            watching.close()
            other.locator("[data-quantity]").first.click()
            other.click("#qtyDown")
            other.click("#confirmQty")
            assert "se publicarán al tener" in other.locator("#publicReview").inner_text()
            assert other.request.get(BASE+"/api/feed").json()["posts"][0]["manual"] == saved
            other.goto(BASE+"/#torneos")
            other.wait_for_selector("#gallery .tile")
            assert other.locator("#gallery .tile").count() == 1
            viewer = browser.new_page()
            viewer.goto(BASE+"/#torneos")
            viewer.wait_for_selector("#gallery .tile")
            assert "Revisión manual de la comunidad" in viewer.locator("#gallery .tile").inner_text()
            viewer.locator("#gallery .tile").click()
            viewer.wait_for_selector("#list .line")
            assert viewer.locator(f'a[href="{url}"]').count() == 1
            assert "50/50" in viewer.locator("#status").inner_text()
            assert "Solo quien" in viewer.locator("#publicReview").inner_text()
            viewer.get_by_role("button",name="Lectura automática",exact=True).click()
            assert "52/50" in viewer.locator("#status").inner_text()
            viewer.get_by_role("button",name="Revisión manual",exact=True).click()
            assert "50/50" in viewer.locator("#status").inner_text()
            direct = browser.new_page()
            direct.goto(BASE)
            direct.click('[data-a="link"]')
            direct.fill("#url", url)
            direct.uncheck("#sharePublic")
            direct.get_by_role("button", name="Solo analizar").click()
            direct.get_by_role("button", name="Revisión manual", exact=True).wait_for()
            assert "50/50" in direct.locator("#status").inner_text()
            assert viewer.request.post(BASE+"/api/read", data={"url":url,"share_public":True}).json()["shared"]["status"] == "existing"
            assert len(viewer.request.get(BASE+"/api/feed").json()["posts"]) == 1
            # The original owner can select Scan only too; those edits must
            # never reach the shared deck, even if the resulting list is valid.
            other.goto(BASE)
            other.click('[data-a="link"]')
            other.fill("#url", url)
            other.uncheck("#sharePublic")
            other.get_by_role("button", name="Solo analizar").click()
            other.get_by_role("button", name="Revisión manual", exact=True).wait_for()
            assert not other.locator("#publicReview").inner_text()
            for group, arrow in [(1,"#qtyDown"), (0,"#qtyUp")]:
                other.locator("[data-quantity]").nth(group).click()
                other.click(arrow)
                other.click("#confirmQty")
            assert "50/50" in other.locator("#status").inner_text()
            assert other.request.get(BASE+"/api/feed").json()["posts"][0]["manual"] == saved
            browser.close()
        print("Shared valid edits autosave; partial and scan-only edits stay private; second visitor sees review and original")
    finally:
        server.should_exit=True
        thread.join(timeout=5)
