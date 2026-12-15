import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest

from PIL import Image

from export_labels import export, prepare, quad


class LabelTests(unittest.TestCase):
    def test_quad_validation(self):
        points = [[0.1, 0.1], [0.8, 0.15], [0.9, 0.75], [0.1, 0.8]]
        self.assertEqual(quad(points), points)
        with self.assertRaises(ValueError):
            quad([points[0], points[2], points[1], points[3]])
        with self.assertRaises(ValueError):
            quad([[float("nan"), 0], *points[1:]])

    def test_export_and_privacy_boundaries(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = []
            consents = {}
            for i, split in enumerate(("train", "val", "test")):
                path = root / "temp.jpg"
                Image.new("RGB", (100, 100), (i*50, 0, 0)).save(path)
                sha = hashlib.sha256(path.read_bytes()).hexdigest()
                path.rename(root / (sha + ".jpg"))
                ref = f"ref-{i}"
                consents[ref] = dict(sha256=sha, scope="decklens-v3-local-training")
                data.append(dict(sha256=sha, player_group=f"p-{i}", photo_group=f"m-{i}",
                    variant_group=f"v-{i}", consent_ref=ref, origin="real", reviewed_complete=True,
                    split=split, regions=[dict(role="main", visibility="partial", layout="stack",
                        visually_verified=True, visible_quantity=2, card_code="OP01-001",
                        quad=[[.1,.1],[.2,.1],[.2,.2],[.1,.2]])]))
            export(prepare(data, consents, {"ref-1"}, root), root / "out")
            out = root / "out"
            self.assertFalse((out / "images").exists())
            train = json.loads((out / "train.coco.json").read_text())
            self.assertEqual(train["annotations"][0]["area"], 100)
            self.assertEqual(train["annotations"][0]["card_code"], "OP01-001")
            self.assertEqual(len(next((out / "labels" / "train").iterdir()).read_text().split()), 9)
            self.assertEqual(json.loads((out / "val.coco.json").read_text())["images"], [])
            self.assertEqual(prepare(data, {}, set(), root), [])
            ambiguous = copy.deepcopy(data[:1])
            ambiguous[0]["regions"].append(dict(ambiguous[0]["regions"][0], visually_verified=False))
            self.assertEqual(prepare(ambiguous, consents, set(), root), [])
            data[1]["variant_group"] = data[0]["variant_group"]
            with self.assertRaisesRegex(ValueError, "cross-split"):
                prepare(data, consents, set(), root)


if __name__ == "__main__":
    unittest.main()
