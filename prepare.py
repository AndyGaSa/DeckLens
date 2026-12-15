"""Build a local reference library. Run from the project directory."""

import hashlib
import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import cv2
import numpy as np

ROOT = Path("cache")
CARDS = ROOT / "cards"
MODEL = "https://media.githubusercontent.com/media/onnx/models/main/validated/vision/classification/mobilenet/model/mobilenetv2-7.onnx"


def fetch(url):
    return subprocess.check_output(
        ["curl", "-fsS", "--max-time", "25", "--max-filesize", "18000000", url],
        stderr=subprocess.DEVNULL,
    )


def catalog():
    refs = {}
    for group in ("allSetCards", "allSTCards", "allPromos"):
        for c in json.loads(fetch(f"https://optcgapi.com/api/{group}/")):
            code, key = c["card_set_id"], c["card_image_id"]
            if not (
                code
                and key
                and re.fullmatch(r"[A-Z0-9]+-\d{3}", code)
                and re.fullmatch(re.escape(code) + r"(_[a-zA-Z0-9]+)?", key)
            ):
                continue
            url = c["card_image"] or ""
            if not url:
                url = f"https://optcgapi.com/media/static/Card_Images/{key}.jpg"
            if not url.startswith("https://optcgapi.com/media/static/Card_Images/"):
                continue
            if key in refs:
                if refs[key].get("url") == url:
                    continue
                key = code + "_v" + hashlib.sha1(url.encode()).hexdigest()[:9]
            refs.setdefault(
                key,
                {
                    "id": code,
                    "url": url,
                    "name": c["card_name"].split(" (Alternate")[0],
                    "color": c["card_color"],
                    "kind": c["card_type"],
                    "cost": c["card_cost"],
                },
            )
    # Distinct official prints with absent or duplicated artwork IDs upstream.
    for key in ("EB05-034_p1", "ST21-003_p3", "OP18-093_p1"):
        code = key.split("_")[0]
        if code in refs:
            refs[key] = {
                **refs[code],
                "url": f"https://en.onepiece-cardgame.com/images/cardlist/card/{key}.png",
            }
    # Regional art variants may not yet be indexed by the English provider.
    for key in ("OP13-043_p1",):
        code = key.split("_")[0]
        if code in refs:
            refs[key + "_jp"] = {
                **refs[code],
                "url": f"https://www.onepiece-cardgame.com/images/cardlist/card/{key}.png",
            }
    (ROOT / "catalog.json").write_text(json.dumps(refs, ensure_ascii=False))
    return refs


def download(key):
    path = CARDS / f"{key}.jpg"
    if path.exists():
        return True
    for url in (
        refs[key]["url"],
        f"https://en.onepiece-cardgame.com/images/cardlist/card/{key}.png",
    ):
        try:
            im = cv2.imdecode(np.frombuffer(fetch(url), np.uint8), 1)
            if im is not None and 0.62 < im.shape[1] / im.shape[0] < 0.8:
                return cv2.imwrite(
                    str(path),
                    cv2.resize(im, (210, 294), interpolation=cv2.INTER_AREA),
                    [1, 91],
                )
        except subprocess.CalledProcessError:
            pass
    return False


if __name__ == "__main__":
    CARDS.mkdir(exist_ok=True, parents=True)
    model = ROOT / "model.onnx"
    if not model.exists():
        model.write_bytes(fetch(MODEL))
    assert (
        hashlib.sha256(model.read_bytes()).hexdigest()
        == "c1c513582d56afceff8516c73804e484c81c6a830712ab6d682253f4a3cd042f"
    )
    refs = catalog()
    print(len(refs), flush=True)
    keys = sorted(refs, key=lambda k: ("_" in k, k), reverse=False)
    with ThreadPoolExecutor(8) as pool:
        for i, ok in enumerate(pool.map(download, keys)):
            if i % 100 == 0:
                print(i, flush=True)
    import vision

    vision.build()
    import geometry

    geometry.build()
