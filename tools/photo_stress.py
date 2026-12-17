"""Run local image-only regressions. Use a JSON list of path, sha256 and truth objects."""

import argparse
import hashlib
import json
import time
from pathlib import Path

import cv2 as cv
import numpy as np

from benchmark import combined
from app import read_print


def variants(image):
    yield "original", image
    for name, edge, quality in (
        ("jpeg", 1280, 72),
        ("small", 1024, 65),
        ("bright", 1460, 87),
    ):
        scale = min(1.0, edge / max(image.shape[:2]))
        tile = cv.resize(image, None, fx=scale, fy=scale, interpolation=cv.INTER_AREA)
        if name == "bright":
            tile = cv.convertScaleAbs(tile, alpha=0.72, beta=53)
        success, encoded = cv.imencode(".jpg", tile, [cv.IMWRITE_JPEG_QUALITY, quality])
        if not success:
            raise ValueError("JPEG encoding failed")
        yield name, cv.imdecode(encoded, cv.IMREAD_COLOR)
    yield "night", np.uint8(np.clip(image.astype("f") * [0.62, 0.73, 0.81] + 9, 0, 255))


def measure(actual, expected):
    missing = expected.keys() - actual.keys()
    extra = actual.keys() - expected.keys()
    wrong = sum(actual[c] != expected[c] for c in actual.keys() & expected.keys())
    error = sum(
        abs(expected.get(c, 0) - actual.get(c, 0))
        for c in actual.keys() | expected.keys()
    )
    return dict(
        exact=not error,
        error=error,
        missing=len(missing),
        extra=len(extra),
        quantities=wrong,
    )


def run(manifest, output):
    records = json.loads(manifest.read_text())
    seen = set()
    with output.open("x") as sink:
        for record in records:
            raw = (manifest.parent / record["path"]).read_bytes()
            digest = hashlib.sha256(raw).hexdigest()
            if digest != record["sha256"] or digest in seen:
                raise ValueError("Changed or duplicate input")
            seen.add(digest)
            image = cv.imdecode(np.frombuffer(raw, np.uint8), cv.IMREAD_COLOR)
            for name, pixels in variants(image):
                start = time.monotonic()
                scan = read_print(pixels, "auto")
                counts = combined(scan["items"])
                result = dict(
                    source=digest,
                    variant=name,
                    counts=counts,
                    seconds=round(time.monotonic() - start, 3),
                    **measure(counts, record["truth"])
                )
                print(json.dumps(result), file=sink, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.manifest, args.output)
