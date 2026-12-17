"""Train on externally labelled deck totals. Never train from predicted quantities."""

import json
import sys
from collections import Counter
from pathlib import Path

import cv2 as cv
import numpy as np

import neural_piles as neural
import vision

cv.setNumThreads(1)


def examples(folder, train):
    for p in sorted(Path(folder).glob("*.json")):
        f, t, s = json.loads(p.read_text())
        if s["mode"] != "photo" or (train and not 2 <= int(p.stem) <= 19):
            continue
        im = cv.imread(f)
        for quality in [0, 72, 48] if train else [0]:
            frame = np.rot90(
                im
                if not quality
                else cv.imdecode(cv.imencode(".jpg", im, [1, quality])[1], 1),
                -s["rotation"],
            )
            for row, x in neural.regions(frame, s["items"], vision.catalog()):
                k = row["id"]
                if 1 <= t.get(k, 0) <= 4:
                    yield x, t[k], row["qty"], p.stem, k


def fit(X, y, seed):
    rng = np.random.default_rng(seed)
    mean = X.mean(0)
    std = X.std(0) + 0.04
    X = (X - mean) / std
    Y = np.eye(4)[y - 1]
    params = [
        rng.normal(size=(21, 24)) * 0.19,
        np.zeros(24),
        rng.normal(size=(24, 4)) * 0.2,
        np.zeros(4),
    ]
    for i in range(650):
        w, b, v, c = params
        h = np.tanh(X @ w + b)
        z = h @ v + c
        p = np.exp(z - z.max(1, keepdims=True))
        d = (p / p.sum(1, keepdims=True) - Y) / len(X)
        e = (d @ v.T) * (1 - h * h)
        for a, g in zip(params, [X.T @ e, e.sum(0), h.T @ d, d.sum(0)]):
            a -= 0.26 * (g + 0.0006 * a)
    return [mean, std, *params]


if __name__ == "__main__":
    data = list(examples(sys.argv[1], True))
    X, y, *_ = map(np.asarray, zip(*data))
    print(len(data), Counter(y))
    models = [fit(X, y, i) for i in range(5)]
    np.savez("piles26.npz", *[np.float32(a) for a in zip(*models)])
