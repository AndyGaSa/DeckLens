import json
import unittest
import cv2 as cv
import numpy as np
from quad_detector import detect_quads, intersection


class Detect(unittest.TestCase):
    def test_slanted_face(self):
        image=np.zeros((420,620,3),np.uint8)
        q=np.int32([[240,79],[338,107],[312,251],[210,221]])
        cv.fillConvexPoly(image,q,(185,205,20))
        hits=detect_quads(image)
        self.assertEqual(len(hits),1)
        self.assertGreater(intersection(hits[0]['quad'],q),.9*cv.contourArea(q))

    def test_square_and_incomplete_border_are_not_faces(self):
        image=np.zeros((380,510,3),np.uint8)
        cv.rectangle(image,(30,60),(130,160),(255,255,255),-1)
        cv.polylines(image,[np.int32([[280,60],[380,60],[380,200],[280,200]])],
                     False,(255,255,255),2)
        self.assertEqual(detect_quads(image),[])


class Verify(unittest.TestCase):
    def setUp(self):
        from quad_verify import verify
        self.verify=verify
        self.image=np.zeros((420,620,3),np.uint8)
        self.q=np.int32([[240,79],[338,107],[312,251],[210,221]])
        cv.fillConvexPoly(self.image,self.q,(185,205,20))
        self.catalog={"OP01-001":{"kind":"Leader","color":"Red"},
                      "OP01-005":{"kind":"Character","color":"Red"}}
        self.items=[{"id":"OP01-001","qty":1}]
        self.calls=0

    def identify(self, images, *, diagnostics=None):
        self.calls+=1
        diagnostics += [[("OP01-005_p1",.87),("OP01-001",.74)] for _ in images]

    def warp(self, frame, q):
        return np.zeros((294,210,3),np.uint8)

    def test_strong_visual_only_is_not_ocr_or_deck_entry(self):
        rows=self.verify(self.image,self.items,self.catalog,self.identify,self.warp)
        self.assertEqual(rows[0]["gate"],"ocr_unconfirmed")
        json.dumps(rows,allow_nan=False)
        self.assertEqual(self.items,[{"id":"OP01-001","qty":1}])

    def test_protects_existing_region_before_classification(self):
        self.items[0]["quad"]=(self.q/[620,420]).tolist()
        rows=self.verify(self.image,self.items,self.catalog,self.identify,self.warp)
        self.assertEqual(rows[0]["gate"],"protected_baseline")
        self.assertEqual(self.calls,0)

    def test_mutation_not_allowed_even_with_exact_ocr(self):
        from unittest.mock import patch
        with patch("quad_verify.read_printed_code",return_value=("OP01-005",98)):
            rows=self.verify(self.image,self.items,self.catalog,self.identify,self.warp,ocr=True)
        self.assertEqual(rows[0]["gate"],"independently_corroborated_shadow_only")
        self.assertEqual(len(self.items),1)
