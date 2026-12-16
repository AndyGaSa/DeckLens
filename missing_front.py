"""Conservative, label-free local missing-face proposals. Does not alter live items."""

import cv2 as cv
import numpy as np

MAX_ROIS = 6
CARD = np.float32([[0, 0], [210, 0], [210, 294], [0, 294]])


def area(q):
    return abs(float(cv.contourArea(np.float32(q))))


def overlap(a, b):
    if not cv.isContourConvex(np.float32(a)) or not cv.isContourConvex(np.float32(b)):
        return 0.0
    common = cv.intersectConvexConvex(np.float32(a), np.float32(b))[0]
    return common / max(1, min(area(a), area(b)))


def ordered(q):
    q = np.float32(q).reshape(4, 2)
    c = q.mean(0)
    q = q[np.argsort(np.arctan2(q[:, 1] - c[1], q[:, 0] - c[0]))]
    return np.roll(q, -int(np.argmin(q.sum(1))), axis=0)


def supported(q):
    return (
        q.shape == (4, 2)
        and np.isfinite(q).all()
        and cv.isContourConvex(q)
        and area(q) > 100
        and np.linalg.norm(q[1] - q[0]) > 8
    )


def layout(items, shape):
    dims = np.float32(shape[:2][::-1])
    q = []
    for r in items:
        if r.get("excluded") or r.get("quad") is None:
            continue
        p = np.float32(r["quad"]) * dims
        if supported(p):
            q.append(p)
    return q


