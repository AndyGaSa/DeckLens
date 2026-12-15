"""Conservative cleanup of nested duplicate geometry in tabletop scans."""

from collections import defaultdict

import cv2 as cv
import numpy as np


def mark_nested_duplicate_groups(scan):
    """Set aside a weak, smaller detection inside a stronger same-code pile.

    Do not merge nearby groups, change quantities, or infer a card from the
    target total. Preserve the discarded pin so the editor can restore it.
    """
    if scan["mode"] != "photo":
        return scan
    groups = defaultdict(list)
    for item in scan["items"]:
        if item.get("excluded") or item.get("qty", 0) < 2:
            continue
        quad = np.asarray(item.get("quad"), dtype=np.float32)
        if quad.shape != (4, 2) or not np.isfinite(quad).all() or not cv.isContourConvex(quad):
            continue
        area = abs(cv.contourArea(quad))
        if area > 0:
            groups[item["id"]].append((item, quad, area))
    for group in groups.values():
        group.sort(key=lambda hit: hit[0].get("matches", 0), reverse=True)
        for i, (strong, outer, outer_area) in enumerate(group):
            support = strong.get("matches", 0)
            if strong.get("excluded") or support < 10:
                continue
            for weak, inner, inner_area in group[i + 1:]:
                if (weak.get("excluded") or weak["qty"] > strong["qty"]
                    or support < 2.5 * max(1, weak.get("matches", 0))
                    or not .26 <= inner_area / outer_area <= .78):
                    continue
                intersection, _ = cv.intersectConvexConvex(outer, inner)
                if intersection >= .88 * inner_area:
                    weak.update(excluded=True, review=True, reason="Posible solapamiento")
    return scan
