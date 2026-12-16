"""One base scan per image, paired review projections. No labels given to inference."""

import copy
import json
import os
import sys
import time
from pathlib import Path
import cv2 as cv
import vision
import missing_front
from examples import examples


def run(root, edge, quality):
    os.environ.pop("DECKLENS_FRONT_V11", None)
    os.environ.pop("DECKLENS_FRONT_V12", None)
    for i, ex in enumerate(examples()):
        cached = json.loads((root / (ex["scan_key"] + ".json")).read_text())
        if cached["mode"] != "photo":
            continue
        photo = cv.imread(str(root / "posts" / f"{ex['id']}-{ex['index']}.jpg"))
        if edge:
            scale = min(1.0, edge / max(photo.shape[:2]))
            resized = cv.resize(
                photo, None, fx=scale, fy=scale, interpolation=cv.INTER_AREA
            )
            photo = cv.imdecode(
                cv.imencode(".jpg", resized, [cv.IMWRITE_JPEG_QUALITY, quality])[1], 1
            )
        scan = vision.analyze(photo)
        locked = copy.deepcopy(scan)
        outputs = []
        for retry in (False, True):
            start = time.perf_counter()
            answers = missing_front.search(photo, scan, vision.catalog(), retry=retry)
            elapsed = round((time.perf_counter() - start) * 1000)
            assert scan == locked
            outputs.append(({r["id"] for r in answers}, elapsed))
        missing = set(ex["deck"]) - {
            r["id"] for r in scan["items"] if not r["excluded"]
        }
        result = {
            "example": i,
            "edge": edge,
            "quality": quality,
            "missing": len(missing),
        }
        for name, (ids, elapsed) in zip(("v11", "v12"), outputs):
            result[name] = {
                "correct": len(ids & missing),
                "wrong": len(ids - missing),
                "ms": elapsed,
            }
        print(json.dumps(result), flush=True)


if __name__ == "__main__":
    for edge, quality in [(900, 50), (1400, 75), (1100, 65), (0, 0)]:
        run(Path(sys.argv[1]), edge, quality)
