import json
import tempfile
import unittest
from pathlib import Path

from check_freeze import check_inputs, digest


class FreezeTest(unittest.TestCase):
    def fixture(self, alias_is_holdout=False):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        base = Path(temporary.name)
        cache, photos = base / "cache", base / "photos"
        cache.mkdir()
        photos.mkdir()
        (cache / "index.npz").write_bytes(b"synthetic-index")
        (photos / "ordinary.jpg").write_bytes(b"synthetic-original")
        sha = digest(photos / "ordinary.jpg")
        manifest = base / "manifest.json"
        manifest.write_text(json.dumps([{"image": "ordinary.jpg", "split": "development"}]))
        lock = base / "lock.json"
        lock.write_text(json.dumps({"assets": {"index.npz": digest(cache / "index.npz")},
                                    "images": {"ordinary.jpg": sha}}))
        metadata = base / "tools/detection-v3/reports"
        metadata.mkdir(parents=True)
        (metadata / "holdout-reservation.json").write_text(json.dumps(
            [{"image": "held-out.jpg", "image_sha256": sha if alias_is_holdout else "0" * 64}]
        ))
        freeze = {"manifest_sha256": digest(manifest), "cache_lock_sha256": digest(lock),
                  "splits": {"development": 1}, "photo_count": 1}
        return base, freeze, manifest, lock, cache, photos

    def test_hashes_only_manifest_members(self):
        args = self.fixture()
        # Reservation lists a file absent from disk; preflight must not need its bytes.
        self.assertEqual(check_inputs(*args), (1, 1))
        (args[-1] / "ordinary.jpg").write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "ordinary.jpg"):
            check_inputs(*args)

    def test_holdout_bytes_rejected_under_another_filename(self):
        args = self.fixture(alias_is_holdout=True)
        # Rejection occurs before attempting to open a bench image.
        (args[-1] / "ordinary.jpg").unlink()
        with self.assertRaisesRegex(ValueError, "holdout content exclusion"):
            check_inputs(*args)


if __name__ == "__main__":
    unittest.main()
