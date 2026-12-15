import unittest
import numpy as np
from forensic_panels import upright,render
class TestPanels(unittest.TestCase):
    def test_roundtrip(self):
        for q in range(4):
            xy=np.array([[.2,.3],[.6,.8]])
            self.assertTrue(np.allclose(upright(upright(xy,q),4-q),xy))
    def test_retains_accepted_anchor_and_ignores_outside_crop(self):
        image=np.zeros((100,100,3),np.uint8)
        obj=dict(items=[],events=[],affine=[dict(key="OP01-001", target=[[.5,.5],[.7,.7]],accepted=[1,0])],quantity=[])
        note=dict(scanned=0,expected=4,notes=[])
        panel=render(obj,image,note,[.2,.2,.6,.6],"OP01-001")
        self.assertEqual(panel.shape,(940,1320,3))
        self.assertEqual(tuple(panel[470+35+30,10+30]),(30,250,100))
if __name__=="__main__": unittest.main()
