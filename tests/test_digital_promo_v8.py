import copy
import unittest

import numpy as np
from digital_promo_v8 import panel_bounds, infer


def image():
    a=np.full((640,1024,3),(72,45,20),dtype=np.uint8)
    a[84:551,529:985]=[194,225,249]
    return a


def reader(leader):
    def scan(_frame,mode):
        if mode=="photo":
            return {"items":[dict(id="leader-test",matches=15,qty=1)]} if leader else {"items":[]}
        return {"items":[dict(id=f"card-{i}",qty=1) for i in range(10)]}
    return scan


class TestTwoScalePoster(unittest.TestCase):
    def test_requires_layout_and_visible_leader(self):
        im=image(); self.assertIsNotNone(panel_bounds(im))
        self.assertIsNone(panel_bounds(im*0))
        cards={f"card-{i}":{"kind":"Character"} for i in range(10)}
        cards["leader-test"]={"kind":"Leader"}
        no_leader=infer(im,{"items":[]},cards,reader(False))
        self.assertEqual(no_leader["state"],"no_unique_visible_leader")
        self.assertEqual(no_leader["proposed_counts"],{})

    def test_never_mutates_or_contradicts_strong_base(self):
        im=image()
        cards={f"card-{i}":{"kind":"Character"} for i in range(10)}
        cards["leader-test"]={"kind":"Leader"}
        original={"items":[dict(id="strong-conflict",qty=1,matches=28)]}
        save=copy.deepcopy(original)
        self.assertEqual(infer(im,original,cards,reader(True))["state"],"conflicting_strong_base")
        self.assertEqual(original,save)
        out=infer(im,{"items":[]},cards,reader(True))
        self.assertEqual(out["proposed_counts"]["leader-test"],1)
        self.assertEqual(sum(out["proposed_counts"].values()),11)


if __name__=="__main__":
    unittest.main()
