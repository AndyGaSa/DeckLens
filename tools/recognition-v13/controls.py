"""Known development negatives. Cached base scans to isolate the extra pass."""

import copy
import json
import sys
import time
from pathlib import Path

import cv2 as cv

import digital_corner as dc
import vision
from examples import examples

root = Path(sys.argv[1])
for index, ex in enumerate(examples()):
    scan = json.loads((root / (ex["scan_key"] + ".json")).read_text())
    path = root / "posts" / f"{ex['id']}-{ex['index']}.jpg"
    image = cv.imread(str(path))
    start = time.perf_counter()
    result = dc.apply(image, copy.deepcopy(scan), vision.catalog())
    print(
        json.dumps(
            {
                "index": index,
                "mode": scan["mode"],
                "changed": scan != result,
                "ms": round(1000 * (time.perf_counter() - start)),
            }
        )
    )
    assert scan == result
