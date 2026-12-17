import os
import unittest
from unittest.mock import patch

import numpy as np

import caption_leader
import gap_review
import physical_review
import tilted_rows


class CaptionTests(unittest.TestCase):
    def setUp(self):
        self.cards = {
            "A": dict(kind="Character", color="Red"),
            "B": dict(kind="Event", color="Blue"),
            "OP01-001": dict(
                kind="Leader",
                name="Beacon",
                color="Red Blue",
                id="OP01-001",
                key="OP01-001",
            ),
        }
        self.rows = [dict(id="A", qty=4) for _ in range(12)] + [dict(id="B", qty=2)]

    def infer(self, text):
        return caption_leader.infer(text, self.rows, self.cards)

    def test_caption_is_a_reviewable_suggestion(self):
        result = self.infer("Leader: Beacon 🔵🔴")
        self.assertEqual(result["id"], "OP01-001")
        self.assertTrue(result["review"] and result["inferred"])
        self.assertIsNone(result["quad"])
        self.assertEqual(len(self.rows), 13)

    def test_no_guess_from_matchups_or_ambiguous_leaders(self):
        for text in (
            "   ",
            "R1 Beacon 🔴🔵",
            "Deck: Beacon",
            "Beacon's deck 🔴",
            "Championship\nDeck: Beacon 🔵🔴",
        ):
            self.assertIsNone(self.infer(text))
        self.cards["OP02-003"] = dict(
            self.cards["OP01-001"], name="Beaker", id="OP02-003"
        )
        self.cards["OP02-003"]["name"] = "Beacon"
        self.assertIsNone(self.infer("Beacon's deck 🔴🔵"))

    def test_incomplete_or_leader_present(self):
        self.rows.pop()
        self.assertIsNone(self.infer("Beacon's deck 🔴🔵"))
        self.rows.append(dict(id="OP01-001", qty=2))
        self.assertIsNone(self.infer("Beacon's deck 🔴🔵"))

    def test_rollback(self):
        with patch.dict(os.environ, {"DECKLENS_GAP_REVIEW": "0"}):
            self.assertIsNone(self.infer("Beacon's deck 🔴🔵"))


class VisualTests(unittest.TestCase):
    def test_uniform_regions_are_not_repeats(self):
        image = np.full((355, 420), 137, dtype=np.uint8)
        self.assertFalse(gap_review.tilted_four(image))
        self.assertEqual(tilted_rows.corner_count(image, 36), 1)

    def test_double_band_required_for_regional_print(self):
        key, (title, cost) = next(iter(gap_review.title_bands().items()))
        code = key.split("_")[0]
        cards = {code: dict(color="Red")}
        tile = np.zeros((294, 210), dtype=np.uint8)
        tile[254:269, 40:168] = title
        self.assertIsNone(gap_review.regional_match(tile, {"Red"}, cards))
        tile[9:29, 9:29] = cost
        self.assertEqual(gap_review.regional_match(tile, {"Red"}, cards), code)
        self.assertIsNone(gap_review.regional_match(tile, {"Blue"}, cards))

    def test_cost_repeats_must_be_contiguous(self):
        tile = np.random.default_rng(42).integers(0, 256, (355, 420, 3), dtype=np.uint8)
        tile[:, 125:151] = tile[:, 197:223]
        self.assertEqual(tilted_rows.corner_count(tile, 36), 1)
        tile[:, 161:187] = tile[:, 197:223]
        self.assertEqual(tilted_rows.corner_count(tile, 36), 3)

    def test_unavailable_ocr(self):
        with patch("gap_review.subprocess.check_output", side_effect=FileNotFoundError):
            self.assertEqual(
                gap_review.read_title(np.zeros((30, 70), dtype=np.uint8)), set()
            )

    def test_digital_bypass(self):
        scan = dict(mode="digital")
        self.assertIs(physical_review.apply(None, scan, {}), scan)

    def test_skip_dice(self):
        rows = [dict(id=str(n), die=True, qty=3, quad=[]) for n in range(15)]
        gap_review.recover(None, rows, {})
        self.assertTrue(all(r["qty"] == 3 for r in rows))
