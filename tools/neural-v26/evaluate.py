"""Evaluate saved scans in shadow without using their reference to pick proposals."""

import json
import sys
from pathlib import Path

import cv2 as cv
import numpy as np

import neural_piles as neural
import vision

cv.setNumThreads(1)


def evaluate(folder):
    cards = vision.catalog()
    print("case,eligible,correct_before,correct_network,corrected,broken")
    for p in sorted(Path(folder).glob("*.json")):
        f, t, s = json.loads(p.read_text())
        if s["mode"] != "photo":
            continue
        frame = np.rot90(cv.imread(f), -s["rotation"])
        rows = s["items"]
        a = [(r, *neural.predict(x)) for r, x in neural.regions(frame, rows, cards)]
        valid = [
            (r["qty"], n, t[r["id"]]) for r, n, c in a if 1 <= t.get(r["id"], 0) <= 4
        ]
        size = sum(
            r["qty"]
            for r in rows
            if not r["excluded"] and cards[r["id"]]["kind"] != "Leader"
        )
        agree = sum(r["qty"] == n for r, n, c in a)
        changes = [(r, n) for r, n, c in a if n == r["qty"] + 1 and c >= 0.9]
        if agree < max(8, len(a) * 0.8) or size + len(changes) > 50:
            changes = []
        print(
            p.stem,
            len(valid),
            sum(q == y for q, n, y in valid),
            sum(n == y for q, n, y in valid),
            sum(n == t.get(r["id"]) for r, n in changes),
            sum(r["qty"] == t.get(r["id"]) for r, n in changes),
            sep=",",
        )


if __name__ == "__main__":
    evaluate(sys.argv[1])
