import os
import unittest
from unittest.mock import patch

import cv2 as cv
import numpy as np

from physical_count_v4 import apply_physical, group_signal, normalize, periodic_peaks, vote


def sample(quantity, offsets):
    return {"quantity":quantity,"offsets":offsets,"quality":.95}


class PhysicalTests(unittest.TestCase):
    def setUp(self):
        self.items=[{"id":"OP01-044","qty":2,"quad":[[.2,.2],[.4,.2],[.4,.6],[.2,.6]],"matches":9}]
        self.doc={"mode":"photo","rotation":0,"items":self.items}
        self.frame=np.zeros((600,850,3),np.uint8)
        self.catalog={"OP01-044":{"kind":"Character"}}

    def test_normalization_and_invalid_boundaries(self):
        gray=cv.cvtColor(self.frame,cv.COLOR_BGR2GRAY)
        q=np.float32(self.items[0]["quad"])*np.float32([850,600])
        self.assertIsNotNone(normalize(gray,q))
        self.assertIsNone(normalize(gray,q-500))

    def test_periodic_run_and_nonphysical_overrun(self):
        curve=[0.]*113
        for offset in (17,34,51):
            curve[offset]=.93
        self.assertEqual(periodic_peaks(curve,.85)["quantity"],4)
        curve[68]=.93
        self.assertIsNone(periodic_peaks(curve,.85))

    def test_e_separated_vs_duplicate(self):
        q=self.items[0]
        self.assertEqual(group_signal([q,q],np.float32([850,600]))["gate"],"possible_duplicate")
        shifted={**q,"quad":[[x+.3,y] for x,y in q["quad"]]}
        self.assertEqual(group_signal([q,shifted],np.float32([850,600]))["gate"],"separated_regions")

    def test_e_geometric_matching_is_one_to_one(self):
        q={**self.items[0],"key":"OP01-044"}
        size=np.float32([850,600])
        pair=group_signal([q,q],size)
        self.assertEqual(pair["deduplicated_group_total"],2)
        self.assertEqual(pair["duplicate_pairs"],[{"keep":0,"drop":1}])
        self.assertIsNone(group_signal([q,q,q],size)["deduplicated_group_total"])
        other={**q,"qty":3}
        self.assertIsNone(group_signal([q,other],size)["deduplicated_group_total"])

    def test_fusion_agreement_and_ablation(self):
        d={"left":{"B":sample(3,[17,35]),"C":sample(3,[19,36]),"D":None}}
        self.assertEqual(vote(d),("left",3))
        self.assertIsNone(vote(d,"CDE"))
        self.assertIsNone(vote({**d,"right":d["left"]}))
        d["left"]["D"]=sample(4,[16,32,49])
        self.assertIsNone(vote(d))

    def test_default_no_fields_and_shadow_preserves_quantity(self):
        with patch.dict(os.environ,{},clear=True):
            self.assertIs(apply_physical(self.frame,self.doc,self.catalog),self.doc)
        self.assertNotIn("physicalV4",self.items[0])
        d={"left":{"B":sample(3,[17,35]),"C":sample(3,[19,36])}}
        with patch("physical_count_v4.stack_signals",return_value=d):
            apply_physical(self.frame,self.doc,self.catalog,mode="shadow")
            self.assertEqual(self.items[0]["qty"],2)
            apply_physical(self.frame,self.doc,self.catalog,mode="fuse",signals="BC")
            self.assertEqual(self.items[0]["qty"],2)
            apply_physical(self.frame,self.doc,self.catalog,mode="fuse",signals="ABCE")
            self.assertEqual(self.items[0]["qty"],3)

    def test_repeated_physical_edges_and_print_strips_agree(self):
        from physical_count_v4 import H, W, M, stack_signals
        rng=np.random.default_rng(42)
        tile=np.full((H+2*M,W+2*M),140,np.uint8)
        pattern=rng.integers(30,220,(H,14),dtype=np.uint8)
        for offset in (0,-21,-42):
            tile[M:M+H,M+offset:M+offset+14]=pattern
            tile[M:M+H,M+offset-3:M+offset]=250
        valid=np.ones_like(tile)
        self.assertEqual(vote(stack_signals(tile,valid,"BC")),("left",3))
        self.assertIsNone(vote(stack_signals(tile,valid,"B")))

    def test_black_image_has_no_stack_votes(self):
        apply_physical(self.frame,self.doc,self.catalog,mode="shadow")
        self.assertEqual(self.items[0]["physicalV4"]["decision"],"ambiguous_or_insufficient")
