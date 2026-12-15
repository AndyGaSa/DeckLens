from copy import deepcopy
import unittest
from unittest.mock import patch

import numpy as np

import quantity_integration_v2 as v2


class CountV2Integration(unittest.TestCase):
    def setUp(self):
        self.im = np.zeros((120,100,3),np.uint8)
        self.row = {"qty":2,"id":"OP01-002",
                    "quad":[[.2,.2],[.6,.2],[.6,.7],[.2,.7]],"excluded":False}
        self.scan = {"mode":"photo","rotation":0,"items":[self.row]}
        self.cards = lambda: {"OP01-002":{"kind":"Character"}}

    def test_flag_disabled_does_not_change_results_or_load_catalog(self):
        with patch.dict("os.environ",{"DECKLENS_COUNT_V2":"off"}):
            self.assertEqual(v2.apply(self.im,self.scan,lambda: self.fail("catalog read")),deepcopy(self.scan))

    def test_shadow_only_reports_and_fusion_cannot_jump_two_copies(self):
        for mode, value, expected in (("shadow",3,2),("fuse",4,2),("fuse",3,3)):
            with self.subTest(mode=mode,value=value):
                scan=deepcopy(self.scan)
                with patch.dict("os.environ",{"DECKLENS_COUNT_V2":mode}), patch(
                    "quantity_model_v2.suggest",return_value={
                    "selected":value,"quantity":value,"probabilities":[.1,.1,.7,.1],"abstained":False,
                }):
                    v2.apply(self.im,scan,self.cards)
                self.assertEqual(scan["items"][0]["qty"],expected)
                self.assertIn("quantityV2",scan["items"][0])

    def test_unlimited_copies_are_never_sent_to_model(self):
        self.row["id"]="OP18-093"
        with patch.dict("os.environ",{"DECKLENS_COUNT_V2":"fuse"}), patch("quantity_model_v2.suggest") as f:
            v2.apply(self.im,self.scan,self.cards)
        f.assert_not_called()
