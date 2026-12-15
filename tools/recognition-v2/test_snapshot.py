from pathlib import Path
import json
import tempfile
import unittest

from snapshot_public_qa import snapshot, REQUIRED


class SnapshotTest(unittest.TestCase):
    def test_only_named_public_photos_and_catalogue_assets_are_copied(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)
            source=base/"source"
            for dr in ("posts","cards","regional-v1"):
                (source/dr).mkdir(parents=True)
            for name in (*REQUIRED, "private.sqlite3", "cards/A.jpg","regional-v1/B.png",
                         "posts/123456789012-0.jpg","posts/999999999999-0.jpg"):
                (source/name).write_bytes(b"fixture")
            manifest=base/"manifest.json"
            manifest.write_text(json.dumps([{"id":"test","url":"https://x.com/Example/status/123456789012",
                "image":"123456789012-0.jpg","split":"test","player":"example",
                "licence":"public-post-reference","expected":{"OP01-001":1,"OP01-002":50}}]))
            dest=base/"snap"
            self.assertEqual(snapshot(source,dest,manifest),{"photos":1,"missing":[]})
            self.assertFalse((dest/"private.sqlite3").exists())
            self.assertFalse((dest/"posts/999999999999-0.jpg").exists())
            self.assertTrue((dest/"cards/A.jpg").is_file())
