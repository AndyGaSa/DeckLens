import unittest
from unittest.mock import patch
import numpy as np
import instances
import pose_net


class Verification(unittest.TestCase):
    def test_alignment_and_wrong_art(self):
        rng = np.random.default_rng(26)
        a = rng.integers(0, 256, (200, 144), np.uint8)
        b = rng.integers(0, 256, (200, 144), np.uint8)
        q = np.float32([[0, 0], [144, 0], [144, 200], [0, 200]])
        with patch.object(pose_net, "reference", return_value=a):
            self.assertGreater(pose_net.score(pose_net.evidence(a, "a", q)), 0.98)
            self.assertLess(pose_net.score(pose_net.evidence(b, "a", q)), 0.1)
            self.assertLess(
                pose_net.score(pose_net.evidence(np.zeros_like(a), "a", q)), 0.1
            )

    def test_partial_geometry_requires_spread(self):
        a = np.float32([[10, 10], [30, 40], [70, 32], [44, 88]])
        self.assertFalse(list(instances.poses(a, a, 210)))
        self.assertEqual(len(list(instances.poses(a, a, 210, partial=True))), 1)
        self.assertFalse(list(instances.poses(a / 10, a / 10, 210, partial=True)))
