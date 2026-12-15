"""Reproducible evaluation. Only pixels go to analyze()."""

import json
import sys
from collections import Counter
from pathlib import Path

import cv2 as cv

from examples import examples
from sources import POSTS, post
from vision import analyze, catalog


def combined(items):
    result = Counter()
    for c in items:
        if not c["excluded"]:
            result[c["id"]] += c["qty"]
    return result


def compare(actual, expected):
    return {
        k: [actual.get(k, 0), expected.get(k, 0)]
        for k in sorted(actual.keys() | expected.keys())
        if actual.get(k) != expected.get(k)
    }


def run(available=False, all_photos=False):
    report = []
    readings = {}
    for d in examples():
        print(d["author"], flush=True)
        if available and not (POSTS / (d["id"] + ".json")).exists():
            continue
        p = post(d["url"])
        if d["index"] >= len(p["photos"]) or (
            d["extra"] is not None and d["extra"] >= len(p["photos"])
        ):
            continue

        def analyze_photo(i, p=p):
            return analyze(cv.imread(str(POSTS / p["photos"][i]["file"])))

        if all_photos:
            from app import Link, read

            if d["id"] not in readings:
                scan = read(Link(url=d["url"]))
                scan.pop("post")
                readings[d["id"]] = [scan, *scan.pop("alternatives")]
            choices = readings[d["id"]]
            expected_file = p["photos"][d["index"]]["file"]
            match = next((r for r in choices if r["file"] == expected_file), None)
            if match is None:
                print("Photo selection mismatch", [r["file"] for r in choices])
                res = {"items": [], "rotation": 0, "mode": "missing"}
            else:
                res = {k: v for k, v in match.items() if k != "file"}
            items = res["items"]
        else:
            res = analyze_photo(d["index"])
            items = res["items"]
            if d["extra"] is not None and not any(
                catalog()[c["id"]]["kind"] == "Leader" for c in items
            ):
                for item in analyze_photo(d["extra"])["items"]:
                    if catalog()[item["id"]]["kind"] == "Leader":
                        item.update(quad=None, review=True, reason="Segunda imagen")
                        items.append(item)
                        break
        actual = combined(items)
        diff = compare(actual, d["deck"])
        rec = {
            "author": d["author"],
            "photo": d["index"],
            "mode": res["mode"],
            "rotation": res["rotation"],
            "identified": len(actual.keys() & d["deck"].keys()),
            "expected": len(d["deck"]),
            "total": sum(actual.values()),
            "differences": diff,
        }
        print(rec, flush=True)
        report.append(rec)
        Path("cache/" + d["scan_key"] + ".json").write_text(json.dumps(res))
    Path("benchmark.json").write_text(json.dumps(report, indent=2))


if __name__ == "__main__":
    run("--available" in sys.argv, "--all-photos" in sys.argv)
