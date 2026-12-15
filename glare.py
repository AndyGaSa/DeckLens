"""Low resolution tabletop recovery with spatial colour matching."""

from functools import lru_cache

import cv2 as cv
import numpy as np

from vision import CARDS, catalog, copies, library, unit


def chroma(photos):
    # Spatially varying colour survives white highlights better than luminance.
    x = photos.astype("f")
    x -= x.mean(-1, keepdims=True)
    x -= x.mean((1, 2), keepdims=True)
    return unit(x.reshape(len(x), -1))


def swatches(im, qs):
    grid = np.stack(
        np.meshgrid(np.linspace(0.066, 0.934, 16), np.linspace(0.08, 0.54, 10)), axis=-1
    ).astype("f")
    out = []
    for i in range(0, len(qs), 700):
        q = np.float32(qs[i : i + 700])
        pos = (
            q[:, 0, None, None]
            + (q[:, 1] - q[:, 0])[:, None, None] * grid[None, :, :, 0:1]
            + (q[:, 3] - q[:, 0])[:, None, None] * grid[None, :, :, 1:]
        )
        samples = cv.remap(im, pos.reshape(-1, 16, 2), None, cv.INTER_LINEAR)
        out.append(samples.reshape(-1, 10, 16, 3))
    return chroma(np.vstack(out))


@lru_cache(maxsize=2)
def art_library(colors):
    keys = [
        str(k)
        for k in library()[1]
        if set(catalog()[k.split("_")[0]]["color"].split()).intersection(colors)
        and catalog()[k.split("_")[0]]["kind"] != "Leader"
    ]
    photos = []
    if not keys:
        return [], None
    for k in keys:
        patch = cv.imread(str(CARDS / f"{k}.jpg"))[16:166, 8:202]
        photos.append(cv.resize(patch, (16, 10), interpolation=cv.INTER_AREA))
    return keys, chroma(np.float32(photos))


def probe_gap(im, q, r, colors):
    keys, vec = art_library(colors)
    if not keys:
        return None
    size = np.linalg.norm(q[0] - q[1]) * 0.4 + np.linalg.norm(r[0] - r[1]) * 0.6
    angles = np.radians(np.arange(-6, 13, 6))
    shapes = []
    for width in [0.92, 1, 1.08]:
        for theta in angles:
            for skew in [-0.07, 0.02, 0.11]:
                corner = np.float32(
                    [[-0.5, -0.7], [0.5, -0.7], [0.5, 0.7], [-0.5, 0.7]]
                )
                shapes.append(corner @ np.float32([[width, theta], [skew, 1]]) * size)
    center = (q.mean(0) + r.mean(0)) / 2
    offsets = np.mgrid[-0.28:0.30:0.05, -0.18:0.19:0.04].reshape(2, -1).T
    qs = (center + np.array(shapes)[None] + size * offsets[:, None, None]).reshape(
        -1, 4, 2
    )
    smooth = cv.GaussianBlur(im, (0, 0), size * 0.023)
    patches = swatches(smooth, qs)
    scores = patches @ vec.T
    rank = np.argsort(-scores.max(0))
    best = rank[0]
    i = scores[:, best].argmax()
    values = scores.max(0)
    options = {}
    for k in rank:
        options.setdefault(keys[k].split("_")[0], float(values[k]))
        if len(options) >= 5:
            break
    if (
        len(options) < 2
        or values[best] < 0.72
        or values[best] - list(options.values())[1] < 0.075
    ):
        return None
    key = keys[best]
    code = key.split("_")[0]
    # Require visible repeated edges in addition to the face colour.
    qty = copies(im, qs[i], code)
    if qty < 2:
        return None
    return {
        "id": code,
        "key": key,
        "qty": qty,
        "die": False,
        "review": True,
        "matches": 0,
        "choices": list(options),
        "quad": np.round(qs[i] / im.shape[:2][::-1], 5).tolist(),
        "reason": "Coincidencia de color bajo reflejo",
        "excluded": False,
    }


