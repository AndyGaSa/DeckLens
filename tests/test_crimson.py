import unittest
from unittest.mock import patch
import cv2 as cv
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import crimson
import vision


class Badges(unittest.TestCase):
    def test_digits_and_wrong_background(self):
        for color in ("#a81836", "#176899"):
            for n in "1234":
                image = Image.new("RGB", (230, 320), "#242427")
                draw = ImageDraw.Draw(image)
                draw.regular_polygon((165, 240, 50), 6, fill=color)
                draw.text(
                    (165, 240),
                    n,
                    font=ImageFont.truetype("DejaVuSans-Bold.ttf", 44),
                    anchor="mm",
                    fill="white",
                )
                tile = cv.cvtColor(np.array(image), cv.COLOR_RGB2BGR)
                tile = cv.imdecode(cv.imencode(".jpg", tile, [1, 60])[1], 1)
                result = crimson.digit(tile, [[0, 0], [200, 0], [200, 280], [0, 280]])
                if color == "#176899":
                    self.assertFalse(result)
                else:
                    self.assertEqual(result[0][0][1], n)

    def test_incomplete_badges_and_overflow_abstain(self):
        frame = np.zeros((600, 1000, 3), np.uint8)
        cards = {"L": {"kind": "Leader"}}
        for size, limit, want in [(12, 12, 4), (12, 8, 1), (13, 13, 1)]:
            rows = [dict(id="L", qty=1)]
            for i in range(size):
                x, y = i % 5 * 0.18, i // 5 * 0.27
                rows.append(
                    dict(
                        id=str(i),
                        qty=1,
                        quad=[[x, y], [x + 0.1, y], [x + 0.1, y + 0.23], [x, y + 0.23]],
                    )
                )
            badges = [[((0.08, "4"), (0.29, "6"), 52, 55)]] * limit + [[]] * (
                size - limit
            )
            with patch.object(crimson, "digit", side_effect=badges):
                crimson.apply(frame, rows, cards)
            self.assertEqual(rows[1]["qty"], want)
            self.assertEqual(rows[0]["qty"], 1)

    def test_leader_colors_survive_cached_provider_error(self):
        entry = {
            "id": "ST13-003",
            "kind": "Leader",
            "color": "Yellow",
            "name": "Monkey.D.Luffy",
        }
        with (
            patch.object(vision.json, "loads", return_value={"ST13-003": entry}),
            patch.object(vision.supplemental, "entries", return_value={}),
            patch.object(vision.Path, "read_text", return_value="{}"),
        ):
            self.assertEqual(
                vision.base_catalog.__wrapped__()["ST13-003"]["color"], "Black Yellow"
            )
