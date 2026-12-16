"""Use a deliberately skewed card and real crop search on an isolated local server."""

import shutil
import cv2 as cv
import numpy as np
from playwright.sync_api import sync_playwright

face = cv.imread("cache/cards/EB01-002.jpg")
q = np.float32([[223, 42], [462, 131], [365, 477], [98, 374]])
im = cv.warpPerspective(
    face,
    cv.getPerspectiveTransform(
        np.float32(
            [
                [0, 0],
                [face.shape[1], 0],
                [face.shape[1], face.shape[0]],
                [0, face.shape[0]],
            ]
        ),
        q,
    ),
    (600, 520),
)
data = cv.imencode(".png", im)[1].tobytes()
with sync_playwright() as pw:
    browser = pw.chromium.launch(executable_path=shutil.which("chromium"))
    for width in [390, 1280]:
        page = browser.new_page(
            viewport={"width": width, "height": 820}, has_touch=True
        )
        page.set_default_timeout(12000)
        page.route(
            "**/api/feed",
            lambda r: r.fulfill(json={"posts": [], "prints": 1, "meta": []}),
        )
        page.route(
            "**/api/scan?*",
            lambda r: r.fulfill(json={"items": [], "rotation": 0, "mode": "photo"}),
        )
        page.goto("http://127.0.0.1:3041/")
        page.wait_for_selector("[data-a=upload]")
        page.set_input_files(
            "#image", dict(name="table.png", mimeType="image/png", buffer=data)
        )
        page.click('[data-a="pick-front"]')
        box = page.locator("#pickFront").bounding_box()

        def screen(x, y):
            return box["x"] + x * box["width"] / 600, box["y"] + y * box["height"] / 520

        client = page.context.new_cdp_session(page)
        for (u, v), target in zip([(-1, -1), (1, -1), (1, 1), (-1, 1)], q):
            start = screen(300 + 93.6 * u, 260 + 131.04 * v)
            end = screen(*target.tolist())
            if width > 500:
                page.mouse.move(*start)
                page.mouse.down()
                page.mouse.move(*end, steps=6)
                page.mouse.up()
            else:
                for kind, coords in [
                    ("touchStart", start),
                    ("touchMove", end),
                    ("touchEnd", None),
                ]:
                    client.send(
                        "Input.dispatchTouchEvent",
                        dict(
                            type=kind,
                            touchPoints=[dict(x=coords[0], y=coords[1])]
                            if coords
                            else [],
                        ),
                    )
        with page.expect_response("**/api/card-crop") as resp:
            page.click("#pickGo")
        assert resp.value.json()["choices"][0] == "EB01-002", resp.value.json()
        page.click('#results [data-id="EB01-002"]')
        page.fill("#qty", "2")
        page.click("#confirm")
        page.wait_for_selector(".pinLabel")
        assert "2×" in page.inner_text(".pinLabel")
        print(width, "OK")
        page.close()
    browser.close()
