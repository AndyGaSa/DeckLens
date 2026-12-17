import os
import re
from collections import Counter
from urllib.parse import parse_qs, urlsplit

import cv2 as cv
import numpy as np

from deck_rules import allowed_copies
from digital_corner import _components, _match, _open_three, _rank, centers, labels


CODE = re.compile(r"(?:(?:OP|EB|ST|PRB)\d{2}|P)-\d{3}")


def enabled():
    return os.getenv("DECKLENS_KAIZOKU", "1") == "1"


def parse_deck(value, cards):
    if not value or len(value) > 4096:
        return None
    try:
        url = urlsplit(value)
        if (url.scheme != "https" or url.netloc not in {"cardkaizoku.com", "www.cardkaizoku.com"}
                or url.path != "/deckbuilder" or url.fragment):
            return None
        query = parse_qs(url.query, max_num_fields=24)
    except ValueError:
        return None
    if query.get("game") != ["onepiece"] or len(query.get("deck", [])) != 1:
        return None
    counts = {}
    for entry in query["deck"][0].split("|"):
        qty, sep, code = entry.partition("x")
        if (not sep or not re.fullmatch(r"[1-9]\d?", qty) or not CODE.fullmatch(code)
                or code in counts or int(qty) > allowed_copies(code)):
            return None
        counts[code] = int(qty)
    leaders = [code for code in counts if cards.get(code, {}).get("kind") == "Leader"]
    if len(leaders) != 1 or counts[leaders[0]] != 1 or sum(counts.values()) != 51:
        return None
    return counts


def qr_deck(frame, cards):
    h, w = frame.shape[:2]
    region = frame[:round(h * .18), round(w * .79):]
    if min(region.shape[:2]) < 64:
        return None
    scale = min(1.0, 900 / max(region.shape[:2]))
    if scale < 1:
        region = cv.resize(region, None, fx=scale, fy=scale, interpolation=cv.INTER_AREA)
    detector = cv.QRCodeDetector()
    value, _, _ = detector.detectAndDecode(region)
    if not value and max(region.shape[:2]) < 400:
        region = frame[:round(h * .2), round(w * .76):]
        region = cv.resize(region, None, fx=2, fy=2, interpolation=cv.INTER_CUBIC)
        value, _, _ = detector.detectAndDecode(region)
    return parse_deck(value, cards)


