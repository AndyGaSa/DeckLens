import os
import unittest
from unittest.mock import patch

import cv2
import numpy as np

from digital_multiplier_v4 import apply, is_grid, scan_badges


def ui(labels, *, top=False):
    img = np.full((480, 450), 120, np.uint8)
    boxes = []
    for n, label in enumerate(labels):
        x, y = 12+(n%3)*138, 12+(n//3)*210
        w, h = 120, 180
        boxes.append((x,y,w,h))
        img[y:y+h,x:x+w] = 45
        cv2.putText(img, "3", (x+5,y+26), cv2.FONT_HERSHEY_SIMPLEX, .7, 245, 2)
        if label:
            cv2.putText(img, label, (x+81,y+(29 if top else 165)), cv2.FONT_HERSHEY_DUPLEX, .56, 250, 1)
    return img, boxes


class DigitalTests(unittest.TestCase):
    def test_prefixed_and_plain(self):
        img, boxes = ui(["x2", "x3", "x4", "2", "3", "4"])
        self.assertTrue(is_grid(boxes))
        self.assertEqual({i:d["quantity"] for i,d in scan_badges(img,boxes).items()},
                         {0:2,1:3,2:4,3:2,4:3,5:4})
        self.assertFalse(scan_badges(img,boxes[:4]))
        bare, boxes = ui(["2", "", "", "", "", ""])
        self.assertFalse(scan_badges(bare,boxes))

    def test_alternate_upper_layout_rejects_printed_power(self):
        img, boxes = ui(["x2", "x3", "x4", "5000", "", ""], top=True)
        self.assertEqual({i:d["quantity"] for i,d in scan_badges(img,boxes).items()},
                         {0:2,1:3,2:4})

    def test_flag_and_existing_detections(self):
        img, boxes = ui(["x2", "x3", "x4", "", "", ""])
        h,w = img.shape
        rows = [dict(id="OP01-"+str(i),qty=1,quad=[
              [x/w,y/h],[(x+a)/w,y/h],[(x+a)/w,(y+b)/h],[x/w,(y+b)/h]])
                for i,(x,y,a,b) in enumerate(boxes)]
        rows[1]["qty"] = 2
        scan = dict(mode="digital",items=rows,rotation=0)
        def catalog():
            return {r["id"]:{"kind":"Character"} for r in rows}
        with patch.dict(os.environ, {"DECKLENS_DIGITAL_MULTIPLIER_V4":"off"}):
            self.assertIs(apply(img,scan,catalog),scan)
            self.assertNotIn("digitalMultiplierV4",rows[0])
        with patch.dict(os.environ, {"DECKLENS_DIGITAL_MULTIPLIER_V4":"shadow"}):
            apply(img,scan,catalog)
            self.assertEqual(rows[0]["qty"],1)
            self.assertEqual(rows[0]["digitalMultiplierV4"]["quantity"],2)
        with patch.dict(os.environ, {"DECKLENS_DIGITAL_MULTIPLIER_V4":"on"}):
            apply(img,scan,catalog)
        self.assertEqual([r["qty"] for r in rows],[2,2,4,1,1,1])
