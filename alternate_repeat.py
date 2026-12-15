"""Experimental corroboration of an obscured fourth copy against local prints."""

from functools import lru_cache
from pathlib import Path
import re

import cv2 as cv
import numpy as np


@lru_cache(maxsize=64)
def templates(root, code):
    if not re.fullmatch(r"[A-Z0-9]+-[0-9]{3}", code):
        return ()
    paths = sorted(Path(root).glob(f"{code}*.jpg"))
    out, seen = [], set()
    for path in paths[:12]:
        if not re.fullmatch(re.escape(code) + r"(?:_[A-Za-z0-9]+)?", path.stem):
            continue
        r = cv.imread(str(path), cv.IMREAD_GRAYSCALE)
        if r is None:
            continue
        r = cv.resize(r,(210,294),interpolation=cv.INTER_AREA)
        bands = tuple((y, r[y:y+30,8:23].copy()) for y in range(18,247,32))
        signature = tuple(x.tobytes() for _,x in bands)
        if signature not in seen:
            seen.add(signature)
            out.append(bands)
    return tuple(out)


def fourth_copy(gray, signal, peaks, root, code):
    """Use a periodic visible run plus a printed strip and a sleeve boundary.

    The predicted location comes only from the spacing of two strong visible
    repeats, not a 50-card target or a registered deck. Candidate reference
    prints are the same already identified code from the local art catalogue.
    """
    if len(peaks) != 2 or min(signal[i] for i in peaks) < .82:
        return False
    a,b = peaks
    spacing = b-a
    if not (27 <= a <= 58 and 27 <= spacing <= 58 and .82 <= spacing/a <= 1.22):
        return False
    x = 290 - round(b + (a+spacing)/2)
    if x < 42 or x + 31 >= gray.shape[1] or gray.shape[0] < 360:
        return False
    edge = np.abs(np.diff(gray[88:328,x-13:x+13].astype(np.float32),axis=1))
    # Boundary must persist down the body of the exposed sleeve, not just
    # a bright cost pip or a line at the corner.
    if sum(np.quantile(g,.55,axis=0).max() >= 22 for g in np.array_split(edge,4)) < 3:
        return False
    for art in templates(str(root),code):
        observations = []
        for y, ref in art:
            if ref.std() < 12:
                continue
            region = gray[60+y-9:60+y+39, x+2:x+30]
            _, score, _, (dx,dy) = cv.minMaxLoc(cv.matchTemplate(region, ref, cv.TM_CCOEFF_NORMED))
            if score >= .81:
                observations.append((y,dx,dy))
        if len(observations) < 5:
            continue
        sample = np.float32(observations)
        if np.ptp(sample[:,0]) < 145:
            continue
        design = np.column_stack((sample[:,0],np.ones(len(sample))))
        ax, ay = np.linalg.lstsq(design,sample[:,1:],rcond=None)[0][0]
        fit = design @ np.linalg.lstsq(design,sample[:,1:],rcond=None)[0]
        if abs(ax) <= .045 and abs(ay) <= .030 and np.max(np.abs(fit-sample[:,1:])) <= 2.4:
            return True
    return False
