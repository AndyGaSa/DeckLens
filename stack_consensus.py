from functools import lru_cache
from pathlib import Path
import pile_reader
import cv2 as cv
import numpy as np
import stack_geometry as sg


def evidence(tile, pitch):
    values = []
    yx = (
        (34, 43, 196, 23),
        (79, 105, 193, 17),
        (184, 93, 193, 17),
        (266, 51, 196, 20),
        (43, 254, 184, 13),
    )
    curves = []
    for y, h, x, w in yx:
        ref = tile[y : y + h, x : x + w]
        region = tile[y - 22 : y + h + 22, x - 174 : x + w]
        scores = cv.matchTemplate(region, ref, cv.TM_CCOEFF_NORMED)
        curves.append(scores.max(0)[::-1] if ref.std() > 7 else np.zeros(175))
    curves = np.float32(curves)
    combined = np.sort(cv.dilate(curves, np.ones((1, 7), np.uint8)), axis=0)[1:4].mean(
        0
    )
    for n in range(1, 4):
        lo = max(13, round((n - 0.42) * pitch))
        hi = min(175, round((n + 0.42) * pitch))
        if hi <= lo:
            return
        best = lo + int(combined[lo:hi].argmax())
        section = curves[:, lo:hi]
        values.extend(
            [
                combined[best],
                best / pitch - n,
                np.std(section.argmax(1)) / pitch,
                *section.max(1),
                *np.sort(section.max(1)),
            ]
        )
    for n in range(1, 4):
        steps = np.arange(max(14, round(0.67 * pitch)), min(56, round(1.38 * pitch)))
        if not len(steps):
            return
        runs = combined[steps[:, None] * np.arange(1, n + 1)]
        values.extend([runs.min(1).max(), runs.mean(1).max()])
    return np.float32(values)


def witness(tile, pitch):
    values = []
    for y, h in ((35, 42), (79, 74), (180, 65), (253, 57)):
        for x, w in ((192, 16), (199, 23), (188, 12)):
            anchor = tile[y : y + h, x : x + w]
            search = tile[y - 22 : y + h + 22, x - 174 : x + w]
            scores = cv.matchTemplate(search, anchor, cv.TM_CCOEFF_NORMED)
            curve = scores.max(axis=0)[::-1]
            best = scores.argmax(axis=0)[::-1]
            response = []
            for n in range(1, 4):
                lo = max(13, round((n - 0.42) * pitch))
                hi = min(175, round((n + 0.42) * pitch))
                if hi <= lo:
                    return
                p = lo + int(curve[lo:hi].argmax())
                response.extend((curve[p], p / pitch - n, abs(best[p] - 22) / 22))
            values.append(response)
    m = np.float32(values).reshape(4, 3, 3, 3)
    result = []
    for n in range(3):
        scores = m[:, :, n, 0]
        offsets = m[:, :, n, 1]
        result.extend(np.sort(scores.ravel()))
        result.extend(scores.max(1))
        result.extend(scores.mean(0))
        result.extend((offsets.std(), abs(offsets).mean(), m[:, :, n, 2].mean()))
        for i in range(4):
            for j in range(3):
                delta = pitch * (n + 1 + offsets[i, j])
                if 20 <= delta <= 157:
                    break
            x = round(190 - delta)
            y = (35, 79, 180, 253)[i]
            region = tile[y : y + 42, max(x - 7, 0) : x + 13]
            result.append(float(region.std()) if region.size else 0)
    return np.concatenate([evidence(tile, pitch), np.float32(result)])


def correct(frame, rows, cards):
    active = [r for r in rows if not r.get("excluded")]
    if not 8 <= len(active) <= 35 or any("qty" not in r for r in active):
        return
    leaders = sum(cards[r["id"]]["kind"] == "Leader" for r in active)
    total = sum(r["qty"] for r in active) - leaders
    if (
        leaders > 1
        or total == 50
        or not 38 <= total <= 54
        or any(r.get("die") for r in active)
    ):
        return
    entries = sg.layout(frame, rows, cards)
    step = sg.spacing_for(entries)
    if step is None or not 19 <= step <= 52:
        return
    proposals = []
    for row, q, profile in entries:
        current = row["qty"]
        if row.get("rawQty") or row.get("priorQty") or row.get("reason"):
            continue
        if total < 50 and current >= 4 or total > 50 and current <= 1:
            continue
        data = witness(profile[-1], step)
        if data is None:
            continue
        qty, confidence = pile_reader.vote(data, forest())
        if confidence < 0.71 or abs(50 - total - qty + current) >= abs(50 - total):
            continue
        if (50 - total) * (50 - total - qty + current) < 0:
            continue
        proposals.append((row, qty))
    if sum(abs(q - r["qty"]) for r, q in proposals) > abs(50 - total):
        return
    for row, qty in proposals:
        row.update(
            qty=qty,
            priorQty=row["qty"],
            review=True,
            reason="Repetición de franjas a varias escalas",
        )


@lru_cache(maxsize=1)
def forest():
    with np.load(Path(__file__).with_name("consensus.npz"), allow_pickle=False) as data:
        return tuple(data[key] for key in ("roots", "nodes", "thresholds", "leaves"))
