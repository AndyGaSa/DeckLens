"""Small neural detector for repeated left strips on rectified physical stacks."""

from collections import Counter

import cv2 as cv
import numpy as np

from stack_review import PLANE


def features(tile):
    curves = []
    for x, y, w, h in (
        (8, 11, 22, 25),
        (4, 57, 15, 51),
        (4, 116, 15, 55),
        (4, 182, 15, 46),
        (2, 250, 22, 36),
    ):
        ref = tile[y + 32 : y + 32 + h, 200 + x : 200 + x + w]
        region = tile[y + 4 : y + 60 + h, x : 200 + x + w]
        scores = cv.matchTemplate(region, ref, cv.TM_CCOEFF_NORMED)
        curves.append(scores.max(0)[::-1] if ref.std() > 9 else np.zeros(201))
    curves = np.float32(curves)
    # Allow perspective residuals between the cost, spine and footer.
    wide = cv.dilate(curves, np.ones((1, 9), np.uint8))
    strength = 0.45 * curves[0] + 0.55 * wide[1:].mean(0)
    strength[:19] = strength[179:] = -1
    out = []
    for _ in range(3):
        i = int(strength.argmax())
        out.extend([i / 170, strength[i], *wide[:, i]])
        strength[max(0, i - 16) : i + 17] = -1
    return np.float32(out)


def regions(frame, items, cards):
    rows = [r for r in items if not r.get("excluded")]
    ids = Counter(r["id"] for r in rows)
    gray = cv.cvtColor(frame, cv.COLOR_BGR2GRAY)
    for r in rows:
        k = r["id"]
        if (
            ids[k] != 1
            or cards[k]["kind"] == "Leader"
            or not r.get("quad")
            or r.get("matches", 0) < 8
            or r.get("die")
            or "derecha" in r.get("reason", "")
        ):
            continue
        q = np.float32(r["quad"]) * np.float32(frame.shape[1::-1])
        edge = q[1] - q[0]
        if edge[0] < 75 or abs(edge[1]) > 0.25 * edge[0] or not cv.isContourConvex(q):
            continue
        tile = cv.warpPerspective(
            gray, cv.getPerspectiveTransform(q, PLANE), (235, 355)
        )
        yield r, features(tile)


from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def weights():
    with np.load(Path(__file__).with_name("piles26.npz"), allow_pickle=False) as data:
        return [data[f"arr_{i}"] for i in range(6)]


def predict(x):
    m, s, w, b, v, c = weights()
    h = np.tanh(np.einsum("ij,ijk->ik", (x - m) / s, w) + b)
    z = np.einsum("ij,ijk->ik", h, v) + c
    p = np.exp(z - z.max(1, keepdims=True))
    probs = p / p.sum(1, keepdims=True)
    label = probs.mean(0).argmax()
    return int(label + 1), float(probs[:, label].min())
