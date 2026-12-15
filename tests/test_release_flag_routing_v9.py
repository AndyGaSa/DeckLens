from copy import deepcopy
import os
import unittest
from unittest.mock import patch
import numpy as np
import vision

DIGITAL=("DECKLENS_DIGITAL_QUANTITY_V7","DECKLENS_DIGITAL_QUANTITY_V8")
PHYSICAL=("DECKLENS_PHYSICAL_V9","DECKLENS_ROLE_V9","DECKLENS_LOCAL_OMISSION_V9")

class ReleaseRouting(unittest.TestCase):
    def setUp(self):
        self.image=np.zeros((100,100,3),np.uint8)
        self.scan=dict(mode="photo",rotation=0,items=[])

    def test_unset_and_unknown_do_not_load_any_reader(self):
        for env in ({},{flag:"true" for flag in (*DIGITAL,*PHYSICAL)}):
            with patch.dict(os.environ,env,clear=True), patch.object(vision,"catalog") as catalog:
                self.assertEqual(vision.finish_scan(self.image,deepcopy(self.scan)),self.scan)
                catalog.assert_not_called()

    def test_digital_flags_are_separate_and_apply_in_order(self):
        scan=dict(self.scan,mode="digital")
        for flags,active in [(DIGITAL,2),(DIGITAL[:1],1),(DIGITAL[1:],1),(PHYSICAL,0)]:
            with patch.dict(os.environ,{k:"candidate" for k in flags},clear=True), patch.object(vision,"catalog",return_value={}), \
                 patch("digital_quantity_v7.apply",side_effect=lambda im,out,cards:out) as first, \
                 patch("digital_quantity_v8.apply",side_effect=lambda im,out,cards:out) as second, \
                 patch("physical_candidate_v9.run") as physical:
                self.assertEqual(vision.finish_scan(self.image,deepcopy(scan)),scan)
                self.assertEqual(first.call_count+second.call_count,active)
                self.assertEqual(first.called,DIGITAL[0] in flags)
                self.assertEqual(second.called,DIGITAL[1] in flags)
                physical.assert_not_called()

    def test_each_physical_switch_can_run_in_isolation(self):
        for flag in PHYSICAL:
            with patch.dict(os.environ,{flag:"shadow"},clear=True), patch.object(vision,"catalog",return_value={}), \
                 patch("physical_candidate_v9.run",side_effect=lambda im,out,*args:out) as physical:
                self.assertEqual(vision.finish_scan(self.image,deepcopy(self.scan)),self.scan)
                physical.assert_called_once()
