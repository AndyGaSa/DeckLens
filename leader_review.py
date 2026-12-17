"""Find a missing leader in photos independently of the general print search."""

from functools import lru_cache
from pathlib import Path

import cv2 as cv
import faiss
import numpy as np


@lru_cache(maxsize=1)
def references():
    from geometry import library

    _, index = library()
    with np.load(Path(__file__).with_name("leaders21.npz")) as extra:
        keys = extra["keys"]
        points = extra["pts"]
        desc = extra["desc"].astype("f") / 510
    search = faiss.IndexIVFFlat(faiss.clone_index(index.quantizer), 128, index.nlist)
    search.nprobe = 14
    search.add(desc)
    return keys, points, search


def locate(frame):
    from geometry import extract

    h, w = frame.shape[:2]
    scale = min(1.35, 1550 / max(h, w))
    gray = cv.resize(
        cv.cvtColor(frame, cv.COLOR_BGR2GRAY),
        None,
        fx=scale,
        fy=scale,
        interpolation=cv.INTER_AREA,
    )
    pts, desc = extract(gray, 10500)
    if len(pts) < 8:
        return []
    keys, points, index = references()
    dist, idx = index.search(desc, 3)
    ii, jj = np.where((idx >= 0) & (dist < 0.34) & (dist < dist[:, 2:3] * 0.90))
    matched = keys[idx[ii, jj]]
    labels, counts = np.unique(matched, return_counts=True)
    found = []
    for key in labels[counts >= 8]:
        mask = matched == key
        source = points[idx[ii[mask], jj[mask]]]
        target = pts[ii[mask]]
        matrix, inside = cv.estimateAffinePartial2D(
            source, target, ransacReprojThreshold=5
        )
        if matrix is None:
            continue
        inliers = np.unique(source[inside.ravel() > 0].round(), axis=0)
        if len(inliers) < 7 or np.ptp(inliers[:, 0]) < 50 or np.ptp(inliers[:, 1]) < 70:
            continue
        q = (
            cv.transform(
                np.float32([[[0, 0], [210, 0], [210, 294], [0, 294]]]), matrix
            )[0]
            / scale
        )
        if not 0.045 * max(h, w) < np.linalg.norm(q[1] - q[0]) < 0.36 * max(h, w):
            continue
        found.append((len(inliers), str(key), q))
    return sorted(found, key=lambda r: -r[0])


def recover(frame, items, cards, *, oversized=False):
    active = [r for r in items if not r.get("excluded") and r.get("quad") is not None]
    if not 3 <= len(active) <= 35 or any(
        cards[r["id"]]["kind"] == "Leader" for r in active
    ):
        return
    hits = locate(frame)
    if not hits:
        return
    n, key, q = hits[0]
    code = key.split("_")[0]
    if n < 9 or cards.get(code, {}).get("kind") != "Leader":
        return
    if any(
        k.split("_")[0] != code and votes >= max(8, n * 0.6) for votes, k, _ in hits[1:]
    ):
        return
    dims = np.float32(frame.shape[1::-1])
    colors = set(cards[code]["color"].split())
    if (
        sum(bool(colors.intersection(cards[r["id"]]["color"].split())) for r in active)
        < len(active) * 0.7
    ):
        return
    boxes = np.float32([r["quad"] for r in active]) * dims
    width = np.linalg.norm(q[1] - q[0])
    typical = np.median(np.linalg.norm(boxes[:, 1] - boxes[:, 0], axis=1))
    if not 0.6 * typical < width < 1.6 * typical:
        return
    if np.min(q / dims) < -0.07 or np.max(q / dims) > 1.07:
        return
    overlaps = [
        r
        for r, b in zip(active, boxes)
        if np.linalg.norm(q.mean(0) - b.mean(0)) < width * 0.48
    ]
    if len(overlaps) > 1:
        return
    if overlaps:
        other = overlaps[0]
        if other["qty"] != 1:
            old = np.float32(other["quad"]) * dims
            old_width = np.linalg.norm(old[1] - old[0])
            common = cv.intersectConvexConvex(np.float32(q), old)[0]
            if (not oversized or other.get("die") or n < max(30, 3 * other.get("matches", 0))
                    or old_width < 1.25 * width or np.min(old / dims) > -.01
                    or common < .85 * cv.contourArea(np.float32(q))):
                return
        elif n < max(20, 2 * other.get("matches", 0)):
            return
        other.update(excluded=True, review=True, reason="Posible solapamiento")
    items.append(
        {
            "id": code,
            "key": cards[code]["key"],
            "qty": 1,
            "die": False,
            "review": True,
            "matches": n,
            "choices": [code],
            "quad": np.round(q / dims, 5).tolist(),
            "excluded": False,
            "reason": "Líder recuperado por ilustración",
        }
    )
