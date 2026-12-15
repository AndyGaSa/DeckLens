import os
import unittest

import cv2 as cv
import numpy as np

from digital_corner_v4 import apply_corner


class CornerTest(unittest.TestCase):
    def smoke(self,names):
        im=np.full((492,505),225,np.uint8); items=[]; cards={}
        for i,label in enumerate(names):
            x,y=25+i%3*155,30+i//3*210
            w,h=130,181
            im[y:y+h,x:x+w]=160
            if label:
                cv.circle(im,(x+w-1,y+1),10,20,-1)
                cv.putText(im,label,(x+w-6,y+6),cv.FONT_HERSHEY_DUPLEX,.46,250,1)
            code="OP01-"+str(i).zfill(3)
            items.append(dict(id=code,qty=1,quad=[[x/505,y/492],[(x+w)/505,y/492],[(x+w)/505,(y+h)/492],[x/505,(y+h)/492]]))
            cards[code]={"kind":"Character"}
        result=apply_corner(im,dict(mode="digital",rotation=0,items=items),cards)
        self.assertEqual([x["qty"] for x in result["items"]],[1]*6)
        return {i:x["digitalCornerV4"]["quantity"] for i,x in enumerate(items) if "digitalCornerV4" in x}

    def test_requires_consistent_repeated_corner_badges(self):
        self.assertEqual(self.smoke(["4","","","","",""]),{})
        self.assertEqual(self.smoke(["2","3","4","","",""]),{0:2,1:3,2:4})
