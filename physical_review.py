import logging
import os
from copy import deepcopy

import cv2 as cv
import numpy as np

import gap_review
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
        frame,
        rows,
        cards,
        allow_decreases=os.getenv("DECKLENS_PHYSICAL_V28_DECREASES") == "1",
        verified_decreases=os.getenv("DECKLENS_PHYSICAL_V29", "1") == "1",
    )
    physical_fronts.recover(frame, rows, cards)
    if os.getenv("DECKLENS_PILE_READER", "1") == "1":
        try:
            entries = stack_geometry.layout(frame, rows, cards)
            step = stack_geometry.spacing_for(entries)
            if step is not None:
                total = sum(
                    row["qty"]
                    for row in rows
                    if not row.get("excluded") and cards[row["id"]]["kind"] != "Leader"
                )
                pile_reader.review(entries, step, total)
        except (OSError, ValueError, IndexError, cv.error):
            logging.getLogger(__name__).warning("Optional pile reader unavailable")
    if os.getenv("DECKLENS_GAP_REVIEW", "1") == "1":
        revised = deepcopy(rows)
        try:
            gap_review.recover(frame, revised, cards)
            candidate["items"] = revised
        except (
            OSError,
            ValueError,
            IndexError,
            KeyError,
            TypeError,
            RuntimeError,
            cv.error,
        ):
            logging.getLogger(__name__).exception("Optional gap review unavailable")
    if os.getenv("DECKLENS_SLEEVE_GRID", "1") == "1":
        import sleeve_grid

        try:
            sleeve_grid.recover(frame, candidate["items"], cards)
        except (OSError, ValueError, KeyError, cv.error):
            logging.getLogger(__name__).exception("Optional sleeve review unavailable")
    if os.getenv("DECKLENS_STACK_CONSENSUS", "1") == "1":
        import stack_consensus

        try:
            stack_consensus.correct(frame, candidate["items"], cards)
        except (ValueError, KeyError, OSError, cv.error):
            logging.getLogger(__name__).exception(
                "Optional stack consensus unavailable"
            )
    return candidate
