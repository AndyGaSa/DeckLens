import json
from pathlib import Path
import tempfile
import unittest

from fetch_public_photos import fetch


class PublicFetchTest(unittest.TestCase):
    def test_selects_manifest_images_and_never_copies_post_metadata(self):
        pid = "123456789012"
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            manifest = root / "manifest.json"
            manifest.write_text(json.dumps([{
                "id": pid, "url": f"https://x.com/author/status/{pid}",
                "image": f"{pid}-1.jpg", "split": "test", "player": "author",
                "licence": "public-post-reference", "expected": {"OP01-001": 51},
            }]))
            state = {}
            def get_post(_):
                for i in [0, 1]:
                    (state["directory"] / f"{pid}-{i}.jpg").write_bytes(b"fixture")
                (state["directory"] / f"{pid}.json").write_text("metadata")
                return {"photos": [{"file": f"{pid}-{i}.jpg"} for i in [0, 1]]}
            out = root / "public"
            self.assertEqual(fetch(manifest, out, get_post,
                                   lambda p: state.update(directory=p)),
                             {"photos": 1, "missing": []})
            self.assertEqual([x.name for x in out.iterdir()], [f"{pid}-1.jpg"])
