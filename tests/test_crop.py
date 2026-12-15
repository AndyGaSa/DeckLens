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
    def test_only_choices(self,identify):
        result = app.card_crop(UploadFile(io.BytesIO(jpeg())))
        self.assertEqual(result, {"choices":["OP01-001","P-001"]})
        self.assertEqual(identify.call_args.args[0][0].shape,(294,210,3))
