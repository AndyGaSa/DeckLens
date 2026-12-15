from copy import deepcopy
import os
import unittest
from unittest.mock import patch

import cv2 as cv
import numpy as np

from digital_grid_v6 import apply_shadow,inspect


def fixture(style="circle"):
    im=np.full((492,505),225,np.uint8)
    rows=[]
    cards={}
    for i,label in enumerate(["2","3","4","","",""]):
        x,y=25+i%3*155,30+i//3*210
        w,h=130,181
        im[y:y+h,x:x+w]=160
        if label and style=="circle":
            cv.circle(im,(x+w-1,y+1),10,20,-1)
            cv.putText(im,label,(x+w-6,y+6),cv.FONT_HERSHEY_DUPLEX,.46,250,1)
        if label and style=="rectangle":
            cv.rectangle(im,(x+w-36,y+h-40),(x+w-4,y+h-18),20,-1)
            cv.putText(im,label+"x",(x+w-34,y+h-22),cv.FONT_HERSHEY_DUPLEX,.46,250,1)
        code=f"OP01-{i:03d}"
        rows.append(dict(id=code,qty=1,matches=15,quad=[
            [x/505,y/492],[(x+w)/505,y/492],[(x+w)/505,(y+h)/492],[x/505,(y+h)/492]]))
        cards[code]={"kind":"Character"}
    duplicate=deepcopy(rows[2])
    duplicate["quad"]=[[x-20/505,y] for x,y in duplicate["quad"]]
    duplicate["matches"]=5
    rows.append(duplicate)
    return im,dict(mode="digital",rotation=0,items=rows),cards


class GridRescueTest(unittest.TestCase):
    def test_strong_duplicate_is_geometry_only(self):
        im,scan,cards=fixture()
        snapshot=deepcopy(scan)
        result=inspect(im,scan,cards)
        self.assertEqual(result["state"],"rescue_hints")
        self.assertEqual(result["dropped_slots"],[6])
        self.assertEqual(result["projection"],{"OP01-000":2,"OP01-001":3})
        self.assertEqual(scan,snapshot)

    def test_legacy_qty_and_conflicting_identity_abstain(self):
        im,scan,cards=fixture()
        scan["items"][0]["qty"]=2
        self.assertNotIn("OP01-000",inspect(im,scan,cards)["projection"])
        scan["items"][-1]["id"]="OP01-005"
        self.assertEqual(inspect(im,scan,cards)["state"],"conflicting_overlapping_codes")

    def test_no_flag_and_rectangular_negative(self):
        im,scan,cards=fixture("rectangle")
        with patch.dict(os.environ,{},clear=True):
            self.assertNotIn("digitalGridV6",apply_shadow(im,scan,lambda:cards))
        with patch.dict(os.environ,{"DECKLENS_DIGITAL_GRID_V6":"shadow"}):
            result=apply_shadow(im,scan,lambda:cards)["digitalGridV6"]
        self.assertEqual(result["state"],"rescue_abstained")
        self.assertEqual(result["projection"],{})


    def test_small_contained_outlier_stays_active(self):
        im,scan,cards=fixture()
        q=np.float32(scan["items"][2]["quad"])
        scan["items"][-1]["quad"]=(q[0] + (q-q[0])*.65 + [.03,.01]).tolist()
        # Eight ordinary tiles plus the existing first column on a third
        # row leaves >=90% of a 10-box grid after dropping one observation.
        im=np.pad(im,((0,210),(0,0)),constant_values=225)
        for i in range(3):
            extra=deepcopy(scan["items"][3+i])
            extra["id"]=f"OP01-{20+i:03d}"
            extra["quad"]=[[x,y+210/492] for x,y in extra["quad"]]
            cards[extra["id"]]={"kind":"Character"}
            scan["items"].append(extra)
        for row in scan["items"]:
            row["quad"]=[[x,y*492/702] for x,y in row["quad"]]
        before=deepcopy(scan)
        result=inspect(im,scan,cards)
        self.assertEqual(result["dropped_slots"],[6])
        self.assertEqual(result["projection"],{"OP01-000":2,"OP01-001":3})
        self.assertEqual(scan,before)
