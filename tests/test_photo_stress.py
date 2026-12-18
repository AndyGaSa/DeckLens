import unittest
import numpy as np
from tools.photo_stress import measure, variants


class PhotoStressTests(unittest.TestCase):
    def test_equal_totals_do_not_imply_equal_lists(self):
        actual = {"A": 4, "B": 2, "C": 1}
        expected = {"A": 2, "B": 4, "D": 1}
        self.assertEqual(
            measure(actual, expected),
            dict(exact=False, error=6, missing=1, extra=1, quantities=2),
        )

    def test_original_is_unchanged(self):
        image = np.full((640, 1600, 3), 100, np.uint8)
        cases = dict(variants(image))
        self.assertEqual(len(cases), 5)
        self.assertEqual(cases["small"].shape[1], 1024)
        self.assertTrue((image == 100).all())
        self.assertFalse(np.array_equal(cases["night"], image))

    def test_extended_variants_keep_baseline_and_add_room_and_chat(self):
        image = np.full((600, 1600, 3), 110, np.uint8)
        extra = dict(variants(image, extended=True))
        self.assertEqual(len(extra), 7)
        for key, pixels in variants(image):
            np.testing.assert_array_equal(extra[key], pixels)
        self.assertEqual(extra["room"].shape[1], 1540)
        self.assertEqual(extra["chat"].shape[1], 1160)
        self.assertGreater(extra["room"][20, 20, 2], extra["room"][20, 20, 0])
        self.assertTrue((image == 110).all())
