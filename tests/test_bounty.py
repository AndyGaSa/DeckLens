import unittest

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from digital_corner import badge


class MultiplierOrder(unittest.TestCase):
    def tile(self, text):
        im = Image.new("RGB",(188,262),"#171717")
        draw = ImageDraw.Draw(im)
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 28)
        draw.text((144,230),text,fill="white",font=font,anchor="mm")
        return np.asarray(im)

    def test_digit_before_or_after_multiplier(self):
        for count in range(1,6):
            for text in (f"{count}x",f"x{count}"):
                with self.subTest(text=text):
                    self.assertEqual(badge(self.tile(text)), count)

    def test_require_both_symbols(self):
        for text in ("44","xx","4","x","0x"):
            self.assertIsNone(badge(self.tile(text)))
