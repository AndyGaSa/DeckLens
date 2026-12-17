from collections import Counter

import cv2 as cv
import numpy as np

from deck_rules import allowed_copies

PLANE = np.float32([[190, 30], [400, 30], [400, 324], [190, 324]])


def profiles(gray, quad):
    matrix = cv.getPerspectiveTransform(np.float32(quad), PLANE)
    tile = cv.warpPerspective(gray, matrix, (420, 355))
    curves = []
    for y, h in ((9, 36), (59, 43), (111, 44), (166, 44), (230, 52)):
        patch = tile[30 + y : 30 + y + h, 193:205]
        if patch.std() < 9:
            continue
        search = tile[12 + y : 49 + y + h, 19:205]
        score = cv.matchTemplate(search, patch, cv.TM_CCOEFF_NORMED)[:, ::-1]
        curves.append(cv.dilate(score, np.ones((3, 5), np.uint8)))
    if len(curves) < 4:
        return None
    votes = np.float32(curves)
    support = np.sort(votes, axis=0)[-4:]
    joint = support.mean(0)
    best = joint.argmax(0)
    at = np.arange(len(best))
    score = joint[best, at]
    weakest = support[0, best, at]
    return score, weakest, best - 18, tile


def peaks(profile):
    score, weakest, shift, _ = profile
    return [
        (i, float(score[i]), float(weakest[i]), int(shift[i]))
        for i in range(13, 156)
        if score[i] >= 0.68
        and weakest[i] >= 0.48
        and score[i] >= score[i - 5 : i + 6].max()
    ]


def sequence(profile, spacing):
    options = peaks(profile)
    if not options:
        return None
    run = []
    last = 0
    for _ in range(3):
        matches = [p for p in options if 0.65 * spacing <= p[0] - last <= 1.4 * spacing]
        if not matches:
            break
        hit = max(matches, key=lambda p: p[1] - 0.12 * abs((p[0] - last) / spacing - 1))
        last = hit[0]
        run.append(hit)
    if not run:
        return None
    return run


def layout(frame, rows, cards):
    items = [r for r in rows if not r.get("excluded") and r.get("quad") is not None]
    if not 8 <= len(items) <= 35 or any(r.get("die") for r in items):
        return []
    dims = np.float32(frame.shape[1::-1])
    boxes = np.float32([r["quad"] for r in items]) * dims
    edges = boxes[:, 1] - boxes[:, 0]
    widths = np.linalg.norm(edges, axis=1)
    typical = np.median(widths)
    if typical < 60 or np.median(np.abs(edges[:, 1])) > 0.13 * typical:
        return []
    counts = Counter(r["id"] for r in items)
    gray = cv.cvtColor(frame, cv.COLOR_BGR2GRAY)
    out = []
    for r, q, width in zip(items, boxes, widths):
        if (
            counts[r["id"]] != 1
            or cards.get(r["id"], {}).get("kind") == "Leader"
            or allowed_copies(r["id"]) != 4
            or r.get("matches", 0) < 6
            or not 0.72 * typical <= width <= 1.38 * typical
            or not cv.isContourConvex(q)
            or abs(q[1, 1] - q[0, 1]) > 0.19 * width
        ):
            continue
        profile = profiles(gray, q)
        if profile is not None:
            out.append((r, q, profile))
    return out


def spacing_for(entries):
    strong = []
    for _, _, p in entries:
        hits = peaks(p)
        for a in hits:
            if not (a[1] >= 0.85 and a[2] >= 0.65 and a[0] <= 65):
                continue
            for b in hits:
                if (
                    b[1] >= 0.80
                    and b[2] >= 0.60
                    and 0.75 * a[0] <= b[0] - a[0] <= 1.28 * a[0]
                ):
                    strong.append(b[0] / 2)
                    break
            else:
                continue
            break
    if len(strong) < 4:
        return None
    spacing = float(np.median(strong))
    if np.median(np.abs(np.array(strong) - spacing)) > 0.2 * spacing:
        return None
    return spacing


