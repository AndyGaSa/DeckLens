from functools import lru_cache
from pathlib import Path
import cv2 as cv
import numpy as np
import vision
from gap_review import row_for


def contrast(gray):
    smooth = cv.GaussianBlur(gray.astype("f"), (3, 3), 0.8)
    return smooth - cv.GaussianBlur(smooth, (11, 11), 3)


@lru_cache(maxsize=6)
def names(colors):
    result = {}
    for code, card in vision.catalog().items():
        if card["kind"] == "Leader" or not colors.intersection(card["color"].split()):
            continue
        path = vision.CARDS / (code + ".jpg")
        if not path.exists():
            continue
        ref = cv.imread(str(path), 0)
        if ref is None:
            continue
        reduced = cv.resize(ref, (120, 168), interpolation=cv.INTER_AREA)
        result[code] = contrast(cv.resize(reduced, (210, 294)))[254:273, 50:160].copy()
    return result


def identify(frame, x, y, h, colors):
    tiles = [
        cv.resize(frame[y : y + h, x : x + round(h * f)], (210, 294))
        for f in (0.676, 0.698, 0.721, 0.743)
    ]
    bands = [
        contrast(cv.cvtColor(tile, cv.COLOR_BGR2GRAY))[231:281, 17:193]
        for tile in tiles
    ]
    ranked = sorted(
        (max(cv.matchTemplate(b, ref, cv.TM_CCOEFF_NORMED).max() for b in bands), code)
        for code, ref in names(colors).items()
    )
    if len(ranked) < 2:
        return
    score, code = ranked[-1]
    with np.load(
        Path(__file__).with_name("promo_vectors.npz"), allow_pickle=False
    ) as data:
        votes = vision.features(tiles) @ data["vectors"].T / 2
        promo = str(data["keys"][votes.max(0).argmax()]).split("_")[0]
    if (
        score > 0.75
        and score - ranked[-2][0] > 0.08
        or score > 0.6
        and promo == code
        and votes.max() > 0.72
    ):
        return code


def groups(gray, height):
    kernel = np.ones((max(3, round(height * 0.04)),) * 2, np.uint8)
    found = []
    for threshold in (48, 55, 62):
        mask = cv.morphologyEx(np.uint8(gray > threshold), cv.MORPH_OPEN, kernel)
        for c in cv.findContours(mask, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE)[0]:
            x, y, w, h = cv.boundingRect(c)
            if not 0.98 * height < h < 1.17 * height or not 0.66 < w / h < 1.11:
                continue
            if any(
                abs(x - a) < height * 0.4 and abs(y - b) < height * 0.4
                for a, b, *_ in found
            ):
                continue
            found.append((x, y, w, h))
    return found


def recover(frame, rows, cards):
    active = [r for r in rows if not r.get("excluded")]
    if len(active) < 9 or any("qty" not in row for row in active):
        return
    leaders = [r for r in active if cards[r["id"]]["kind"] == "Leader"]
    total = sum(r["qty"] for r in active)
    if (
        len(leaders) != 1
        or not 9 <= len(active) <= 23
        or total >= 46
        or any(r.get("die") or r.get("quad") is None for r in active)
    ):
        return
    dims = np.float32(frame.shape[1::-1])
    boxes = np.float32([r["quad"] for r in active]) * dims
    height = np.median(np.linalg.norm(boxes[:, 3] - boxes[:, 0], axis=1))
    if height < 90 or np.median(abs(boxes[:, 1, 1] - boxes[:, 0, 1])) > 0.055 * height:
        return
    gray = cv.cvtColor(frame, cv.COLOR_BGR2GRAY)
    if np.mean(gray < 45) < 0.08:
        return
    stacks = groups(gray, height)
    if not len(active) - 2 <= len(stacks) <= len(active) + 3:
        return
    changes = {}
    missing = []
    for x, y, w, h in stacks:
        qty = int(np.clip(1 + round((w / h - 0.72) / 0.09), 1, 4))
        center = np.float32([x + 0.36 * h, y + 0.5 * h])
        distances = np.linalg.norm(boxes.mean(1) - center, axis=1)
        i = int(distances.argmin())
        if distances[i] < 0.15 * h:
            if active[i] is not leaders[0]:
                changes[i] = qty
        elif distances[i] > 0.6 * h:
            missing.append((x, y, h, qty))
    if (
        len(changes) < len(active) - 2
        or sum(q == 4 for q in changes.values()) < 4
        or len(missing) > 3
    ):
        return
    colors = frozenset(cards[leaders[0]["id"]]["color"].split())
    extra = []
    seen = {r["id"] for r in rows}
    for x, y, h, qty in missing:
        code = identify(frame, x, y, h, colors)
        if not code or code in seen:
            continue
        seen.add(code)
        q = np.float32([[0, 0], [0.71, 0], [0.71, 1], [0, 1]]) * h + [x, y]
        extra.append(
            row_for(code, cards[code]["key"], qty, q, dims, "Nombre impreso en funda")
        )
    if (
        sum(changes.get(i, r["qty"]) for i, r in enumerate(active))
        + sum(r["qty"] for r in extra)
        != 51
    ):
        return
    for i, qty in changes.items():
        r = active[i]
        if r["qty"] != qty:
            r.update(
                priorQty=r["qty"],
                qty=qty,
                review=True,
                reason="Separación entre fundas",
            )
    rows.extend(extra)
