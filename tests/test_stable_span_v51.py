"""Numerical fixture: retry narrow failed models without replacing accepted fits."""
import os
import unittest
from unittest.mock import patch, Mock

import numpy as np

import geometry


class SpanRetryTest(unittest.TestCase):
    def locate(self, *, enabled, reverse):
        old_sort = np.argsort
        calls = 0

        def sort(values, *args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 1 and reverse:
                return np.arange(len(values))[::-1]
            return old_sort(values, *args, **kwargs)

        src = np.float32([[90, 20], [130, 20], [0, 20], [10, 20], [20, 20], [30, 20]])
        points = src + [20, 20]
        desc = np.zeros((len(src), 128), np.float32)
        dist = np.tile([0.01, 2, 2, 2], (len(src), 1))
        idx = np.c_[np.arange(len(src)), np.zeros((len(src), 3), dtype=int)]
        index = Mock()
        index.search.return_value = (dist, idx)
        data = {"points": src, "keys": np.array(["TEST-001"]),
                "owners": np.zeros(len(src), dtype=int)}

        def fit(a, b, **kwargs):
            mask = np.ones((len(a), 1), dtype=np.uint8)
            if a[0, 0] == 30:  # fit all four close points, not the wide support
                mask[4:] = 0
            return np.float32([[.35, 0, 20], [0, .35, 20]]), mask

        with patch.dict(os.environ, {"DECKLENS_STABLE_SPAN_RETRY_V51": str(int(enabled))}), \
                patch.object(geometry, "library", return_value=(data, index)), \
                patch.object(geometry, "extract", return_value=(points, desc)), \
                patch.object(geometry.np, "argsort", side_effect=sort), \
                patch.object(geometry.cv, "estimateAffinePartial2D", side_effect=fit) as fit_mock:
            result = geometry.locate(np.zeros((800, 800, 3), dtype=np.uint8))
        return result, fit_mock.call_count

    def test_flag_off_skips_retry(self):
        found, fits = self.locate(enabled=False, reverse=True)
        self.assertEqual((len(found), fits), (0, 1))

    def test_flag_on_restores_wide_support(self):
        found, fits = self.locate(enabled=True, reverse=True)
        self.assertEqual((len(found), fits), (1, 2))
        self.assertEqual(found[0][:2], (6, "TEST-001"))

    def test_valid_fit_uses_only_one_call(self):
        found, fits = self.locate(enabled=True, reverse=False)
        self.assertEqual((len(found), fits), (1, 1))


if __name__ == "__main__":
    unittest.main()
