import unittest

import numpy as np

from microprint_repeat import weak_second_copy


class MicroprintRepeatTests(unittest.TestCase):
    def setup_data(self, pattern):
        rng = np.random.default_rng(42)
        image = np.full((400, 500), 90, dtype=np.uint8)
        peak = 45
        for i, y in enumerate(range(98, 320, 36)):
            texture = rng.integers(30, 230, size=(34, 12), dtype=np.uint8)
            image[y:y+34, 296:308] = texture
            if pattern == "unrelated":
                texture = rng.integers(30, 230, size=(34, 12), dtype=np.uint8)
            shift = i if pattern != "unrelated_positions" else (10 if i % 2 else 1)
            image[y+3:y+37, 251+shift:263+shift] = texture
            image[y:y+34, 244+shift:247+shift] = 220
        signal = np.zeros(210)
        signal[peak] = .66
        witnesses = [np.zeros(210) for _ in range(3)]
        witnesses[0][peak], witnesses[2][peak] = .67, .88
        return signal, witnesses, [peak], image

    def test_requires_consistent_print_drift_across_height(self):
        self.assertTrue(weak_second_copy(*self.setup_data("aligned")))

    def test_sleeve_only_and_unrelated_illustration_do_not_count(self):
        self.assertFalse(weak_second_copy(*self.setup_data("unrelated")))

    def test_shifting_false_hits_do_not_form_a_stack(self):
        self.assertFalse(weak_second_copy(*self.setup_data("unrelated_positions")))

    def test_cost_icon_alone_cannot_skip_the_edge_requirement(self):
        signal, witnesses, peaks, image = self.setup_data("aligned")
        for i, y in enumerate(range(98, 320, 36)):
            image[y:y+34, 244+i:247+i] = 90
        self.assertFalse(weak_second_copy(signal, witnesses, peaks, image))
