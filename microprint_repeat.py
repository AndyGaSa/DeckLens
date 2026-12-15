"""Cross-check a lone weak header with the exposed print and physical edge."""
from __future__ import annotations

import cv2 as cv
import numpy as np


def weak_second_copy(signal, witnesses, peaks, gray):
    """Recognize a second physical copy with evidence across the card height.

    Independent windows have to agree on a single nearly linear lateral drift
    and a common vertical offset. A matching cost number or empty sleeve edge
    alone is never sufficient. Inputs use the original 210x294 print plane.
    """
    if len(peaks) != 1 or gray.shape != (400, 500):
        return False
    peak = peaks[0]
    if not (29 <= peak <= 59 and .62 <= signal[peak] < .73
            and witnesses[-1][peak] >= .84 and witnesses[0][peak] >= .62):
        return False
    x = 290 - peak
    accepted = []
    for y in range(98, 320, 36):
        reference = gray[y:y+34, 296:308]
        if reference.std() < 12:
            continue
        search = gray[y-8:y+42, x+2:x+25]
        _, score, _, (dx, dy) = cv.minMaxLoc(
            cv.matchTemplate(search, reference, cv.TM_CCOEFF_NORMED)
        )
        if score >= .84:
            accepted.append((y, dx - 4, dy - 8, score))
    if len(accepted) < 6:
        return False
    y, dx, dy, scores = np.asarray(accepted).T
    slope, offset = np.polyfit(y - y[0], dx, 1)
    edges = 0
    for yy, xx in zip(y.astype(int), dx.astype(int)):
        # Examine the gray sleeve boundary to the LEFT of the matched patch.
        # Art texture inside the patch cannot stand in for physical separation.
        edge = np.abs(np.diff(gray[yy:yy+34, x+xx-4:x+xx+5].astype(np.float32), axis=1))
        edges += np.percentile(edge, 65, axis=0).max() >= 22
    return bool(
        edges >= 5
        and
        abs(slope) <= .045
        and np.max(np.abs(dx - (slope * (y - y[0]) + offset))) <= 1.8
        and np.max(np.abs(dy - np.median(dy))) <= 2.5
        and np.median(scores) >= .9
    )
