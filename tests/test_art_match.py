import unittest

import cv2 as cv
import numpy as np

from art_match import accepts


class ArtMatchTests(unittest.TestCase):
    def test_partial_match_and_unrelated_art(self):
        random = np.random.default_rng(42)
        reference = random.integers(0, 256, (135, 96), np.uint8)
        quad = np.float32([[0, 0], [96, 0], [96, 135], [0, 135]])
        frame = cv.convertScaleAbs(reference, alpha=.65, beta=35)
        frame[90:] = 0
        self.assertTrue(accepts(frame, quad, reference))
        self.assertFalse(accepts(frame, quad, np.flipud(reference)))
        self.assertFalse(accepts(frame, quad, np.zeros_like(reference)))
