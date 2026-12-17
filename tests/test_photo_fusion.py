import unittest
from copy import deepcopy
import numpy as np
from photo_fusion import choose, enhance, retry_kind


class PhotoFusionTests(unittest.TestCase):
    def setUp(self):
        self.cards = {
            str(i): dict(kind="Character" if i else "Leader", color="Red")
            for i in range(16)
        }
        self.rows = [dict(id=str(i), qty=4 if i else 1, matches=20) for i in range(13)]
        self.first = dict(mode="photo", rotation=0, items=self.rows)
        self.second = deepcopy(self.first)
        self.second["items"].append(dict(id="13", qty=2, matches=20))
        self.img = np.random.default_rng(42).integers(
            0, 256, (600, 900, 3), dtype=np.uint8
        )

    def test_selects_complete_agreement(self):
        self.assertIs(choose(self.first, self.second, self.cards), self.second)
        self.assertTrue(self.second["items"][-1]["review"])

    def test_preserve_complete_or_digital(self):
        self.assertIsNone(retry_kind(self.img, self.second, self.cards))
        self.first["mode"] = "digital"
        self.assertIsNone(retry_kind(self.img, self.first, self.cards))

    def test_conflicts(self):
        for key, value in (("mode", "digital"), ("rotation", 1)):
            self.assertIs(
                choose(self.first, {**self.second, key: value}, self.cards), self.first
            )
        self.second["items"][3]["id"] = "15"
        self.assertIs(choose(self.first, self.second, self.cards), self.first)

    def test_illumination_and_scale(self):
        dark = self.img // 2
        self.assertEqual(retry_kind(dark, self.first, self.cards), "balance")
        self.assertEqual(retry_kind(self.img, self.first, self.cards), "detail")
        self.assertEqual(enhance(dark, "balance").shape, dark.shape)
        self.assertGreater(enhance(self.img, "detail").shape[0], self.img.shape[0])

    def test_bad_inventory(self):
        for index in (0, 1):
            altered = deepcopy(self.second)
            altered["items"][index]["qty"] += 1
            altered["items"][-1]["qty"] -= 1
            self.assertIs(choose(self.first, altered, self.cards), self.first)
        self.cards["13"]["color"] = "Blue"
        self.assertIs(choose(self.first, self.second, self.cards), self.first)

    def test_missing_leader(self):
        incomplete = deepcopy(self.second)
        incomplete["items"].pop(0)
        self.assertEqual(retry_kind(self.img, incomplete, self.cards), "detail")
        self.assertIs(choose(incomplete, self.second, self.cards), self.second)
        self.assertIs(choose(incomplete, incomplete, self.cards), incomplete)
