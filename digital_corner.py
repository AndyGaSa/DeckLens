"""Dark lower-right ×N badges on axis-aligned deck-builder screenshots."""

import itertools
from collections import Counter
from functools import lru_cache

import cv2 as cv
import numpy as np

from deck_rules import allowed_copies


def _components(mask):
    _, labels, stats, centers = cv.connectedComponentsWithStats(mask.astype(np.uint8))
    return labels, stats[1:], centers[1:]


def _normalize(mask):
    x, y, w, h = cv.boundingRect(mask.astype(np.uint8))
    if w < 1 or h < 3:
        return None
    return cv.resize(
        mask[y : y + h, x : x + w].astype(np.float32),
        (20, 32),
        interpolation=cv.INTER_AREA,
    ), w / h


@lru_cache(maxsize=1)
def _templates():
    from PIL import Image, ImageDraw, ImageFont

    masks = []
    for family in (
        "DejaVuSans",
        "DejaVuSans-Bold",
        "LiberationSans-Regular",
        "LiberationSans-Bold",
        "Lato-Bold",
        "Lato-Heavy",
        "OpenSans-Bold",
        "OpenSans-ExtraBold",
    ):
        try:
            font = ImageFont.truetype(family + ".ttf", 42)
        except OSError:
            continue
        for label in "0123456789xX×":
            im = Image.new("L", (58, 60))
            ImageDraw.Draw(im).text((3, 0), label, font=font, fill=255)
            glyph = _normalize(np.asarray(im) >= 128)
            if glyph is not None:
                masks.append((label, *glyph))
    return masks


def _rank(mask):
    value = _normalize(mask)
    if value is None:
        return []
    glyph, ratio = value
    best = {}
    for char, template, aspect in _templates():
        label = "x" if char in "xX×" else char
        loss = np.mean(np.abs(glyph - template)) + 0.12 * abs(np.log(ratio / aspect))
        best[label] = min(best.get(label, float("inf")), float(loss))
    return sorted((loss, char) for char, loss in best.items())


