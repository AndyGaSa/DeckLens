"""Generate compact regional descriptors from official Japanese printings."""

import json
import sys
from pathlib import Path

import cv2 as cv
import numpy as np

from geometry import extract

keys = []
points = []
vectors = []
for key, row in json.loads(Path("cache/catalog.json").read_text()).items():
    path = Path("cache/cards") / (key + ".jpg")
    if row["kind"] != "Leader" or not path.exists():
        continue
    tile = cv.resize(cv.imread(str(path), 0), (210, 294), interpolation=cv.INTER_AREA)
    p, d = extract(tile, 310)
    ok = (p[:, 1] < 237) & ((p[:, 1] < 118) | (p[:, 1] > 166))
    keys.extend([key] * int(ok.sum()))
    points.append(p[ok])
    vectors.append(d[ok])
for name in sorted(Path(sys.argv[1]).glob("*.png")):
    if name.stem not in {
        "OP10-003_p2",
        "EB05-010",
        "OP14-020",
        "OP14-001_p1",
        "OP13-001_p2",
    }:
        continue
    tile = cv.resize(cv.imread(str(name), 0), (210, 294), interpolation=cv.INTER_AREA)
    p, d = extract(tile, 520)
    ok = (p[:, 1] < 237) & ((p[:, 1] < 118) | (p[:, 1] > 166))
    keys.extend([name.stem] * int(ok.sum()))
    points.append(p[ok])
    vectors.append(d[ok])
np.savez_compressed(
    "leaders21.npz",
    keys=keys,
    pts=np.vstack(points),
    desc=np.rint(np.vstack(vectors) * 510).clip(0, 255).astype("u1"),
)
