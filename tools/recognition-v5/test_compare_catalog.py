import copy
import unittest

from compare_catalog import INDEX_FILES, compare, compare_inputs


def traces():
    locked = {"manifest_sha256": "abc", "images": {"photo": "sha"}, "missing_images": [],
              "assets": dict.fromkeys(INDEX_FILES | {"model.onnx", "cards/base.jpg"}, "old")}
    rows = [{"id": f"original-id-{i}", "split": "development", "image": "photo",
             "expected": {"A": 1}, "detected": {"A": 1}, "status": "scanned",
             "mode": "physical", "rotation": 0, "seconds": 2, "differences": {},
             "per_code": [{"expected_quantity": 1, "detected_quantity": 1,
                           "detected_code": "A", "regions": []}]}
            for i in range(34)]
    a = {"lock": locked, "opencv": "v", "numpy": "v", "measurements": {}, "results": rows}
    b = copy.deepcopy(a)
    b["lock"]["assets"]["cards/candidate.jpg"] = "new_art"
    b["lock"]["assets"]["index.npz"] = "new_index"
    return a, b


class CatalogComparisonTest(unittest.TestCase):
    def test_refuses_changes_to_existing_assets_and_photo_lock(self):
        a, b = traces()
        compare_inputs(a, b, ["cards/candidate.jpg"])
        b["lock"]["assets"]["cards/base.jpg"] = "changed"
        with self.assertRaisesRegex(ValueError, "Existing art"):
            compare_inputs(a, b, ["cards/candidate.jpg"])
        b["lock"]["images"]["photo"] = "other"
        with self.assertRaisesRegex(ValueError, "non-catalog"):
            compare_inputs(a, b, ["cards/candidate.jpg"])

    def test_compares_by_code_and_does_not_export_source_id(self):
        a, b = traces()
        b["results"][0]["detected"]["A"] = 2
        b["results"][0]["differences"]["A"] = [2, 1]
        b["results"][0]["per_code"][0]["detected_quantity"] = 2
        report, rows, changes = compare(a, b, ["cards/candidate.jpg"])
        self.assertEqual(report["exact_lost"], 1)
        self.assertEqual(report["results"]["all"]["candidate"]["quantity"], 1)
        self.assertEqual(changes[0]["direction"], "regressed")
        self.assertEqual(changes[0]["case"], "case-01")
        self.assertNotIn("original-id", repr((report, rows, changes)))


if __name__ == "__main__":
    unittest.main()
