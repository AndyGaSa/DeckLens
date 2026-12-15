import os
import unittest
from copy import deepcopy
from unittest.mock import patch

import cv2 as cv
import numpy as np
from PIL import Image,ImageDraw,ImageFont

from digital_quantity_v8 import apply, inspect


def sample(style,counts=(2,3,4,5),first_code="OP18-093"):
    """Simple fixtures with generic card faces, exact polygons and explicit badges."""
    width,height=750,760
    paper=Image.new("RGB",(width,height),(240,242,245))
    d=ImageDraw.Draw(paper)
    font=ImageFont.truetype("DejaVuSans.ttf",25)
    items=[];c={}
    for i in range(12):
        x,y=36+i%4*176,36+i//4*235
        shape=(x,y,x+140,y+196)
        d.rectangle(shape,fill=(109+i*3,123,136),outline=(57,75,93))
        d.rectangle((x+10,y+37,x+130,y+152),fill=(160,172,184))
        q=5 if i==0 else counts[i%len(counts)]
        if "circle" in style and i<12:
            cx,cy=x+137,y+4
            d.ellipse((cx-19,cy-19,cx+19,cy+19),fill=(18,22,32))
            d.text((cx,cy),str(q),font=font,anchor="mm",fill="white")
        if "rectangle" in style:
            cx,cy=x+128,y+193
            d.rectangle((cx-31,cy-17,cx+31,cy+17),fill=(30,32,35))
            d.text((cx,cy),f"x{q}",font=font,anchor="mm",fill="white")
        if "bare" in style:
            cx,cy=x+134,y+215
            d.text((cx,cy),str(q),font=font,anchor="mm",fill="black")
        if "printed" in style:
            d.text((x+120,y+18),str(q),font=font,anchor="mm",fill=(20,28,40))
        k=first_code if i==0 else f"OP01-{i:03}"
        items.append({"id":k,"qty":1,"quad":[[x/width,y/height],[(x+140)/width,y/height],
                    [(x+140)/width,(y+196)/height],[x/width,(y+196)/height]],"excluded":False})
        c[k]={"kind":"Character"}
    return cv.cvtColor(np.array(paper),cv.COLOR_RGB2BGR),dict(mode="digital",rotation=0,items=items),c


class DigitalV8(unittest.TestCase):
    def test_circle_reads_explicit_five_only_on_legal_code(self):
        img,scan,c=sample("circle")
        x=inspect(img,scan,c)
        self.assertEqual((x["layout"],x["projection"].get("OP18-093")),("black_disc",5))
        img,scan,c=sample("circle",first_code="OP01-099")
        x=inspect(img,scan,c)
        self.assertNotIn("OP01-099",x["projection"])
        self.assertFalse(next(r for r in x["evidence"] if r["slot"]==0)["eligible"])

    def test_rectangles_project_local_prefix_digits(self):
        img,scan,c=sample("rectangle",(2,3,4))
        x=inspect(img,scan,c)
        self.assertEqual(x["layout"],"rectangle_lower")
        self.assertTrue(all(r["prefixed"] for r in x["evidence"]))
        self.assertEqual(x["projection"]["OP18-093"],5)

    def test_bare_footer_with_consistent_varied_geometry(self):
        img,scan,c=sample("bare",(2,3,4))
        x=inspect(img,scan,c)
        self.assertEqual(x["layout"],"bare_footer")
        self.assertEqual(x["projection"]["OP18-093"],5)

    def test_unrelated_printed_numbers_and_mixed_ui_abstain(self):
        img,scan,c=sample("printed")
        self.assertEqual(inspect(img,scan,c)["projection"],{})
        img,scan,c=sample("circle_rectangle")
        self.assertEqual(inspect(img,scan,c)["state"],"layout_conflict")

    def test_no_flag_is_noop_and_shadow_never_modifies_counts(self):
        img,scan,c=sample("circle")
        before=deepcopy(scan)
        with patch.dict(os.environ,{},clear=True):
            self.assertEqual(apply(img,scan,c),before)
        with patch.dict(os.environ,{"DECKLENS_DIGITAL_QUANTITY_V8":"shadow"},clear=True):
            after=apply(img,scan,c)
        self.assertEqual(after["items"],before["items"])
        self.assertNotIn("leader",after["digitalQuantityV8"]["projection"])

    def test_candidate_applies_only_old_projected_rows(self):
        img,scan,c=sample("circle")
        expected=inspect(img,scan,c)["projection"]
        before=deepcopy(scan)
        with patch.dict(os.environ,{"DECKLENS_DIGITAL_QUANTITY_V8":"candidate"},clear=True):
            result=apply(img,scan,c)
        self.assertEqual(result["digitalQuantityV8"]["applied"],expected)
        self.assertEqual([r["id"] for r in result["items"]],
                         [r["id"] for r in before["items"]])
        self.assertEqual({r["id"]:r["qty"] for r in result["items"]},
                         {r["id"]:r["qty"] for r in before["items"]}|expected)

    def test_photos_and_sparse_single_badge_abstain(self):
        img,scan,c=sample("circle")
        scan["mode"]="photo"
        self.assertEqual(inspect(img,scan,c)["state"],"unsupported_mode")
        scan["mode"]="digital"
        scan["items"]=scan["items"][:2]
        self.assertEqual(inspect(img,scan,c)["state"],"grid_unverified")


if __name__=="__main__":
    unittest.main()
