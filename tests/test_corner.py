import copy
import unittest
from unittest.mock import patch

import numpy as np

import digital_corner as dc


class Corner(unittest.TestCase):
    def setUp(self):
        self.frame = np.zeros((480, 720, 3), np.uint8)
        self.cards = {}
        self.items = []
        self.badges = []
        self.names = []
        for i in range(8):
            x, y = 15 + 120 * (i % 4), 10 + 180 * (i // 4)
            quad = np.float32([[x, y], [x + 100, y], [x + 100, y + 140], [x, y + 140]])
            code = f"OP01-{i + 1:03}"
            self.cards[code] = {"kind": "Character", "color": "Red", "key": code}
            self.badges.append((i % 4 + 1, quad))
            self.names.append(code)
            self.items.append(
                {
                    "id": code,
                    "quad": (quad / [720, 480]).tolist(),
                    "qty": 1,
                    "excluded": False,
                }
            )
        self.cards["lead"] = {"kind": "Leader", "color": "Red"}
        self.items.append({"id": "lead", "qty": 1, "excluded": False})
        self.scan = {"mode": "digital", "items": self.items, "rotation": 0}

    def apply(self):
        with (
            patch.object(dc, "cells", return_value=self.badges),
            patch.object(dc, "labels", return_value=self.names),
        ):
            dc.apply(self.frame, self.scan, self.cards)

    def test_metahub_white_pills(self):
        from PIL import Image, ImageDraw, ImageFont

        image = Image.fromarray(self.frame)
        draw = ImageDraw.Draw(image)
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 17)
        for qty, quad in self.badges:
            x, y = map(int, quad[0])
            draw.rounded_rectangle((x-5, y-7, x+38, y+24), 15, fill="white")
            draw.text((x+9, y+9), "×", font=font, fill="black", anchor="mm")
            draw.text((x+24, y+9), str(qty), font=font, fill="black", anchor="mm")
        self.frame = np.asarray(image)
        self.apply()
        self.assertEqual([item["qty"] for item in self.items], [1, 2, 3, 4] * 2 + [1])

    def test_metahub_ignores_plain_white_corner(self):
        self.frame[3:35, 10:54] = 255
        self.assertIsNone(dc.metahub_badge(self.frame, self.badges[0][1]))

    def test_small_metahub_three_without_optional_fonts(self):
        # Thresholded 32 × 44 badge on the 8-cost card, Young_TDB 2134948646349381723.
        bits = bytes.fromhex(
            "0001c8f0000003fffffc0000fffffff0003fffffff8007fffffffc00ffffffff"
            "f01fffffffff01fffffffff83fffffffffc7fffffc7ffc7fffff01ffe7ffffe0"
            "0ffefff18c007feffe004387feffe007f0ffefff00fc0ffffff81fc1ffffff00"
            "fc0fffffe007f87feffe004387fe7ff18c007fe7ffffe00ffe7fffff00ffc3ff"
            "fff83ffc3fffffffff81fffffffff80fffffffff007fffffffe003fffffffc00"
            "1fffffff00007fffffc00000fffff000"
        )
        badge = np.unpackbits(np.frombuffer(bits, dtype=np.uint8)).reshape(32, 44)
        self.frame[3:35, 10:54] = badge[:, :, None] * 255
        with patch.object(dc, "_templates", return_value=dc._templates()[:26]):
            self.assertEqual(dc.metahub_badge(self.frame, self.badges[0][1]), 3)

    def test_blank_and_photos(self):
        self.assertFalse(dc.cells(self.frame, self.items, self.cards))
        self.scan["mode"] = "photo"
        before = copy.deepcopy(self.scan)
        self.apply()
        self.assertEqual(self.scan, before)

    def test_disagree_or_absent_text(self):
        before = copy.deepcopy(self.scan)
        self.names = [None] * 8
        self.apply()
        self.assertEqual(self.scan, before)

    def test_protect_counts_and_limits(self):
        self.items[1]["qty"] = 3
        self.items[2]["excluded"] = True
        self.badges[3] = (9, self.badges[3][1])
        self.apply()
        self.assertEqual([r["qty"] for r in self.items], [1, 3, 1, 1, 1, 2, 3, 4, 1])

    def test_missing_column(self):
        del self.items[6], self.items[2]
        self.cards[self.names[6]]["color"] = "Green"
        self.apply()
        self.assertEqual(self.items[-1]["id"], self.names[2])
        self.assertEqual(self.items[-1]["qty"], 3)
        self.assertNotIn(self.names[6], [r["id"] for r in self.items])

    def test_caption_disagreement(self):
        self.items[1].update(id="OP01-099",matches=3)
        with patch.object(dc,"cells",return_value=self.badges), patch.object(
                dc,"labels",side_effect=[self.names,[self.names[1]]]):
            dc.apply(self.frame,self.scan,self.cards)
        self.assertEqual(self.items[1]["id"],self.names[1])
        self.assertEqual(self.items[1]["qty"],2)
        self.assertEqual(self.items[1]["previousId"],"OP01-099")

    def test_strong_confirmed_front_needs_no_manual_review(self):
        self.items[1].update(matches=10,review=True)
        self.apply()
        self.assertEqual(self.items[1]["qty"],2)
        self.assertFalse(self.items[1]["review"])
