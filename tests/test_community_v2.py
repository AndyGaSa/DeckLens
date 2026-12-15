import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import community_v2 as v2
from quantity import Case


def row(author, panel, card, baseline, count, value=None):
    value = count * 40 if value is None else value
    return Case(author.encode(),hashlib.sha256(panel.encode()).digest(),card,
                baseline,count,bytes([value]) * 20)


class CommunityQuantityV2Test(unittest.TestCase):
    def test_duplicates_and_conflicts_are_deterministic(self):
        a=row("A","photo","A001",2,3)
        b=row("B","photo","A001",2,3)
        c=row("B","photo","A001",2,2)
        clean, groups, conflicts=v2.assemble([a,b,a])
        self.assertEqual(len(clean),1)
        self.assertEqual(conflicts,0)
        clean, _, conflicts=v2.assemble([a,b,c])
        self.assertEqual((clean,conflicts),([],1))
        self.assertEqual(v2.digest_rows([a,b,a]), v2.digest_rows([b,a]))

    def test_train_and_holdout_disjoint(self):
        rows=[row(f"a{i}",f"p{i}",f"code-{i}",2,3) for i in range(40)]
        picked,groups,_=v2.assemble(rows)
        train,val=v2.partition(picked,groups)
        self.assertTrue(train and val)
        for key in ("author","source","code"):
            self.assertFalse({getattr(r,key) for r in train} & {getattr(r,key) for r in val})

    def test_regression_and_abstention_are_not_promoted_as_success(self):
        class Fake:
            def __init__(self, value): self.value=value
            def predict(self, _): return self.value
        good=row("A","P1","A001",2,2)
        bad=row("B","P2","A002",2,3)
        self.assertEqual(v2.evaluate(None,Fake(None),[good,bad])["before_errors"],1)
        r=v2.evaluate(None,Fake(3),[good,bad])
        self.assertEqual((r["before_errors"],r["after_errors"],r["improved_photos"],r["regressed_photos"]),(1,1,1,1))

    def test_model_invalidates_on_consent_deletion_and_purge(self):
        cases=[row(f"A{i}",f"P{i}",f"C{i}",2,3) for i in range(5)]
        with (
            tempfile.TemporaryDirectory() as d,
            patch.object(v2,"ROOT",Path(d)),
            patch.dict("os.environ",{"DECKLENS_COMMUNITY_V2":"1"}),
        ):
            v2.write("current.json",{
                "schema":v2.SCHEMA, "dataset":v2.digest_rows(cases),
                "classes":[2,3], "centroids":[[.3]*20,[.6]*20], "version":"demo",
            })
            m=v2.load_active(cases)
            self.assertIsNotNone(m)
            self.assertIsNone(v2.load_active(cases[:-1]))
            self.assertEqual(v2.rollback(lambda: cases),"legacy")
            self.assertIsNone(v2.load_active(cases))
            v2.write("evaluation.json",{"checked_at":1})
            v2.forget()
            self.assertFalse((v2.ROOT/"evaluation.json").exists())

    def test_too_few_labelled_examples_do_not_enable_a_model(self):
        r,model=v2.report_for([row("A","P1","A001",2,3)])
        self.assertFalse(r["promotable"])
        self.assertIsNone(model)
