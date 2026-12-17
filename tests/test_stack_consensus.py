import unittest
from unittest.mock import patch
import numpy as np
import stack_consensus as sc


class StackConsensusTests(unittest.TestCase):
    def test_numeric_weights(self):
        image = np.random.default_rng(42).integers(0, 256, (355, 420), dtype=np.uint8)
        x = sc.witness(image, 35)
        self.assertTrue(np.isfinite(x).all())
        qty, confidence = sc.pile_reader.vote(x, sc.forest())
        self.assertIn(qty, range(1, 5))
        self.assertTrue(0 <= confidence <= 1)

    def test_conflicting_predictions_are_not_applied(self):
        cards = {"A": {"kind": "Event"}, "B": {"kind": "Character"}}
        rows = [dict(id="A", qty=3), dict(id="B", qty=3)] + [
            dict(id="A", qty=4) for _ in range(11)
        ]
        rows[-1]["qty"] = 3
        entries = [(row, None, [None]) for row in rows[:2]]
        with patch.object(sc.sg, "layout", return_value=entries), patch.object(
            sc.sg, "spacing_for", return_value=35
        ), patch.object(sc, "witness", return_value=[]), patch.object(
            sc.pile_reader, "vote", return_value=(4, 0.95)
        ):
            sc.correct(None, rows, cards)
        self.assertEqual([r["qty"] for r in rows[:2]], [3, 3])

    def test_complete_lists_and_dice_bypass(self):
        for qty, die in [(2, False), (1, True)]:
            rows = [dict(id="A", qty=4) for _ in range(12)] + [
                dict(id="A", qty=qty, die=die)
            ]
            with patch.object(sc.sg, "layout") as layout:
                sc.correct(None, rows, {"A": {"kind": "Character"}})
                layout.assert_not_called()
