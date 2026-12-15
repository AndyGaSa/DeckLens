import unittest

import cv2 as cv
import numpy as np

from recognition_evidence import describe_region


class RegionEvidenceTests(unittest.TestCase):
    def test_regions_report_independent_edges_and_icon_peaks(self):
        im = np.full((300,400,3),20,np.uint8)
        pattern = np.full((168,120,3),220,np.uint8)
        cv.putText(pattern, "5", (4,22), cv.FONT_HERSHEY_SIMPLEX, .7, (7,7,7),2)
        for x in (100,125,150):
            im[70:238,x:x+120] = pattern
        q = (np.array([[150,70],[270,70],[270,238],[150,238]]) / [400,300]).tolist()
        e = describe_region(im,{"quad":q,"matches":25})
        self.assertEqual(e["geometric_matches"],25)
        self.assertTrue(e["edges"]["left"])
        self.assertTrue(e["cost_icon"]["left"])
        self.assertFalse(e["confidence_is_calibrated"])

    def test_no_geometry_does_not_make_up_evidence(self):
        frame = np.zeros((300,400,3),np.uint8)
        self.assertIsNone(describe_region(frame,{"quad":None}))
        self.assertIsNone(describe_region(frame,{"quad":[[0,0]]*4}))
