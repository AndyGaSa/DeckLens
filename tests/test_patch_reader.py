import unittest
from unittest.mock import patch

import cv2 as cv
import numpy as np

import patch_reader as reader


class PatchReaderTests(unittest.TestCase):
    def setUp(self):
        self.frame = np.zeros((410, 710, 3), np.uint8)
        self.cards = {
            str(i): dict(kind="Leader" if i == 0 else "Character", color="Blue")
            for i in range(14)
        }
        self.rows = [dict(id=str(i), qty=4 if i else 1) for i in range(13)]
        self.scan = dict(mode="photo", items=self.rows, rotation=0)
        self.q = reader.TARGET.copy()

    def attempt(self, votes, key="13", slots=1):
        with (
            patch.object(
                reader.missing_front, "layout", return_value=[self.q + 300] * 13
            ),
            patch.object(
                reader.missing_front,
                "seed_slots",
                return_value=[("gap", self.q)] * slots,
            ),
            patch.object(reader.vision, "library", return_value=(None, [key])),
            patch.object(reader, "gallery", return_value=([key], np.zeros((1, 744)))),
            patch.object(reader, "candidate", return_value=(key, self.q)),
            patch.object(reader.vision, "copies", side_effect=votes),
        ):
            return reader.recover(self.frame, self.scan, self.cards)

    def test_requires_independent_count(self):
        self.assertIs(self.attempt([1, 1, 1, 2, 2]), self.scan)
        result = self.attempt([1, 2, 2, 1, 2])
        self.assertEqual(len(self.rows), 13)
        self.assertEqual(result["items"][-1]["qty"], 2)
        self.assertTrue(result["items"][-1]["review"])

    def test_ambiguous_duplicate_and_color(self):
        self.assertIs(self.attempt([2] * 10, slots=2), self.scan)
        self.assertIs(self.attempt([], key="1"), self.scan)
        self.cards["13"]["color"] = "Red"
        self.assertIs(self.attempt([]), self.scan)

    def test_complete_or_no_leader(self):
        self.rows.append(dict(id="13", qty=2))
        self.assertIs(reader.recover(self.frame, self.scan, self.cards), self.scan)
        self.rows.pop(0)
        self.assertIs(reader.recover(self.frame, self.scan, self.cards), self.scan)

    def test_retrieval_under_exposure_change(self):
        rng = np.random.default_rng(433)
        art = rng.integers(30, 210, (6, 49, 35), dtype=np.uint8)
        features = reader.normalize([reader.texture(im) for im in art])
        tile = np.zeros((374, 410), np.uint8)
        tile[36:330, 96:306] = cv.resize(
            art[2] // 2 + 40, (210, 294), interpolation=cv.INTER_NEAREST
        )
        best = reader.retrieve(tile, list("abcdef"), features)[0]
        self.assertEqual(best[1], "c")
        self.assertGreater(best[0], 0.99)
        self.assertFalse(reader.retrieve(np.zeros_like(tile), list("abcdef"), features))
