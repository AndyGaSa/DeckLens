import os
import copy
import json
import unittest
from unittest.mock import patch
import cv2 as cv
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import digital_quantity_v7 as reader


def sample(layout="pill"):
    H,W = 645, 940
    p=Image.new("RGB",(W,H),(15,21,34) if layout=="pill" else (234,233,238))
    draw=ImageDraw.Draw(p)
    font=ImageFont.truetype("DejaVuSans-Bold.ttf",19)
    rows=[]
    for n in range(12):
        col=n%4; row=n//4; x,y=60+155*col,64+183*row
        w,h=116,162
        draw.rectangle((x,y,x+w,y+h),fill=(83+n*3,45+12*n,101))
        q=((x/W,y/H),((x+w)/W,y/H),((x+w)/W,(y+h)/H),(x/W,(y+h)/H))
        row_id=f"OP01-{n+1:03d}"
        v=(n%4)+1
        if layout=="pill":
            draw.rounded_rectangle((x+79,y+5,x+111,y+25),radius=10,fill=(245,193,96))
            draw.text((x+95,y+15),"×"+str(v),font=font,fill=(25,23,20),anchor="mm")
        elif layout=="circle":
            draw.ellipse((x+w-18,y-18,x+w+18,y+18),fill=(14,18,24))
            draw.text((x+w,y),str(v),font=font,fill=(251,251,251),anchor="mm")
        rows.append(dict(id=row_id, qty=1, quad=list(q)))
    return np.asarray(p)[:,:,::-1].copy(),dict(mode="digital",items=rows,rotation=0),{r["id"]:{"kind":"Character"} for r in rows}


class TestDigitalQuantityV7(unittest.TestCase):
    def test_explicit_multipliers(self):
        im,scan,cards=sample()
        kind, proposals=reader.project(im,scan,cards)
        self.assertEqual(kind,"pill")
        self.assertEqual({i:e["quantity"] for i,e in proposals.items()},
                         {i:i%4+1 for i in range(12)})

    def test_plain_circle_is_never_projected(self):
        im,scan,cards=sample("circle")
        with patch.dict(os.environ,DECKLENS_DIGITAL_QUANTITY_V7="candidate"):
            result=reader.apply(im,scan,cards)
        self.assertTrue(all("digitalQuantityV7" not in r for r in result["items"]))
        self.assertTrue(all(r["qty"]==1 for r in result["items"]))

    def test_shadow_and_off_preserve_counts(self):
        im,scan,cards=sample()
        with patch.dict(os.environ,DECKLENS_DIGITAL_QUANTITY_V7="off"):
            self.assertFalse(any("digitalQuantityV7" in r for r in reader.apply(im,scan,cards)["items"]))
        with patch.dict(os.environ,DECKLENS_DIGITAL_QUANTITY_V7="shadow"):
            result=reader.apply(im,scan,cards)
        self.assertEqual([r["qty"] for r in result["items"]],[1]*12)
        self.assertEqual(sum("digitalQuantityV7" in r for r in result["items"]),12)

    def test_photo_and_plain_grid_are_unchanged(self):
        im,scan,cards=sample("plain")
        self.assertEqual(reader.project(im,scan,cards),(None,{}))
        im,scan,cards=sample()
        scan["mode"]="photo"
        self.assertEqual(reader.project(im,scan,cards),(None,{}))

    def test_duplicate_identity_is_not_overwritten(self):
        im,scan,cards=sample()
        scan["items"][3]["id"]=scan["items"][1]["id"]
        _,projected=reader.project(im,scan,cards)
        self.assertNotIn(1,projected)
        self.assertNotIn(3,projected)

    def test_main_finish_hook_schema_and_disabled_behavior(self):
        import vision
        im, scan, cards = sample()
        for row in scan["items"]:
            row["excluded"] = False
        with patch.object(vision, "catalog", return_value=cards):
            with patch.dict(os.environ, {"DECKLENS_DIGITAL_QUANTITY_V7":"unrecognized"}):
                self.assertEqual(vision.finish_scan(im, copy.deepcopy(scan)), scan)
            with patch.dict(os.environ, {"DECKLENS_DIGITAL_QUANTITY_V7":"shadow"}):
                shadow = vision.finish_scan(im, copy.deepcopy(scan))
            self.assertEqual(len(json.loads(json.dumps(shadow))["items"]), 12)
            for row in shadow["items"]:
                row.pop("digitalQuantityV7")
            self.assertEqual(shadow, scan)
            with patch.dict(os.environ, {"DECKLENS_DIGITAL_QUANTITY_V7":"candidate"}):
                changed = vision.finish_scan(im, copy.deepcopy(scan))
            self.assertEqual([r["qty"] for r in changed["items"]], [i%4+1 for i in range(12)])
            for before, after in zip(scan["items"], changed["items"]):
                for key in ("id", "quad", "excluded"):
                    self.assertEqual(before[key], after[key])


if __name__=="__main__":
    unittest.main()
