"""Fixed axes; one layout. Development sensitivity, not new independent decks."""

import importlib.util
import json
import sys
from pathlib import Path

import cv2 as cv
import numpy as np

import digital_corner as current
import vision

src = Path(__file__).parents[1] / "digital-v12"
sys.path.insert(0, str(src))
from replay import fixture

spec = importlib.util.spec_from_file_location("v12", sys.argv[1])
old = importlib.util.module_from_spec(spec)
spec.loader.exec_module(old)
lines = {
    s.split("x")[1]: int(s.split("x")[0])
    for s in (src / "reference.txt").read_text().splitlines()
}
for font in ["DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf", "OpenSans-Bold.ttf"]:
    for size in (12, 13, 14, 15, 16):
        for quality in (45, 58, 75, 85):
            data, scan = fixture(lines, font, size, quality)
            im = cv.imdecode(np.frombuffer(data, np.uint8), 1)
            row = {"font": font, "size": size, "quality": quality}
            for name, reader in (("v12", old), ("v13", current)):
                found = reader.cells(im, scan["items"], vision.catalog())
                got = {
                    (round((q[0, 1] - 246) / 165) * 6 + round((q[0, 0] - 24) / 103)): n
                    for n, q in found
                }
                expected = list(lines.values())[1:]
                row[name] = [
                    sum(i not in got for i in range(len(expected))),
                    sum(
                        i >= len(expected) or i < 0 or expected[i] != n
                        for i, n in got.items()
                    ),
                ]
            print(json.dumps(row), flush=True)
