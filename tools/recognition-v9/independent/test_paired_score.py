import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from paired_score import delta, quantile95, stats


class PairedScoreTest(unittest.TestCase):
    def test_metrics_distinguish_omissions_extras_and_quantity(self):
        want = {"one": 1, "two": 2, "three": 3}
        got = {"one": 2, "three": 3, "four": 1}
        self.assertEqual(stats(got, want), {"exact": 0, "scanner_errors": 0, "omissions": 1,
                                             "extras": 1, "quantities": 1, "count_abs_error": 4})
        self.assertEqual(stats(want, want)["exact"], 1)
        self.assertEqual(stats(None, want)["scanner_errors"], 1)

    def test_regression_detected_even_when_another_code_improves(self):
        self.assertEqual(delta({"improves": 1, "worsens": 2, "unchanged_error": 1},
                               {"improves": 2, "worsens": 1, "unchanged_error": 3},
                               {"improves": 2, "worsens": 2, "unchanged_error": 2}),
                         {"improves": (1, 2, 2), "worsens": (2, 1, 2)})
        self.assertEqual(quantile95(list(range(1,43))), 40)
        self.assertEqual(quantile95([1,2]), 2)

    def test_tampering_aborts_before_opening_labels(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=Path(tmp)
            for name in ("seal", "freeze", "v8-base", "v8-digital", "v9-combined"):
                (d/name).write_text("{}")
            (d/"seal").write_text(json.dumps({"freeze_sha256": "bad"}))
            argv=[sys.executable,str(Path(__file__).with_name("paired_score.py"))]
            for name in ("seal", "freeze", "v8-base", "v8-digital", "v9-combined", "labels", "out"):
                argv += ["--"+name, str(d/name)]
            got=subprocess.run(argv,capture_output=True,text=True)
            self.assertNotEqual(got.returncode,0)
            self.assertIn("Configuration commitment mismatch",got.stderr)
            self.assertNotIn("FileNotFoundError",got.stderr)


if __name__=="__main__":
    unittest.main()
