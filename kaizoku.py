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


def small_qr(region):
    try:
        import zxingcpp
    except ImportError:
        return None
    for factor in (1, 2, 4):
        tile = cv.resize(region, None, fx=factor, fy=factor, interpolation=cv.INTER_CUBIC)
        sharpened = cv.addWeighted(tile, 2, cv.GaussianBlur(tile, (0, 0), factor * .6), -1, 0)
        for view in (tile, sharpened):
            code = zxingcpp.read_barcode(view, formats=zxingcpp.BarcodeFormat.QRCode)
            if code:
                return code.text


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
    if not value and max(region.shape[:2]) <= 800 and os.getenv("DECKLENS_QR_RETRY", "1") == "1":
        crop = frame[:round(h * .2), round(w * .76):]
        if max(crop.shape[:2]) <= 400:
            value = small_qr(crop)
            if value:
                return parse_deck(value, cards)
        gray = cv.cvtColor(crop, cv.COLOR_BGR2GRAY)
        for factor in (4, 3):
            enlarged = cv.resize(gray, None, fx=factor, fy=factor, interpolation=cv.INTER_CUBIC)
            sharp = cv.addWeighted(enlarged, 2, cv.GaussianBlur(enlarged, (0, 0), factor * .65), -1, 0)
            for view in (sharp, enlarged, cv.threshold(enlarged, 0, 255, cv.THRESH_OTSU)[1]):
                value, _, _ = detector.detectAndDecode(view)
                if value:
                    return parse_deck(value, cards)
    return parse_deck(value, cards)


def badge(tile, dense=False):
    gray = cv.cvtColor(tile[25:76, 150:202], cv.COLOR_BGR2GRAY)
    if np.mean(gray < 100) < .68:
        return None
    votes = []
    thresholds = (110, 125, 135, 150, 165, 180, 195, 210) if dense else (110, 125, 135, 165, 195)
    for threshold in thresholds:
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


def badge_ocr(tile):
    import subprocess

    gray = cv.cvtColor(tile[25:76, 150:202], cv.COLOR_BGR2GRAY)
    if np.mean(gray < 100) < .68:
        return None
    _, stats, _ = _components(gray > 160)
    glyphs = [s for s in stats if 15 <= s[0] + s[2] / 2 <= 36 and
              18 <= s[1] + s[3] / 2 <= 33 and 15 <= s[3] <= 27 and
              5 <= s[2] <= 24 and s[4] >= 55]
    if len(glyphs) != 1:
        return None
    crop = cv.resize(gray[8:42, 8:44], None, fx=4, fy=4, interpolation=cv.INTER_CUBIC)
    crop = cv.normalize(255 - crop, None, 0, 255, cv.NORM_MINMAX)
    binary = cv.threshold(crop, 0, 255, cv.THRESH_BINARY + cv.THRESH_OTSU)[1]
    votes = []
    for value in (crop, binary):
        value = cv.copyMakeBorder(value, 20, 20, 20, 20, cv.BORDER_CONSTANT, value=255)
        try:
            result = subprocess.check_output(
                ["tesseract", "stdin", "stdout", "--psm", "10", "-c",
                 "tessedit_char_whitelist=1234"],
                input=cv.imencode(".png", value)[1].tobytes(),
                env={**os.environ, "OMP_THREAD_LIMIT": "1"}, timeout=1,
                stderr=subprocess.DEVNULL,
            ).decode().strip()
        except (OSError, subprocess.SubprocessError):
            return None
        if result not in {"1", "2", "3", "4"}:
            return None
        votes.append(int(result))
    return votes[0] if votes[0] == votes[1] else None


def grid(frame, items, refine=False):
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
    unresolved = []
    for y in axes[1]:
        for x in axes[0]:
            q = np.float32([[-1, -1], [1, -1], [1, 1], [-1, 1]]) * size / 2 + np.float32([x, y])
            matrix = cv.getPerspectiveTransform(q, np.float32([[0, 0], [210, 0], [210, 294], [0, 294]]))
            tile = cv.warpPerspective(frame, matrix, (210, 76))
            qty = badge(tile)
            if qty is None and refine:
                qty = badge(tile, dense=True)
            if qty:
                result.append((qty, q))
            elif refine:
                unresolved.append((tile, q))
    if len(result) < max(5, .85 * len(points)):
        return []
    if refine:
        checked = 0
        for tile, q in unresolved:
            if checked >= 4:
                break
            if np.mean(cv.cvtColor(tile[25:76, 150:202], cv.COLOR_BGR2GRAY) < 100) < .68:
                continue
            checked += 1
            qty = badge_ocr(tile)
            if qty:
                result.append((qty, q))
    return sorted(result, key=lambda cell: (float(cell[1][0, 1]), float(cell[1][0, 0])))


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


