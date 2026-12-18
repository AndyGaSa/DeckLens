from functools import lru_cache
from pathlib import Path
from collections import Counter

import cv2 as cv
import numpy as np

from deck_rules import allowed_copies
from stack_geometry import PLANE, layout, spacing_for


def crop(tile, pitch):
    step = min(49, max(23, pitch))
    m = np.float32([[step / 12, 0, 190 - 48 * step / 12], [0, 5.25, 8]])
    return cv.warpAffine(
        tile,
        m,
        (64, 64),
        flags=cv.WARP_INVERSE_MAP | cv.INTER_LINEAR,
        borderMode=cv.BORDER_REFLECT,
    )


def tensor(tile):
    gray = cv.cvtColor(tile, cv.COLOR_BGR2GRAY).astype(np.float32)
    hp = gray - cv.GaussianBlur(gray, (0, 0), 1.85)
    edge = cv.Sobel(gray, cv.CV_32F, 1, 0, ksize=3)
    channels = np.array([gray, hp, edge])
    return np.clip(
        (channels - channels.mean((1, 2), keepdims=True))
        / np.maximum(channels.std((1, 2), keepdims=True), 4),
        -4,
        4,
    )


@lru_cache(maxsize=1)
def params():
    with np.load(Path(__file__).with_name("stack_cnn.npz"), allow_pickle=False) as data:
        return [
            (data[f"w{i}"].astype("f"), data[f"b{i}"].astype("f")) for i in range(8)
        ]


def forward(batch):
    x = batch.transpose(0, 2, 3, 1)
    layers = params()
    for (dy, dx), (kernel, bias) in zip(
        ((2, 2), (1, 1), (2, 2), (1, 1), (2, 2), (1, 1), (2, 1)), layers
    ):
        padded = np.pad(x, ((0, 0), (1, 1), (1, 1), (0, 0)))
        patches = np.lib.stride_tricks.sliding_window_view(padded, (3, 3), axis=(1, 2))[
            :, ::dy, ::dx
        ]
        values = patches.transpose(0, 1, 2, 4, 5, 3).reshape(-1, kernel.shape[1])
        features = values @ kernel.T + bias
        x = np.maximum(features, 0).reshape(*patches.shape[:3], -1)
    flat = x.mean(1).transpose(0, 2, 1).reshape(len(batch), -1)
    kernel, bias = layers[-1]
    scores = flat @ kernel.T + bias
    p = np.exp(scores - scores.max(1, keepdims=True))
    return p / p.sum(1, keepdims=True)


def readings(tiles):
    batch = []
    for tile in tiles:
        for scale, offset in ((1, 0), (0.93, -1), (1.07, 1), (0.98, 2), (1.02, -2)):
            m = np.float32([[scale, 0, 48 * (1 - scale) + offset], [0, 1, 0]])
            batch.append(
                tensor(cv.warpAffine(tile, m, (64, 64), borderMode=cv.BORDER_REFLECT))
            )
    return np.vstack(
        [forward(np.stack(batch[i : i + 20])) for i in range(0, len(batch), 20)]
    ).reshape(-1, 5, 4)


def proposals(active, counts, gap):
    options = []
    ids = Counter(r["id"] for r in active)
    for row, p in zip(active, counts):
        if ids[row["id"]] != 1 or allowed_copies(row["id"]) != 4:
            continue
        if not np.isfinite(p).all():
            continue
        avg = p.mean(0)
        label = int(avg.argmax())
        delta = label + 1 - row["qty"]
        if delta * gap <= 0 or abs(delta) > abs(gap):
            continue
        if avg[label] < 0.82 or p[:, label].min() < 0.75:
            continue
        options.append((row, label + 1))
    if sum(abs(n - r["qty"]) for r, n in options) > abs(gap):
        return []
    return options


def correct(image, scan, cards):
    if scan.get("mode") != "photo":
        return scan
    rows = [r for r in scan["items"] if not r.get("excluded")]
    if not 10 <= len(rows) <= 26 or any(
        r.get("die") or not r.get("quad") for r in rows
    ):
        return scan
    leaders = [r for r in rows if cards[r["id"]]["kind"] == "Leader"]
    if len(leaders) != 1 or leaders[0]["qty"] != 1:
        return scan
    gap = 51 - sum(r["qty"] for r in rows)
    if not 1 <= abs(gap) <= 6:
        return scan
    frame = np.ascontiguousarray(np.rot90(image, -scan["rotation"]))
    step = spacing_for(layout(frame, rows, cards))
    if step is None or not 17 <= step <= 64:
        return scan
    dims = np.float32(frame.shape[1::-1])
    boxes = np.float32([r["quad"] for r in rows]) * dims
    widths = np.linalg.norm(boxes[:, 1] - boxes[:, 0], axis=1)
    median = np.median(widths)
    ids = Counter(r["id"] for r in rows)
    tiles = []
    accepted = []
    for row, q, width in zip(rows, boxes, widths):
        if row in leaders or ids[row["id"]] != 1 or allowed_copies(row["id"]) != 4:
            continue
        if (
            row.get("rawQty")
            or not 0.67 * median < width < 1.38 * median
            or q[1, 0] - q[0, 0] < 0.86 * width
            or not cv.isContourConvex(q)
        ):
            continue
        if gap > 0 and row["qty"] >= 4 or gap < 0 and row["qty"] <= 1:
            continue
        tile = cv.warpPerspective(
            frame, cv.getPerspectiveTransform(q, PLANE), (256, 355)
        )
        tiles.append(crop(tile, step))
        accepted.append(row)
    if not tiles:
        return scan
    changes = proposals(accepted, readings(tiles), gap)
    if not changes:
        return scan
    revised = {
        id(r): dict(
            r,
            priorQty=r["qty"],
            qty=qty,
            review=True,
            reason="Recuento visual de la pila a cinco escalas",
        )
        for r, qty in changes
    }
    return {**scan, "items": [revised.get(id(r), r) for r in scan["items"]]}
