from argparse import Namespace
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
import json

import numpy as np

from count_models import eligible, summary, score, pick, region_hash, run_train, verified_input, sha, require_balanced_training


def row(**overrides):
    record=dict(partition="development",id="annotation",photo_group="photo",
                player_group="player",variant_group="variant",consent_ref="receipt",sha256="b"*64,
                event_group="event",deck_group="deck",origin="real",checked_visual=True,
                ambiguity="none",stack_kind="physical",copies=3,layout="horizontal",card_code="OP01-001",
                reviewer_ref="reviewer",review_evidence_ref="private-review",
                quad=[[.1,.1],[.3,.1],[.3,.4],[.1,.4]])
    return record|overrides


def permission():
    return {"receipt":dict(scope="decklens-local-training",authority_confirmed=True,
                           provenance_ref="private-proof",sha256="b"*64,opt_in=True,active=True)}


class Comparisons(unittest.TestCase):
    def test_denies_public_and_non_human_examples(self):
        for r,consent in ((row(),{}),(row(origin="synthetic"),permission()),
                          (row(checked_visual=False),permission()),(row(copies=5),permission())):
            self.assertEqual(eligible([r],consent,set(),"development")[0],[])
        self.assertEqual(eligible([row()],permission(),{"event"},"development")[0],[])
        self.assertEqual(len(eligible([row()],permission(),set(),"development")[0]),1)

    def test_current_consent_and_phase3_bound_handoff(self):
        grant=permission()
        grant["receipt"]["active"]=False
        self.assertEqual(eligible([row(layout="stack")],grant,set(),"development")[0],[])
        self.assertEqual(len(eligible([row(layout="stack")],permission(),set(),"development")[0]),1)
        with TemporaryDirectory() as td:
            p=Path(td)
            files={name:p/name for name in ("annotations","consents","withdrawals")}
            for name,data in (("annotations",[]),("consents",{}),("withdrawals",[])):
                files[name].write_text(json.dumps(data))
            proof={"schema":"v8-admission-handoff-1","eligible":0,
                   "sha256":{k:sha(v) for k,v in files.items()}}
            receipt=p/"handoff"
            receipt.write_text(json.dumps(proof))
            args=Namespace(**files,admission_receipt=receipt)
            self.assertEqual(verified_input(args),[])
            files["withdrawals"].write_text('["revoked"]')
            with self.assertRaisesRegex(ValueError,"admission"):
                verified_input(args)

    def test_full_balanced_gate_requires_each_quantity(self):
        def samples(n):
            return [dict(copies=k) for k in range(1,5) for _ in range(n)]
        self.assertIsNone(require_balanced_training(samples(100),samples(25)))
        with self.assertRaisesRegex(ValueError,"insufficient authorized balance"):
            require_balanced_training(samples(100),samples(25)[:-1])

    def test_never_trains_without_groups(self):
        rows=[row()]
        with self.assertRaisesRegex(ValueError,"insufficient authorized"):
            run_train(Namespace(models="must-not-write"),rows,summary(rows,{}))

    def test_leakage_and_heldback_contents_not_consumed(self):
        other=row(id="another",partition="reserved",copies="not parsed")
        with self.assertRaisesRegex(ValueError,"crosses partitions"):
            eligible([row(),other],permission(),set(),"development")
        other.update(event_group="other",deck_group="other",player_group="other",
                     photo_group="other",variant_group="other",sha256="a"*64)
        self.assertEqual(len(eligible([row(),other],permission(),set(),"development")[0]),1)

    def test_same_region_and_exact_deck_scoring(self):
        r=row()
        legacy=dict(engine_sha256="b"*64,index_sha256="a"*64,
                    regions={"annotation":dict(qty=2,card_code=r["card_code"],region_sha256=region_hash(r))})
        only_regions=score([r],legacy,{"annotation":3},[1.,2.,3.])
        self.assertEqual(only_regions["full_decks"],0)
        self.assertEqual(only_regions["improved"],1)
        self.assertEqual(only_regions["shadow_confusion"][2][2],1)
        legacy["decks"]={"deck":dict(reference_is_complete=True,paired_ids=["annotation"],
              baseline_counts={"OP01-001":2,"OP01-002":47},expected_counts={"OP01-001":3,"OP01-002":47})}
        full=score([r],legacy,{"annotation":3},[])
        self.assertEqual(full["baseline_exact_decks"],0)
        self.assertEqual(full["shadow_exact_decks"],1)
        abstained=score([r],legacy,{"annotation":None},[])
        self.assertEqual(abstained["abstentions"],1)
        self.assertEqual(abstained["shadow_exact_decks"],0)
        legacy["regions"]["annotation"]["region_sha256"]="a"*64
        with self.assertRaisesRegex(ValueError,"region digest"):
            score([r],legacy,{},[])
        self.assertIsNone(pick(np.array([.25,.25,.25,.25])))
        self.assertEqual(pick(np.array([.07,.05,.80,.08])),3)
