import sys
import cv2 as cv
import numpy as np
import pose_net

sys.path.insert(0, "tools/instances-v23")
from scene import scene


def samples(seed):
    rng = np.random.default_rng(seed)
    im, _, a = scene(seed, int(rng.integers(43, 90)), True)
    gray = cv.cvtColor(im, cv.COLOR_BGR2GRAY)
    for i, (k, q) in enumerate(a):
        u = q + rng.normal(0, 1.8, q.shape)
        yield pose_net.evidence(gray, k, u), 1
        other = next(j for j, _ in a[i:] + a[:i] if j != k)
        yield pose_net.evidence(gray, other, u), 0
        yield (
            pose_net.evidence(
                gray, k, u + rng.uniform(21, 62, 2) * rng.choice([-1, 1], 2)
            ),
            0,
        )


def train():
    cv.setNumThreads(1)
    rng = np.random.default_rng(271)
    data = [s for seed in range(27000, 27032) for s in samples(seed)]
    x, y = map(np.asarray, zip(*data))
    x = (x - 0.5) * 5
    params = [
        rng.normal(size=(12, 16)) * 0.2,
        np.zeros(16),
        rng.normal(size=16) * 0.2,
        np.zeros(1),
    ]
    for _ in range(1800):
        idx = rng.integers(0, len(y), 256)
        w, b, v, c = params
        h = np.tanh(x[idx] @ w + b)
        d = (1 / (1 + np.exp(-(h @ v + c))) - y[idx]) / len(idx)
        e = d[:, None] * v * (1 - h * h)
        for a, g in zip(params, [x[idx].T @ e, e.sum(0), h.T @ d, d.sum()]):
            a -= 0.15 * g
    np.savez("pose27.npz", *[np.float32(a) for a in params])
    test = [s for seed in range(28000, 28010) for s in samples(seed)]
    X, Y = map(np.asarray, zip(*test))
    p = pose_net.score(X)
    for t in [0.9, 0.95, 0.98, 0.99]:
        print(t, ((p >= t) & (Y == 1)).sum(), ((p >= t) & (Y == 0)).sum(), Y.sum())


if __name__ == "__main__":
    train()
