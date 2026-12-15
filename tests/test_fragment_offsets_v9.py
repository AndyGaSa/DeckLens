from copy import deepcopy
from unittest.mock import patch
import unittest

import cv2 as cv
import numpy as np

from fragment_offsets_v9 import apply, estimate, rootsift


def art(seed):
    rng=np.random.default_rng(seed)
    y=rng.integers(20,225,(294,210),dtype=np.uint8)
    y=cv.GaussianBlur(y,(7,7),1.2)
    for i in range(145):
        x1,y1=rng.integers(8,202),rng.integers(24,245)
        cv.circle(y,(int(x1),int(y1)),int(rng.integers(2,7)),int(rng.integers(0,255)),-1)
    return y


def demo(reference,different=None):
    ground=np.full((535,635),180,np.uint8)
    if different is not None:ground[120:414,122:332]=different
    ground[120:414,185:395]=reference
    return ground,np.float32([[185,120],[395,120],[395,414],[185,414]])


class FragmentTests(unittest.TestCase):
    def test_art_support_repeats_and_mixed_print(self):
        cv.setNumThreads(1)
        front,back=art(5),art(7)
        cases=([front],front,2),([front,back],back,2),([front],back,None),([front],None,None)
        for bank,hidden,wanted in cases:
            im,q=demo(front,hidden)
            prints=[(str(i),rootsift(piece,380)) for i,piece in enumerate(bank)]
            actual=estimate(im,q,prints)
            self.assertEqual(actual["count"],wanted,actual["state"])

    def test_projection_is_separate_and_reversible(self):
        one=dict(id="OP01-001",qty=1,matches=9,quad=[[0,0],[1,0],[1,1],[0,1]])
        scan=dict(mode="photo",rotation=0,items=[one])
        before=deepcopy(scan)
        with patch("fragment_offsets_v9.inspect",return_value=dict(count=2)):
            out=apply(np.zeros((40,60),np.uint8),scan,".",mode="project")
            self.assertEqual(out["projection"],{"OP01-001":2})
            self.assertEqual(scan,before)
            shadow=apply(np.zeros((40,60),np.uint8),scan,".")
            self.assertEqual(shadow["projection"],{})
            self.assertEqual(shadow["candidate_projection"],out["projection"])
            scan["items"].append(one)
            self.assertEqual(apply(np.zeros((40,60),np.uint8),scan,".",mode="project")["projection"],{})
