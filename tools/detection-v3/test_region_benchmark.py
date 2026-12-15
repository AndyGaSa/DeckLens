import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from region_benchmark import evaluate, iou, read_rows


class RegionTest(unittest.TestCase):
    def test_duplicates_cannot_fake_recall(self):
        q=[[.1,.1],[.3,.1],[.3,.4],[.1,.4]]
        self.assertAlmostEqual(iou(q,q),1,places=6)
        result=evaluate([q],[q,q],.5)
        self.assertEqual((result["true_positive"],result["false_positive"],result["false_negative"]),(1,1,0))

    def test_agent_review_never_enters_human_scope_by_default(self):
        q=[[.1,.1],[.3,.1],[.3,.4],[.1,.4]]
        with TemporaryDirectory() as d:
            f=Path(d)/"labels.jsonl"
            r={"image":"123456789012-0.jpg","sha256":"a"*64,"reviewed_complete":True,
                "regions":[{"quad":q,"visually_verified":False,"agent_reviewed":True}]}
            f.write_text(json.dumps(r)+"\n")
            with self.assertRaisesRegex(ValueError,"no exhaustive"):
                read_rows(f,False)
            self.assertEqual(read_rows(f,True),[r])
