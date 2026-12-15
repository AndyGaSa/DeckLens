"""Recover a fully visible, separately placed copy from the photo itself."""

from functools import lru_cache

import cv2 as cv
import numpy as np


W, H = 136, 190
REF = np.float32([[0, 0], [W, 0], [W, H], [0, H]])


def gaps(boxes):
    # The gap is bounded by two detected cards in roughly the same row.
    for q in boxes:
        size = np.linalg.norm(q[0] - q[1])
        if size < 55 or abs(q[0, 1] - q[1, 1]) > size * .2:
            continue
        u = q.mean(0)
        for r in boxes:
            v = r.mean(0)
            dx, dy = v - u
            if not 1.73 < dx / size < 2.85 or abs(dy) > .4 * size:
                continue
            if not .77 < np.linalg.norm(r[1] - r[0]) / size < 1.3:
                continue
            center = (u + v) / 2
            if any(np.linalg.norm(t.mean(0) - center) < .7 * size for t in boxes):
                continue
            yield center, size


def repeat_quad(gray, target, template, offset, expected, width):
    pts, desc = template
    other, observed = target
    if desc is None or observed is None or len(observed) < 2:
        return None
    good = [a for pair in cv.BFMatcher().knnMatch(desc, observed, k=2)
            if len(pair) == 2 for a, b in [pair] if a.distance < .72 * b.distance]
    # Require unique target features so a repetitive pattern cannot inflate a match.
    good = list({a.trainIdx: a for a in sorted(good, key=lambda a: -a.distance)}.values())
    if len(good) < 14:
        return None
    a = np.float32([pts[x.queryIdx].pt for x in good])
    b = np.float32([other[x.trainIdx].pt for x in good])
    mat, inliers = cv.findHomography(a, b, cv.RANSAC, 3.0)
    if mat is None or inliers is None or inliers.sum() < max(14, .72 * len(good)):
        return None
    support = a[inliers.ravel() > 0]
    if np.ptp(support[:, 0]) < .35 * W or np.ptp(support[:, 1]) < .46 * H:
        return None
    q = cv.perspectiveTransform(REF[None], mat)[0] + offset
    if not np.isfinite(q).all() or not cv.isContourConvex(q.astype(np.float32)):
        return None
    sides = np.linalg.norm(q - np.roll(q, -1, axis=0), axis=1)
    if not (.77 < sides[0] / width < 1.26 and 1.08 < sides[1] / width < 1.95
            and .8 < sides[0] / sides[2] < 1.24 and .8 < sides[1] / sides[3] < 1.24):
        return None
    if abs(q[0, 1] - q[1, 1]) > .23 * width or np.linalg.norm(q.mean(0) - expected) > .26 * width:
        return None
    if np.any(q < 0) or np.any(q >= gray.shape[::-1]):
        return None
    return q, int(inliers.sum())


def recover_visible_copies(im, items, catalog):
    active = [c for c in items if not c["excluded"] and c.get("quad") is not None]
    if not 8 <= len(active) <= 35 or any(c.get("die") for c in active):
        return
    if sum(catalog.get(c["id"], {}).get("kind") == "Leader" for c in active) != 1:
        return
    scale = np.float32(im.shape[:2][::-1])
    boxes = [np.float32(c["quad"]) * scale for c in active]
    targets = list(gaps(boxes))[:3]
    if not targets:
        return
    gray = cv.cvtColor(im, cv.COLOR_BGR2GRAY)
    sift = cv.SIFT_create(500)
    sources = [i for i, c in enumerate(active)
               if c["qty"] == 1 and c.get("matches", 0) >= 6
               and catalog.get(c["id"], {}).get("kind") not in (None, "Leader")]

    @lru_cache(maxsize=24)
    def template(i):
        mat = cv.getPerspectiveTransform(boxes[i], REF)
        patch = cv.warpPerspective(gray, mat, (W, H))
        mask = np.zeros_like(patch)
        mask[10:-14, 8:-8] = 255
        return sift.detectAndCompute(patch, mask)

    for center, size in targets:
        offset = np.maximum(0, center - [.72 * size, .96 * size]).astype(int)
        x, y = offset
        xx, yy = (center + [.72 * size, .96 * size]).astype(int)
        target = sift.detectAndCompute(gray[y:yy, x:xx], None)
        hits = []
        for i in sorted(sources, key=lambda k: abs(boxes[k].mean(0)[1] - center[1]))[:10]:
            candidate = repeat_quad(gray, target, template(i), offset, center, size)
            if candidate is None:
                continue
            q, score = candidate
            if any(cv.intersectConvexConvex(q.astype(np.float32), box)[0] > cv.contourArea(q.astype(np.float32)) * .2 for box in boxes):
                continue
            hits.append((score, i, q))
        if not hits:
            continue
        score, i, q = max(hits, key=lambda t: t[0])
        if any(active[j]["id"] != active[i]["id"] and s >= .8 * score for s, j, _ in hits):
            continue
        source = active[i]
        items.append({
            "id": source["id"], "key": source["key"], "choices": [source["id"]],
            "qty": 1, "matches": score, "quad": np.round(q / scale, 5).tolist(),
            "die": False, "excluded": False, "review": True,
            "reason": "Otra copia visible en la foto",
        })
        boxes.append(q.astype(np.float32))
