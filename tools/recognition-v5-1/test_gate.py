from copy import deepcopy
import unittest
from gate import score


def example():
    runs={"lock":{"assets":{},"manifest_sha256":"a","images":{},"missing_images":[]},
          "numpy":"a","opencv":"b","results":[]}
    additions=[f"cards/a{i}.jpg" for i in range(4)]
    for i in range(1,35):
        split="development" if i<=31 else "validation" if i==32 else "test"
        expected={"TARGET":2,"KEEP":2}
        detected=expected.copy()
        if i<=4:detected.pop("TARGET")
        if i in (5,6,7):detected["TARGET"]=1
        runs["results"].append({"id":str(i),"image":str(i),"split":split,"status":"scanned",
                                "expected":expected,"detected":detected})
    corrected=deepcopy(runs)
    corrected["lock"]["assets"].update({x:"v" for x in additions})
    changes=[]
    for i in range(7):
        row=corrected["results"][i]; counts=row["detected"]
        changes.append(dict(case=f"case-{i+1:02}",code="TARGET",expected=2,baseline=counts.get("TARGET",0),
                            candidate=2,baseline_result="missing" if i<4 else "quantity",candidate_result="correct"))
        counts["TARGET"]=2
    return runs,corrected,changes,additions


class Gate(unittest.TestCase):
    def test_abs_per_code_regression(self):
        base,corrected,changes,additions=example()
        candidate=deepcopy(corrected)
        candidate["results"][0]["detected"]["KEEP"]=1
        report,_,_=score(base,corrected,candidate,changes,additions)
        self.assertFalse(report["eligible_to_propose_independent_evaluation"])
        self.assertTrue(report["gates"]["retains_four_recoveries"])
        self.assertEqual(report["code_regressions"],1)

    def test_base_preserving_sidecar(self):
        base,corrected,changes,additions=example()
        candidate=deepcopy(corrected);candidate["lock"]=base["lock"]
        report,_,_=score(base,corrected,candidate,changes,additions,sidecar="verified")
        self.assertTrue(report["eligible_to_propose_independent_evaluation"])
        with self.assertRaisesRegex(ValueError,"unchanged V4"):
            score(base,corrected,corrected,changes,additions,sidecar="bad")

    def test_aggregate_equal_does_not_allow_missed_recovery(self):
        base,corrected,changes,additions=example()
        candidate=deepcopy(corrected)
        candidate["results"][0]["detected"].pop("TARGET")
        self.assertFalse(score(base,corrected,candidate,changes,additions)[0]["gates"]["retains_four_recoveries"])
