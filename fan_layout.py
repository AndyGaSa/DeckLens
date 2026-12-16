"""Detect repeated printed side strips even when the table is level."""

import cv2 as cv
import numpy as np


def repeated(tile):
    # Three exposed full-height strips beside the front. Check printed detail
    # rather than relying on a repeated sleeve edge or a plain playmat.
    for step in range(13, 34):
        left = 110 - step
        ref = tile[16:198, left : left + step - 2]
        if ref.std() < 22 or np.mean(np.abs(np.diff(ref.astype("f"), axis=0))) < 4:
            continue
        for n in (2, 3):
            start = 110 - n * step - 3
            patch = tile[10:204, start : start + step + 4]
            if cv.matchTemplate(patch, ref, cv.TM_CCOEFF_NORMED).max() < 0.83:
                break
        else:
            return True
    return False


def is_fanned(image, hits):
    if len(hits) < 7:
        return False
    gray = cv.cvtColor(image, cv.COLOR_BGR2GRAY)
    plane = np.float32([[110, 0], [260, 0], [260, 210], [110, 210]])
    votes = [set(), set()]
    for n, key, q in hits[:18]:
        if n < 8 or np.linalg.norm(q[0] - q[1]) < 95:
            continue
        tile = cv.warpPerspective(
            gray, cv.getPerspectiveTransform(np.float32(q), plane), (370, 210)
        )
        for i, side in enumerate((tile, tile[:, ::-1])):
            if repeated(side):
                votes[i].add(key.split("_")[0])
                if len(votes[i]) >= 3:
                    return True
    return False
