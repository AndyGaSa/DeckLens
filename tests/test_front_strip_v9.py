import copy
from pathlib import Path
import tempfile
import unittest

import cv2 as cv
import numpy as np
from front_strip_v9 import inspect, propose


def print_art(seed):
    rng=np.random.default_rng(seed)
    base=rng.integers(30,225,(74,53,3),dtype=np.uint8)
    art=cv.resize(base,(210,294),interpolation=cv.INTER_CUBIC)
    cv.rectangle(art,(0,0),(209,293),(225,215,193),4)
    cv.circle(art,(20,20),15,(10,96,206),-1)
    return art


class RightPeer(unittest.TestCase):
    def make(self,root,kind):
        a,b=print_art(123),print_art(632)
        code="OP01-001"
        cv.imwrite(str(root/(code+".jpg")),a,[cv.IMWRITE_JPEG_QUALITY,97])
        frame=np.full((645,934,3),72,np.uint8)
        x,y=240,140
        frame[y:y+294,x:x+210]=a
        if kind in {"repeat","other"}:
            frame[y+5:y+299,x+76:x+286]=a if kind=="repeat" else b
        h,w=frame.shape[:2]
        row=dict(id=code,key=code,quad=(np.float32([[x,y],[x+210,y],[x+210,y+294],[x,y+294]])/[w,h]).tolist(),
                 qty=1,matches=12,excluded=False)
        return frame,row

    def test_right_repeat_requires_matching_art(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            for family,expect in (("repeat",True),("other",False),("single",False)):
                frame,row=self.make(root,family)
                result=inspect(frame,row,[],root)
                self.assertEqual(result is not None,expect,(family,result))
                if expect:self.assertLessEqual(abs(result["offset_px"]-76),2)

    def test_no_write_or_photo_only(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            frame,row=self.make(root,"repeat")
            scan=dict(mode="digital",items=[row],rotation=0)
            initial=copy.deepcopy(scan)
            self.assertEqual(propose(frame,scan,{row["id"]:{"kind":"Character"}},root)["projection"],{})
            self.assertEqual(scan,initial)


if __name__=="__main__":
    unittest.main()
