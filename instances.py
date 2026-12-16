"""Find several independent poses per illustration in mixed-orientation photos."""

from collections import Counter

import cv2 as cv
import faiss
import numpy as np

from deck_rules import allowed_copies

PLANE = np.float32([[0, 0], [210, 0], [210, 294], [0, 294]])


def poses(src, dst, width):
    # Refit after removing only the correspondences of the previous instance.
    # Masking its entire rectangle would erase cards underneath it.
    for _ in range(7):
        if len(src) < 6:
            break
        matrix, mask = cv.estimateAffinePartial2D(
            src, dst, ransacReprojThreshold=max(3, width * 0.027), maxIters=1400
        )
        if matrix is None:
            break
        used = mask.ravel().astype(bool)
        if used.sum() < 6:
            break
        pts = np.unique(np.round(src[used]), axis=0)
        target = dst[used]
        src, dst = src[~used], dst[~used]
        n = min(len(pts), len(np.unique(np.round(target), axis=0)))
        if (
            n < 6
            or np.linalg.norm(np.ptp(pts, axis=0)) < 54
            or cv.contourArea(cv.convexHull(pts)) < 470
        ):
            continue
        q = cv.transform(PLANE[None], matrix)[0]
        if 0.74 * width < np.linalg.norm(q[1] - q[0]) < 1.32 * width:
            yield n, q


def candidates(frame, keys, width):
    import geometry
    import vision
    from catalog_sync import ROOT

    faiss.omp_set_num_threads(2)
    index = faiss.IndexIVFFlat(
        faiss.clone_index(geometry.library()[1].quantizer),
        128,
        geometry.library()[1].nlist,
    )
    index.nprobe = 20
    points = []
    owners = []
    for key in sorted(keys):
        path = vision.CARDS / (key + ".jpg")
        if not path.exists():
            path = ROOT / (key + ".jpg")
        if not path.exists():
            continue
        gray = cv.imread(str(path), 0)
        if gray is None:
            continue
        p, d = geometry.extract(cv.resize(gray, (210, 294)), 520)
        ok = (p[:, 1] < 245) & (p[:, 0] > 4) & (p[:, 0] < 206)
        if ok.sum() < 8:
            continue
        points.append(p[ok])
        index.add(d[ok])
        owners.extend([key] * int(ok.sum()))
    if not points:
        return []
    owners = np.array(owners)
    points = np.vstack(points)
    scale = min(210 / width, 2000 / max(frame.shape[:2]), 1.5)
    gray = cv.resize(
        cv.cvtColor(frame, cv.COLOR_BGR2GRAY),
        None,
        fx=scale,
        fy=scale,
        interpolation=cv.INTER_LINEAR,
    )
    pts, desc = geometry.extract(gray, 24000)
    if len(pts) < 8:
        return []
    dist, idx = index.search(desc, 2)
    valid = (idx[:, 0] >= 0) & (dist[:, 0] < 0.32) & (dist[:, 0] < 0.84 * dist[:, 1])
    ids = idx[valid, 0]
    dest = pts[valid] / scale
    hits = []
    for key in np.unique(owners[ids]):
        mask = owners[ids] == key
        for n, q in poses(points[ids[mask]], dest[mask], width):
            hits.append((n, str(key), q))
    return sorted(hits, key=lambda hit: -hit[0])


def recover(frame, rows, cards):
    active = [
        r
        for r in rows
        if not r.get("excluded")
        and r.get("quad") is not None
        and cards[r["id"]]["kind"] != "Leader"
    ]
    total = sum(r["qty"] for r in active)
    if not 6 <= len(active) <= 34 or total >= 45 or any(r.get("die") for r in active):
        return
    dims = np.float32(frame.shape[1::-1])
    boxes = np.float32([r["quad"] for r in active]) * dims
    edges = boxes[:, 1] - boxes[:, 0]
    width = np.median(np.linalg.norm(edges, axis=1))
    angles = np.arctan2(edges[:, 1], edges[:, 0])
    if width < 64 or abs(np.exp(1j * angles).mean()) > 0.94:
        return
    keys = {r["key"] for r in active if r.get("key") and r.get("matches", 0) >= 4}
    keys.update(r["id"] for r in active)
    hits = candidates(frame, keys, width)
    merge(rows, active, boxes, dims, width, hits, cards)


def merge(rows, active, boxes, dims, width, hits, cards):
    # Competing printings can share the same illustration. One vote per centre.
    accepted = []
    occupied = [
        np.mean(r["quad"], 0) * dims
        for r in rows
        if not r.get("excluded")
        and r.get("quad") is not None
        and cards[r["id"]]["kind"] == "Leader"
    ]
    for n, key, q in hits:
        center = q.mean(0)
        if np.any(center < 0) or np.any(center > dims):
            continue
        if any(np.linalg.norm(center - c) < 0.46 * width for c in occupied):
            continue
        accepted.append((n, key, q))
        occupied.append(center)
    if len(accepted) < len(active) + 2:
        return
    visible = Counter(k.split("_")[0] for _, k, _ in accepted)
    anchors = Counter(r["id"] for r in active)
    if not set(visible) <= set(anchors):
        return
    # In a dispersed scene with comprehensive geometric support, replace the
    # edge estimates. Do not discard unmatched high-confidence originals.
    strong = [h for h in accepted if h[0] >= 10]
    supported = all(
        any(
            np.linalg.norm(q.mean(0) - box.mean(0)) < 0.38 * width
            and (key.split("_")[0] == r["id"] or n > 3 * r["matches"])
            for n, key, q in strong
        )
        or r.get("matches", 0) < 8
        for r, box in zip(active, boxes)
    )
    rebuild = (
        supported
        and len(strong) >= max(20, len(active) * 1.5)
        and len(strong) >= 0.9 * len(accepted)
        and len(accepted) > sum(r["qty"] for r in active)
        and all(v <= allowed_copies(k) for k, v in visible.items())
    )
    if rebuild:
        selected = accepted
    else:
        # Keep each pile estimate intact in mixed scenes. Its count already
        # includes obscured cards, so only add independent poses beyond it.
        selected = []
        totals = Counter()
        for r in active:
            totals[r["id"]] += r["qty"]
        for n, key, q in accepted:
            code = key.split("_")[0]
            if totals[code] >= allowed_copies(code) or totals[code] >= visible[code]:
                continue
            if any(
                np.linalg.norm(q.mean(0) - box.mean(0)) < 0.52 * width for box in boxes
            ):
                continue
            if n < 8:
                continue
            selected.append((n, key, q))
            totals[code] += 1
    if (
        not selected
        or len(selected) + (0 if rebuild else sum(r["qty"] for r in active)) > 50
    ):
        return
    if rebuild:
        replaced = {id(r) for r in active}
        rows[:] = [r for r in rows if id(r) not in replaced]
    for n, key, q in selected:
        code = key.split("_")[0]
        rows.append(
            dict(
                id=code,
                key=key,
                qty=1,
                die=False,
                excluded=False,
                review=True,
                choices=[code],
                matches=n,
                quad=np.round(q / dims, 5).tolist(),
                reason="Copia localizada por ilustración",
            )
        )
