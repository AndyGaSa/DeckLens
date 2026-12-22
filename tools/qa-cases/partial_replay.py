"""Reproduce public image regressions with partial visible labels.

Do not score deck exactness or extras with incomplete/occluded references.
"""
import argparse
import hashlib
import io
import json
import subprocess
from pathlib import Path


def measure_visible(actual, visible):
    missing = sorted(code for code in visible if code not in actual)
    shortfalls = {code: count - actual.get(code, 0) for code, count in visible.items()
                  if actual.get(code, 0) < count}
    return {
        "known_visible_codes": len(visible),
        "known_visible_copies": sum(visible.values()),
        "missing_known_codes": missing,
        "visible_shortfalls": shortfalls,
        "known_visible_shortfall": sum(shortfalls.values()),
        "unlabeled_predictions": {code: count for code, count in actual.items()
                                  if code not in visible},
    }


def materialize(manifest, record):
    from PIL import Image, ImageOps

    path = (manifest.parent / record["path"]).resolve()
    if not path.exists():
        source = record["source"]
        raw = subprocess.check_output(
            ["curl", "--fail", "--location", "--max-time", "30",
             source["original_image"]])
        if hashlib.sha256(raw).hexdigest() != source["original_sha256"]:
            raise ValueError(f"Original bytes changed: {record['id']}")
        with Image.open(io.BytesIO(raw)) as image:
            output = io.BytesIO()
            ImageOps.exif_transpose(image).convert("RGB").save(output, "JPEG", quality=96)
        data = output.getvalue()
        if hashlib.sha256(data).hexdigest() != record["sha256"]:
            raise ValueError(f"Normalized bytes changed: {record['id']}")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    if hashlib.sha256(path.read_bytes()).hexdigest() != record["sha256"]:
        raise ValueError(f"Cached bytes changed: {record['id']}")
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--prepare-only", action="store_true")
    args = parser.parse_args()
    records = json.loads(args.manifest.read_text())
    paths = [materialize(args.manifest, r) for r in records]
    if args.prepare_only:
        print("Verified", len(paths), "inputs")
        return
    import cv2
    from app import read_print
    from benchmark import combined

    with args.output.open("x") as sink:
        for record, path in zip(records, paths, strict=True):
            pixels = cv2.imread(str(path))
            if pixels is None:
                raise ValueError(f"Unreadable image: {path}")
            actual = combined(read_print(pixels, "auto")["items"])
            row = {"id": record["id"], "sha256": record["sha256"], "counts": actual,
                   **measure_visible(actual, record["visible_counts"])}
            print(json.dumps(row), file=sink, flush=True)
            print(record["id"], row["known_visible_shortfall"], "visible copies short")


if __name__ == "__main__":
    main()
