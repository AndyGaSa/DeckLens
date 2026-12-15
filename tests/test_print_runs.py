import unittest
from unittest.mock import patch

import numpy as np

from print_runs import check_print_runs, evidence, narrow_run


class StackEvidence(unittest.TestCase):
    def stack(self, count, gap):
        image = np.full((380, 480), 125, np.uint8)
        pattern = np.random.default_rng(42).integers(0, 255, (294, 210), np.uint8)
        for i in reversed(range(count)):
            x = 210 - gap * i
            image[32:326, x : x + 210] = pattern
        q = np.float32([[210, 32], [420, 32], [420, 326], [210, 326]])
        return image, q

    def test_strips(self):
        for count in (2, 3, 4):
            self.assertEqual(evidence(*self.stack(count, 42))[0], count)
        self.assertTrue(narrow_run(*self.stack(4, 20)))
        self.assertFalse(narrow_run(*self.stack(2, 20)))
        self.assertIsNone(evidence(*self.stack(1, 42)))

    def test_skip_obscured_decks_dice_and_screenshots(self):
        g, q = self.stack(4, 42)
        image = np.repeat(g[..., None], 3, axis=-1)
        for mode, extra in [
            ("digital", {}),
            ("photo", {"die": True}),
            ("photo", {"reason": "Parcialmente tapada"}),
        ]:
            items = [
                {"id": "OP01-001", "matches": 15, "qty": 2, "quad": q / [480, 380]}
                for _ in range(10)
            ]
            items[-1].update(extra)
            with patch("print_runs.evidence") as probe:
                check_print_runs(
                    image,
                    {"items": items, "rotation": 0, "mode": mode},
                    {"OP01-001": {"kind": "Character"}},
                )
                probe.assert_not_called()
