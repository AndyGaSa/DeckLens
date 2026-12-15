import hashlib
from pathlib import Path
import tempfile
import unittest

from evaluate import validate_locks
from extend_index import plan_additions


class CatalogRoundTest(unittest.TestCase):
    def test_only_new_art_and_index_changes_are_allowed(self):
        a={"images":{"a.jpg":"p"},"manifest_sha256":"j","missing_images":[],
           "assets":{"model.onnx":"a","index.npz":"b","cards/OP01-001.jpg":"c"}}
        b=a | {"assets":a["assets"] | {"index.npz":"d","cards/OP01-002.jpg":"e"}}
        self.assertEqual(validate_locks(a,b),["cards/OP01-002.jpg"])
        with self.assertRaisesRegex(ValueError,"baseline asset changed"):
            validate_locks(a,b | {"assets":b["assets"] | {"cards/OP01-001.jpg":"e"}})
        with self.assertRaisesRegex(ValueError,"identical complete"):
            validate_locks(a,b | {"images":{"a.jpg":"z"}})

    def test_rejects_recovered_bytes_that_differ_from_codex(self):
        with tempfile.TemporaryDirectory() as work:
            folder=Path(work)
            (folder/"OP01-002.jpg").write_bytes(b"synthetic test input")
            sha=hashlib.sha256(b"synthetic test input").hexdigest()
            by_code={"OP01-002":{}}
            self.assertEqual(set(plan_additions(set(),folder,{"cards/OP01-002.jpg":sha},by_code)),{"OP01-002"})
            with self.assertRaisesRegex(ValueError,"Codex SHA mismatch"):
                plan_additions(set(),folder,{},by_code)
            with self.assertRaisesRegex(ValueError,"existing key"):
                plan_additions({"OP01-002"},folder,{"cards/OP01-002.jpg":sha},by_code)
