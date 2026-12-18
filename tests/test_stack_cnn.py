import os
import unittest
from unittest.mock import patch

import numpy as np

import app
import stack_cnn as cnn


class StackCnnTests(unittest.TestCase):
    def setUp(self):
        self.items = [dict(id="OP01-002", qty=2), dict(id="OP01-003", qty=1)]
        self.views = np.zeros((2, 5, 4), dtype=np.float32)
        self.views[:, :, 2] = 1

    def test_batch_matches_single_inference(self):
        rng = np.random.default_rng(42)
        samples = rng.normal(size=(4, 3, 64, 64)).astype("f")
        scores = cnn.forward(samples)
        self.assertEqual(scores.shape, (4, 4))
        np.testing.assert_allclose(scores.sum(1), 1, atol=1e-5)
        np.testing.assert_allclose(scores[:1], cnn.forward(samples[:1]), atol=1e-5)

    def test_contradiction_or_overshoot(self):
        self.assertFalse(cnn.proposals(self.items, self.views, 2))
        self.assertFalse(cnn.proposals(self.items, self.views, -3))
        self.assertEqual(
            cnn.proposals(self.items, self.views, 3), [(r, 3) for r in self.items]
        )
        self.views[0, 0] = [0, 0.4, 0.6, 0]
        self.assertEqual(cnn.proposals(self.items, self.views, 3), [(self.items[1], 3)])
        self.views[1, 2] = np.nan
        self.assertFalse(cnn.proposals(self.items, self.views, 3))

    def test_no_changes_to_exempt_or_split_cards(self):
        self.items[0]["id"] = "OP18-093"
        self.assertEqual(cnn.proposals(self.items, self.views, 3), [(self.items[1], 3)])
        self.items[0]["id"] = self.items[1]["id"]
        self.assertFalse(cnn.proposals(self.items, self.views, 3))

    def test_uniform_crop_produces_finite_features(self):
        frame = np.zeros((355, 256, 3), np.uint8)
        x = cnn.tensor(cnn.crop(frame, 36))
        self.assertTrue(np.isfinite(x).all())
        self.assertFalse(x.any())

    def test_flag_and_failure_preserve_previous_result(self):
        result = dict(mode="photo", items=self.items)
        with patch.object(app, "_read_combined", return_value=result), patch.object(
            app.v, "catalog", return_value={}
        ), patch.object(cnn, "correct", side_effect=ValueError) as correct:
            with patch.dict(os.environ, DECKLENS_STACK_CNN="0"):
                self.assertIs(app.read_print(None, "auto"), result)
                correct.assert_not_called()
            with patch.dict(os.environ, DECKLENS_STACK_CNN="1"), self.assertLogs(
                "app", level="ERROR"
            ):
                self.assertIs(app.read_print(None, "auto"), result)
