import io
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from PIL import Image

import app


class ReaderTests(unittest.TestCase):
    def setUp(self):
        app.full_art.cache_clear()
        self.addCleanup(app.full_art.cache_clear)
        self.enterContext(patch.object(app.v, "catalog", return_value={"OP12-061": {}}))

    @patch("app.subprocess.check_output")
    def test_artwork(self, fetch):
        out = io.BytesIO()
        Image.new("RGB", (600, 838)).save(out, "PNG")
        fetch.side_effect = [b"invalid", out.getvalue()]
        self.assertEqual(app.artwork("OP12-061").media_type, "image/png")
        self.assertEqual(app.artwork("OP12-061").body, out.getvalue())
        self.assertEqual(fetch.call_count, 2)

    @patch("app.subprocess.check_output")
    def test_unknown(self, fetch):
        with self.assertRaises(HTTPException):
            app.artwork("OP99-999")
        fetch.assert_not_called()
