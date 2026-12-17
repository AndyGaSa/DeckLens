import copy
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

import cv2 as cv
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import kaizoku


class Kaizoku(unittest.TestCase):
    def setUp(self):
        self.codes = [f"OP01-{i:03}" for i in range(1, 15)]
        self.cards = {code: {"kind": "Character", "key": code} for code in self.codes[:-1]}
        self.cards[self.codes[0]]["kind"] = "Leader"
        self.counts = dict(zip(self.codes, [1] + [4] * 12 + [2]))
        self.frame = np.zeros((900, 920, 3), np.uint8)
        self.cells = []
        self.rows = []
        for i, (code, qty) in enumerate(self.counts.items()):
            x, y = 10 + i % 5 * 182, 20 + i // 5 * 270
            q = np.float32([[x, y], [x + 176, y], [x + 176, y + 246], [x, y + 246]])
            self.cells.append((qty, q))
            if code in self.cards:
                self.rows.append(dict(id=code, key=code, qty=1, excluded=False, matches=40,
                                      quad=(q / [920, 900]).tolist()))
        self.scan = dict(mode="digital", rotation=0, items=self.rows)

    def url(self, counts=None):
        data = counts if counts is not None else self.counts
        return "https://www.cardkaizoku.com/deckbuilder?" + urlencode({
            "game": "onepiece", "deck": "|".join(f"{n}x{code}" for code, n in data.items())
        })

    def apply(self, first=None, second=None, qr=None):
        with (
            patch.object(kaizoku, "grid", return_value=self.cells),
            patch.object(kaizoku, "labels", side_effect=[
                list(self.counts) if first is None else first,
                list(self.counts) if second is None else second]),
            patch.object(kaizoku, "qr_deck", return_value=qr),
            patch.object(kaizoku, "verify_caption", return_value=None),
        ):
            return kaizoku.apply(self.frame, self.scan, self.cards)

    def test_partial_text_requires_full_qr_agreement(self):
        names = list(self.counts)
        names[5:13] = [None] * 8
        self.assertIsNone(self.apply(first=names, second=names))
        result = self.apply(first=names, second=names, qr=self.counts)
        self.assertEqual(result["kaizoku"], "qr")
        stale = {**self.counts, self.codes[2]: 3, self.codes[-1]: 3}
        self.assertIsNone(self.apply(first=names, second=names, qr=stale))
        names[4] = None
        self.assertIsNone(self.apply(first=names, second=names, qr=self.counts))

    def test_strict_qr(self):
        url = self.url()
        self.assertEqual(kaizoku.parse_deck(url, self.cards), self.counts)
        for invalid in (
            url.replace("www.cardkaizoku.com", "cardkaizoku.com.example.com"),
            url.replace("https://", "http://"),
            url.replace("game=onepiece", "game=pokemon"),
            url + "&deck=1xOP01-001",
            url + "%7C1xOP01-001",
            url.replace("4xOP01-002", "5xOP01-002"),
            url.replace("4xOP01-002", "3xOP01-002"),
            url.replace("OP01-002", "not-a-code"),
            url.replace("1xOP01-001", "2xOP01-001"),
        ):
            self.assertIsNone(kaizoku.parse_deck(invalid, self.cards), invalid)

    def test_visual_exact_with_missing_catalog_entry(self):
        original = copy.deepcopy(self.scan)
        result = self.apply()
        self.assertEqual(result["kaizoku"], "visual")
        self.assertEqual({r["id"]: r["qty"] for r in result["items"]}, self.counts)
        self.assertTrue(result["items"][-1]["unknownCatalog"])
        self.assertTrue(result["items"][-1]["review"])
        self.assertEqual(self.scan, original)

    def test_qr_confirms_unknown_read_once(self):
        second = list(self.counts)
        second[-1] = None
        self.assertIsNone(self.apply(second=second))
        result = self.apply(second=second, qr=self.counts)
        self.assertEqual(result["kaizoku"], "qr")
        self.assertEqual({r["id"]: r["qty"] for r in result["items"]}, self.counts)

    def test_stale_qr_does_not_override_badges(self):
        stale = {**self.counts, self.codes[2]: 3, self.codes[-1]: 3}
        result = self.apply(qr=stale)
        self.assertEqual(result["kaizoku"], "visual")
        self.assertEqual({r["id"]: r["qty"] for r in result["items"]}, self.counts)
        second = list(self.counts)
        second[-1] = None
        self.assertIsNone(self.apply(second=second, qr=stale))

    def test_qr_corroborates_strong_front_despite_ocr_conflict(self):
        names = list(self.counts)
        names[2] = "OP99-999"
        result = self.apply(first=names, second=names, qr=self.counts)
        self.assertEqual(result["kaizoku"], "qr")
        self.assertEqual({r["id"]: r["qty"] for r in result["items"]}, self.counts)
        stale = {**self.counts, self.codes[2]: 4, self.codes[3]: 3, self.codes[-1]: 3}
        self.assertIsNone(self.apply(first=names, second=names, qr=stale))

    def test_conflicts_and_unrelated_photos(self):
        first = list(self.counts)
        first[2] = "OP99-999"
        self.assertIsNone(self.apply(first=first, second=first))
        self.scan["mode"] = "photo"
        with patch.object(kaizoku, "grid") as grid:
            self.assertIsNone(kaizoku.apply(self.frame, self.scan, self.cards))
            grid.assert_not_called()
        self.scan["mode"] = "digital"
        with patch.dict("os.environ", {"DECKLENS_KAIZOKU": "0"}):
            self.assertIsNone(kaizoku.apply(self.frame, self.scan, self.cards))

    def test_low_resolution_caption_fallback(self):
        frame = cv.resize(self.frame, None, fx=.5, fy=.5)
        cells = [(qty, q * .5) for qty, q in self.cells]
        names = list(self.counts)
        with (
            patch.object(kaizoku, "grid", return_value=cells),
            patch.object(kaizoku, "labels", return_value=[None] * len(cells)),
            patch.object(kaizoku, "qr_deck", return_value=None),
            patch.object(kaizoku, "enhanced_labels", return_value=names) as enhanced,
        ):
            result = kaizoku.apply(frame, self.scan, self.cards)
            self.assertTrue(result["enhancedCaption"])
            self.assertEqual({r["id"]: r["qty"] for r in result["items"]}, self.counts)
            self.assertEqual(enhanced.call_count, 2)
            with patch.dict("os.environ", {"DECKLENS_KAIZOKU_ENHANCE": "0"}):
                self.assertIsNone(kaizoku.apply(frame, self.scan, self.cards))
            self.assertEqual(enhanced.call_count, 2)

    def test_low_resolution_caption_conflict_is_rejected(self):
        frame = cv.resize(self.frame, None, fx=.5, fy=.5)
        cells = [(qty, q * .5) for qty, q in self.cells]
        first = list(self.counts)
        second = first.copy()
        second[-1] = "OP99-999"
        with (
            patch.object(kaizoku, "grid", return_value=cells),
            patch.object(kaizoku, "labels", return_value=[None] * len(cells)),
            patch.object(kaizoku, "qr_deck", return_value=None),
            patch.object(kaizoku, "enhanced_labels", side_effect=[first,second]),
            patch.object(kaizoku, "verify_caption", return_value=None),
        ):
            self.assertIsNone(kaizoku.apply(frame, self.scan, self.cards))

    def test_dark_upper_right_single_digit(self):
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 29)
        for qty in range(1, 5):
            tile = Image.new("RGB", (210, 294), (90, 150, 200))
            draw = ImageDraw.Draw(tile)
            draw.rounded_rectangle((150, 25, 201, 75), radius=8, fill=(18, 19, 20))
            box = font.getbbox(str(qty))
            draw.text((176 - (box[2] + box[0]) / 2, 50 - (box[3] + box[1]) / 2),
                      str(qty), font=font, fill=(255, 255, 255))
            self.assertEqual(kaizoku.badge(cv.cvtColor(np.array(tile), cv.COLOR_RGB2BGR)), qty)
        self.assertIsNone(kaizoku.badge(np.ones((294, 210, 3), dtype=np.uint8) * 230))

    def test_footless_one_without_matching_font(self):
        tile = np.full((294, 210, 3), 90, dtype=np.uint8)
        tile[25:76, 150:202] = 18
        cv.rectangle(tile, (178, 39), (182, 60), (255, 255, 255), -1)
        cv.line(tile, (173, 43), (180, 39), (255, 255, 255), 2)
        with patch.object(kaizoku, "_match", return_value=None):
            self.assertEqual(kaizoku.badge(tile), 1)

    def test_badge_ocr_requires_two_matching_digits(self):
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 29)
        tile = Image.new("RGB", (210, 294), (90, 150, 200))
        draw = ImageDraw.Draw(tile)
        draw.rectangle((150, 25, 201, 75), fill=(18, 19, 20))
        box = font.getbbox("3")
        draw.text((176 - (box[2] + box[0]) / 2, 50 - (box[3] + box[1]) / 2),
                  "3", font=font, fill=(255, 255, 255))
        image = cv.cvtColor(np.array(tile), cv.COLOR_RGB2BGR)
        with patch("subprocess.check_output", side_effect=[b"3\n", b"3\n"]):
            self.assertEqual(kaizoku.badge_ocr(image), 3)
        with patch("subprocess.check_output", side_effect=[b"3\n", b"2\n"]):
            self.assertIsNone(kaizoku.badge_ocr(image))
        with patch("subprocess.check_output") as run:
            self.assertIsNone(kaizoku.badge_ocr(np.zeros_like(image)))
            run.assert_not_called()

    def test_grid_reads_the_missing_cell(self):
        frame = self.frame.copy()
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 29)
        for qty, q in self.cells:
            tile = Image.new("RGB", (210, 294), (90, 150, 200))
            draw = ImageDraw.Draw(tile)
            draw.rectangle((150, 25, 201, 75), fill=(18, 19, 20))
            box = font.getbbox(str(qty))
            draw.text((176 - (box[2] + box[0]) / 2, 50 - (box[3] + box[1]) / 2),
                      str(qty), font=font, fill=(255, 255, 255))
            x, y = q[0].astype(int)
            w, h = (q[2] - q[0]).astype(int)
            frame[y:y+h, x:x+w] = cv.resize(cv.cvtColor(np.array(tile), cv.COLOR_RGB2BGR), (w, h))
        self.assertEqual([qty for qty, _ in kaizoku.grid(frame, self.rows)], list(self.counts.values()))


if __name__ == "__main__":
    unittest.main()


class GuidedCaptions(unittest.TestCase):
    def test_only_unique_malformed_codes_can_be_repaired(self):
        from printed_code import constrained_code

        codes = {"EB01-004", "EB01-005"}
        self.assertEqual(constrained_code("E601-005", codes), "EB01-005")
        self.assertEqual(constrained_code("EB01-006", codes), "EB01-006")
        self.assertIsNone(constrained_code("EB01-00S", codes))
        self.assertIsNone(constrained_code("E601-005", None))
        self.assertIsNone(constrained_code("E601-00S", codes))

    def test_secondary_qr_decoder(self):
        value = "https://www.cardkaizoku.com/deckbuilder?game=onepiece"
        tile = cv.QRCodeEncoder_create().encode(value)
        qr = cv.resize(tile, None, fx=3, fy=3, interpolation=cv.INTER_NEAREST)
        self.assertEqual(kaizoku.small_qr(qr), value)
        self.assertIsNone(kaizoku.small_qr(np.zeros_like(qr)))
