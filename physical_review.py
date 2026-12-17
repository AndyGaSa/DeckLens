import logging
import os
from copy import deepcopy

import cv2 as cv
import numpy as np

import leader_review
import physical_fronts
import pile_reader
import stack_geometry


def enabled():
    return os.getenv("DECKLENS_PHYSICAL_V28", "1") == "1"


def apply(image, scan, cards):
    if scan.get("mode") != "photo" or not enabled():
        return scan
    candidate = deepcopy(scan)
    rows = candidate["items"]
    frame = np.ascontiguousarray(np.rot90(image, -candidate["rotation"]))
    active = [r for r in rows if not r.get("excluded")]
    if not any(cards[r["id"]]["kind"] == "Leader" for r in active) and any(
        r["qty"] > 1 and r.get("quad") is not None and np.min(r["quad"]) < -0.01
        for r in active
    ):
        leader_review.recover(frame, rows, cards, oversized=True)
    stack_geometry.suppress_oversized(frame, rows, cards)
    stack_geometry.review(
        frame, rows, cards,
        allow_decreases=os.getenv("DECKLENS_PHYSICAL_V28_DECREASES") == "1",
        verified_decreases=os.getenv("DECKLENS_PHYSICAL_V29", "1") == "1",
    )
    physical_fronts.recover(frame, rows, cards)
    if os.getenv("DECKLENS_PILE_READER", "1") == "1":
        try:
            entries = stack_geometry.layout(frame, rows, cards)
            step = stack_geometry.spacing_for(entries)
            if step is None:
                return candidate
            total = sum(
                row["qty"] for row in rows
                if not row.get("excluded") and cards[row["id"]]["kind"] != "Leader"
            )
            pile_reader.review(entries, step, total)
        except (OSError, ValueError, IndexError, cv.error):
            logging.getLogger(__name__).warning("Optional pile reader unavailable")
    return candidate
