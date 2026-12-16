"""Local synthetic orientation and leader smoke tests using official PNGs."""

import sys
from pathlib import Path

import cv2 as cv
import numpy as np

import app
import vision

for i, k in enumerate(["OP10-003_p2", "OP14-001_p1", "OP14-020", "EB05-010"]):
    im = np.full((970, 1320, 3), 45, np.uint8)
    tile = cv.resize(cv.imread(str(Path(sys.argv[1]) / (k + ".png"))), (180, 252))
    im[72:324, 65:245] = tile
    im = cv.warpAffine(im, cv.getRotationMatrix2D((155, 198), 13, 1), (1320, 970))
    colors = vision.catalog()[k.split("_")[0]]["color"].split()
    cards = [
        r["key"]
        for r in vision.catalog().values()
        if r["kind"] == "Character"
        and r["color"] in colors
        and (vision.CARDS / (r["key"] + ".jpg")).exists()
    ]
    for j, card in enumerate(cards[20:32]):
        x = 290 + (j % 4) * 249
        y = 45 + j // 4 * 290
        a = cv.resize(cv.imread(str(vision.CARDS / (card + ".jpg"))), (155, 217))
        for d in range(3, -1, -1):
            u = x + d * (26 if i == 2 else -18)
            im[y : y + 217, u : u + 155] = a
    if i == 1:
        cv.line(im, (300, 550), (1000, 700), (250, 250, 250), 25)
    im = cv.imdecode(cv.imencode(".jpg", im, [cv.IMWRITE_JPEG_QUALITY, 75])[1], 1)
    result = app.read_print(im, "auto")
    leaders = [
        r["id"]
        for r in result["items"]
        if not r["excluded"] and vision.catalog()[r["id"]]["kind"] == "Leader"
    ]
    print(k, result["mode"], leaders, flush=True)
    assert leaders == [k.split("_")[0]] and result["mode"] == "photo"
