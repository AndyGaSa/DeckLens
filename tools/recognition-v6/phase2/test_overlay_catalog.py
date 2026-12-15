import hashlib
from pathlib import Path
import tempfile
import unittest

from overlay_catalog import validate


class OverlayReceiptTest(unittest.TestCase):
    def setUp(self):
        staging = tempfile.TemporaryDirectory()
        self.addCleanup(staging.cleanup)
        self.folder = Path(staging.name)
        (self.folder / "sample.jpg").write_bytes(b"synthetic asset")
        self.base = {"OP01-001": {"id": "OP01-001"},
                     "OP01-001_p2": {"id": "OP01-001"}}
        self.row = dict(key="OP01-001_p2", code="OP01-001", file="sample.jpg",
                        evidence="catalog_exact_url", sha256=hashlib.sha256(b"synthetic asset").hexdigest())

    def test_recovers_catalog_metadata_key_not_yet_indexed(self):
        out = list(validate([self.row], self.base, self.folder, {"OP01-001"}))
        self.assertEqual(out[0][1].name, "sample.jpg")

    def test_refuses_unverified_candidate_and_index_replacement(self):
        with self.assertRaisesRegex(ValueError, "evidence"):
            list(validate([self.row | {"evidence": "unknown"}], self.base, self.folder, set()))
        with self.assertRaisesRegex(ValueError, "indexed"):
            list(validate([self.row], self.base, self.folder, {"OP01-001_p2"}))

    def test_refuses_changed_asset(self):
        (self.folder / "sample.jpg").write_bytes(b"new")
        with self.assertRaisesRegex(ValueError, "receipt"):
            list(validate([self.row], self.base, self.folder, set()))


if __name__ == "__main__":
    unittest.main()
