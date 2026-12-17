import sys
from pathlib import Path

import cv2 as cv
import numpy as np


def build(paths, output):
    bands = {}
    for path in paths:
        gray = cv.imread(str(path), cv.IMREAD_GRAYSCALE)
        reduced = cv.resize(gray, (96, 135), interpolation=cv.INTER_AREA)
        reference = cv.resize(reduced, (210, 294))
        parts = [reference[254:269, 40:168], reference[9:29, 9:29]]
        bands[path.stem] = np.concatenate(
            [cv.normalize(part, None, 0, 255, cv.NORM_MINMAX).ravel() for part in parts]
        )
    np.savez_compressed(output, **bands)


if __name__ == "__main__":
    build([Path(arg) for arg in sys.argv[1:]], "title_bands.npz")
