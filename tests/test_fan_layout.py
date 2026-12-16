import unittest

import numpy as np

from fan_layout import is_fanned, repeated


class FanLayout(unittest.TestCase):
    def test_strips(self):
        image = np.zeros((210, 370), np.uint8)
        self.assertFalse(repeated(image))
        pattern = np.random.default_rng(42).integers(0, 255, (210, 24), dtype=np.uint8)
        for i in range(3):
            image[:, 110 - 24 * (i + 1) : 110 - 24 * i] = pattern
            self.assertEqual(repeated(image), i == 2)

    def test_side_and_distinct_codes(self):
        tile = np.zeros((210, 370, 3), np.uint8)
        tile[:, 38:110] = np.tile(
            np.random.default_rng(2).integers(0, 255, (210, 24, 3), dtype=np.uint8),
            (1, 3, 1),
        )
        quad = np.float32([[110, 0], [260, 0], [260, 210], [110, 210]])
        for frame in [tile, tile[:, ::-1]]:
            self.assertTrue(is_fanned(frame, [(20, str(i), quad) for i in range(7)]))
            self.assertFalse(is_fanned(frame, [(20, "A", quad)] * 7))
