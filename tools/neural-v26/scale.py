"""Reproduce the 4096 px paired test from the project root."""

from collections import Counter
import copy
import sys
import time
from unittest.mock import patch

import cv2 as cv
import numpy as np
import app
import instances
import vision

sys.path.insert(0, "tools/instances-v23")
from scene import scene


def source(seed):
    image, truth, _ = scene(seed, 65, True)
    image = cv.resize(image, (4096, 3121), interpolation=cv.INTER_CUBIC)
    return cv.imencode(".jpg", image, [1, 86])[1], truth


def count(rows):
    c = Counter()
    for r in rows:
        if not r["excluded"]:
            c[r["id"]] += r["qty"]
    return c


if __name__ == "__main__":
    cv.setNumThreads(1)
    for seed in [1173, 2601, 2602, 2603]:
        raw, t = source(seed)
        im = cv.imdecode(raw, 1)
        with patch.object(instances, "rescue"):
            s = app.read_print(im, "auto")
        frame = np.rot90(im, -s["rotation"])
        for remove in [0, 2]:
            dropped = sorted(k for k, n in t.items() if n == 4)[:remove]
            rows = [r for r in copy.deepcopy(s["items"]) if r["id"] not in dropped]
            a = count(rows)
            start = time.monotonic()
            instances.rescue(frame, rows, vision.catalog())
            b = count(rows)
            print(
                seed,
                remove,
                sum((t - a).values()),
                sum((a - t).values()),
                sum((t - b).values()),
                sum((b - t).values()),
                round(time.monotonic() - start, 2),
                sep=",",
                flush=True,
            )
