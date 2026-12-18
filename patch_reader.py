from functools import lru_cache

import cv2 as cv
import numpy as np

import art_match
import gap_review
import missing_front
import vision

CARD = gap_review.CARD
TARGET = CARD + np.float32([100, 40])
SCALES = (0.92, 1.0, 1.08)


def texture(image):
    patch = image[2:26, 2:33].astype(np.float32)
    return (patch - cv.GaussianBlur(patch, (0, 0), 2)).ravel()


def normalize(features):
    values = np.float32(features)
    values -= values.mean(1, keepdims=True)
    return values / np.maximum(np.linalg.norm(values, axis=1, keepdims=True), 1)


@lru_cache(maxsize=1)
def gallery(folder, keys):
    names = []
    features = []
    for key in keys:
        path = folder / f"{key}.jpg"
        if not path.is_file():
            continue
        ref = cv.imread(str(path), cv.IMREAD_GRAYSCALE)
        if ref is None:
            continue
        names.append(key)
        features.append(texture(cv.resize(ref, (35, 49), interpolation=cv.INTER_AREA)))
    if not features:
        return (), None
    return tuple(names), normalize(features)


def retrieve(tile, names, vectors):
    best = {}
    for scale in SCALES:
        ratio = 1 / (6 * scale)
        small = cv.resize(tile, None, fx=ratio, fy=ratio, interpolation=cv.INTER_AREA)
        windows = np.lib.stride_tricks.sliding_window_view(small, (49, 35))
        features = normalize([texture(w) for w in windows.reshape(-1, 49, 35)])
        scores = features @ vectors.T
        peaks = scores.max(axis=0)
        for j in np.argsort(-peaks)[:6]:
            key = names[j]
            if peaks[j] < 0.32 or key in best and peaks[j] <= best[key][0]:
                continue
            y, x = np.unravel_index(scores[:, j].argmax(), windows.shape[:2])
            best[key] = (
                peaks[j],
                np.float32(scale * (CARD + np.float32([6 * x, 6 * y]))),
            )
    return sorted(((v, k, q) for k, (v, q) in best.items()), reverse=True)[:5]


def title(tile, ref):
    best = None
    for scale in SCALES:
        strip = cv.resize(
            ref[250:274, 33:177], None, fx=scale, fy=scale, interpolation=cv.INTER_AREA
        )
        correlation = cv.matchTemplate(tile[172:364], strip, cv.TM_CCOEFF_NORMED)
        _, score, _, (x, y) = cv.minMaxLoc(correlation)
        local = np.float32((CARD - [33, 250]) * scale + [x, y + 172])
        similarity = float(art_match.features(tile, local, ref).mean())
        if best is None or score + similarity > best[0]:
            best = (score + similarity, score, similarity, local)
    return best


def candidate(frame, slot, names, vectors):
    matrix = cv.getPerspectiveTransform(slot, TARGET)
    tile = cv.warpPerspective(cv.cvtColor(frame, cv.COLOR_BGR2GRAY), matrix, (410, 374))
    ranked = {}
    for score, key, loc in retrieve(tile, names, vectors):
        ref = cv.imread(str(vision.CARDS / f"{key}.jpg"), 0)
        if ref is None or ref.shape != (294, 210):
            continue
        _, caption, similarity, local = title(tile, ref)
        quality = art_match.features(tile, loc, ref).mean()
        code = key.split("_")[0]
        strength = score + max(quality, similarity)
        if code not in ranked or strength > ranked[code][0]:
            ranked[code] = (
                strength,
                key,
                score,
                caption,
                quality,
                similarity,
                local,
                loc,
            )
    if not ranked:
        return
    order = sorted(ranked.values(), key=lambda m: -m[0])
    strength, key, score, caption, quality, similarity, local, loc = order[0]
    if len(order) > 1 and strength - order[1][0] < 0.07:
        return
    if (
        np.linalg.norm(local - loc) > 42
        or caption < 0.45
        or min(quality, similarity) < 0.44
        or strength < 0.80
    ):
        return
    target = cv.perspectiveTransform(np.float32([local]), np.linalg.inv(matrix))[0]
    return key, target


def recover(image, scan, cards):
    active = [r for r in scan["items"] if not r.get("excluded")]
    leaders = [r for r in active if cards.get(r["id"], {}).get("kind") == "Leader"]
    if (
        len(leaders) != 1
        or not 10 <= len(active) <= 26
        or any(r.get("die") for r in active)
    ):
        return scan
    missing = 51 - sum(r["qty"] for r in active)
    if not 1 <= missing <= 4 or leaders[0]["qty"] != 1:
        return scan
    frame = np.ascontiguousarray(np.rot90(image, -scan["rotation"]))
    boxes = missing_front.layout(active, frame.shape)
    if len(boxes) != len(active):
        return scan
    slots = missing_front.seed_slots(frame, boxes, 3)
    if not slots:
        return scan
    colors = set(cards[leaders[0]["id"]]["color"].split())
    keys = tuple(str(k) for k in vision.library()[1])
    names, vectors = gallery(vision.CARDS, keys)
    indices = [
        i
        for i, k in enumerate(names)
        if (card := cards.get(k.split("_")[0]))
        and card["kind"] != "Leader"
        and colors.intersection(card["color"].split())
    ]
    if not indices:
        return scan
    subset = [names[i] for i in indices]
    data = vectors[indices]
    dims = np.float32(frame.shape[1::-1])
    proposals = []
    for _, q in slots:
        hit = candidate(frame, q, subset, data)
        if not hit:
            continue
        key, target = hit
        code = key.split("_")[0]
        if any(r["id"] == code for r in scan["items"]) or any(
            missing_front.overlap(target, b) > 0.25 for b in boxes
        ):
            continue
        if np.min(target / dims) < -0.02 or np.max(target / dims) > 1.02:
            continue
        votes = [
            vision.copies(frame, target + dx * (target[1] - target[0]), code)
            for dx in (-0.06, -0.03, 0, 0.03, 0.06)
        ]
        if votes.count(missing) < 3:
            continue
        proposals.append(
            gap_review.row_for(
                code,
                key,
                missing,
                target,
                dims,
                "Textura, título y bordes coincidentes",
            )
        )
    if len(proposals) != 1:
        return scan
    return {**scan, "items": scan["items"] + proposals}
