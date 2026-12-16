"""Known photos, leave one detected face out. No pixel or catalog changes."""

import json
from pathlib import Path
from time import perf_counter

import cv2 as cv
import numpy as np

import vision
from examples import examples
from missing_front import search


def run(root):
    stats = {"photos": 0, "controls": 0, "trials": 0, "recovered": 0, "unexpected": 0}
    times = []
    for ex in examples():
        scan = json.loads((root / (ex["scan_key"] + ".json")).read_text())
        if scan["mode"] != "photo":
            continue
        photo = cv.imread(str(root / "posts" / f"{ex['id']}-{ex['index']}.jpg"))
        stats["photos"] += 1
        stats["controls"] += len(search(photo, scan, vision.catalog()))
        for row in scan["items"]:
            if (
                not row.get("quad")
                or row.get("excluded")
                or row["id"] not in ex["deck"]
            ):
                continue
            other = [r for r in scan["items"] if r is not row]
            if any(r["id"] == row["id"] for r in other):
                continue
            start = perf_counter()
            ids = {
                r["id"]
                for r in search(photo, dict(scan, items=other), vision.catalog())
            }
            times.append(perf_counter() - start)
            stats["trials"] += 1
            stats["recovered"] += int(row["id"] in ids)
            stats["unexpected"] += len(ids - set(ex["deck"]))
    if not times:
        raise ValueError("No eligible photos")
    print(
        json.dumps(
            dict(
                stats,
                median_ms=round(np.median(times) * 1000),
                p95_ms=round(np.percentile(times, 95) * 1000),
            )
        )
    )


if __name__ == "__main__":
    import sys

    run(Path(sys.argv[1]))
