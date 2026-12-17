from functools import lru_cache
from pathlib import Path

import cv2 as cv
import numpy as np


def signals(tile):
    signals = []
    for x, width in ((190, 14), (196, 12), (201, 12), (207, 11)):
        scores = []
        for y, h in ((31, 39), (73, 60), (140, 62), (221, 62), (280, 42)):
            ref = tile[y:y+h, x:x+width]
            region = tile[y-23:y+h+23, x-178:x+width]
            match = cv.matchTemplate(region, ref, cv.TM_CCOEFF_NORMED)
            scores.append(match.max(0)[::-1] if ref.std() > 8 else np.zeros(179))
        signals.append(scores)
    return np.float32(signals)


def features(tile, step):
    curves = signals(tile)
    smoothed = cv.dilate(curves.reshape(-1, 179), np.ones((1, 7), np.uint8)).reshape(curves.shape)
    quality = np.sort(smoothed, axis=1)[:, 1:].mean(1)
    combined = np.sort(quality, axis=0)[-2:].mean(0)
    scores = []
    indices = []
    for i in np.argsort(-combined):
        if i < max(14, step * .48) or i > 167 or any(abs(int(i)-j) < max(13, step*.55) for j in indices):
            continue
        indices.append(int(i))
        vals = smoothed[:, :, i]
        scores.extend([combined[i], *np.sort(quality[:, i]), *np.sort(vals.max(0)), *np.sort(vals.mean(0)), vals[:,0].max(), vals[:,-1].max()])
        if len(indices) == 3:
            break
    if len(indices) != 3:
        return None
    for n in range(1,4):
        gaps = np.diff([0]+sorted(indices[:n])) / step
        scores.extend([min(gaps),max(gaps),np.std(gaps), np.mean(gaps)])
    return scores


@lru_cache(maxsize=1)
def model():
    with np.load(Path(__file__).with_name("piles.npz"), allow_pickle=False) as data:
        return tuple(data[key] for key in ("roots", "nodes", "thresholds", "leaves"))


def predict(values):
    return vote(values, model())


def vote(values, forest):
    roots, nodes, thresholds, leaves = forest
    x = np.float32(values)
    positions = roots.copy()
    while True:
        ids = nodes[positions, 0]
        active = ids >= 0
        if not active.any():
            break
        current = positions[active]
        positions[active] = np.where(x[ids[active]] <= thresholds[current],
                                     current + 1, nodes[current, 1])
    votes = leaves[nodes[positions, 1]].mean(axis=0)
    return int(votes.argmax()) + 1, float(votes.max())


def review(entries, step, total):
    if step is None or not 18 <= step <= 60:
        return
    proposals = []
    for row, _, profile in entries:
        if row.get("rawQty") or row.get("reason") in {
            "Copias visibles hacia la derecha", "Pila vertical", "Parcialmente tapada"
        }:
            continue
        if row["qty"] == 1 and narrow_fan(profile[-1], step):
            proposals.append((row, 4))
            continue
        if row["qty"] == 1 and repeated_right(profile[-1]):
            proposals.append((row, 2))
            continue
        data = features(profile[-1], step)
        if data is None:
            continue
        qty, confidence = predict(data)
        if confidence < .80 or row["qty"] == qty or qty == 1:
            continue
        proposals.append((row, qty))
    projected = total + sum(qty - row["qty"] for row, qty in proposals)
    for row, qty in proposals:
        if projected > 50 and qty > row["qty"]:
            continue
        row.update(priorQty=row["qty"], qty=qty, review=True,
                   reason="Franjas repetidas de la ilustración")


def repeated_right(tile):
    support = []
    for y, height in ((35, 42), (80, 105), (213, 89)):
        patch = tile[y:y + height, 197:223]
        if patch.std() < 12:
            return False
        region = tile[y - 27:y + height + 27, 237:349]
        scores = cv.matchTemplate(region, patch, cv.TM_CCOEFF_NORMED)
        support.append(cv.dilate(scores.max(0)[None], np.ones((1, 7), np.uint8)))
    return np.min(support, axis=0).max() >= .85


def narrow_fan(tile, step):
    if step > 42:
        return False
    for x in range(180, 191, 2):
        patch = tile[50:306, x:x + 11]
        if patch.std() < 24:
            continue
        def matches(region):
            scores = cv.matchTemplate(region[34:322, x - 150:x + 11], patch, cv.TM_CCOEFF_NORMED)
            return scores.max(0)[::-1]

        scores = matches(tile)
        peaks = [
            i for i in range(13, 135)
            if scores[i] > .76 and scores[i] == scores[i - 6:i + 7].max()
        ]
        for first in peaks:
            if not step * .55 <= first <= step * 1.25:
                continue
            for second in peaks:
                if not 1.8 * first <= second <= 2.2 * first:
                    continue
                start = second + max(12, int(first * .50))
                stop = min(150, second + int(first * 1.35))
                if start >= stop:
                    continue
                for shift in (0, -6, 6, -12, 12):
                    transform = np.float32([[1, shift / 256, -shift * 178 / 256], [0, 1, 0]])
                    adjusted = cv.warpAffine(tile, transform, (210, 355))
                    if matches(adjusted)[start:stop].max() > .81:
                        return True
    return False
