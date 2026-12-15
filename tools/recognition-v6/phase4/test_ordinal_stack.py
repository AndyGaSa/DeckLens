import numpy as np
import unittest

from ordinal_stack import admit, evaluate, fit, probabilities, pair_legacy, region_hash


def record(**change):
    return dict(dict(partition="development",id="annotation",photo_group="photo",
            player_group="player",variant_group="variant",consent_ref="receipt",sha256="b"*64,
            origin="real",checked_visual=True,ambiguity="none",stack_kind="physical",copies=3,
            quad=[[.1,.1],[.3,.1],[.3,.4],[.1,.4]]),**change)


def ledger():
    return {"receipt":dict(scope="decklens-local-training",authority_confirmed=True,
                           provenance_ref="private-proof",sha256="b"*64)}


class OrdinalTests(unittest.TestCase):
    def test_public_verified_not_eligible_without_independent_permission(self):
        self.assertEqual(admit([record()],{},set(),"development")[0],[])
        self.assertEqual(admit([record(origin="synthetic")],ledger(),set(),"development")[0],[])
        self.assertEqual(admit([record(checked_visual=False)],ledger(),set(),"development")[0],[])
        self.assertEqual(admit([record()],ledger(),{"receipt"},"development")[0],[])
        self.assertEqual(admit([record()],ledger(),set(),"development")[0],[record()])

    def test_split_and_reserved_bodies(self):
        reserve=record(id="other",partition="reserved",copies="must-not-parse",sha256="c"*64)
        with self.assertRaisesRegex(ValueError,"cross-partition"):
            admit([record(),reserve],ledger(),set(),"development")
        reserve.update(photo_group="other",player_group="other",variant_group="other")
        self.assertEqual(len(admit([record(),reserve],ledger(),set(),"development")[0]),1)
        with self.assertRaisesRegex(ValueError,"reserved"):
            admit([],{},set(),"reserved")

    def test_ordered_probabilities_and_abstention(self):
        data=np.repeat(np.arange(4),10).astype(float)[:,None]
        fitted=fit(data,np.repeat(np.arange(1,5),10))
        predicted=probabilities(data,fitted)
        self.assertTrue(np.all(predicted>=0))
        self.assertTrue(np.allclose(predicted.sum(1),1))
        self.assertTrue(np.all(np.diff(np.array(fitted["cuts"]))>0))
        p=np.array([[.02,.02,.94,.02],[.26,.24,.25,.25],[.02,.02,.02,.94]])
        report=evaluate(p,np.array([3,3,2]),np.array([2,3,2]))
        self.assertEqual((report["improved"],report["regressed"],report["abstentions"]),(1,1,1))


    def test_baseline_requires_identical_region(self):
        r=record()
        self.assertEqual(pair_legacy([r], {}), [])
        with self.assertRaisesRegex(ValueError,"digest mismatch"):
            pair_legacy([r], {"annotation":{"qty":2,"region_sha256":"a"*64}})
        self.assertEqual(pair_legacy([r], {"annotation":{"qty":2,"region_sha256":region_hash(r)}}),[(r,2)])
