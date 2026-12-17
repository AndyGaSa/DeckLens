"""Neural verification of partially visible card faces after geometric alignment."""

from functools import lru_cache
from pathlib import Path
import cv2 as cv
import numpy as np


@lru_cache(maxsize=48)
def reference(key):
    import vision
    from catalog_sync import ROOT

    path = vision.CARDS / (key + ".jpg")
    if not path.exists():
        path = ROOT / (key + ".jpg")
    im = cv.imread(str(path), 0) if path.exists() else None
    if im is not None:
        return cv.resize(im, (144, 200), interpolation=cv.INTER_AREA)


def evidence(gray, key, q):
    ref = reference(key)
    if ref is None:
        return None
    target = np.float32([[5, 5], [149, 5], [149, 205], [5, 205]])
    tile = cv.warpPerspective(
        gray, cv.getPerspectiveTransform(np.float32(q), target), (154, 210)
    )
    scores = []
    for y in range(10, 166, 26):
        for x in range(10, 119, 27):
            patch = ref[y : y + 23, x : x + 23]
            if patch.std() < 10:
                scores.append(0.0)
            else:
                scores.append(
                    float(
                        cv.matchTemplate(
                            tile[y : y + 33, x : x + 33], patch, cv.TM_CCOEFF_NORMED
                        ).max()
                    )
                )
    return np.float32(sorted(scores, reverse=True)[:12])


@lru_cache(maxsize=1)
def weights():
    with np.load(Path(__file__).with_name("pose27.npz"), allow_pickle=False) as f:
        return [f[f"arr_{i}"] for i in range(4)]


def score(x):
    w, b, v, c = weights()
    return 1 / (1 + np.exp(-(np.tanh((x - 0.5) * 5 @ w + b) @ v + c[0])))
