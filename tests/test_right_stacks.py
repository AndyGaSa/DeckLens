import unittest

import cv2 as cv
import numpy as np

from right_stacks import allowed_copies, sleeve_count
from vision import copies


class RightStacksTests(unittest.TestCase):
    def tile(self, count):
        tile = np.full((325, 620, 3), 59, dtype=np.uint8)
        for i in reversed(range(count)):
            x = 15 + i * 36
            cv.rectangle(tile, (x, 15), (x+210, 309), (226, 236, 247), -1)
            cv.rectangle(tile, (x+6, 21), (x+203, 303), (25 + i*7, 45, 80 + i*5), -1)
        return tile

    def test_six_sleeves_but_standard_cards_capped_at_four(self):
        tile = self.tile(6)
        self.assertEqual(sleeve_count(tile, allowed_copies("OP18-093"), 575), 6)
        self.assertLessEqual(sleeve_count(tile, allowed_copies("OP01-020"), 575), 4)

    def test_unrelated_edge_cannot_promote_a_lone_card(self):
        tile = self.tile(1)
        cv.line(tile, (301, 60), (301, 242), (255, 255, 255), 3)
        self.assertEqual(sleeve_count(tile, 4, 575), 1)

    def test_stops_before_next_group(self):
        self.assertEqual(sleeve_count(self.tile(6), 50, 250), 1)

    def test_mirrored_probe_does_not_change_base_api(self):
        tile = self.tile(1)
        q = np.float32([[15,15],[225,15],[225,309],[15,309]])
        self.assertIsInstance(copies(tile, q, "OP01-020"), int)
        self.assertEqual(copies(tile, q, "OP01-020", right_probe=True), (1, 0, 0))
