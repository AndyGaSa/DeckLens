"""Partial references must never masquerade as full deck truth."""
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "partial_replay", ROOT / "tools/qa-cases/partial_replay.py")
PARTIAL = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PARTIAL)


class PartialReferenceTests(unittest.TestCase):
    def test_only_visible_shortfalls_are_scored(self):
        actual = {"known": 2, "other": 4, "over": 5}
        result = PARTIAL.measure_visible(actual, {"known": 4, "missing": 1, "over": 4})
        self.assertEqual(result["known_visible_shortfall"], 3)
        self.assertEqual(result["missing_known_codes"], ["missing"])
        self.assertEqual(result["unlabeled_predictions"], {"other": 4})
        self.assertNotIn("exact", result)
        self.assertNotIn("extra", result)

    def test_hanpen_bank_keeps_predictions_separate(self):
        path = ROOT / "tools/qa-cases/hanpen17-partial.json"
        records = json.loads(path.read_text())
        self.assertEqual(len(records), 3)
        self.assertEqual(len({record["sha256"] for record in records}), 3)
        for record in records:
            self.assertNotIn("truth", record)
            replay = PARTIAL.measure_visible(record["observed_production"]["reported_counts"],
                                             record["visible_counts"])
            self.assertEqual(replay["known_visible_shortfall"],
                             record["observed_production"]["known_visible_shortfall"])
        self.assertEqual(sum(records[0]["visible_counts"].values()), 47)
        self.assertEqual(sum(r["observed_production"]["selected_as_primary"] for r in records), 1)
