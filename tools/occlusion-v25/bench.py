"""Replay the exact same candidate poses through both merge functions."""

from collections import Counter
import copy
import json
import sys
from unittest.mock import patch

import cv2 as cv
import app
import instances
import base25

sys.path.insert(0, "tools/instances-v23")
from scene import scene


def counts(rows):
    c = Counter()
    for r in rows:
        if not r.get("excluded"):
            c[r["id"]] += r["qty"]
    return c


def score(got, truth):
    return [sum((truth - got).values()), sum((got - truth).values()), int(got == truth)]


def measure(image, truth):
    results = []
    original = base25.merge

    def both(rows, active, boxes, dims, width, hits, cards):
        other, other_active = copy.deepcopy((rows, active))
        original(rows, active, boxes, dims, width, hits, cards)
        instances.merge(other, other_active, boxes, dims, width, hits, cards)
        results.append((counts(rows), counts(other)))

    with (
        patch.object(instances, "recover", base25.recover),
        patch.object(base25, "merge", both),
    ):
        scan = app.read_print(image, "auto")
    actual = counts(scan["items"])
    if not results:
        return score(actual, truth) * 2 + [0]
    [(x, y)] = results
    if x != actual:
        print("Downstream changes", file=sys.stderr)
    return (
        score(x, truth)
        + score(y, truth)
        + [
            sum(
                abs(y[k] - truth[k]) > abs(x[k] - truth[k])
                for k in set(x) | set(y) | set(truth)
            )
        ]
    )


if __name__ == "__main__":
    cv.setNumThreads(1)
    data = json.load(open("tools/eu-v22/candidates.json"))
    print("scene,missing24,extra24,exact24,missing25,extra25,exact25,worse_codes")
    for i in range(-3, len(data)):
        im, truth, _ = scene(
            1174 + i if i < 0 else 2500 + i,
            65,
            True,
            None if i < 0 else data[i]["truth"],
        )
        print(i, *measure(im, truth), sep=",", flush=True)
