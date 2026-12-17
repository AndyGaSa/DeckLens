"""Find several independent poses per illustration in mixed-orientation photos."""

from collections import Counter

import cv2 as cv
import faiss
import numpy as np

from deck_rules import allowed_copies

PLANE = np.float32([[0, 0], [210, 0], [210, 294], [0, 294]])


def poses(src, dst, width, attempts=7, partial=False):
    # Refit after removing only the correspondences of the previous instance.
    # Masking its entire rectangle would erase cards underneath it.
    minimum = 3 if partial else 6
    for _ in range(attempts):
        if len(src) < minimum:
            break
        matrix, mask = cv.estimateAffinePartial2D(
            src, dst, ransacReprojThreshold=max(3, width * 0.027), maxIters=1400
        )
        if matrix is None:
            break
        used = mask.ravel().astype(bool)
        if used.sum() < minimum:
            break
        pts = np.unique(np.round(src[used]), axis=0)
        target = dst[used]
        src, dst = src[~used], dst[~used]
        n = min(len(pts), len(np.unique(np.round(target), axis=0)))
        if (
            n < minimum
            or np.linalg.norm(np.ptp(pts, axis=0)) < (32 if partial else 54)
            or cv.contourArea(cv.convexHull(pts)) < (150 if partial else 470)
        ):
            continue
        q = cv.transform(PLANE[None], matrix)[0]
        if 0.74 * width < np.linalg.norm(q[1] - q[0]) < 1.32 * width:
            yield n, q


def candidates(frame, keys, width, *, native=False, hypotheses=None):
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
    scale = 1.0 if native else min(210 / width, 2000 / max(frame.shape[:2]), 1.5)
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
        for n, q in poses(points[ids[mask]], dest[mask], width, 14 if native else 7):
            hits.append((n, str(key), q))
    if native and hypotheses is not None:
        extras = hypotheses
        hits = [h for h in hits if h[0] >= 8]
        # Keep the original search intact. Only reconsider poses that have
        # independent visual support in the aligned artwork.

        weak = (idx[:, 0] >= 0) & (dist[:, 0] < 0.41) & (dist[:, 0] < 0.95 * dist[:, 1])
        nearby = idx[weak, 0]
        dest = pts[weak]
        for key in np.unique(owners[nearby]):
            mask = owners[nearby] == key
            for n, q in poses(
                points[nearby[mask]], dest[mask], width, 16, partial=True
            ):
                if any(
                    n0 >= 8 and np.linalg.norm(q.mean(0) - box.mean(0)) < 0.20 * width
                    for n0, _, box in hits
                ):
                    continue
                # Pass hypotheses separately so weak matches never displace
                # an existing geometric detection.
                extras.append((n, str(key), q))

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
    rescue(frame, rows, cards)


def distinct_pose(q, other, width):
    """Two strong fits can be neighbours even if their centres nearly coincide."""
    delta = np.linalg.norm(q.mean(0) - other.mean(0)) / width
    if delta < 0.21:
        return False
    # Compare physical footprints, independent of corner order. A reversed
    # orientation alone cannot establish that the back card is visible.
    overlap, _ = cv.intersectConvexConvex(np.float32(q), np.float32(other))
    smaller = min(cv.contourArea(np.float32(x)) for x in (q, other))
    return smaller > 0 and overlap < 0.76 * smaller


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
    close = []
    for n, key, q in hits:
        center = q.mean(0)
        if np.any(center < 0) or np.any(center > dims):
            continue
        if any(np.linalg.norm(center - c) < 0.46 * width for c in occupied):
            continue
        conflicts = [
            p
            for _, _, p in accepted
            if np.linalg.norm(center - p.mean(0)) < 0.46 * width
        ]
        if conflicts:
            if n >= 14 and all(distinct_pose(q, p, width) for p in conflicts):
                close.append((n, key, q))
            continue
        accepted.append((n, key, q))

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
        selected = accepted[:]
        # Only extend a well supported reconstruction, never a pile estimate.
        # Check *all* neighbours again, including other deferred printings.
        for n, key, q in close:
            code = key.split("_")[0]
            if code not in anchors or visible[code] >= allowed_copies(code):
                continue
            if all(
                np.linalg.norm(q.mean(0) - p.mean(0)) >= 0.46 * width
                or distinct_pose(q, p, width)
                for _, _, p in selected
            ):
                selected.append((n, key, q))
                visible[code] += 1
        if len(selected) > 50:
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


