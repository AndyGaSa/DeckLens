import unittest
from unittest.mock import patch

import numpy as np

import gap_review
import print_anchors as pa


class PrintAnchorsTests(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(349)
        self.image = np.zeros((390, 402, 3), np.uint8)
        self.title = self.rng.integers(10, 250, (15, 128), np.uint8)
        self.cost = self.rng.integers(10, 250, (20, 20), np.uint8)

    def test_title_and_icon_localize_together(self):
        plane = self.image[:, :, 0]
        with patch.object(pa, "templates", return_value=[(1.0, self.title, self.cost)]):
            plane[294:309, 140:268] = self.title
            self.assertIsNone(pa.locate(plane, "x"))
            plane[49:69, 109:129] = self.cost
            q = pa.locate(plane, "x")
            np.testing.assert_allclose(q, gap_review.CARD + [100, 40])
            plane[:90] = 0
            plane[49:69, 20:40] = self.cost
            self.assertIsNone(pa.locate(plane, "x"))

    def test_repeat_slots_and_quantity_checks(self):
        rows = [dict(id=str(n), qty=4 if n else 1) for n in range(13)]
        rows[-1]["qty"] = 2
        cards = {
            str(i): dict(kind="Character" if i else "Leader", color="Red")
            for i in range(14)
        }
        scan = dict(items=rows, mode="photo", rotation=0)
        q = pa.SLOT
        with (
            patch.object(pa.missing_front, "layout", return_value=[q] * 13),
            patch.object(pa.gap_review, "title_bands", return_value={"13_p1": None}),
            patch.object(
                pa, "unoccupied", return_value=[("13_p1", q), ("13_p1", q + 1)]
            ),
            patch.object(pa.vision, "copies", return_value=4) as copies,
        ):
            new = pa.recover(self.image, scan, cards)
            self.assertEqual(len(new["items"]), 14)
            self.assertEqual(len(rows), 13)
            self.assertEqual(new["items"][-1]["qty"], 4)
            self.assertTrue(new["items"][-1]["review"])
            copies.side_effect = [4, 3, 4, 3, 4] * 2
            self.assertIs(pa.recover(self.image, scan, cards), scan)
            cards["13"]["color"] = "Blue"
            self.assertIs(pa.recover(self.image, scan, cards), scan)

    def test_ocr_requires_leader_type_and_unique_card(self):
        ref = self.rng.integers(0, 255, (294, 210), np.uint8)
        cards = {"x": dict(name="Test", kind="Leader", key="x", color="Blue")}
        tile = ref.copy()
        with (
            patch.object(pa.gap_review, "faces", return_value=[pa.SLOT]),
            patch.object(pa.gap_review, "read_title", return_value={"test"}),
            patch.object(pa.vision, "warp", return_value=tile),
            patch.object(pa.cv, "imread", return_value=ref),
        ):
            self.assertEqual(pa.printed_leader(self.image, [], [], cards)["id"], "x")
            cards["y"] = cards["x"]
            self.assertIsNone(pa.printed_leader(self.image, [], [], cards))
            del cards["y"]
            tile[247:257, 81:129] = 0
            self.assertIsNone(pa.printed_leader(self.image, [], [], cards))
