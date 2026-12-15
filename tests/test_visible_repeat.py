import unittest

import cv2 as cv
import numpy as np

from repeated import recover_visible_copies
from vision import horizontal_evidence, second_print_has_edge


class VisibleRepeatTests(unittest.TestCase):
    def example(self, duplicate=True):
        image = np.full((800, 1400, 3), 14, np.uint8)
        cells = [(90, 43), (250, 43), (410, 43), (570, 43), (730, 43),
                 (200, 320), (340, 320), (620, 320)]
        dims = np.float32(image.shape[1::-1])
        rng = np.random.default_rng(42)
        originals = []
        items = []
        for i, (x, y) in enumerate(cells):
            code = str(i)
            pattern = np.full((168, 120, 3), 226, np.uint8)
            for _ in range(75):
                center = tuple(int(v) for v in rng.integers([10, 10], [108, 157]))
                cv.circle(pattern, center, int(rng.integers(2, 9)),
                          tuple(float(v) for v in rng.integers(10, 230, size=3)), -1)
            originals.append(pattern)
            image[y:y+168, x:x+120] = pattern
            items.append({"id":code, "key":code, "qty":1, "matches":13, "excluded":False,
                          "quad":(np.float32([[x,y],[x+120,y],[x+120,y+168],[x,y+168]]) / dims).tolist()})
        image[320:488, 480:600] = originals[5] if duplicate else originals[6]
        catalog = {str(i):{"kind":"Leader" if i == 6 else "Character"} for i in range(len(items))}
        return image, items, catalog

    def test_recovers_second_visible_group_without_increasing_first(self):
        im, items, catalog = self.example()
        recover_visible_copies(im, items, catalog)
        self.assertEqual(len(items), 9)
        self.assertEqual((items[5]["qty"], items[-1]["qty"], items[-1]["id"]), (1, 1, "5"))
        self.assertTrue(items[-1]["review"])
        recover_visible_copies(im, items, catalog)
        self.assertEqual(len(items), 9)

    def test_does_not_recover_leader_or_guess_an_empty_gap(self):
        im, items, catalog = self.example(duplicate=False)
        recover_visible_copies(im, items, catalog)
        self.assertEqual(len(items), 8)
        im[320:488, 480:600] = 14
        recover_visible_copies(im, items, catalog)
        self.assertEqual(len(items), 8)

    def test_quantity_requires_print_and_edge_not_just_a_border(self):
        signal = np.zeros(210); witnesses = [signal.copy() for _ in range(3)]
        gray = np.zeros((400, 500), np.uint8)
        signal[37] = .98; signal[85] = .39
        witnesses[2][37] = .99; witnesses[2][85] = .25
        self.assertEqual(horizontal_evidence(signal, witnesses, [37], gray), 2)
        signal[45], signal[75] = .73, .74
        witnesses[2][45], witnesses[2][75] = .8, .83
        witnesses[0][106], witnesses[2][106] = .51, .54
        self.assertIsNone(horizontal_evidence(signal, witnesses, [45, 75], gray))
        gray[:, 186:190] = 200
        self.assertEqual(horizontal_evidence(signal, witnesses, [45, 75], gray), 4)

    def test_faint_print_must_have_a_long_edge(self):
        signal = np.zeros(210)
        signals = [signal.copy() for _ in range(3)]
        gray = np.zeros((400, 500), np.uint8)
        signal[33] = .70
        signals[0][33], signals[-1][33] = .78, .94
        self.assertFalse(second_print_has_edge(signal, signals, [33], gray))
        gray[85:245, 255:260] = 90
        self.assertTrue(second_print_has_edge(signal, signals, [33], gray))
        signals[-1][33] = .65
        self.assertFalse(second_print_has_edge(signal, signals, [33], gray))