def recover_gaps(im, items):
    """Only test slots between two cards of the same row with no visible face."""
    h, w = im.shape[:2]
    active = [c for c in items if not c["excluded"]]
    leaders = [c for c in active if catalog()[c["id"]]["kind"] == "Leader"]
    if (
        len(leaders) != 1
        or len(active) < 8
        or any(c["die"] or "reason" in c for c in active)
    ):
        return
    if sum(c["qty"] > 1 for c in active) < len(active) / 2:
        return
    colors = tuple(catalog()[leaders[0]["id"]]["color"].split())
    cards = [np.float32(c["quad"]) * [w, h] for c in active if c not in leaders]
    tried = 0
    for q in cards:
        u = q[1] - q[0]
        size = np.linalg.norm(u)
        if size < 45 or abs(u[1]) > size * 0.26:
            continue
        for r in cards:
            if q is r:
                continue
            a, b = r.mean(0) - q.mean(0)
            if (
                not 2.3 < a / size < 4
                or abs(b / size) > 1.1
                or abs(b - u[1] / size * a) > size * 0.65
            ):
                continue
            if not 0.72 < np.linalg.norm(r[1] - r[0]) / size < 1.28:
                continue
            if any(
                np.linalg.norm(t.mean(0) - (q + r).mean(0) / 2) < size for t in cards
            ):
                continue
            tried += 1
            if tried > 3:
                return
            hit = probe_gap(im, q, r, colors)
            if hit and all(hit["id"] != c["id"] for c in items):
                items.append(hit)


def row_ends(cards, w, h):
    """Only project one more stack from an aligned pair, inside the frame."""
    for q in cards:
        u = q[1] - q[0]
        size = np.linalg.norm(u)
        if size < 45 or abs(u[1]) > size * 0.25:
            continue
        center = q.mean(0)
        for r in cards:
            step = center - r.mean(0)
            if not 1.35 < abs(step[0]) / size < 2.05:
                continue
            if abs(step[1] - u[1] / u[0] * step[0]) > size * 0.32:
                continue
            target = center + step
            if min(*target, *([w, h] - target)) < size * 0.7:
                continue
            if min(np.linalg.norm(p.mean(0) - target) for p in cards) < size:
                continue
            yield target, size, u


def recover_ends(im, items):
    """Check for a repeated print outside the last well-matched stack."""
    from geometry import locate

    h, w = im.shape[:2]
    active = [c for c in items if not c["excluded"]]
    leaders = [c for c in active if catalog()[c["id"]]["kind"] == "Leader"]
    if len(leaders) != 1 or len(active) < 8 or any(c["die"] for c in active):
        return
    if sum(c["qty"] >= 3 for c in active) < len(active) / 2:
        return
    colors = set(catalog()[leaders[0]["id"]]["color"].split())
    cards = [np.float32(c["quad"]) * [w, h] for c in active if c not in leaders]
    axis = np.median([q[3] - q[0] for q in cards], axis=0)
    if abs(axis[0]) > axis[1] * 0.2:
        return
    for c in active:
        if c["qty"] in (3, 4) and "reason" not in c:
            q = np.float32(c["quad"]) * [w, h]
            qty = copies(im, q, c["id"], recheck=c["qty"])
            if qty != c["qty"]:
                c.update(qty=qty, review=True, reason="Bordes de la pila revisados")
    if any(c.get("reason") == "Pila vertical" for c in active):
        return
    for i, (target, size, u) in enumerate(row_ends(cards.copy(), w, h)):
        if i >= 3:
            return
        left, top = np.maximum(0, np.int32(target - 1.35 * size))
        right, bottom = np.int32(target + 1.35 * size)
        roi = cv.resize(
            im[top:bottom, left:right], None, fx=2, fy=2, interpolation=cv.INTER_CUBIC
        )
        # Relax descriptor distance only inside this narrow prediction.
        # Reject a loose match without both geometry and repeated edges.
        for n, key, q in locate(roi, constrained=True):
            code = key.split("_")[0]
            if code not in catalog() or catalog()[code]["kind"] == "Leader":
                continue
            if not colors.intersection(catalog()[code]["color"].split()):
                continue
            if any(c["id"] == code for c in items):
                continue
            q = q / 2 + [left, top]
            center = q.mean(0)
            side = q[1] - q[0]
            if min(np.linalg.norm(p.mean(0) - center) for p in cards) < 0.85 * size:
                continue
            if (
                np.linalg.norm(center - target) > 0.45 * size
                or np.linalg.norm(side - u) > 0.24 * size
            ):
                continue
            # Partial affine fits may tilt the left edge badly. Use the
            # median direction of adjacent sleeves for perspective.
            depth = axis * np.linalg.norm(q[3] - q[0]) / np.linalg.norm(axis)
            q = (
                center
                + np.array([-side - depth, side - depth, side + depth, -side + depth])
                * 0.5
            )
            qty = copies(im, q, code)
            if qty < 3:
                continue
            items.append(
                {
                    "id": code,
                    "key": key,
                    "matches": n,
                    "choices": [code],
                    "qty": qty,
                    "die": False,
                    "excluded": False,
                    "review": True,
                    "quad": np.round(q / [w, h], 5).tolist(),
                    "reason": "Pila al final de la fila",
                }
            )
            cards.append(q)
            break
