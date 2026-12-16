import unittest
from unittest.mock import patch

import numpy as np

import stack_review as sr


class StackReview(unittest.TestCase):
    def test_print_and_blank(self):
        tile = np.zeros((355, 235), np.uint8)
        self.assertEqual(sr.print_count(tile), 1)
        self.assertFalse(sr.narrow_four(tile))
        stripe = np.random.default_rng(42).integers(0, 255, (294, 35), dtype=np.uint8)
        tile[32:326, 200:] = stripe
        tile[35:329, 158:193] = stripe
        self.assertEqual(sr.print_count(tile), 2)
        tile[100:, 158:193] = 0
        self.assertEqual(sr.print_count(tile), 1)

    def test_tight_group_needs_all_three_exposed_strips(self):
        tile = np.zeros((355, 235), np.uint8)
        stripe = np.random.default_rng(42).integers(0, 255, (294, 23), dtype=np.uint8)
        for offset in [0, 25, 50, 75]:
            tile[32:326, 198 - offset : 221 - offset] = stripe
            self.assertEqual(bool(sr.narrow_four(tile)), offset == 75)

    def test_nested_or_separate(self):
        front = dict(
            id="X",
            qty=5,
            matches=60,
            excluded=False,
            reason="Copias visibles hacia la derecha",
        )
        for dx, dy, matches, exclude in [
            (120, 0, 4, True),
            (220, 0, 4, False),
            (120, 60, 4, False),
            (120, 0, 40, False),
        ]:
            other = dict(front, qty=2, matches=matches)
            boxes = np.float32([sr.PLANE, sr.PLANE + [dx, dy]])
            sr.suppress_nested([front, other], boxes)
            self.assertEqual(other["excluded"], exclude)
            self.assertFalse(front["excluded"])

    def test_separate_prints_and_complete_decks(self):
        frame = np.zeros((400, 500, 3), np.uint8)
        quad = sr.PLANE / [500, 400]
        cards = {str(i): dict(kind="Character") for i in range(20)}
        for size, second, want in [(8, 2, 2), (8, 3, 1), (14, 2, 1)]:
            rows = [
                dict(id=str(i), qty=4, matches=20, excluded=False, quad=quad)
                for i in range(size)
            ]
            rows[0].update(qty=1)
            rows[1].update(id="0", qty=second)
            with patch.object(sr, "print_count", return_value=2):
                sr.review(frame, rows, cards)
            self.assertEqual(rows[0]["qty"], want)
            self.assertEqual(rows[1]["qty"], second)