def shifted_runs(tile, spacing):
    groups = []
    for x in range(178, 229, 6):
        maps = []
        for y, h in ((9, 36), (59, 43), (111, 44), (166, 44), (230, 52)):
            patch = tile[30 + y : 30 + y + h, x : x + 9]
            if patch.std() < 9:
                continue
            field = tile[12 + y : 49 + y + h, x - 165 : x + 9]
            scores = cv.matchTemplate(field, patch, cv.TM_CCOEFF_NORMED)[:, ::-1]
            maps.append(cv.dilate(scores, np.ones((3, 3), np.uint8)))
        if len(maps) < 4:
            continue
        support = np.sort(np.float32(maps), axis=0)[-4:]
        joint = support.mean(0)
        best = joint.argmax(0)
        at = np.arange(len(best))
        strength, weakest = joint[best, at], support[0, best, at]
        hits = []
        for i in sorted(range(13, 156), key=lambda k: -strength[k]):
            if strength[i] < 0.93:
                break
            if weakest[i] >= 0.82 and all(abs(i - p) > 10 for p in hits):
                hits.append(i)
        hits.sort()
        if len(hits) != 3:
            continue
        gaps = np.diff([0] + hits)
        if (
            min(gaps) < max(14, 0.48 * spacing)
            or max(gaps) > min(70, 1.65 * spacing)
            or max(gaps) > 1.5 * min(gaps)
        ):
            continue
        if max(best[hits]) - min(best[hits]) > 15:
            continue
        for prior, positions in groups:
            if x - prior <= 12 and np.max(np.abs(np.array(hits) - positions)) <= 5:
                return hits
        groups.append((x, np.array(hits)))
    return []


def bounded_end(tile, last):
    g = tile.astype(np.float32)
    gx = np.abs(cv.Sobel(g, cv.CV_32F, 1, 0, ksize=3, scale=0.25))
    gy = np.abs(cv.Sobel(g, cv.CV_32F, 0, 1, ksize=3, scale=0.25))
    gx = cv.dilate(gx, np.ones((1, 5), np.uint8))
    edge = np.sort(
        [np.percentile(gx[y : y + 55], 45, axis=0) for y in (45, 110, 175, 240)], axis=0
    )[1]
    top = gy[7:58].max(0)
    bottom = gy[295:354].max(0)
    for x in range(max(22, 180 - last), min(202, 201 - last)):
        if edge[x] < 35 or edge[x] < edge[x - 3 : x + 4].max():
            continue
        inner = [np.median(v[x + 5 : x + 19]) for v in (top, bottom)]
        outer = [np.median(v[x - 20 : x - 5]) for v in (top, bottom)]
        if min(inner) > 40 and all(a < 0.45 * b for a, b in zip(outer, inner)):
            return True
    return False


def neighbor_boundary(q, boxes, row, expected):
    transform = cv.getPerspectiveTransform(np.float32(q), PLANE)
    for other, box in boxes:
        if other["id"] == row["id"] or other.get("matches", 0) < 8:
            continue
        p = cv.perspectiveTransform(np.float32([box]), transform)[0][[1, 2]]
        if (
            np.max(np.abs(p[:, 0] - (190 - expected))) <= 12
            and np.max(np.abs(p[:, 1] - [30, 324])) <= 24
        ):
            return True
    return False


def verified_decrease(gray, quad, profile, strong, refs):
    if len(strong) >= 2 and len(refs) == len(strong) and all(
        abs(a[0] - b[0]) <= 6 and b[1] >= 0.90 and b[2] >= 0.80
        for a, b in zip(strong, refs)
    ):
        return True
    if not bounded_end(profile[-1], strong[-1][0]):
        return False
    from print_runs import evidence

    hit = evidence(gray, quad)
    return bool(hit and hit[0] == len(strong) + 1 and hit[1] >= 0.90 and hit[2] >= 0.60)


def review(frame, rows, cards, *, allow_decreases=False, verified_decreases=False):
    from vision import library

    entries = layout(frame, rows, cards)
    spacing = spacing_for(entries)
    if spacing is None:
        return
    keys = {}
    for key in library()[1]:
        keys.setdefault(key.split("_")[0], []).append(str(key))
    boxes = [
        (r, np.float32(r["quad"]) * np.float32(frame.shape[1::-1]))
        for r in rows
        if not r.get("excluded") and r.get("quad") is not None
    ]
    gray = cv.cvtColor(frame, cv.COLOR_BGR2GRAY)
    changes = []
    for row, q, profile in entries:
        if row.get("reason") in (
            "Copias visibles hacia la derecha",
            "Pila vertical",
            "Parcialmente tapada",
        ):
            continue
        refs = reference_profiles(gray, q, keys.get(row["id"], []), spacing)
        n = len(refs) + 1
        if (
            n > row["qty"]
            and min(p[1] for p in refs) >= 0.90
            and min(p[2] for p in refs) >= 0.75
            and max(p[3] for p in refs) - min(p[3] for p in refs) <= 12
        ):
            changes.append((row, n))
            continue
        if row["qty"] < 4 and len(shifted_runs(profile[-1], spacing)) == 3:
            changes.append((row, 4))
            continue
        if not (allow_decreases or verified_decreases):
            continue
        run = sequence(profile, spacing) or []
        strong = [p for p in run if p[1] >= 0.89 and p[2] >= 0.76]
        if (
            not strong
            or len(strong) + 2 != row["qty"]
            or len(refs) >= row["qty"] - 1
            or any(p[0] < strong[-1][0] for p in run if p not in strong)
        ):
            continue
        last = strong[-1][0]
        expected = last + np.median(np.diff([0] + [p[0] for p in strong]))
        blocked = neighbor_boundary(q, boxes, row, expected)
        if not blocked and (
            len(run) != len(strong) or not bounded_end(profile[-1], last)
        ):
            continue
        if not allow_decreases and not verified_decrease(gray, q, profile, strong, refs):
            continue
        changes.append((row, len(strong) + 1))
    total = sum(
        r["qty"]
        for r in rows
        if not r.get("excluded") and cards[r["id"]]["kind"] != "Leader"
    )
    if total + sum(n - r["qty"] for r, n in changes) > 50 and any(
        n > r["qty"] for r, n in changes
    ):
        changes = [(r, n) for r, n in changes if n < r["qty"]]
    for r, n in changes:
        r.update(
            priorQty=r["qty"], qty=n, review=True, reason="Franjas impresas alineadas"
        )


