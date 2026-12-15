from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import cv2 as cv
import numpy as np

from alternate_repeat import fourth_copy


class AlternateRepeatTests(unittest.TestCase):
    def test_art_support_is_required_at_the_periodic_fourth_edge(self):
        rng=np.random.default_rng(139)
        with TemporaryDirectory() as d:
            root=Path(d)
            tex=rng.integers(30,220,(294,210),dtype=np.uint8)
            cv.imwrite(str(root/"OP01-010.jpg"),tex,[cv.IMWRITE_JPEG_QUALITY,100])
            tile=np.full((400,500),20,np.uint8)
            peak=np.zeros(205,np.float32)
            peak[37],peak[73]=.94,.90
            # 290 - (73 + (37 + 36) / 2) is the periodic next copy.
            x=290-round(73+(37+36)/2)
            tile[60:354,x:x+26]=tex[:,:26]
            self.assertTrue(fourth_copy(tile,peak,[37,73],root,"OP01-010"))
            self.assertFalse(fourth_copy(tile,peak,[37,73],root,"OP01-011"))
            self.assertFalse(fourth_copy(tile,peak,[25,73],root,"OP01-010"))
            tile[60:354,x:x+26]=rng.integers(30,220,(294,26),dtype=np.uint8)
            self.assertFalse(fourth_copy(tile,peak,[37,73],root,"OP01-010"))
