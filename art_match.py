import cv2 as cv
import numpy as np


def features(gray, quad, reference):
    target = np.float32([[8, 8], [104, 8], [104, 143], [8, 143]])
    tile = cv.warpPerspective(gray, cv.getPerspectiveTransform(np.float32(quad), target), (112, 151))
    ref = cv.resize(reference, (96, 135), interpolation=cv.INTER_AREA)
    scores = []
    for y in (6, 27, 48, 69):
        for x in (6, 27, 48, 69):
            patch = ref[y:y+20, x:x+20]
            region = tile[y:y+36, x:x+36]
            score = cv.matchTemplate(region, patch, cv.TM_CCOEFF_NORMED)
            scores.append(float(score.max()) if patch.std() > 8 else 0.)
    return np.sort(scores).reshape(4, 4).mean(axis=1)


def accepts(gray, quad, reference):
    weights = np.array([7.56321806, 9.89020203, 14.82769062, 11.18538445])
    return bool(features(gray, quad, reference) @ weights - 23.89963982 > np.log(99))
