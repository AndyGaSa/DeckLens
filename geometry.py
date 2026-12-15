"""Find visible cards independently of the playmat, sleeves or rotation."""

import os
from functools import lru_cache

import cv2 as cv
import faiss
import numpy as np

from vision import CARDS, ROOT


def extract(g, n):
    pts, desc = cv.SIFT_create(n, contrastThreshold=0.028).detectAndCompute(g, None)
    if desc is None:
        return np.empty((0, 2), "f"), np.empty((0, 128), "f")
    return np.float32([k.pt for k in pts]), np.sqrt(
        desc / np.maximum(desc.sum(1, keepdims=True), 1)
    )


def build():
    faiss.omp_set_num_threads(2)
    keys = np.load(ROOT / "index.npz")["keys"]
    points, features, ids = [], [], []
    for i, k in enumerate(keys):
        im = cv.imread(str(CARDS / f"{k}.jpg"), 0)
        # Exclude bottom rules text and central SAMPLE watermark.
        p, d = extract(im, 330)
        mask = (p[:, 1] < 237) & ((p[:, 1] < 118) | (p[:, 1] > 166))
        p, d = p[mask][:165], d[mask][:165]
        points.append(p)
        features.append(d)
        ids.extend([i] * len(d))
        if i % 500 == 0:
            print(i, flush=True)
    data = np.vstack(features)
    print(data.shape, flush=True)
    index = faiss.IndexIVFFlat(faiss.IndexFlatL2(128), 128, 1536)
    index.cp.niter = 9
    index.train(data[np.random.default_rng(42).choice(len(data), 68000, replace=False)])
    index.add(data)
    np.savez(
        ROOT / "points.npz", points=np.vstack(points), owners=np.int32(ids), keys=keys
    )
    faiss.write_index(index, str(ROOT / "local.ivf"))


if __name__ == "__main__":
    build()


@lru_cache
def library():
    data = dict(np.load(ROOT / "points.npz"))
    index = faiss.read_index(str(ROOT / "local.ivf"))
    index.nprobe = 10
    return data, index


def locate(im, enhance=0, *, constrained=False):
    faiss.omp_set_num_threads(2)
    data, index = library()
    h, w = im.shape[:2]
    scale = min(1, (enhance or 2300) / max(h, w))
    gray = cv.resize(
        cv.cvtColor(im, cv.COLOR_BGR2GRAY),
        None,
        fx=scale,
        fy=scale,
        interpolation=cv.INTER_AREA,
    )
    if enhance:
        gray = cv.createCLAHE(clipLimit=3, tileGridSize=(16, 16)).apply(gray)
    pts, desc = extract(gray, 22000 if enhance else 14500)
    if len(pts) < 4:
        return []
    dist, idx = index.search(desc, 4)
    # Vote only with close correspondences. Reprints can share the closest two hits.
    ii, jj = np.where(
        (dist < (0.4 if constrained else 0.35 if enhance else 0.27))
        & (dist < dist[:, 3:4] * (0.985 if constrained else 0.965 if enhance else 0.87))
    )
    owners = data["owners"][idx[ii, jj]]
    order = np.argsort(owners)
    hits = []
    for group in np.split(order, np.where(np.diff(owners[order]))[0] + 1):
        if len(group) < 4:
            continue
        source = data["points"][idx[ii[group], jj[group]]]
        target = pts[ii[group]]
        a, mask = cv.estimateAffinePartial2D(
            source, target, ransacReprojThreshold=6, maxIters=500
        )
        if a is None:
            continue
        inside = mask.ravel() > 0
        n = len(np.unique(source[inside].round(), axis=0))
        min_inliers = 6 if enhance else 4
        span = np.linalg.norm(np.ptp(source[inside], axis=0)) if n else 0
        # The default stays the original fit. Only a span-bound failure can retry.
        if n >= min_inliers and span < 52 and os.getenv("DECKLENS_STABLE_SPAN_RETRY_V51") == "1":
            stable = np.argsort(group)
            if not np.array_equal(stable, np.arange(len(group))):
                ss, tt = source[stable], target[stable]
                aa, mm = cv.estimateAffinePartial2D(
                    ss, tt, ransacReprojThreshold=6, maxIters=500
                )
                if aa is not None:
                    support = ss[mm.ravel() > 0]
                    nn = len(np.unique(support.round(), axis=0))
                    if nn >= min_inliers and np.linalg.norm(np.ptp(support, axis=0)) >= 52:
                        a, source, target, inside, n = aa, ss, tt, mm.ravel() > 0, nn
                        span = np.linalg.norm(np.ptp(support, axis=0))
        if n < min_inliers or span < 52:
            continue
        if n >= 7:
            full, m = cv.estimateAffine2D(source, target, ransacReprojThreshold=6)
            if (
                full is not None
                and np.linalg.det(full[:, :2]) > 0
                and np.linalg.cond(full[:, :2]) < 1.38
                and m.sum() >= n
            ):
                a = full
        quad = (
            cv.transform(np.float32([[[0, 0], [210, 0], [210, 294], [0, 294]]]), a)[0]
            / scale
        )
        side = np.linalg.norm(quad[0] - quad[1])
        if side < 0.036 * max(w, h) or side > min(w, h) * 1.25:
            continue
        hits.append((n, str(data["keys"][owners[group[0]]]), quad))
    result = []

    def aligned(q, r):
        a, b = q[1] - q[0], r[1] - r[0]
        return a @ b > 0.95 * np.linalg.norm(a) * np.linalg.norm(b)

    for n, key, q in sorted(hits, key=lambda t: -t[0]):
        if not any(
            np.linalg.norm(r.mean(0) - q.mean(0)) < np.linalg.norm(q[0] - q[1]) * 0.48
            and (n < 8 or aligned(q, r))
            for _, _, r in result
        ):
            result.append((n, key, q))
    return result[:70]
