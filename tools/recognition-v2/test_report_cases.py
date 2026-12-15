import csv
import json
from pathlib import Path
import tempfile
import unittest

from compare_locks import compare
from report_cases import errors, run


class SummaryTest(unittest.TestCase):
    def test_errors_distinguish_missing_extra_quantity(self):
        rows=list(errors({"A":1,"B":2},{"A":3,"C":1}))
        self.assertEqual([x[-1] for x in rows],["quantity","omission","false_positive"])

    def test_shadow_never_modifies_print_and_records_overconfidence(self):
        card={"expected_quantity":2,"detected_quantity":2,"detected_code":"A",
              "regions":[{"quad":[],"quantityV2":{"algorithm_probabilities":
                {"linear":[.96,.04,0,0],"cnn":[.96,.04,0,0]},
                "probabilities":[.96,.04,0,0],"abstained":False}}]}
        r={"id":"i","mode":"photo","status":"scanned","split":"test",
           "expected":{"A":2},"detected":{"A":2},"per_code":[card]}
        with tempfile.TemporaryDirectory() as tmp:
            out=Path(tmp)
            data=run({"results":[r]},{"results":[r]},[{"id":"i","image":"a"}],out,
                     {k:x for m in ("linear","cnn","fusion") for k,x in
                      [(f"{m}_threshold",.9),(f"{m}_margin",.1)]})
            actual={(d["variant"],d["group"]):d for d in data}
            self.assertEqual(actual["print","test"]["exact"],1)
            self.assertEqual(actual["linear_shadow_proxy","test"]["quantity"],1)
            self.assertEqual(r["detected"],{"A":2})
            with (out/"high-confidence-errors.csv").open() as f:
                self.assertEqual(len(list(csv.DictReader(f))),3)
            metrics=json.loads((out/"calibration.json").read_text())
            self.assertTrue(all(d["harmed"]==1 for d in metrics))

    def test_lock_comparison_reports_byte_changes(self):
        a,b={"assets":{"common":"1","diff":"2","left":"3"},"images":{}},{"assets":{"common":"1","diff":"9"},"images":{"new":"a"}}
        c=compare(a,b)
        self.assertEqual(c["assets"]["different_sha256"],{"diff":{"here":"2","there":"9"}})
        self.assertEqual(c["assets"]["only_here"],["left"])
        self.assertEqual(c["images"]["only_there"],["new"])
