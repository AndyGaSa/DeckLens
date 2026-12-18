from functools import lru_cache

import cv2 as cv
import numpy as np

import gap_review
import missing_front
import vision

SLOT = gap_review.CARD + np.float32([96, 48])


def printed_leader(frame, active, boxes, cards):
    found = []
    dims = np.float32(frame.shape[1::-1])
    gray = cv.cvtColor(frame, cv.COLOR_BGR2GRAY)
    for quad in gap_review.faces(frame, boxes):
        tile = vision.warp(gray, quad)
        names = gap_review.read_title(tile[220:])
        code = gap_review.leader_by_name(names, active, cards)
        if not code:
            continue
        key = cards[code]["key"]
        ref = cv.imread(str(vision.CARDS / (key + ".jpg")), 0)
        if ref is None or ref.shape != tile.shape:
            continue
        scores = cv.matchTemplate(
            tile[240:283], ref[251:274, 46:164], cv.TM_CCOEFF_NORMED
        )
        _, score, _, (x, y) = cv.minMaxLoc(scores)
        if score < 0.72:
            continue
        band = tile[234 + y : 248 + y, 32 + x : 86 + x]
        role = cv.matchTemplate(band, ref[247:257, 81:129], cv.TM_CCOEFF_NORMED)
        if role.max() >= 0.66:
            found.append(
                gap_review.row_for(
                    code, key, 1, quad, dims, "Nombre, tipo de líder y colores"
                )
            )
    if len(found) == 1:
        return found[0]


@lru_cache(maxsize=32)
def templates(key):
    title, cost = gap_review.title_bands()[key]
    return tuple(
        (
            scale,
            cv.resize(title, None, fx=scale, fy=scale),
            cv.resize(cost, None, fx=scale, fy=scale),
        )
        for scale in (0.9, 0.95, 1.0, 1.05, 1.1)
    )


def locate(tile, key):
    best = 0
    result = None
    for scale, title, icon in templates(key):
        names = cv.matchTemplate(tile[225:380], title, cv.TM_CCOEFF_NORMED)
        if names.max() < 0.66:
            continue
        icons = cv.matchTemplate(tile[:151], icon, cv.TM_CCOEFF_NORMED)
        peaks = (names == cv.dilate(names, np.ones((13, 29), np.uint8))) & (
            names >= 0.66
        )
        for y, x in zip(*np.where(peaks)):
            x0, y0 = np.int32([x, y + 225]) - np.rint(
                np.array([31, 245]) * scale
            ).astype(int)
            if x0 < 0 or y0 < 0:
                continue
            left = max(0, x0 - 35)
            top = max(0, y0 - 16)
            region = icons[top : y0 + 17, left : x0 + 36]
            if not region.size:
                continue
            _, score, _, (dx, dy) = cv.minMaxLoc(region)
            quality = float(names[y, x]) + 0.5 * score
            if score < 0.70 or quality <= best:
                continue
            upper = np.float32([left + dx, top + dy]) - np.float32([9, 9]) * scale
            lower = np.float32([x, y + 225]) - np.float32([40, 254]) * scale
            across = np.float32([210 * scale, 0])
            down = (lower - upper) * 294 / 245 + np.float32([0, 294 * scale])
            best = quality
            result = np.float32(
                [upper, upper + across, upper + across + down, upper + down]
            )
    return result


def unoccupied(frame, boxes, eligible):
    gray = cv.cvtColor(frame, cv.COLOR_BGR2GRAY)
    dims = np.float32(frame.shape[1::-1])
    for _, q in missing_front.seed_slots(frame, boxes, 4):
        matrix = cv.getPerspectiveTransform(q, SLOT)
        tile = cv.warpPerspective(gray, matrix, (402, 390))
        hits = []
        for key in eligible:
            local = locate(tile, key)
            if local is None:
                continue
            target = cv.perspectiveTransform(
                np.float32([local]), np.linalg.inv(matrix)
            )[0]
            if np.min(target / dims) < -0.02 or np.max(target / dims) > 1.02:
                continue
            if missing_front.overlap(target, q) < 0.42 or any(
                missing_front.overlap(target, b) > 0.25 for b in boxes
            ):
                continue
            hits.append((key, target))
        if len(hits) == 1:
            yield hits[0]


def recover(image, scan, cards):
    active = [r for r in scan["items"] if not r.get("excluded")]
    if (
        scan.get("mode") != "photo"
        or not 10 <= len(active) <= 26
        or any(r.get("die") for r in active)
    ):
        return scan
    total = sum(r["qty"] for r in active)
    if not 46 <= total <= 50:
        return scan
    leaders = [r for r in active if cards.get(r["id"], {}).get("kind") == "Leader"]
    if len(leaders) > 1:
        return scan
    frame = np.ascontiguousarray(np.rot90(image, -scan["rotation"]))
    boxes = missing_front.layout(active, frame.shape)
    if len(boxes) != len(active):
        return scan
    present = {r["id"] for r in scan["items"]}
    if not leaders:
        leader = printed_leader(frame, active, boxes, cards)
        if leader and leader["id"] not in present:
            return {**scan, "items": scan["items"] + [leader]}
        return scan
    if leaders[0]["qty"] != 1:
        return scan
    colors = set(cards[leaders[0]["id"]]["color"].split())
    eligible = []
    for key in gap_review.title_bands():
        code = key.split("_")[0]
        card = cards.get(code)
        if (
            code not in present
            and card
            and card["kind"] != "Leader"
            and colors.intersection(card["color"].split())
        ):
            eligible.append(key)
    if not eligible:
        return scan
    dims = np.float32(frame.shape[1::-1])
    proposals = []
    for key, target in unoccupied(frame, boxes, eligible):
        code = key.split("_")[0]
        if any(
            r["id"] == code
            and missing_front.overlap(target, np.float32(r["quad"]) * dims) >= 0.9
            for r in proposals
        ):
            continue
        votes = [
            vision.copies(frame, target + dx * (target[1] - target[0]), code)
            for dx in (-0.04, -0.02, 0, 0.02, 0.04)
        ]
        qty = votes[2]
        if votes.count(qty) < 4 or not 1 <= qty <= 4 or total + qty > 51:
            continue
        proposals.append(
            gap_review.row_for(code, key, qty, target, dims, "Coste y título alineados")
        )
    if len(proposals) != 1:
        return scan
    return {**scan, "items": scan["items"] + proposals}
