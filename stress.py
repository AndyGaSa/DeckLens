"""Lossy versions of the development fixtures. Not an independent test set."""

import argparse
import json

import cv2 as cv

from benchmark import combined, compare
from examples import examples
from sources import POSTS, post
from vision import analyze, catalog


def run(edge=1280, quality=72, output="stress.json"):
    report = []
    for d in examples():
        data = post(d["url"])

        def scan(i, data=data):
            im = cv.imread(str(POSTS / data["photos"][i]["file"]))
            factor = min(1.0, edge / max(im.shape[:2]))
            small = cv.resize(
                im, None, fx=factor, fy=factor, interpolation=cv.INTER_AREA
            )
            return analyze(cv.imdecode(cv.imencode(".jpg", small, [1, quality])[1], 1))[
                "items"
            ]

        items = scan(d["index"])
        if d["extra"] is not None and not any(
            catalog()[c["id"]]["kind"] == "Leader" for c in items
        ):
            items.extend(
                c for c in scan(d["extra"]) if catalog()[c["id"]]["kind"] == "Leader"
            )
        obj = combined(items)
        diff = compare(obj, d["deck"])
        report.append(
            {
                "author": d["author"],
                "photo": d["index"],
                "identified": len(obj.keys() & d["deck"].keys()),
                "expected": len(d["deck"]),
                "total": sum(obj.values()),
                "wrong_codes": len(obj.keys() - d["deck"].keys()),
                "missing_codes": len(d["deck"].keys() - obj.keys()),
                "wrong_counts": sum(a > 0 and b > 0 for a, b in diff.values()),
                "differences": diff,
            }
        )
        print(
            d["author"],
            d["index"],
            report[-1]["identified"],
            len(d["deck"]),
            len(diff),
            flush=True,
        )
    matched = sum(not r["differences"] for r in report)
    ids = sum(r["identified"] for r in report)
    expected = sum(r["expected"] for r in report)
    print(f"Exact lists {matched}/{len(report)}, expected codes found {ids}/{expected}")
    with open(output, "w") as f:
        json.dump({"edge": edge, "quality": quality, "results": report}, f, indent=2)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--edge", type=int, default=1280)
    parser.add_argument("--quality", type=int, default=72)
    parser.add_argument("--output", default="stress.json")
    args = parser.parse_args()
    if args.edge < 160 or not 1 <= args.quality <= 100:
        parser.error("Use an edge of at least 160 pixels and quality from 1 to 100")
    run(args.edge, args.quality, args.output)