def rescue(frame, rows, cards):
    """Retry a dispersed reconstruction at a second image scale, preserving its votes."""
    import geometry

    active = [r for r in rows if not r.get("excluded")]
    leaders = [r for r in active if cards[r["id"]]["kind"] == "Leader"]
    main = [r for r in active if cards[r["id"]]["kind"] != "Leader"]
    if (
        len(leaders) != 1
        or not 25 <= len(main) < 50
        or any(
            r.get("reason") != "Copia localizada por ilustración" or r["qty"] != 1
            for r in main
        )
    ):
        return
    dims = np.float32(frame.shape[1::-1])
    boxes = [np.float32(r["quad"]) * dims for r in active if r.get("quad")]
    width = np.median([np.linalg.norm(q[0] - q[1]) for q in boxes])
    colors = set(cards[leaders[0]["id"]]["color"].split())
    # Downsample before SIFT, not after. Preserve all original coordinates.
    scale = min(1600 / max(dims), 1.0)
    small = (
        cv.resize(frame, None, fx=scale, fy=scale, interpolation=cv.INTER_AREA)
        if scale < 1
        else frame
    )
    seen = Counter(r["id"] for r in main)
    keys = {r["key"] for r in main if seen[r["id"]] < allowed_copies(r["id"])}
    keys.update(k for k in seen if seen[k] < allowed_copies(k))
    proposals = {}
    for n, key, q in geometry.locate(small) if max(dims) > 2100 else []:
        k = key.split("_")[0]
        if (
            n < 8
            or k in seen
            or k not in cards
            or cards[k]["kind"] == "Leader"
            or not colors.intersection(cards[k]["color"].split())
        ):
            continue
        proposals.setdefault(k, []).append(q / scale)
        keys.add(key)
    if not keys:
        return
    pending = []
    import pose_net

    extra = []
    hits = candidates(small, keys, width * scale, native=True, hypotheses=extra)
    gray = cv.cvtColor(small, cv.COLOR_BGR2GRAY)
    # A new identity needs one unoccupied anchor detected by both indices.
    # Its other poses can then use the same local check as existing IDs.
    confirmed = set()
    for n, key, q in hits:
        k = key.split("_")[0]
        if k not in proposals or n < 14:
            continue
        q = q / scale
        if not any(
            np.linalg.norm(q - p, axis=1).mean() < 0.13 * width for p in proposals[k]
        ):
            continue
        if any(np.linalg.norm(q.mean(0) - p.mean(0)) < 0.46 * width for p in boxes):
            continue
        confirmed.add(k)
    regular = 0
    for i, (n, key, q) in enumerate(hits + sorted(extra, key=lambda hit: -hit[0])):
        neural = i >= len(hits)
        k = key.split("_")[0]
        if (
            (k not in seen and k not in confirmed)
            or n < (3 if neural else 8)
            or seen[k] >= allowed_copies(k)
        ):
            continue
        q = q / scale
        center = q.mean(0)
        if np.any(center < 0) or np.any(center > dims):
            continue
        if k in proposals and (k not in confirmed or n < 12):
            continue
        if any(
            not distinct_pose(q, p, width)
            for p in boxes
            if np.linalg.norm(center - p.mean(0)) < 0.55 * width
        ):
            continue
        if neural:
            x = pose_net.evidence(gray, key, q * scale)
            if x is None or not pose_net.score(x) >= 0.90:
                continue
        else:
            regular += 1
        pending.append(
            dict(
                id=k,
                key=key,
                qty=1,
                die=False,
                excluded=False,
                review=True,
                choices=[k],
                matches=n,
                quad=np.round(q / dims, 5).tolist(),
                reason="Copia localizada por ilustración",
            )
        )
        if neural:
            pending[-1]["poseVerified"] = True
        boxes.append(q)
        seen[k] += 1
    if len(main) + len(pending) > 50:
        pending = pending[:regular]
    if len(main) + len(pending) <= 50:
        rows.extend(pending)
