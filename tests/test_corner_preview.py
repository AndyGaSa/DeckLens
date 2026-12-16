import copy
import io
import unittest
from unittest.mock import patch

from fastapi import UploadFile
from PIL import Image

import app


class Preview(unittest.TestCase):
    def run_scan(self, mode, n=7, fail=False):
        data = io.BytesIO()
        Image.new("RGB", (300, 400)).save(data, "JPEG")
        data.seek(0)
        source = {
            "mode": "photo" if mode == "photo" else "digital",
            "rotation": 0,
            "items": [
                {"id": f"OP01-{k:03}", "qty": 1, "excluded": False} for k in range(n)
            ],
        }

        def suggest(image, scan, cards):
            scan["items"][0].update(qty=3, cornerEvidence=True)
            if fail:
                raise RuntimeError("unavailable")
            scan["items"].append(
                {"id": "EB01-003", "qty": 2, "excluded": False, "cornerEvidence": True}
            )
            return scan

        with (
            patch("app.v.analyze", return_value=copy.deepcopy(source)),
            patch("app.v.catalog", return_value={}),
            patch("digital_corner.apply", side_effect=suggest) as run,
            patch("app.learning.describe", side_effect=lambda im, s: s),
        ):
            result = app._scan_upload(UploadFile(data), mode)
            return result, source, run.called

    def test_preview_keeps_originals(self):
        for mode in ("auto", "digital"):
            result, original, called = self.run_scan(mode)
            self.assertTrue(called)
            self.assertEqual(original["items"], result["items"])
            self.assertEqual([x["index"] for x in result["cornerChanges"]], [0, 7])

    def test_explicit_rescan(self):
        result, _, _ = self.run_scan("corner")
        self.assertEqual(result["cornerReview"], 2)
        self.assertEqual(result["items"][0]["qty"], 3)
        self.assertNotIn("cornerChanges", result)

    def test_no_extra_work(self):
        for mode, size in [("photo", 10), ("auto", 5)]:
            result, original, called = self.run_scan(mode, size)
            self.assertFalse(called)
            self.assertEqual(result, original)

    def test_optional_failure(self):
        with self.assertLogs("app", level="WARNING"):
            result, original, _ = self.run_scan("auto", fail=True)
        self.assertEqual(original, result)
