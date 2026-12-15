"""Offline comparison on labeled images. No web, telemetry or public submissions."""

import argparse
import json
from collections import Counter
from copy import deepcopy
from pathlib import Path

import cv2 as cv

import vision
from deck_rules import apply_copy_limits


def errors(scan, reference):
    totals = Counter()
    for c in scan["items"]:
        if not c["excluded"]:
            totals[c["id"]] += c["qty"]
    return {
        k: [totals[k], reference.get(k, 0)]
        for k in sorted(totals.keys() | reference.keys())
        if totals[k] != reference.get(k, 0)
    }


def audit(image, reference):
    raw = vision._scan_with_refinement(image)
    return compare(image, raw, reference)


def compare(image, raw, reference):
    initial = apply_copy_limits(deepcopy(raw))
    result = vision.finish_scan(image, deepcopy(raw))
    return {
        "mode": raw["mode"],
        "rotation": raw["rotation"],
        "before": errors(initial, reference),
        "after": errors(result, reference),
        "regions": [
            {
                k: row[k]
                for k in (
                    "id",
                    "qty",
                    "quad",
                    "excluded",
                    "matches",
                    "reason",
                    "rawQty",
                    "priorQty",
                    "regionalScore",
                )
                if k in row
            }
            for row in result["items"]
        ],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("references", type=Path)
    parser.add_argument("photos", type=Path)
    args = parser.parse_args()
    for name, reference in json.loads(args.references.read_text()).items():
        if Path(name).name != name:
            raise ValueError("Expected a filename")
        image = cv.imread(str(args.photos / name))
        if image is None:
            print(json.dumps({"file": name, "error": "unreadable"}))
            continue
        print(json.dumps({"file": name, **audit(image, reference)}), flush=True)
