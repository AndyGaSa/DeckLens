import cv2 as cv
import numpy as np

from deck_rules import allowed_copies
from missing_front import layout, overlap, seed_slots, supported


def candidates(frame, boxes, limit=8):
    from geometry import locate
    from pose_net import evidence, score

    dims = np.float32(frame.shape[1::-1])
    width = np.median([np.linalg.norm(q[1] - q[0]) for q in boxes])
    gray = cv.cvtColor(frame, cv.COLOR_BGR2GRAY)
    results = []
    for _, q in seed_slots(frame, boxes, limit):
        expanded = (q - q.mean(0)) * 1.48 + q.mean(0)
        size = np.float32([[[0, 0], [420, 0], [420, 588], [0, 588]]])
        transform = cv.getPerspectiveTransform(expanded, size[0])
        crop = cv.warpPerspective(frame, transform, (420, 588))
        inverse = cv.getPerspectiveTransform(size[0], expanded)
        for n, key, local in locate(crop, enhance=588, constrained=True):
            if n < 8:
                continue
            target = cv.perspectiveTransform(np.float32([local]), inverse)[0]
            if (
                not supported(target)
                or overlap(target, q) < 0.48
                or np.min(target / dims) < -0.025
                or np.max(target / dims) > 1.025
                or not 0.72 * width
                <= np.linalg.norm(target[1] - target[0])
                <= 1.32 * width
                or any(overlap(target, old) > 0.25 for old in boxes)
            ):
                continue
            features = evidence(gray, key, target)
            if features is None or score(features) < 0.98:
                continue
            results.append((n, key, target))
    return sorted(results, key=lambda x: -x[0])


def recover(frame, rows, cards):
    from vision import copies, identify, warp

    live = [r for r in rows if not r.get("excluded")]
    leaders = [r for r in live if cards.get(r["id"], {}).get("kind") == "Leader"]
    if len(leaders) != 1 or not 8 <= len(live) <= 30 or any(r.get("die") for r in live):
        return
    total = sum(r["qty"] for r in live if r not in leaders)
    if total >= 50 or sum(r["qty"] >= 2 for r in live) < 0.4 * len(live):
        return
    seen = {r["id"] for r in rows}
    boxes = layout(live, frame.shape)
    if len(boxes) < 8:
        return
    edges = np.float32([q[1] - q[0] for q in boxes])
    if np.median(np.abs(edges[:, 1])) > 0.15 * np.median(np.linalg.norm(edges, axis=1)):
        return
    colors = set(cards[leaders[0]["id"]]["color"].split())
    dims = np.float32(frame.shape[1::-1])
    proposed = []
    hits = candidates(frame, boxes)
    if not hits:
        return
    for n, key, q in hits:
        code = key.split("_")[0]
        card = cards.get(code)
        if (
            code in seen
            or not card
            or card["kind"] == "Leader"
            or not colors.intersection(card["color"].split())
            or any(overlap(q, old) > 0.25 for old in boxes)
        ):
            continue
        matches = identify([warp(frame, q)])[0]
        if code not in [k.split("_")[0] for k, _ in matches[:3]]:
            continue
        count = min(int(copies(frame, q, code)), allowed_copies(code))
        proposed.append(
            dict(
                id=code,
                key=key,
                qty=count,
                die=False,
                review=True,
                matches=n,
                choices=[code],
                quad=np.round(q / dims, 5).tolist(),
                excluded=False,
                reason="Frente localizado en región libre",
            )
        )
        seen.add(code)
        boxes.append(q)
        if len(proposed) == 3:
            break
    if total + sum(p["qty"] for p in proposed) <= 50:
        rows.extend(proposed)
