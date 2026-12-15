import hashlib
import io
import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageDraw

from perceptual_check import compare_pixels, run


def sample(quality=95, change=None):
    im = Image.new("RGB", (256, 360), "white")
    d = ImageDraw.Draw(im)
    d.rectangle((15, 15, 240, 260), fill="red" if change != "large" else "black")
    if change == "small":
        d.rectangle((0, 0, 5, 80), fill="black")
    buf = io.BytesIO()
    im.save(buf, format="JPEG", quality=quality)
    return buf.getvalue()


class PerceptualTest(unittest.TestCase):
    def test_examples(self):
        a = sample()
        self.assertEqual(compare_pixels(a, sample(80))[0], "visually_same_or_reencoded")
        self.assertEqual(compare_pixels(a, sample(change="large"))[0], "materially_different")
        self.assertEqual(compare_pixels(a, sample(change="small"))[0], "ambiguous")
        self.assertEqual(compare_pixels(a, b"broken")[0], "ambiguous")

    def test_authoritative_hashes(self):
        with tempfile.TemporaryDirectory() as loc:
            root = Path(loc)
            for x in ("code", "dot"):
                (root / x / "cards").mkdir(parents=True)
            a, b = sample(80), sample()
            path = "cards/A.jpg"
            ca, db = (hashlib.sha256(x).hexdigest() for x in (a, b))
            rows = [{"archivo": path, "Codex_5472": ca, "Dot_5444": db}]
            for x in ("code", "dot"):
                (root / x / path).write_bytes(b)
            check = lambda: run(rows, {path: ca}, [root / "code"], [root / "dot"])["pairs"][0]
            self.assertEqual(check()["result"], "missing_comparator_bytes")
            self.assertTrue(check()["dot_verified"])
            self.assertFalse(check()["codex_verified"])
            (root / "code" / path).write_bytes(a)
            self.assertEqual(check()["result"], "visually_same_or_reencoded")
