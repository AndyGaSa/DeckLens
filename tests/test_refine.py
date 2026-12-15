import unittest
from unittest.mock import patch

import numpy as np

import app
from refine import check_stacks, remove_overlaps


class RefineTests(unittest.TestCase):
    def setUp(self):
        self.image = np.zeros((300, 1500, 3), dtype="uint8")
        self.card = {
            "id": "A",
            "key": "A",
            "qty": 1,
            "die": False,
            "matches": 4,
            "quad": np.float32([[0.1, 0.2], [0.2, 0.2], [0.2, 0.4], [0.1, 0.4]]),
        }

    def test_only_weak_aligned_duplicates_are_set_aside(self):
        stack = dict(self.card, reason="Pila vertical", qty=4)
        far = dict(self.card, quad=self.card["quad"] + 0.35)
        strong = dict(self.card, matches=15)
        remove_overlaps(self.image, [stack, far, strong, self.card])
        self.assertTrue(self.card["excluded"])
        for c in (stack, far, strong):
            self.assertFalse(c.get("excluded"))

    def test_no_change_without_multiple_votes(self):
        for votes, expected in [([1, 1, 1, 4], 1), ([3, 3, 1, 3], 3)]:
            with patch("vision.vertical_stack", side_effect=votes):
                check_stacks(self.image, [self.card], [self.card])
                self.assertEqual(self.card["qty"], expected)

    def test_background_reading_is_a_copy(self):
        source = {"items": []}
        with (
            patch("app.gallery_cache", {}),
            patch("app.cv.imread", return_value=self.image),
            patch(
                "refine.refine", side_effect=lambda im, r: r["items"].append(1)
            ) as repair,
        ):
            app.refresh_reading("key", "photo.jpg", source)
            app.refresh_reading("key", "photo.jpg", source)
            self.assertEqual(source["items"], [])
            self.assertEqual(app.gallery_cache["key"]["items"], [1])
            repair.assert_called_once()