def badge(tile):
    gray = cv.cvtColor(tile[25:76, 150:202], cv.COLOR_BGR2GRAY)
    if np.mean(gray < 100) < .68:
        return None
    votes = []
    for threshold in (110, 125, 135, 165, 195):
        components, stats, _ = _components(gray > threshold)
        readings = []
        for j, (x, y, w, h, area) in enumerate(stats, 1):
            if (15 <= x + w / 2 <= 36 and 18 <= y + h / 2 <= 33
                    and 15 <= h <= 27 and 5 <= w <= 24 and area >= 55):
                mask = components == j
                value = _match(mask, "1234", .24, .035)
                if value is None and w / h < .58:
                    stem = mask[y:y+h, x:x+w]
                    if (np.max(np.sum(stem, axis=0)) >= .85 * h and
                            np.min(np.argmax(stem[h//2:], axis=1)) >= .28 * w):
                        value = "1"
                if value is None:
                    ranks = _rank(mask)
                    if ({key for _, key in ranks[:2]} == {"3", "8"} and
                            ranks[1][0] < .28 and _open_three(mask)):
                        value = "3"
                if value:
                    readings.append(int(value))
        if len(readings) == 1:
            votes.extend(readings)
    return votes[0] if len(votes) >= 2 and len(set(votes)) == 1 else None


def grid(frame, items):
    dims = np.float32(frame.shape[1::-1])
    anchors = []
    for row in items:
        if row.get("excluded") or row.get("matches", 0) < 12 or not row.get("quad"):
            continue
        q = np.float32(row["quad"]) * dims
        if q.shape != (4, 2) or not np.isfinite(q).all():
            continue
        w, h = q[2] - q[0]
        if w >= 65 and .66 * h < w < .78 * h and abs(q[1, 1] - q[0, 1]) < .025 * w:
            anchors.append(q)
    if len(anchors) < 5:
        return []
    size = np.median([q[2] - q[0] for q in anchors], axis=0)
    points = [q.mean(0) for q in anchors if np.all(abs((q[2] - q[0]) / size - 1) < .05)]
    if len(points) < 5:
        return []
    axes = []
    for coords, span, limit, lo, hi in zip(np.array(points).T, size, dims, (1.01, 1.04), (1.17, 1.24)):
        values = centers(coords, span * .12)
        gaps = [g for g in np.diff(values) if lo * span < g < hi * span]
        if len(values) < 2 or not gaps:
            return []
        step = np.median(gaps)
        slots = np.rint((np.array(values) - values[0]) / step)
        origin = np.median(values - slots * step)
        if max(abs(values - origin - slots * step)) > .04 * span:
            return []
        axis = [origin + i * step for i in range(-24, 25)
                if .49 * span <= origin + i * step <= limit - .49 * span]
        axes.append(axis)
    if len(axes[0]) * len(axes[1]) > 64:
        return []
    result = []
    for y in axes[1]:
        for x in axes[0]:
            q = np.float32([[-1, -1], [1, -1], [1, 1], [-1, 1]]) * size / 2 + np.float32([x, y])
            matrix = cv.getPerspectiveTransform(q, np.float32([[0, 0], [210, 0], [210, 294], [0, 294]]))
            qty = badge(cv.warpPerspective(frame, matrix, (210, 76)))
            if qty:
                result.append((qty, q))
    return result if len(result) >= max(5, .85 * len(points)) else []


def verify_caption(frame, q):
    from printed_code import read_rows

    x, y = q[3]
    w = q[2, 0] - x
    crop = cv.getRectSubPix(frame, (round(.9 * w), round(.19 * w)),
                            (float(x + w / 2), float(y + .085 * w)))
    gray = cv.resize(cv.cvtColor(crop, cv.COLOR_BGR2GRAY), None, fx=4, fy=4,
                     interpolation=cv.INTER_CUBIC)
    gray = 255 - gray
    gray = cv.copyMakeBorder(gray, 12, 12, 12, 12, cv.BORDER_CONSTANT, value=255)
    return read_rows([gray])[0]


def apply(image, scan, cards):
    if not enabled() or scan.get("mode") != "digital":
        return None
    frame = np.ascontiguousarray(np.rot90(image, -scan.get("rotation", 0)))
    dims = np.float32(frame.shape[1::-1])
    items = [row for row in scan["items"] if not row.get("excluded")]
    cells = grid(frame, items)
    if not cells:
        return None
    quads = [q for _, q in cells]
    near = []
    for q in quads:
        rows = [r for r in items if r.get("quad") and
                np.linalg.norm(np.mean(r["quad"], axis=0) * dims - q.mean(0)) < .28 * (q[1, 0] - q[0, 0])]
        if len(rows) > 1:
            return None
        near.append(rows[0] if rows else None)
    if any(not any(r is row for r in near) for row in items):
        return None
    first = labels(frame, quads, compact=True)
    second = labels(frame, quads, compact=True, alternate=True)
    agreed = sum(row is not None and row["id"] in (a, b) and row.get("matches", 0) >= 12
                 for row, a, b in zip(near, first, second))
    if agreed < max(5, .65 * len(items)):
        return None
    qr = qr_deck(frame, cards)
    result = []
    qr_dependent = False
    retries = 0
    for (qty, q), row, a, b in zip(cells, near, first, second):
        strong = row is not None and row.get("matches", 0) >= 12
        if strong:
            code = row["id"]
            if a and b and code not in (a, b):
                if qr and qr.get(code) == qty and row.get("matches", 0) >= 20:
                    qr_dependent = True
                elif retries >= 6 or verify_caption(frame, q) != code:
                    return None
                else:
                    retries += 1
        elif a and a == b:
            code = a
        elif qr and len({c for c in (a, b) if c and qr.get(c) == qty}) == 1:
            code = next(c for c in (a, b) if c and qr.get(c) == qty)
            qr_dependent = True
        elif (a or b) and retries < 6:
            retries += 1
            code = verify_caption(frame, q)
            if not code or code not in (a, b):
                return None
        else:
            return None
        if not CODE.fullmatch(code) or qty > allowed_copies(code):
            return None
        card = cards.get(code, {})
        if card.get("kind") == "Leader" and qty != 1:
            return None
        item = dict(row) if row and row["id"] == code else {
            "id": code, "key": card.get("key", code), "choices": [code],
            "matches": 0, "die": False, "excluded": False,
            "quad": (q / dims).tolist(),
        }
        item.update(qty=qty, cornerEvidence=True,
                    review=not card or not strong, reason="Cantidad CardKaizoku")
        if code in (a, b):
            item["printedCode"] = code
        if not card:
            item["unknownCatalog"] = True
        result.append(item)
    counts = Counter({r["id"]: r["qty"] for r in result})
    leaders = [r for r in result if cards.get(r["id"], {}).get("kind") == "Leader"]
    if len(counts) != len(result) or len(leaders) != 1 or sum(counts.values()) > 51:
        return None
    if qr_dependent and counts != qr:
        return None
    if qr == counts:
        for item in result:
            item["reason"] = "QR y cantidad CardKaizoku"
    return {**scan, "items": result, "cornerOriginal": scan["items"],
            "cornerAuto": sum(row is None or row["id"] != item["id"] or row["qty"] != item["qty"]
                              for row, item in zip(near, result)),
            "kaizoku": "qr" if qr == counts else "visual"}
