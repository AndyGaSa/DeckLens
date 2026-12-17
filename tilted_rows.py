import cv2 as cv
import numpy as np

import missing_front as mf
import stack_geometry as sg
import vision


def corner_count(tile, step):
    curves = []
    for x, width in ((199, 15), (207, 16)):
        patch = tile[34:71, x : x + width]
        if patch.std() < 14:
            return 1
        curves.append(
            cv.matchTemplate(tile[13:96, : x + width], patch, cv.TM_CCOEFF_NORMED).max(
                0
            )[::-1]
        )
    for n in range(1, 4):
        center = round(n * step)
        lo, hi = center - 7, center + 8
        scores = [c[lo:hi].max() for c in curves]
        positions = [c[lo:hi].argmax() for c in curves]
        if max(scores) < 0.59 or (
            max(scores) < 0.70
            and (min(scores) < 0.47 or abs(positions[0] - positions[1]) > 3)
        ):
            return n
    return 4


def free_ends(boxes, dims):
    centers = np.float32([q.mean(0) for q in boxes])
    for q in boxes:
        u = q[1] - q[0]
        v = q[3] - q[0]
        center = q.mean(0)
        for side in (-1, 1):
            delta = centers - center
            if np.any(
                (np.abs(delta[:, 1]) < 0.5 * abs(v[1]))
                & (delta[:, 0] * side > 0.5 * u[0])
            ):
                continue
            probe = (center + side * 1.1 * u) / dims
            if np.any(probe < 0) or np.any(probe > 1):
                continue
            yield q, side


def recover(frame, rows, cards, boxes, colors, total):
    from geometry import locate

    aspect = [np.linalg.norm(q[3] - q[0]) / np.linalg.norm(q[1] - q[0]) for q in boxes]
    slopes = [(q[3, 0] - q[0, 0]) / np.linalg.norm(q[1] - q[0]) for q in boxes]
    if np.median(aspect) > 1.30 or np.ptp(slopes) < 0.35:
        return []
    entries = sg.layout(frame, rows, cards)
    step = sg.spacing_for(entries)
    if step is None or not 27 <= step <= 48:
        return []
    dims = np.float32(frame.shape[1::-1])
    seen = {r["id"] for r in rows}
    extra = []
    occupied = boxes.copy()
    for i, (q, side) in enumerate(free_ends(boxes, dims)):
        if i >= 6:
            break
        dst = sg.PLANE + np.float32([80 - side * 280, 0])
        matrix = cv.getPerspectiveTransform(q, dst)
        crop = cv.warpPerspective(frame, matrix, (570, 355))
        for matches, key, local in locate(crop, enhance=588, constrained=True):
            code = key.split("_")[0]
            card = cards.get(code)
            if (
                matches < 9
                or not card
                or code in seen
                or card["kind"] == "Leader"
                or not colors.intersection(card["color"].split())
            ):
                continue
            if (
                not 170 < np.linalg.norm(local[1] - local[0]) < 245
                or abs(local.mean(0)[1] - 177) > 34
            ):
                continue
            target = cv.perspectiveTransform(
                np.float32([local]), np.linalg.inv(matrix)
            )[0]
            if (
                not mf.supported(target)
                or (target / dims).min() < -0.06
                or (target / dims).max() > 1.06
                or any(mf.overlap(target, b) > 0.15 for b in occupied)
            ):
                continue
            tile = cv.warpPerspective(
                crop, cv.getPerspectiveTransform(local, sg.PLANE), (420, 355)
            )
            count = corner_count(tile, step)
            if count < 2:
                continue
            extra.append((key, count, target, matches))
            seen.add(code)
            occupied.append(target)
    if not extra:
        return []
    changes = []
    for r, q, _ in entries:
        if r["qty"] != 1 or r.get("rawQty") or r.get("priorQty"):
            continue
        tile = cv.warpPerspective(
            frame, cv.getPerspectiveTransform(q, sg.PLANE), (420, 355)
        )
        count = corner_count(tile, step)
        if count > 1:
            changes.append((r, count))
    projected = total + sum(a[1] for a in extra)
    if projected > 50:
        return []
    if projected + sum(n - 1 for _, n in changes) == 50:
        for r, n in changes:
            r.update(
                qty=n, priorQty=1, review=True, reason="Costes repetidos en perspectiva"
            )
    return extra