def _open_three(mask):
    """Both bowls must open to the left, with a shorter middle stroke."""
    x,y,w,h = cv.boundingRect(mask.astype(np.uint8))
    if w < 10 or h < 16:
        return False
    ink = mask[y:y+h,x:x+w]
    background = np.pad((~ink).astype(np.uint8),1,constant_values=1)
    if cv.connectedComponents(background,connectivity=4)[0] != 2:
        return False
    edge = np.argmax(ink,axis=1) / w
    top = edge[h//5:round(.43*h)]
    bottom = edge[round(.56*h):round(.8*h)]
    return (np.count_nonzero(top > .52) >= 2 and np.count_nonzero(bottom > .52) >= 2
            and .15 < np.min(edge[round(.43*h):round(.56*h)]) < .48)


def _match(mask, allowed, maximum=0.29, margin=0.025):
    ranked = _rank(mask)
    if len(ranked) < 2:
        return None
    err, char = ranked[0]
    if (char == "3" and "3" in allowed and ranked[1][1] == "8"
            and err <= min(maximum, .24) and ranked[1][0] - err < margin
            and len(ranked)>2 and ranked[2][0]-err >= margin and _open_three(mask)):
        return char
    if char not in allowed or err > maximum or ranked[1][0] - err < margin:
        return None
    return char


S = 2


def badge(tile):
    # Tile normalized to 188x262. White × and digit must be distinct components.
    region = cv.cvtColor(tile[198:258, 102:182], cv.COLOR_BGR2GRAY)
    if np.mean(region < 100) < 0.51:
        return None
    votes = []
    for threshold in (110, 130, 145, 160, 190):
        labels, stats, _ = _components(region > threshold)
        pair = []
        for j, (x, y, w, h, area) in enumerate(stats, 1):
            cx, cy = x + w / 2, y + h / 2
            if not (16 <= cy <= 43 and 8 <= h <= 36 and 4 <= w <= 31 and area >= 35):
                continue
            if 12 <= cx <= 36 or 39 <= cx <= 65:
                pair.append((cx, cy, h, labels == j))
        if len(pair) != 2:
            continue
        left, right = sorted(pair, key=lambda p: p[0])
        if not (
            11 <= right[0] - left[0] <= 32
            and max(left[2], right[2]) >= 16
            and abs(right[1] - left[1]) <= 7
        ):
            continue
        # Some builders put the multiplier after the digit (4x), others before (×4).
        if right[2] >= 16 and _match(left[3], "x", 0.34, 0.005) == "x":
            digit = right
        elif left[2] >= 16 and _match(right[3], "x", 0.34, 0.005) == "x":
            digit = left
        else:
            continue
        value = _match(digit[3], "123456789", 0.30, 0.018)
        if value:
            votes.append(int(value))
    if len(votes) >= 2 and len(set(votes)) == 1:
        return votes[0]
    return None


def centers(coords, tol):
    groups = []
    for x in sorted(coords):
        if not groups or x - groups[-1][0] > tol:
            groups.append([])
        groups[-1].append(x)
    return [float(np.median(g)) for g in groups]


def cells(frame, items, cards):
    dims = np.float32(frame.shape[1::-1])
    points = []
    for row in items:
        if not row.get("quad") or cards.get(row["id"], {}).get("kind") == "Leader":
            continue
        q = np.float32(row["quad"]) * dims
        if q.shape != (4, 2) or not np.isfinite(q).all():
            continue
        w, h = q[2] - q[0]
        if (
            w >= 55
            and h > 0
            and 0.63 < w / h < 0.81
            and abs(q[1, 1] - q[0, 1]) < 0.04 * w
        ):
            points.append([*q.mean(axis=0), w, h])
    if len(points) < 6:
        return []
    a = np.float32(points)
    w, h = np.median(a[:, 2:], axis=0)
    a = a[np.all(abs(a[:, 2:] / [w, h] - 1) < 0.08, axis=1)]
    xs, ys = centers(a[:, 0], w * 0.15), centers(a[:, 1], h * 0.15)
    if len(xs) < 3 or len(ys) < 2 or len(xs) * len(ys) > 64:
        return []
    if min(np.diff(xs)) < 0.96 * w or min(np.diff(ys)) < h:
        return []
    # Interpolate one empty column only when adjacent pitches agree.
    pitch = np.median(np.diff(xs))
    if 0.97 * w < pitch < 1.35 * w:
        gaps = [
            (l + r) / 2
            for l, r in itertools.pairwise(xs)
            if 1.9 * pitch < r - l < 2.1 * pitch
        ]
        if len(gaps) == 1 and (len(xs) + 1) * len(ys) <= 64:
            xs = sorted(xs + gaps)
    cells = []
    for y in ys:
        for x in xs:
            q = np.float32([[-1, -1], [1, -1], [1, 1], [-1, 1]]) * [w / 2, h / 2] + [
                x,
                y,
            ]
            if np.min(q) < -1 or np.any(q > dims + 1):
                continue
            transform = cv.getPerspectiveTransform(
                np.float32(q), np.float32([[0, 0], [188, 0], [188, 262], [0, 262]])
            )
            tile = cv.warpPerspective(frame, transform, (188, 262))
            n = badge(tile)
            if n:
                cells.append((n, np.float32(q)))
    return cells if len(cells) >= max(5, 0.6 * len(a)) else []


def labels(frame, quads, alternate=False, compact=False):
    """Read captions under individual tiles, independently of the deck total."""
    from printed_code import read_rows
    if not quads:
        return []
    strips = []
    for q in quads:
        x, y = q[3]
        w = q[2, 0] - x
        # Narrow gutters place the caption directly beneath the frame.
        width, height, offset = (.72, .16, .08) if compact else (1, .23, .15)
        box = cv.getRectSubPix(
            frame, (round(width*w), round(height*w)), (float(x + w / 2), float(y + offset*w))
        )
        g = cv.resize(
            cv.cvtColor(box, cv.COLOR_BGR2GRAY), (360, 80) if compact else (376, 88), interpolation=cv.INTER_CUBIC
        )
        strips.append(255 - g if alternate != compact else
                      255 - cv.threshold(g, 0, 255, cv.THRESH_BINARY + cv.THRESH_OTSU)[1])
    return read_rows(strips)


def apply(image, scan, cards):
    if scan["mode"] != "digital":
        return scan
    frame = np.ascontiguousarray(np.rot90(image, -scan["rotation"]))
    dims = np.float32(frame.shape[1::-1])
    items = scan["items"]
    badges = cells(frame, items, cards)
    if not badges:
        return scan
    quads = [quad for _, quad in badges]
    pitch = np.diff(sorted({float(q[0,1]) for q in quads}))
    compact = bool(len(pitch) and np.median(pitch) < 1.68 * (quads[0][1,0]-quads[0][0,0]))
    names = labels(frame, quads, compact=compact)
    seen = Counter(r["id"] for r in items)
    printed = Counter(names)
    colors = [
        set(cards[r["id"]]["color"].split())
        for r in items
        if not r["excluded"] and cards.get(r["id"], {}).get("kind") == "Leader"
    ]
    pairs = []
    for (qty, q), name in zip(badges, names):
        near = [
            r
            for r in items
            if r.get("quad")
            and np.linalg.norm(np.mean(r["quad"], axis=0) * dims - q.mean(0))
            < 0.4 * (q[1, 0] - q[0, 0])
        ]
        if len(near) > 1:
            continue
        row = near[0] if near else None
        if row and (row["excluded"] or row.get("die") or seen[row["id"]] != 1):
            continue
        pairs.append((qty, q, name, row))
    # Confirm the layout by agreement between existing fronts and local printed IDs.
    agreement = sum(row is not None and row["id"] == name for _, _, name, row in pairs)
    if agreement < max(4, 0.4 * len(badges)):
        return scan
    from printed_code import replace_weak
    conflicts = [(q,name,row) for _,q,name,row in pairs
                 if row and row.get("matches",0)<7 and name and name!=row["id"]
                 and printed[name]==1 and not seen[name]]
    if conflicts:
        repeated = labels(frame,[q for q,_,_ in conflicts],alternate=True,compact=compact)
        for (_,name,row),check in zip(conflicts,repeated):
            if name==check and replace_weak(row,name,cards,items):
                row.update(printedCode=name,cornerEvidence=True)
    for qty, q, name, row in pairs:
        code = row["id"] if row else name
        card = cards.get(code)
        if (
            not card
            or card.get("kind") not in {"Character", "Stage", "Event"}
            or qty > allowed_copies(code)
        ):
            continue
        if row is not None:
            if (
                row["qty"] == 1
                and qty > 1
                and not row.get("rawQty")
                # A duplicated OCR label cannot displace two strong distinct
                # fronts. The quantity is read from the tile independently.
                and (name in (None, code) or
                     (row.get("matches",0) >= 20 and (name not in cards or printed[name] > 1)))
            ):
                row.update(
                    qty=qty,
                    cornerEvidence=True,
                    priorQty=1,
                    review=not (name == code and row.get("matches",0) >= 7 and not row.get("previousId")),
                    reason="Código impreso" if row.get("previousId") else "Multiplicador inferior",
                )
        elif (
            name
            and not seen[name]
            and printed[name] == 1
            and len(colors) == 1
            and colors[0].intersection(card["color"].split())
        ):
            items.append(
                {
                    "id": name,
                    "key": card["key"],
                    "choices": [name],
                    "qty": qty,
                    "excluded": False,
                    "cornerEvidence": True,
                    "die": False,
                    "matches": 0,
                    "review": True,
                    "reason": "Código bajo la carta",
                    "quad": (q / dims).tolist(),
                }
            )
            seen[name] += 1
    return scan