def seed_slots(frame, boxes, limit=MAX_ROIS):
    """Infer full-card-size slots; never look beyond a bounded neighborhood."""
    if len(boxes) < 7:
        return []
    widths = np.array([np.linalg.norm(q[1] - q[0]) for q in boxes])
    w = float(np.median(widths))
    if w < 20:
        return []
    h0 = float(np.median([np.linalg.norm(q[3] - q[0]) for q in boxes]))
    unit = np.median([(q[1] - q[0]) / wi for q, wi in zip(boxes, widths)], axis=0)
    unit = unit / max(0.001, np.linalg.norm(unit))
    across = np.float32([-unit[1], unit[0]])
    centers = np.asarray([q.mean(0) for q in boxes])
    U, V = centers @ unit, centers @ across
    W, H = frame.shape[1], frame.shape[0]
    outline = np.float32(
        [[-w / 2, -h0 / 2], [w / 2, -h0 / 2], [w / 2, h0 / 2], [-w / 2, h0 / 2]]
    )
    seeds = []

    def add(c, kind, rank, q=None):
        c = np.float32(c)
        r = (outline @ np.float32([unit, across]) + c) if q is None else np.float32(q)
        if not supported(r) or (r < -2).any() or (r > np.float32([W + 2, H + 2])).any():
            return
        if any(overlap(r, existing) > 0.35 for existing in boxes):
            return
        if any(np.linalg.norm(c - t[2]) < w * 0.40 for t in seeds):
            return
        seeds.append((rank, kind, c, r))

    # Row intersections from widely spaced adjacent items, not a presumed deck size.
    pitches = []
    for i, c in enumerate(centers):
        dif = U - U[i]
        candidates = dif[
            (abs(V - V[i]) < h0 * 0.42) & (dif > w * 0.84) & (dif < 2.8 * w)
        ]
        if candidates.size:
            pitches.append(float(candidates.min()))
    pitch = float(np.median(pitches)) if pitches else w * 1.35
    for i, c in enumerate(centers):
        row = np.where((abs(V - V[i]) < h0 * 0.46) & (U > U[i] + 0.84 * w))[0]
        if len(row):
            j = min(row, key=lambda t: U[t])
            dist = U[j] - U[i]
            if max(1.65 * pitch, 1.9 * w) <= dist <= min(2.55 * pitch, 5.1 * w):
                add((c + centers[j]) / 2, "between_aligned_cards", 0)
        # Extrapolation only if another row has a known face near inferred column.
        for sign in (-1, 1):
            if np.any((np.abs(V - V[i]) < h0 * 0.46) & (sign * (U - U[i]) > 0.72 * w)):
                continue
            for scale in (1.0, 0.78, 1.22):
                cu = U[i] + sign * pitch * scale
                support = np.sum(
                    (np.abs(U - cu) < 0.48 * w)
                    & (np.abs(V - V[i]) > h0 * 0.62)
                    & (np.abs(V - V[i]) < 2 * h0)
                )
                if not support:
                    continue
                add(
                    c + unit * sign * pitch * scale,
                    "row_end_supported_by_column",
                    2 - 0.17 * min(support, 3) + abs(scale - 1.0),
                )
    # Full-face rectangle proposals from local-size contours, not a whole-image
    # SIFT scan. Edges remain useful where a gap is absent at a table boundary.
    small = min(1.0, 1400 / max(H, W))
    g = cv.cvtColor(frame, cv.COLOR_BGR2GRAY)
    g = (
        cv.resize(g, None, fx=small, fy=small, interpolation=cv.INTER_AREA)
        if small < 1
        else g
    )
    e = cv.Canny(g, 45, 115)
    e = cv.morphologyEx(e, cv.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    contours, _ = cv.findContours(e, cv.RETR_LIST, cv.CHAIN_APPROX_SIMPLE)
    for contour in sorted(contours, key=cv.contourArea, reverse=True)[:350]:
        a = abs(cv.contourArea(contour)) / (small * small)
        if not 0.48 * w * h0 <= a <= 1.65 * w * h0:
            continue
        x = cv.approxPolyDP(contour, 0.026 * cv.arcLength(contour, True), True)
        if len(x) != 4 or not cv.isContourConvex(x):
            continue
        q = ordered(x) / small
        wi, he = np.linalg.norm(q[1] - q[0]), np.linalg.norm(q[3] - q[0])
        if not (0.67 * w <= wi <= 1.37 * w and 0.67 * h0 <= he <= 1.37 * h0):
            continue
        if min(np.linalg.norm(q.mean(0) - x) for x in centers) > 3.3 * w:
            continue
        add(q.mean(0), "visible_contour", 1, q)
    return [(kind, q) for _, kind, _, q in sorted(seeds, key=lambda s: s[0])[:limit]]


def consensus(frame, slot, first, key, votes, locate, warp):
    """Retry one weak fit. These views share pixels, so never auto-accept."""
    inner = (slot - slot.mean(0)) * 1.12 + slot.mean(0)
    for count, other, quad in locate(warp(frame, inner), constrained=True):
        if other != key or min(count, votes) < 4 or max(count, votes) < 6:
            continue
        second = cv.perspectiveTransform(
            np.float32([quad]), cv.getPerspectiveTransform(CARD, inner)
        )[0]
        if not supported(second):
            continue
        width = np.linalg.norm(first[1] - first[0])
        if (
            overlap(first, second) >= 0.8
            and np.max(np.linalg.norm(first - second, axis=1)) <= 0.2 * width
        ):
            return True
    return False


def search(image, scan, cards, *, retry=False):
    """Offer at most three distinct missing identities. Never estimate copies."""
    if scan["mode"] != "photo":
        return []
    items = scan["items"]
    live = [r for r in items if not r.get("excluded")]
    leaders = [r for r in live if cards.get(r["id"], {}).get("kind") == "Leader"]
    total = sum(r["qty"] for r in live if r not in leaders)
    if len(leaders) > 1 or (leaders and total >= 50):
        return []
    colors = set(cards[leaders[0]["id"]]["color"].split()) if leaders else set()
    seen = {r["id"] for r in items}
    frame = np.ascontiguousarray(np.rot90(image, -scan["rotation"]))
    dims = np.float32(frame.shape[1::-1])
    boxes = layout(items, frame.shape)
    slots = seed_slots(frame, boxes)
    if not slots:
        return []
    import faiss

    from geometry import locate
    from vision import identify, warp

    faiss.omp_set_num_threads(2)
    found = []
    weak = []
    for _, q in slots:
        # Project a slightly wider patch. Allow a small displacement of the
        # detected front relative to the predicted gap between stacks.
        expanded = (q - q.mean(0)) * 1.28 + q.mean(0)
        crop = warp(frame, expanded)
        for votes, key, local in locate(crop, constrained=True):
            code = key.split("_")[0]
            if votes < (4 if retry else 6) or code in seen or code not in cards:
                continue
            card = cards[code]
            if card["kind"] == "Leader":
                if leaders:
                    continue
            elif (
                total >= 50
                or card["kind"] not in ("Stage", "Character", "Event")
                or (colors and not colors.intersection(card["color"].split()))
            ):
                continue
            target = cv.perspectiveTransform(
                np.float32([local]), cv.getPerspectiveTransform(CARD, expanded)
            )[0]
            if (
                not supported(target)
                or overlap(target, q) < 0.6
                or np.min(target) < 0
                or np.max(target / dims) > 1
                or any(overlap(target, old) > 0.3 for old in boxes)
            ):
                continue
            # A second, appearance-based check on the rectified face.
            visual = identify([warp(frame, target)])[0] if votes >= 6 else []
            if code not in [k.split("_")[0] for k, _ in visual]:
                if retry and colors and card["kind"] != "Leader":
                    weak.append((q, target, key, votes))
                continue
            found.append({"id": code, "quad": (target / dims).round(6).tolist()})
            seen.add(code)
            boxes.append(target)
            if len(found) == 3:
                return found
            break
    if not found:
        for slot, front, key, votes in weak[:2]:
            if consensus(frame, slot, front, key, votes, locate, warp):
                return [
                    {
                        "id": key.split("_")[0],
                        "quad": (front / dims).round(6).tolist(),
                        "evidence": "scale_agreement",
                    }
                ]
    return found


def prepare_feedback(image, result):
    """Uploads only. Keep the counter baseline separate from the deck."""
    import learning
    import vision

    frame = np.rot90(image, -result["rotation"])
    dims = np.float32(frame.shape[1::-1])
    faces = []
    for proposal in result.get("missingFronts", []):
        if vision.catalog()[proposal["id"]]["kind"] == "Leader":
            continue
        quad = np.float32(proposal["quad"]) * dims
        count = int(vision.copies(frame, quad, proposal["id"]))
        if 1 <= count <= 4:
            faces.append(dict(proposal, qty=count, excluded=False))
    if not faces:
        return
    review = {"mode": "photo", "rotation": result["rotation"], "items": faces}
    learning.offer(learning.describe(image, review))
    by_id = {r["id"]: r for r in faces}
    for proposal in result["missingFronts"]:
        face = by_id.get(proposal["id"])
        if face and face.get("ticket") and face.get("verifyQuantity"):
            proposal.update(ticket=face["ticket"], qty=face["qty"], verifyQuantity=True)
