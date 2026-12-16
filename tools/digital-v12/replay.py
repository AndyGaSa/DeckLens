"""Generate development fixtures locally from the card catalog. No player photos."""

import io
import json
import sys
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import digital_corner as dc
import vision


def fixture(lines, font, size, quality):
    poster = Image.new("RGB", (654, 742), "#43424f")
    draw = ImageDraw.Draw(poster)
    digit = ImageFont.truetype(font, size)
    caption = ImageFont.truetype("DejaVuSans-Bold.ttf", 12)
    items = []
    for j, (key, n) in enumerate(lines.items()):
        x = 24 + (j - 1) % 6 * 103 if j else 24
        y = 246 + (j - 1) // 6 * 165 if j else 16
        w, h = (94, 131) if j else (151, 212)
        with Image.open(Path("cache/cards") / (key + ".jpg")) as card:
            poster.paste(card.resize((w, h)), (x, y))
        if not j or (j - 1) % 6 != 4:
            quad = (
                np.array([[x, y], [x + w, y], [x + w, y + h], [x, y + h]]) / [654, 742]
            ).tolist()
            items.append({"id": key, "qty": 1, "quad": quad, "excluded": False})
        if not j:
            continue
        draw.rounded_rectangle((x + 52, y + 101, x + 90, y + 127), 4, fill="#0b1814")
        draw.text(
            (x + 71, y + 114), "×" + str(n), font=digit, fill="white", anchor="mm"
        )
        draw.text((x + 47, y + 145), key, font=caption, fill="white", anchor="mm")
    out = io.BytesIO()
    poster.save(out, format="JPEG", quality=quality)
    return out.getvalue(), {"mode": "digital", "items": items, "rotation": 0}


if __name__ == "__main__":
    lines = {
        s.split("x")[1]: int(s.split("x")[0])
        for s in Path(__file__).with_name("reference.txt").read_text().splitlines()
    }
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_bytes(fixture(lines, "DejaVuSans-Bold.ttf", 14, 78)[0])
    for font in ["DejaVuSans-Bold.ttf", "LiberationSans-Bold.ttf", "OpenSans-Bold.ttf"]:
        for size in (13, 15):
            for quality in (58, 85):
                data, scan = fixture(lines, font, size, quality)
                im = cv.imdecode(np.frombuffer(data, np.uint8), 1)
                result = dc.apply(im, scan, vision.catalog())
                got = {r["id"]: r["qty"] for r in result["items"] if not r["excluded"]}
                errors = sum(got.get(k) != lines.get(k) for k in set(got) | set(lines))
                print(
                    json.dumps(
                        {
                            "font": font,
                            "size": size,
                            "quality": quality,
                            "errors": errors,
                        }
                    ),
                    flush=True,
                )
