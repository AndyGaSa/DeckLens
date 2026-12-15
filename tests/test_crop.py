import io
import unittest
from unittest.mock import patch

from fastapi import HTTPException, UploadFile
from PIL import Image

import app


def jpeg(size=(210, 294)):
    data = io.BytesIO()
    Image.new("RGB", size).save(data, format="JPEG")
    return data.getvalue()


class CropTest(unittest.TestCase):
    @patch("app.v.identify")
    def test_bad_bytes(self, identify):
        for data, status in [(b"",422), (b"x"*256001,413), (jpeg((10,20)),422),
                             (jpeg()[:-100],422)]:
            with self.assertRaises(HTTPException) as exc:
                app.card_crop(UploadFile(io.BytesIO(data)))
            self.assertEqual(exc.exception.status_code,status)
        identify.assert_not_called()

    @patch("app.v.identify",return_value=[[("OP01-001_p2",.7),("P-001",.6)]])
    @patch("geometry.locate",return_value=[])
    def test_only_choices(self,locate,identify):
        result = app.card_crop(UploadFile(io.BytesIO(jpeg())))
        self.assertEqual(result, {"choices":["OP01-001","P-001"]})
        self.assertEqual(identify.call_args.args[0][0].shape,(294,210,3))

    @patch("geometry.locate")
    def test_rerank(self, locate):
        from front_search import rank_front
        import numpy as np
        quad = np.array([[0,0],[210,0],[210,294],[0,294]])
        initial = list("ABCDEF")
        locate.return_value = [(8,"B_p1",quad+100),(4,"C",quad),(7,"D_p2",quad)]
        self.assertEqual(rank_front(None,initial),list("DABCEF"))
        locate.return_value = [(9,"G",quad)]
        self.assertEqual(rank_front(None,initial),list("GABCDE"))
        locate.side_effect = FileNotFoundError()
        self.assertEqual(rank_front(None,initial),initial)
