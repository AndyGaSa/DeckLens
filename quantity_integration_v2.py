"""Experimental counter integration; default byte-for-byte unchanged."""
from collections import Counter
import os

import cv2 as cv
import numpy as np

from deck_rules import allowed_copies


def apply(image, scan, get_catalog):
    mode = os.getenv("DECKLENS_COUNT_V2", "off")
    if mode not in {"shadow", "fuse"} or scan["mode"] != "photo":
        return scan
    from quantity_model_v2 import suggest

    rows = [r for r in scan["items"] if not r.get("excluded")]
    counts = Counter(r["id"] for r in rows)
    eligible = [r for r in rows
                if r.get("quad") is not None and not r.get("die")
                and r.get("rawQty") is None and 1 <= r.get("qty", 0) <= 4
                and counts[r["id"]] == 1 and allowed_copies(r["id"]) == 4]
    if not eligible:
        return scan
    cards = get_catalog()
    # Ignore unclassified cards, alternative special cases and unseen pile
    # groupings. A learner may never convert an unknown code into a count.
    eligible = [r for r in eligible if cards.get(r["id"],{}).get("kind") in {
        "Character", "Event", "Stage",
    }]
    if not eligible:
        return scan
    frame = np.ascontiguousarray(np.rot90(image, -scan["rotation"]))
    gray = cv.cvtColor(frame, cv.COLOR_BGR2GRAY) if frame.ndim == 3 else frame
    scale = np.float32(gray.shape[:2][::-1])
    for r in eligible:
        quad = np.asarray(r["quad"], np.float32)
        if quad.shape != (4, 2):
            continue
        result = suggest(gray, quad * scale, legacy_qty=r["qty"])
        if result is None:
            continue
        r["quantityV2"] = result
        # The model code enforces the rollout marker. An additional guard
        # constrains accepted adjustments to one copy and never fills to 50.
        if (mode == "fuse" and result["selected"] in (1, 2, 3, 4)
            and abs(result["selected"] - r["qty"]) == 1):
            r.update(priorQty=r["qty"], qty=result["selected"], review=True,
                     reason="Recuento experimental")
    return scan
