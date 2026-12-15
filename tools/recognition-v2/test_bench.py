"""Standard-library tests for the benchmark's reproducibility gates."""
import copy
from pathlib import Path
import tempfile
import unittest

from bench import ASSETS, compare_pair, describe_settings, lock_inputs, score, validate_manifest, verify_inputs, write
from bench_manifest import post_ids


def row(pid,player,split="development",**extra):
    return {"id":pid,"url":f"https://x.com/player/status/{pid}","image":pid+"-0.jpg",
            "expected":{"OP11-041":1,"OP16-042":50},"split":split,
            "player":player,"licence":"public-post-reference",**extra}


class BenchmarkTest(unittest.TestCase):
    def setUp(self):
        self.one=row("10000000000","Player 1")
        self.two=row("10000000001","Player 2","validation")

    def test_splits_prevent_leakage_by_player_variant_or_bytes(self):
        validate_manifest([self.one,self.two])
        for a,b,hashes in (
            (self.one,dict(self.two,player="player1"),None),
            (dict(self.one,variant_groups=["Build"]),dict(self.two,variant_groups=["build"]),None),
            (self.one,self.two,{self.one["image"]:"abc",self.two["image"]:"abc"}),
            (self.one,dict(self.two,exposed=True),None),
        ):
            with self.assertRaises(ValueError):
                validate_manifest([a,b],hashes)

    def test_rejects_nonpublic_location(self):
        with self.assertRaises(ValueError):
            validate_manifest([dict(self.one,url="https://example.com/image.jpg")])
        with self.assertRaises(ValueError):
            validate_manifest([dict(self.one,image="../10000000000-0.jpg")])

    def test_complete_asset_lock_and_no_silent_missing(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)
            for x in ASSETS:
                (p/x).write_text(x)
            (p/"cards").mkdir()
            (p/"cards/one.jpg").write_text("v1")
            manifest=p/"manifest.json"
            write(manifest,[self.one])
            with self.assertRaisesRegex(ValueError,"missing public photos"):
                lock_inputs(manifest,p,p)
            (p/self.one["image"]).write_text("photo")
            lock=lock_inputs(manifest,p,p)
            verify_inputs(lock,manifest,p,p)
            (p/"cards/one.jpg").write_text("v2")
            with self.assertRaisesRegex(ValueError,"hashes differ"):
                verify_inputs(lock,manifest,p,p)

    def test_confusion_highlights_missing_extra_and_count_errors(self):
        rows=[{"id":"a","split":"test","status":"scanned",
               "differences":{"A":[2,0],"B":[0,3],"C":[4,2]},
               "per_code":[{"detected_quantity":q,"expected_quantity":n} for q,n in [(2,0),(0,3),(4,2)]]},
              {"id":"b","split":"test","status":"missing_frozen_image"}]
        doc={"opencv":"x","numpy":"x","lock":{"a":"x"},"results":rows,"measurements":{}}
        result=score(doc)["test"]
        self.assertEqual(result["status"],{"scanned":1,"missing_frozen_image":1})
        self.assertEqual(result["error_categories"],{"missing_code":1,"extra_code":1,"wrong_quantity":1})
        self.assertEqual(result["quantity_confusion"],{"0,2":1,"2,4":1,"3,0":1})
        self.assertEqual(compare_pair(doc,copy.deepcopy(doc))["changes"],[])
        with self.assertRaises(ValueError):
            compare_pair(doc,dict(doc,lock={"a":"y"}))

    def test_quantity_weights_fingerprinted_without_absolute_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"weights.npz"
            config={"DECKLENS_COUNT_V2_WEIGHTS":str(p)}
            with self.assertRaises(ValueError):
                describe_settings(config)
            p.write_bytes(b"fixture")
            sig=describe_settings(config)["DECKLENS_COUNT_V2_WEIGHTS"]
            self.assertEqual(sig["filename"],"weights.npz")
            self.assertEqual(sig["size_bytes"],7)
            self.assertNotIn(tmp,str(sig))
            p.write_bytes(b"different")
            self.assertNotEqual(sig,describe_settings(config)["DECKLENS_COUNT_V2_WEIGHTS"])

    def test_archived_qa_link_count(self):
        qa=Path(__file__).resolve().parents[1]/"launch-qa"/"links.txt"
        self.assertEqual(len(post_ids(qa)),147)


if __name__=="__main__":
    unittest.main()