def reference_profiles(gray, quad, keys, spacing):
    from pose_net import reference

    tile = cv.warpPerspective(
        gray, cv.getPerspectiveTransform(np.float32(quad), PLANE), (420, 355)
    )
    options = []
    for key in keys:
        art = reference(key)
        if art is None:
            continue
        art = cv.resize(art, (210, 294), interpolation=cv.INTER_CUBIC)
        maps = []
        x = 5
        for y, h in (
            (10, 25),
            (45, 28),
            (80, 29),
            (115, 28),
            (150, 28),
            (195, 32),
            (240, 33),
        ):
            patch = art[y : y + h, x : x + 12]
            if patch.std() < 12:
                continue
            search = tile[y + 12 : y + 49 + h, 22:207]
            scores = cv.matchTemplate(search, patch, cv.TM_CCOEFF_NORMED)[:, ::-1]
            maps.append(cv.dilate(scores, np.ones((3, 5), np.uint8)))
        if len(maps) < 6:
            continue
        maps = np.sort(np.float32(maps), axis=0)[-5:]
        joint = maps.mean(0)
        best = joint.argmax(0)
        x = np.arange(len(best))
        strength = joint[best, x]
        weakest = maps[0, best, x]
        for i in range(13, 156):
            if (
                strength[i] >= 0.78
                and weakest[i] >= 0.56
                and strength[i] == strength[i - 5 : i + 6].max()
            ):
                options.append(
                    (i, float(strength[i]), float(weakest[i]), int(best[i] - 18))
                )
    distinct = []
    for p in sorted(options, key=lambda x: -x[1]):
        if all(abs(p[0] - q[0]) > 7 for q in distinct):
            distinct.append(p)
    last = 0
    run = []
    for _ in range(3):
        matches = [
            p for p in distinct if 0.70 * spacing <= p[0] - last <= 1.33 * spacing
        ]
        if not matches:
            break
        hit = max(matches, key=lambda p: p[1])
        last = hit[0]
        run.append(hit)
    return run


def suppress_oversized(frame, rows, cards):
    dims = np.float32(frame.shape[1::-1])
    active = [r for r in rows if not r.get("excluded") and r.get("quad") is not None]
    if len(active) < 8 or any(r.get("die") for r in active):
        return
    boxes = np.float32([r["quad"] for r in active]) * dims
    widths = np.linalg.norm(boxes[:, 1] - boxes[:, 0], axis=1)
    typical = np.median(widths)
    for i, (row, q, width) in enumerate(zip(active, boxes, widths)):
        if (
            width < 1.4 * typical
            or row["qty"] != 1
            or not cv.isContourConvex(q)
            or (np.min(q / dims) > -0.01 and np.max(q / dims) < 1.01)
        ):
            continue
        for j, (other, p, w) in enumerate(zip(active, boxes, widths)):
            if (
                i == j
                or other["id"] != row["id"]
                or other.get("excluded")
                or other.get("matches", 0) < 8
                or not 0.72 * typical <= w <= 1.25 * typical
                or width < 1.4 * w
                or not cv.isContourConvex(p)
            ):
                continue
            if cv.intersectConvexConvex(p, q)[0] < 0.85 * cv.contourArea(p):
                continue
            row.update(excluded=True, review=True, reason="Detección fuera de escala")
            break
