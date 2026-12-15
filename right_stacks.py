"""Count right-exposed copies using print matches and actual sleeve edges."""

import cv2 as cv
import numpy as np


UNLIMITED = {"OP18-093"}  # Sleeptids card text allows more than four.
FRONT = np.float32([[15, 15], [225, 15], [225, 309], [15, 309]])


def allowed_copies(code):
    return 50 if code in UNLIMITED else 4


def sleeve_count(tile, limit, stop):
    """Find an exposed stack's end and require a physical edge for every copy.

    All measurements are in a rectified 210px card plane. An isolated edge
    or a length alone is not enough; the borders must form a coherent run.
    """
    g = cv.GaussianBlur(cv.cvtColor(tile, cv.COLOR_BGR2GRAY).astype(np.float32), (3, 3), .7)
    gx = np.abs(cv.Sobel(g, cv.CV_32F, 1, 0, ksize=3, scale=.25))
    gy = np.abs(cv.Sobel(g, cv.CV_32F, 0, 1, ksize=3, scale=.25))
    gx = cv.dilate(gx, np.ones((1, 5), np.uint8))
    strong = np.sort([np.percentile(gx[y:y+52], 45, axis=0)
                      for y in (35, 100, 166, 235)], axis=0)[1]
    bottom = gy[288:323].max(0)
    top = gy[:32].max(0)
    matches = []
    for x in range(250, min(stop, tile.shape[1] - 24)):
        if strong[x] < 33 or strong[x] < max(strong[x-4:x+5]):
            continue
        before = np.median(bottom[x-14:x-3])
        after = np.median(bottom[x+7:x+23])
        if before <= 30 or after >= min(22, before * .48):
            continue
        if (np.maximum(top[231:x-4], bottom[231:x-4]) > 34).mean() < .78:
            continue
        for n in range(1, min(limit, 1 + (x-219)//27)):
            for start in range(220, 233):
                step = (x-start) / n
                if not 27 <= step <= 58:
                    continue
                points = [round(start + i * step) for i in range(1, n+1)]
                strength = min(float(strong[p-7:p+8].max()) for p in points)
                if strength >= 33:
                    matches.append((n+1, strength))
    best = max((strength for _, strength in matches), default=0)
    # Reject the extra division of a pile when it depends on a weaker,
    # unrelated edge inside the artwork. Never force a deck total.
    return max((n for n, strength in matches if strength >= .92 * best), default=1)


def check_right_stacks(im, scan, catalog):
    """Leave a left-facing baseline intact unless the right-hand evidence wins."""
    from vision import copies

    if scan["mode"] != "photo" or max(im.shape[:2]) < 1150:
        return
    frame = np.ascontiguousarray(np.rot90(im, -scan["rotation"]))
    h, w = frame.shape[:2]
    items = [c for c in scan["items"] if c.get("quad") is not None]
    active = [c for c in items if not c["excluded"]]
    if not 6 <= len(active) <= 35 or sum(bool(c.get("die")) for c in active) >= 3:
        return
    boxes = np.float32([c["quad"] for c in items]) * np.float32([w, h])
    flipped = cv.flip(frame, 1)
    votes = []
    for c, q in zip(items, boxes):
        code = c["id"]
        cap = allowed_copies(code)
        if c["excluded"] or c.get("die") or c["qty"] >= cap or catalog.get(code, {}).get("kind") == "Leader":
            continue
        if not cv.isContourConvex(q) or np.linalg.norm(q[0] - q[1]) < 55:
            continue
        other = q[[1, 0, 3, 2]].copy()
        other[:, 0] = w - 1 - other[:, 0]
        qty, confidence, offset = copies(flipped, other, code, right_probe=True)
        matrix = cv.getPerspectiveTransform(q, FRONT)
        projected = cv.perspectiveTransform(boxes, matrix)
        bounds = [int(p[:, 0].min()) - 4 for p in projected
                  if p[:, 0].min() > 237 and 55 < p.mean(axis=0)[1] < 269]
        stop = min(bounds, default=575)
        if 225 + offset >= stop:
            qty, confidence = 1, 0
        # Narrow the work: only rectify the right side when it has room
        # for another visible strip.
        if stop < 252:
            continue
        votes.append((c, q, matrix, min(qty, cap), confidence, stop, cap))

    strong_right = sum(qty >= 3 and confidence >= .82 and qty > c["qty"]
                       for c, _, _, qty, confidence, _, _ in votes)
    right_layout = strong_right >= 3
    for c, _, matrix, qty, confidence, stop, cap in votes:
        original = c["qty"]
        # Also recognize a strong isolated right-facing stack in a mixed
        # arrangement, without guessing from weaker sleeve patterns there.
        if not right_layout and not (qty >= 3 and confidence >= .90):
            continue
        count = qty if confidence >= (.72 if right_layout else .90) else 1
        if right_layout and max(count, original) < cap:
            tile = cv.warpPerspective(frame, matrix, (min(620, stop+24), 325))
            if tile.shape[1] > 274:
                count = max(count, sleeve_count(tile, cap, stop))
        if count > original:
            c.update(qty=count, review=True, reason="Copias visibles hacia la derecha")
