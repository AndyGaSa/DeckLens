import importlib.util
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
from additive_sift_v51 import eligible_additions, load, matches
# This is the separate, unselected experimental geometry, not the
# bounded-retry geometry installed in the V5.1 branch.
spec = importlib.util.spec_from_file_location(
    "additive_geometry_preview",
    Path(__file__).resolve().parents[1] / "tools/recognition-v5-1/alternatives/additive_geometry.py",
)
geometry = importlib.util.module_from_spec(spec)
spec.loader.exec_module(geometry)


class DeltaTests(unittest.TestCase):
    def test_distance_gate_and_padded_ids(self):
        d=np.float32([[.02,.08,.23,.50],[.06,.08,.12,.43]])
        i=np.int32([[0,1,2,-1],[0,1,2,3]])
        base=np.float32([[.03,.12,.31,.50],[.03,.04,.05,.06]])
        ii,jj=eligible_additions(d,i,base,.27,.87)
        self.assertEqual(list(zip(ii,jj)),[(0,0),(0,1)])

    def test_delta_load_rejects_replaced_key_and_is_off_by_default(self):
        with patch.dict(os.environ,{},clear=True):
            self.assertIsNone(matches(None,None,[],.27,.87))
        with tempfile.TemporaryDirectory() as tmp:
            archive=Path(tmp)/"only.npz"
            np.savez(archive,points=np.zeros((4,2),np.float32),vectors=np.zeros((4,128),np.float32),
                     owners=np.zeros(4,np.int32),keys=np.array(["OP01-001_variant"]))
            with patch.dict(os.environ,{"DECKLENS_ADDITIVE_SIFT_V51":"1",
                                         "DECKLENS_ADDITIVE_SIFT_V51_INDEX":str(archive)}):
                with self.assertRaisesRegex(ValueError,"immutable"):
                    matches(None,None,["OP01-001_variant"],.27,.87)
                self.assertEqual(load(str(archive))[1].ntotal,4)

    def test_joint_geometry_keeps_separate_tiles_not_overlapping_duplicates(self):
        pts=np.float32([[5,5],[90,30],[20,110],[120,146],[80,220],[170,110]])
        # First six map to identical base and duplicate variants, other six
        # correspond to a physically separate tile of the same playable code.
        q=np.vstack((pts+[70,70],pts+[480,300])).astype(np.float32)
        d=np.zeros((12,128),np.float32)
        src=dict(points=pts,owners=np.zeros(6,np.int32),keys=np.array(["OP01-001_old"]))
        class FakeBase:
            def search(self,descriptors,k):
                dist=np.ones((12,4),np.float32)
                dist[:6,0]=.1
                ids=np.zeros((12,4),np.int32)
                ids[:6,0]=np.arange(6)
                return dist,ids
        delta=dict(points=np.vstack((pts,pts)),owners=np.repeat([0,1],6),
                   keys=np.array(["OP01-001_overlap","OP01-001_other"]))
        photo=np.zeros((710,710,3),np.uint8)
        with patch.object(geometry,"extract",return_value=(q,d)), patch.object(
            geometry,"library",return_value=(src,FakeBase())), patch(
            "additive_sift_v51.matches",return_value=(delta,np.arange(12),np.arange(12))
        ) as routed:
            with patch.dict(os.environ,{},clear=True):
                result=geometry.locate(photo)
                self.assertEqual([k for _,k,_ in result],["OP01-001_old"])
                routed.assert_not_called()
            with patch.dict(os.environ,{"DECKLENS_ADDITIVE_SIFT_V51":"1"}):
                result=geometry.locate(photo)
                self.assertEqual([k for _,k,_ in result],["OP01-001_old","OP01-001_other"])
                self.assertIs(routed.call_args.args[0],d)
