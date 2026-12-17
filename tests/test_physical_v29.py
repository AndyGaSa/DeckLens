import subprocess
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

import app
import idle_training
import regional
import stack_geometry


class PhysicalV29Tests(unittest.TestCase):
    def setUp(self):
        self.gray = np.zeros((300, 300), dtype=np.uint8)
        self.quad = np.float32([[30, 30], [130, 30], [130, 170], [30, 170]])

    def test_strong_reference_requires_agreeing_offsets(self):
        strong = [(30, 0.96, 0.95, 0), (60, 0.96, 0.95, 0)]
        with patch.object(stack_geometry, "bounded_end", return_value=False):
            self.assertTrue(stack_geometry.verified_decrease(self.gray, self.quad, [None], strong, strong))
            self.assertFalse(stack_geometry.verified_decrease(self.gray, self.quad, [None], strong, [(30, 0.99, 0.99, 0), (75, 0.99, 0.99, 0)]))
            self.assertFalse(stack_geometry.verified_decrease(self.gray, self.quad, [None], strong, strong[:1]))

    def test_boundary_alone_does_not_reduce(self):
        strong = [(40, 0.96, 0.93, 0)]
        with patch.object(stack_geometry, "bounded_end", return_value=True):
            for evidence, expected in ((None, False), ((2, 0.96, 0.86, 40), True), ((3, 0.96, 0.86, 40), False)):
                with patch("print_runs.evidence", return_value=evidence):
                    self.assertEqual(stack_geometry.verified_decrease(self.gray, self.quad, [None], strong, []), expected)

    def test_regional_count_needs_three_agreeing_reads(self):
        hit = (2, 0.98, 0.92, 40)
        with patch.dict("os.environ", {"DECKLENS_PHYSICAL_V29": "1"}):
            with patch("print_runs.evidence", side_effect=[hit, hit, hit]):
                self.assertEqual(regional.verified_count(self.gray, self.quad, 3), 2)
            with patch("print_runs.evidence", side_effect=[hit, None, hit]):
                self.assertEqual(regional.verified_count(self.gray, self.quad, 3), 3)
        with patch.dict("os.environ", {"DECKLENS_PHYSICAL_V29": "0"}):
            with patch("print_runs.evidence") as evidence:
                self.assertEqual(regional.verified_count(self.gray, self.quad, 3), 3)
                evidence.assert_not_called()

    def test_fallback_is_bounded_and_reversible(self):
        key = regional.PRINTS[0]
        with TemporaryDirectory() as folder, patch.object(regional, "ROOT", Path(folder) / "primary"), patch.object(regional, "MIRROR", Path(folder) / "mirror"), patch.object(regional, "PRINTS", (key,)):
            with patch.dict("os.environ", {"DECKLENS_PHYSICAL_V29": "1"}), patch.object(regional, "fetch_reference", side_effect=[subprocess.CalledProcessError(1, "curl"), True]) as fetch:
                regional.populate()
                first, second = fetch.call_args_list
                self.assertTrue(first.args[0].startswith("https://www.onepiece-cardgame.com/"))
                self.assertEqual(second.args[0], f"https://one-piece.cards/img/{key}")
                self.assertEqual(second.args[1], regional.MIRROR / f"{key}.png")
                self.assertEqual(regional.path_for(key), second.args[1])
            with patch.dict("os.environ", {"DECKLENS_PHYSICAL_V29": "0"}):
                self.assertEqual(regional.path_for(key), regional.ROOT / f"{key}.png")

    def test_catalog_status_reports_reference_availability(self):
        with patch.object(regional, "signature", return_value=(("A", "present"), ("B", ""))), patch.dict("os.environ", {"DECKLENS_PHYSICAL_V29": "1"}):
            status = app.catalog_status()
            self.assertEqual(status["regionalTemplates"], 1)
            self.assertTrue(status["physicalV29"])

    def test_template_arrival_invalidates_public_cache_and_quality_version(self):
        self.addCleanup(app._public_scan.cache_clear)
        with TemporaryDirectory() as folder, patch("app.cv.imread", return_value=object()), patch("app.read_print", return_value={"items": []}) as reader:
            path = Path(folder) / "photo.jpg"
            path.write_bytes(b"first")
            with patch.object(regional, "signature", return_value=(("A", ""),)):
                app.scan_public_photo(path)
                version = idle_training.scanner_version()
            with patch.object(regional, "signature", return_value=(("A", "present"),)):
                app.scan_public_photo(path)
                app.scan_public_photo(path)
                self.assertNotEqual(version, idle_training.scanner_version())
            self.assertEqual(reader.call_count, 2)


if __name__ == "__main__":
    unittest.main()
