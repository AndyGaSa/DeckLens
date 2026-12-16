import unittest
import numpy as np
from PIL import Image,ImageDraw,ImageFont
import digital_corner as dc
import supplemental


class Upper(unittest.TestCase):
    def test_top(self):
        for text in ["×2","×3","×4","44","xx"]:
            im=Image.new("RGB",(210,294),"#111827")
            font=ImageFont.truetype("DejaVuSans-Bold.ttf",27)
            draw=ImageDraw.Draw(im)
            draw.text((167,31),text,font=font,anchor="mm",fill="#75ccff")
            result=dc.upper_badge(np.asarray(im)[:,:,::-1])
            self.assertEqual(result,int(text[1]) if text.startswith("×") else None,text)

    def test_index(self):
        keys,refs=supplemental.index()
        self.assertEqual(set(keys),set(supplemental.entries()))
        self.assertEqual(len(refs),18)
        self.assertIsNone(supplemental.identify(np.zeros((294,210,3),np.uint8)))

    def test_blank_grid(self):
        anchors=[(42,"",np.float32([[x,y],[x+100,y],[x+100,y+140],[x,y+140]]))
                 for x in (10,130,250) for y in (10,170)]
        self.assertIsNone(dc.upper_grid(np.zeros((320,370,3),np.uint8),anchors))
