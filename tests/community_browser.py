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
            assert not page.request.get(BASE+"/api/feed").json()["posts"]
            other = browser.new_page()
            other.goto(BASE)
            other.click('[data-a="link"]')
            other.fill("#url", url + "?s=20")
            assert other.is_checked("#sharePublic")
            other.get_by_role("button", name="Analizar y compartir").click()
            other.wait_for_selector("#list .line")
            other.wait_for_function("document.querySelector('#toast').innerText.includes('añadido')")
            other.goto(BASE+"/#torneos")
            other.wait_for_selector("#gallery .tile")
            assert other.locator("#gallery .tile").count() == 1
            viewer = browser.new_page()
            viewer.goto(BASE+"/#torneos")
            viewer.wait_for_selector("#gallery .tile")
            assert "sin verificar" in viewer.locator("#gallery .tile").inner_text()
            viewer.locator("#gallery .tile").click()
            viewer.wait_for_selector("#list .line")
            assert viewer.locator(f'a[href="{url}"]').count() == 1
            assert viewer.request.post(BASE+"/api/read", data={"url":url,"share_public":True}).json()["shared"]["status"] == "existing"
            assert len(viewer.request.get(BASE+"/api/feed").json()["posts"]) == 1
            browser.close()
        print("Scan only, public import, separate browser, single copy, canonical link")
    finally:
        server.should_exit=True
        thread.join(timeout=5)
