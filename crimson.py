"""White copy digits on crimson badges in digital grids."""

import cv2 as cv
import numpy as np
from digital_corner import _rank
from deck_rules import allowed_copies


def digit(frame, q):
    # Crop with a little padding past the lower right card corner.
    matrix = cv.getPerspectiveTransform(
        np.float32(q), np.float32([[-110, -185], [90, -185], [90, 95], [-110, 95]])
    )
    tile = cv.warpPerspective(frame, matrix, (106, 111))
    white = cv.inRange(tile, (151, 151, 151), (255, 255, 255))
    _, labels, stats, centers = cv.connectedComponentsWithStats(white)
    b, g, r = cv.split(tile.astype(np.int16))
    red = (r > 90) & (r > g + 62) & (r > b + 41)
    candidates = []
    for i, ((x, y, w, h, area), (cx, cy)) in enumerate(zip(stats, centers)):
        if not (
            i and 25 <= h <= 54 and 8 <= w <= 46 and 30 <= cx <= 81 and 29 <= cy <= 83
        ):
            continue
        side = round(0.85 * h)
        mask = red[
            max(0, round(cy) - side) : round(cy) + side,
            max(0, round(cx) - side) : round(cx) + side,
        ]
        if mask.mean() < 0.57:
            continue
        ranked = _rank(labels == i)
        if len(ranked) > 1:
            candidates.append((ranked[0], ranked[1], cx, cy))
    return candidates


def apply(frame, rows, cards):
    active = [r for r in rows if not r.get("excluded")]
    leaders = [r for r in active if cards.get(r["id"], {}).get("kind") == "Leader"]
    if len(leaders) != 1 or not 11 <= len(active) <= 40:
        return
    items = [r for r in active if r is not leaders[0]]
    if any(r.get("die") or r.get("quad") is None for r in items):
        return
    if len({r["id"] for r in items}) != len(items):
        return
    quads = np.float32([r["quad"] for r in items]) * np.float32(frame.shape[1::-1])
    widths = quads[:, 1, 0] - quads[:, 0, 0]
    if widths.min() < 52 or widths.max() > 1.18 * widths.min():
        return
    if np.any(np.abs(quads[:, 1, 1] - quads[:, 0, 1]) > 0.06 * widths):
        return
    found = []
    for row, q in zip(items, quads):
        values = digit(frame, q)
        if len(values) != 1:
            continue
        (loss, char), (second, _), x, y = values[0]
        if (
            char in "1234"
            and loss <= 0.21
            and second - loss >= 0.055
            and int(char) <= allowed_copies(row["id"])
        ):
            found.append((row, int(char), x, y))
    if len(found) < max(9, 0.88 * len(items)):
        return
    centers = np.array([[x, y] for _, _, x, y in found])
    if np.ptp(centers, axis=0).max() > 17:
        return
    # Existing estimates may include a stray digit from the illustration.
    # Only supersede them when the whole grid independently reads as 50.
    if any(r["qty"] != 1 for r in items) and (
        len(found) != len(items) or sum(n for _, n, _, _ in found) != 50
    ):
        return
    if sum(n for _, n, _, _ in found) + len(items) - len(found) > 50:
        return
    for row, n, _, _ in found:
        row.update(qty=n, crimsonEvidence=True)
