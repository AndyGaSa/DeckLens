import unittest

import numpy as np

from separate_regions import separate_region


class SeparateRegionsTests(unittest.TestCase):
    def setUp(self):
        self.features = np.float32([(x, y) for x in (20, 85, 180)
                                     for y in (40, 100, 160, 240)])
        self.primary = np.float32([[0, 0], [210, 0], [210, 294], [0, 294]]) * .6 + [25, 30]
        self.primary = self.primary.astype(np.float32)

    def test_recovers_a_disjoint_same_print(self):
        source = np.vstack((self.features, self.features))
        target = np.vstack((self.features * .6 + [25, 30],
                            self.features * .61 + [220, 34])).astype(np.float32)
        result = separate_region(source, target, self.primary)
        self.assertIsNotNone(result)
        n, q = result
        self.assertEqual(n, len(self.features))
        np.testing.assert_allclose(q[0], [220, 34], atol=.01)

    def test_does_not_count_an_overlapping_sleeve_as_separate(self):
        source = np.vstack((self.features, self.features))
        target = np.vstack((self.features * .6 + [25, 30],
                            self.features * .6 + [44, 31])).astype(np.float32)
        self.assertIsNone(separate_region(source, target, self.primary))

    def test_rejects_repeated_marks_without_two_dimensional_support(self):
        source = np.float32([(30, 12 * i) for i in range(13)])
        target = np.float32(source * .6 + [220, 34])
        self.assertIsNone(separate_region(source, target, self.primary))
