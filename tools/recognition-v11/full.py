"""Fresh scans of known physical examples. Score after scanning. No labels passed to vision."""

import json
import os
import resource
import sys
from pathlib import Path

import cv2 as cv

import vision
from examples import examples

if os.getenv("DECKLENS_FRONT_V11") != "review":
    raise SystemExit("Set DECKLENS_FRONT_V11=review")
root = Path(sys.argv[1])
for i, ex in enumerate(examples()):
    cached = json.loads((root / (ex["scan_key"] + ".json")).read_text())
    if cached["mode"] != "photo":
        continue
    path = root / "posts" / f"{ex['id']}-{ex['index']}.jpg"
    image = cv.imread(str(path))
    if "--compressed" in sys.argv:
        scale = min(1.0, 1100 / max(image.shape[:2]))
        resized = cv.resize(
            image, None, fx=scale, fy=scale, interpolation=cv.INTER_AREA
        )
        image = cv.imdecode(
            cv.imencode(".jpg", resized, [cv.IMWRITE_JPEG_QUALITY, 65])[1], 1
        )
    scan = vision.analyze(image)
    active = {row["id"] for row in scan["items"] if not row["excluded"]}
    missing = set(ex["deck"]) - active
    offered = {p["id"] for p in scan.get("missingFronts", [])}
    print(
        json.dumps(
            {
                "example": i,
                "missing": len(missing),
                "suggested": len(offered),
                "correct": len(offered & missing),
                "rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            }
        ),
        flush=True,
    )
