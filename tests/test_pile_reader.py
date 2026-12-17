import unittest
from unittest.mock import patch

import numpy as np

import pile_reader


class PileReaderTests(unittest.TestCase):
    def test_numeric_model(self):
        tile = np.random.default_rng(42).integers(0, 256, (355, 420), dtype=np.uint8)
        values = pile_reader.features(tile, 40)
        self.assertEqual(len(values), 63)
        qty, confidence = pile_reader.predict(values)
        self.assertIn(qty, range(1, 5))
        self.assertTrue(0 <= confidence <= 1)

    def test_uncertain_or_protected_counts(self):
        rows = [dict(qty=3), dict(qty=2), dict(qty=3, rawQty=4)]
        entries = [(row, None, [None]) for row in rows]
        with patch.object(pile_reader, "features", return_value=[]), patch.object(
            pile_reader, "predict", side_effect=[(2, .79), (1, .99)]
        ):
            pile_reader.review(entries, None, 45)
            pile_reader.review(entries, 40, 45)
        self.assertEqual([r["qty"] for r in rows], [3, 2, 3])

    def test_balanced_corrections(self):
        for total, expected in [(50, [4, 2]), (51, [3, 2])]:
            rows = [dict(qty=3), dict(qty=3)]
            entries = [(row, None, [None]) for row in rows]
            with patch.object(pile_reader, "features", return_value=[]), patch.object(
                pile_reader, "predict", side_effect=[(4, .94), (2, .92)]
            ):
                pile_reader.review(entries, 40, total)
            self.assertEqual([r["qty"] for r in rows], expected)
            self.assertEqual(rows[1]["priorQty"], 3)
            self.assertTrue(rows[1]["review"])

    def test_right_requires_agreement_across_the_card(self):
        tile = np.random.default_rng(7).integers(0, 256, (355, 420), dtype=np.uint8)
        tile[:100, 274:300] = tile[:100, 197:223]
        self.assertFalse(pile_reader.repeated_right(tile))
        tile[:, 274:300] = tile[:, 197:223]
        self.assertTrue(pile_reader.repeated_right(tile))

    def test_three_distinct_repeats_required(self):
        tile = np.random.default_rng(8).integers(0, 256, (355, 420), dtype=np.uint8)
        for offset in (25, 50):
            tile[:, 184 - offset:195 - offset] = tile[:, 184:195]
        self.assertFalse(pile_reader.narrow_fan(tile, 25))
        tile[:, 109:120] = tile[:, 184:195]
        self.assertTrue(pile_reader.narrow_fan(tile, 25))
        self.assertFalse(pile_reader.narrow_fan(np.zeros_like(tile), 25))
