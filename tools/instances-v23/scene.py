"""Generate known counts from catalog images without embedding any target deck."""

import random
from collections import Counter

import cv2 as cv
import numpy as np

import vision


def scene(seed, quality=85, hard=False, deck=None):
    rng = random.Random(seed)
    color = rng.choice(["Red", "Green", "Purple", "Yellow", "Blue", "Black"])
    cards = vision.catalog()

    def choose(leader):
        return sorted(
            k
            for k, r in cards.items()
            if color == r["color"]
            and (r["kind"] == "Leader") == leader
            and (vision.CARDS / (k + ".jpg")).exists()
        )

    leader = rng.choice(choose(True))
    ids = rng.sample(choose(False), 15)
    amounts = [4] * 8 + [3] * 5 + [2, 1]
    rng.shuffle(amounts)
    flat = [k for k, n in zip(ids, amounts) for _ in range(n)] + [leader]
    if deck is not None:
        flat = list(Counter(deck).elements())
        rng.shuffle(flat)
    assert len(flat) == 51
    img = np.random.default_rng(seed).integers(45, 76, (1280, 1680, 3), dtype=np.uint8)
    anchors = []
    for i, k in enumerate(flat):
        row, col = divmod(i, 9)
        x, y = (
            155 + col * 170 + rng.randint(-28, 28),
            139 + row * 200 + rng.randint(-26, 26),
        )
        if hard:
            x, y = (
                190 + col * 149 + rng.randint(-51, 51),
                165 + row * 169 + rng.randint(-42, 42),
            )
        angle = rng.choice(
            [rng.uniform(-8, 8), rng.uniform(-165, 165), rng.uniform(78, 100)]
        )
        tile = cv.resize(
            cv.imread(str(vision.CARDS / (k + ".jpg"))),
            (160, 224),
            interpolation=cv.INTER_AREA,
        )
        mat = cv.getRotationMatrix2D((80, 112), angle, 1)
        mat[:, 2] += [x - 80, y - 112]
        q = cv.transform(np.float32([[[0, 0], [160, 0], [160, 224], [0, 224]]]), mat)[0]
        anchors.append((k, q))
        cv.warpAffine(
            tile, mat, img.shape[1::-1], dst=img, borderMode=cv.BORDER_TRANSPARENT
        )
    if hard:
        layer = img.copy()
        cv.line(layer, (70, 750), (1550, 250), (255, 255, 255), 30)
        img = cv.addWeighted(img, 0.55, layer, 0.45, 0)
        img = cv.GaussianBlur(img, (3, 3), 0.65)
    return (
        cv.imdecode(cv.imencode(".jpg", img, [1, quality])[1], 1),
        Counter(flat),
        anchors,
    )
