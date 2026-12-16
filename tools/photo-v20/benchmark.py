"""Replay a local directory of [image path, truth, V19 result] JSON files."""

from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import sys
import time

import cv2 as cv
import numpy as np
import stack_review
import vision


def counts(scan):
    result = Counter()
    for row in scan["items"]:
        if not row["excluded"]:
            result[row["id"]] += row["qty"]
    return result


def compare(root, writer, verify=None):
    cards = vision.catalog()
    for path in sorted(root.glob("*.json")):
        filename, truth, scan = json.loads(path.read_text())
        if scan["mode"] != "photo":
            continue
        data = Path(filename).read_bytes()
        frame = np.rot90(
            cv.imdecode(np.frombuffer(data, np.uint8), cv.IMREAD_COLOR),
            -scan["rotation"],
        )
        old = counts(scan)
        start = time.perf_counter()
        stack_review.review(frame, scan["items"], cards)
        ms = round(1000 * (time.perf_counter() - start), 2)
        new = counts(scan)
        keys = sorted(set(old) | set(new) | set(truth))

        def errors(c):
            return sum(c[k] != truth.get(k, 0) for k in keys)

        changes = " ".join(
            f"{k}={old[k]}->{new[k]}/{truth.get(k, 0)}"
            for k in keys
            if old[k] != new[k]
        )
        if verify and changes:
            other = json.loads((verify / path.name).read_text())
            assert other[:2] == [filename, truth] and counts(other[2]) == new, path
        writer.writerow(
            [
                root.name,
                path.stem,
                hashlib.sha256(data).hexdigest(),
                errors(old),
                errors(new),
                ms,
                changes,
            ]
        )


if __name__ == "__main__":
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(
        [
            "batch",
            "case",
            "sha256",
            "v19_errors",
            "v20_errors",
            "review_ms",
            "before->after/truth",
        ]
    )
    compare(Path(sys.argv[1]), writer, Path(sys.argv[3]) if len(sys.argv) > 3 else None)
    compare(Path(sys.argv[2]), writer)