def enhanced_labels(frame, quads, sharpen=False, candidates=None):
    from printed_code import read_rows

    gray = cv.cvtColor(frame, cv.COLOR_BGR2GRAY)
    strips = []
    width, height, offset = (.72, .12, .075) if sharpen else (.72, .16, .08)
    for q in quads:
        x, y = q[3]
        w = q[2, 0] - x
        matrix = np.float32([[width * w / 360, 0, x + w * (.5 - width / 2)],
                             [0, height * w / 96, y + w * (offset - height / 2)]])
        strip = cv.warpAffine(gray, matrix, (360, 96), flags=cv.INTER_CUBIC | cv.WARP_INVERSE_MAP,
                              borderMode=cv.BORDER_REPLICATE)
        strip = cv.normalize(255 - strip, None, 0, 255, cv.NORM_MINMAX)
        if sharpen:
            strip = cv.addWeighted(strip, 1.8, cv.GaussianBlur(strip, (0, 0), 2), -.8, 0)
        strips.append(cv.copyMakeBorder(strip, 8, 8, 8, 8, cv.BORDER_CONSTANT, value=255))
    return read_rows(strips, candidates) if candidates else read_rows(strips)


def apply(image, scan, cards):
    if not enabled() or scan.get("mode") != "digital":
        return None
    frame = np.ascontiguousarray(np.rot90(image, -scan.get("rotation", 0)))
    items = [row for row in scan["items"] if not row.get("excluded")]
    cells = grid(frame, items)
    if not cells:
        return None
    readings = {}
    candidate = read_grid(frame, scan, cards, cells, items, readings=readings)
    if candidate is not None:
        return candidate
    if (os.getenv("DECKLENS_KAIZOKU_ENHANCE", "1") != "1" or
            np.median([q[1, 0] - q[0, 0] for _, q in cells]) > 140):
        return None
    refined = grid(frame, items, refine=True)
    candidate = read_grid(frame, scan, cards, refined, items, readings=readings) if len(refined) > len(cells) else None
    if candidate is None:
        candidate = read_grid(frame, scan, cards, refined, items, enhanced=True, readings=readings)
    if candidate is not None:
        candidate["enhancedCaption"] = True
    return candidate


def read_grid(frame, scan, cards, cells, items, enhanced=False, readings=None):
    if not cells:
        return None
    dims = np.float32(frame.shape[1::-1])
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
    if enhanced:
        first = enhanced_labels(frame, quads)
        second = enhanced_labels(frame, quads, sharpen=True)
    else:
        first = labels(frame, quads, compact=True)
        second = labels(frame, quads, compact=True, alternate=True)
    if readings is not None:
        if "qr" not in readings:
            readings["qr"] = qr_deck(frame, cards)
        qr = readings["qr"]
        if enhanced and qr and len(qr) == len(cells):
            first, second = reconcile_labels(frame, cells, near, readings, first, second)
        else:
            readings.update({q.tobytes(): (a, b) for q, a, b in zip(quads, first, second)})
        return resolve(frame, scan, cards, cells, near, first, second, qr)
    return resolve(frame, scan, cards, cells, near, first, second, qr_deck(frame, cards))


def reconcile_labels(frame, cells, near, readings, first, second):
    qr = readings["qr"]
    left, right = list(first), list(second)
    if Counter(qty for qty, _ in cells) != Counter(qr.values()):
        return left, right
    weak = [i for i, row in enumerate(near) if not row or row.get("matches", 0) < 12]
    if len(weak) > min(8, len(cells) * .4):
        return left, right
    quads = [cells[i][1] for i in weak]
    extra = {}
    if weak:
        extra = dict(zip(weak, zip(enhanced_labels(frame, quads, candidates=qr),
                                    enhanced_labels(frame, quads, sharpen=True, candidates=qr))))
    for i, ((qty, quad), row) in enumerate(zip(cells, near)):
        previous = readings.get(quad.tobytes(), ())
        votes = (*previous, first[i], second[i], *extra.get(i, ()))
        if i not in extra:
            if row["id"] in previous and qr.get(row["id"]) == qty:
                left[i], right[i] = previous
            continue
        choices = {c for c in votes if c and qr.get(c) == qty}
        if row and row.get("matches", 0) >= 6 and qr.get(row["id"]) == qty:
            choices.add(row["id"])
        if len(choices) == 1:
            left[i] = next(iter(choices))
            right[i] = None
    return left, right


def resolve(frame, scan, cards, cells, near, first, second, qr):
    dims = np.float32(frame.shape[1::-1])
    items = [row for row in scan["items"] if not row.get("excluded")]
    agreed = sum(row is not None and row["id"] in (a, b) and row.get("matches", 0) >= 12
                 for row, a, b in zip(near, first, second))
    backed = bool(qr and len(cells) == len(qr) and agreed >= 5
                  and Counter(qty for qty, _ in cells) == Counter(qr.values())
                  and len({row["id"] for row, (qty, _) in zip(near, cells)
                           if row and row.get("matches", 0) >= 12 and qr.get(row["id"]) == qty})
                  >= .6 * len(cells))
    qr_dependent = agreed < max(5, .65 * len(items))
    if qr_dependent and not backed:
        return None
    result = []
    retries = 0
    for (qty, q), row, a, b in zip(cells, near, first, second):
        strong = row is not None and row.get("matches", 0) >= 12
        if strong:
            code = row["id"]
            if a and b and code not in (a, b):
                if qr and qr.get(code) == qty and (row.get("matches", 0) >= 20 or
                                                    (backed and a not in qr and b not in qr)):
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
