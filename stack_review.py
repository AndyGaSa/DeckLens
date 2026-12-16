"""Cross-check physical stacks using independent regions of exposed prints."""

from collections import Counter

import cv2 as cv
import numpy as np

from deck_rules import allowed_copies

PLANE = np.float32([[200, 32], [410, 32], [410, 326], [200, 326]])


def suppress_nested(items, boxes):
    """A weak match on a buried card can count the end of a fan twice."""
    for front, q in zip(items, boxes):
        if (
            front.get("reason") != "Copias visibles hacia la derecha"
            or front.get("matches", 0) < 16
            or front["qty"] < 3
            or front["excluded"]
        ):
            continue
        matrix = cv.getPerspectiveTransform(q, PLANE)
        for other, r in zip(items, boxes):
            if (
                other is front
                or other["id"] != front["id"]
                or other["excluded"]
                or other.get("reason") != front["reason"]
                or other.get("matches", 999) > 6
                or other["qty"] >= front["qty"]
            ):
                continue
            delta = cv.perspectiveTransform(r[None], matrix)[0] - PLANE
            shift = float(delta[:, 0].mean())
            # All four corners must be displaced along the same horizontal axis.
            if (
                24 < shift < 175
                and np.max(np.abs(delta[:, 1])) < 18
                and np.ptp(delta[:, 0]) < 22
                and 20 < shift / (front["qty"] - other["qty"]) < 60
            ):
                other.update(excluded=True, review=True, reason="Posible solapamiento")


def print_count(g):
    """Match cost, counter and footer separately, allowing for slight tilt."""
    curves = []
    for x, y, w, h in ((10, 12, 21, 24), (4, 107, 14, 68), (1, 249, 21, 40)):
        ref = g[y + 32 : y + 32 + h, 200 + x : 200 + x + w]
        if ref.std() < 12:
            return 1
        search = g[y + 7 : y + 57 + h, x : 200 + x + w]
        curves.append(cv.matchTemplate(search, ref, cv.TM_CCOEFF_NORMED).max(0)[::-1])
    cost, counter, footer = curves
    last = 0
    steps = []
    for i in range(24, 158):
        if cost[i] < 0.86 or cost[i] < cost[i - 10 : i + 11].max():
            continue
        if not 25 <= i - last <= 58:
            continue
        mid, bottom = (float(c[i - 5 : i + 6].max()) for c in (counter, footer))
        if min(mid, bottom) < 0.55 or cost[i] + mid + bottom < 2.2:
            continue
        steps.append(i - last)
        last = i
        if len(steps) == 3:
            break
    if steps and max(steps) > 1.4 * min(steps):
        return 1
    return 1 + len(steps)


def review(frame, rows, cards):
    items = [r for r in rows if not r.get("excluded") and r.get("quad") is not None]
    if not 8 <= len(items) <= 35 or any(r.get("die") for r in items):
        return
    boxes = np.float32([r["quad"] for r in items]) * np.float32(frame.shape[1::-1])
    suppress_nested(items, boxes)
    totals = Counter()
    for r in items:
        if not r["excluded"]:
            totals[r["id"]] += r["qty"]
    # Never inflate a complete deck or use the gap to invent a copy.
    size = sum(n for code, n in totals.items() if cards[code]["kind"] != "Leader")
    if size >= 50:
        return
    changes = []
    gray = cv.cvtColor(frame, cv.COLOR_BGR2GRAY)
    tight = []
    for r, q in zip(items, boxes):
        code = r["id"]
        if (
            r["excluded"]
            or r.get("matches", 0) < 8
            or cards[code]["kind"] == "Leader"
            or allowed_copies(code) != 4
            or totals[code] > 4
            or r.get("reason") == "Copias visibles hacia la derecha"
            or not cv.isContourConvex(q)
            or np.linalg.norm(q[1] - q[0]) < 85
        ):
            continue
        tile = cv.warpPerspective(
            gray, cv.getPerspectiveTransform(q, PLANE), (235, 355)
        )
        if narrow_four(tile):
            tight.append(r)
        if totals[code] >= 4:
            continue
        count = print_count(tile)
        if count == r["qty"] + 1:
            totals[code] += 1
            changes.append((r, count))

    # Require corroboration by several other stacks on the same table.
    if len({r["id"] for r in tight}) >= max(5, len(items) * 0.35):
        for r in tight:
            if totals[r["id"]] == r["qty"] < 4:
                changes.append((r, 4))
    if size + sum(n - r["qty"] for r, n in changes) <= 50:
        for r, n in changes:
            r.update(
                priorQty=r["qty"],
                qty=n,
                review=True,
                reason="Costes y bordes repetidos",
            )


def narrow_four(tile):
    """Three slim exposed bands, each supported along the whole card height."""
    curves = []
    kernel = np.ones((1, 7), np.uint8)
    for y, h in ((32, 39), (75, 80), (159, 70), (231, 91)):
        ref = tile[y : y + h, 198:211]
        if ref.std() < 12:
            return False
        search = tile[y - 23 : y + h + 23, :211]
        score = cv.matchTemplate(search, ref, cv.TM_CCOEFF_NORMED).max(0)[::-1]
        curves.append(cv.dilate(score[None], kernel)[0])
    support = np.array(curves)
    mean = support.mean(0)
    peaks = []
    for i in range(18, 91):
        if (
            mean[i] < 0.72
            or mean[i] < mean[i - 10 : i + 11].max()
            or support[:, i].min() < 0.61
            or (peaks and i - peaks[-1] < 15)
        ):
            continue
        peaks.append(i)
        if len(peaks) == 3:
            steps = np.diff([0] + peaks)
            return (
                min(steps) >= 18 and max(steps) <= 32 and max(steps) < 1.5 * min(steps)
            )
    return False
