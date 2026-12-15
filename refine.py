"""Bounded checks for uncertain tabletop readings at original resolution."""

import cv2 as cv
import numpy as np


def corners(item, image):
    return np.float32(item["quad"]) * image.shape[:2][::-1]


def remove_overlaps(image, active):
    # A weak detection of an upper copy can survive grouping when tilted.
    for stack in active:
        if stack.get("reason") != "Pila vertical" or stack["qty"] < 2:
            continue
        q = corners(stack, image)
        for c in active:
            if (
                c["qty"] != 1
                or c["key"] != stack["key"]
                or c["matches"] > 5
                or c.get("reason")
            ):
                continue
            delta = np.abs(corners(c, image).mean(0) - q.mean(0))
            if np.all(delta < np.ptp(q, axis=0) * [0.25, 0.35]):
                c.update(excluded=True, review=True, reason="Posible solapamiento")


def check_stacks(image, active, items):
    from vision import vertical_stack

    # Check only uncertain piles without a readable die. Match the same
    # count at multiple scales before changing a quantity.
    for c in active:
        if c["die"] or c["qty"] not in (1, 3):
            continue
        probes = [c]
        if c["qty"] == 3:
            probes += [
                r
                for r in items
                if r["key"] == c["key"]
                and r.get("reason") == "Posible solapamiento"
                and r["excluded"]
            ]
            if len(probes) == 1:
                continue
        for probe in probes:
            q = corners(probe, image)
            votes = [
                vertical_stack(image, q, edge) for edge in (1650, 1700, 1850, 2000)
            ]
            if votes.count(4) >= 2 or (c["qty"] == 1 and votes.count(3) >= 3):
                c.update(
                    qty=4 if votes.count(4) >= 2 else 3,
                    review=True,
                    reason="Bordes de la pila revisados",
                )
                break


def check_pairs(image, active, items, colors):
    from geometry import locate
    from vision import catalog, copies

    # Inspect the sliver immediately to the left of two-copy stacks.
    h, w = image.shape[:2]
    for c in [a for a in active if a["qty"] == 2][:3]:
        q = corners(c, image)
        side = np.linalg.norm(q[1] - q[0])
        if not 55 <= side <= 360 or abs(q[1, 1] - q[0, 1]) > side * 0.25:
            continue
        left, top = np.maximum(0, (q[0] - [side * 1.35, side * 0.18]).astype(int))
        roi = image[top : top + int(side * 1.85), left : left + int(side * 2.35)]
        if not roi.size:
            continue
        for n, key, t in locate(roi, constrained=True):
            code = key.split("_")[0]
            if n < 6 or any(a["id"] == code for a in items):
                continue
            card = catalog()[code]
            if card["kind"] == "Leader" or not colors.intersection(
                card["color"].split()
            ):
                continue
            t = t + [left, top]
            dx, dy = (q.mean(0) - t.mean(0)) / side
            if not (
                0.4 < dx < 1
                and abs(dy) < 0.2
                and np.linalg.norm(t[1] - t[0] - (q[1] - q[0])) < side * 0.25
            ):
                continue
            qty = copies(image, t, code)
            if qty < 2:
                continue
            items.append(
                {
                    "id": code,
                    "key": key,
                    "choices": [code],
                    "qty": qty,
                    "die": False,
                    "review": True,
                    "matches": n,
                    "excluded": False,
                    "quad": np.round(t / [w, h], 5).tolist(),
                    "reason": "Parcialmente tapada",
                }
            )
            break


def refine(image, result):
    from glare import recover_gaps
    from vision import catalog

    items = result["items"]
    active = [c for c in items if not c["excluded"]]
    if result["mode"] != "photo" or len(active) < 8:
        return
    leaders = [c for c in active if catalog()[c["id"]]["kind"] == "Leader"]
    if len(leaders) != 1:
        return
    piles = [c for c in active if c is not leaders[0]]
    if any(c.get("quad") is None for c in piles):
        return
    total = sum(c["qty"] for c in piles)
    if total == 50:
        return
    frame = np.rot90(image, -result["rotation"])
    if total > 50:
        remove_overlaps(frame, piles)
    elif sum(c["die"] for c in piles) >= 3:
        check_stacks(frame, piles, items)
    else:
        scale = 1280 / max(frame.shape[:2])
        small = cv.resize(frame, None, fx=scale, fy=scale, interpolation=cv.INTER_AREA)
        before = len(items)
        recover_gaps(small, items)
        if len(items) == before and any(c["qty"] == 2 for c in piles):
            check_pairs(
                frame, piles, items, set(catalog()[leaders[0]["id"]]["color"].split())
            )
