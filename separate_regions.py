"""Conservative extra geometric hypothesis, for physically separate copies."""
from __future__ import annotations

import cv2 as cv
import numpy as np


_PLANE = np.float32([[0, 0], [210, 0], [210, 294], [0, 294]])


def separate_region(source, target, primary, minimum=9):
    """Fit one more print outside the primary card's padded image footprint.

    All coordinates are in the feature-search image. Finding another print
    does not establish its count and never consults a decklist.
    """
    primary = np.asarray(primary, dtype=np.float32)
    if not cv.isContourConvex(primary):
        return None
    local = cv.getPerspectiveTransform(primary, _PLANE)
    coords = cv.perspectiveTransform(target[None], local)[0]
    outside = np.any((coords < [-14, -14]) | (coords > [224, 308]), axis=1)
    if outside.sum() < minimum:
        return None
    source, target = source[outside], target[outside]
    mat, inliers = cv.estimateAffinePartial2D(
        source, target, ransacReprojThreshold=4., maxIters=300
    )
    if mat is None or inliers is None:
        return None
    mask = inliers.ravel() > 0
    source_support = source[mask]
    target_support = target[mask]
    support = min(len(np.unique(source_support.round(), axis=0)),
                  len(np.unique(target_support.round(), axis=0)))
    if support < minimum or np.any(np.ptp(source_support, axis=0) < [60, 90]):
        return None
    candidate = cv.transform(_PLANE[None], mat)[0]
    if not np.isfinite(candidate).all() or not cv.isContourConvex(candidate):
        return None
    a, b = primary[1] - primary[0], candidate[1] - candidate[0]
    wa, wb = np.linalg.norm(a), np.linalg.norm(b)
    if wa <= 0 or not 0.72 <= wb / wa <= 1.36 or a @ b < .96 * wa * wb:
        return None
    intersection, _ = cv.intersectConvexConvex(primary, candidate)
    if intersection > .10 * min(cv.contourArea(primary), cv.contourArea(candidate)):
        return None
    return support, candidate
