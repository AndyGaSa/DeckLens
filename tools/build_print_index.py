import argparse
import hashlib
import json
from pathlib import Path

import cv2 as cv
import numpy as np

from geometry import extract
from print_index import PACK, signature


def load_image(path, digest):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError(f"Unexpected digest for {path.name}")
    image = cv.imdecode(np.frombuffer(raw, np.uint8), cv.IMREAD_COLOR)
    if image is None:
        raise ValueError(f"Invalid image in {path.name}")
    return cv.resize(image, (210, 294), interpolation=cv.INTER_AREA)


def build(directory, output):
    records = json.loads(Path(__file__).with_name("print_sources.json").read_text())
    keys = []
    points = []
    descriptors = []
    owners = []
    signatures = []
    for record in records:
        key = record["key"]
        tile = load_image(directory / key, record["sha256"])
        pts, features = extract(cv.cvtColor(tile, cv.COLOR_BGR2GRAY), 420)
        y = pts[:, 1]
        keep = (y < 118) | ((y > 166) & (y < 237))
        pts = pts[keep][:200]
        if len(pts) < 8 or key in keys:
            raise ValueError(f"Unusable print {key}")
        points.append(pts)
        descriptors.append(features[keep][:len(pts)])
        owners.extend([len(keys)] * len(pts))
        signatures.append(signature(tile))
        keys.append(key)
    quantized = np.clip(np.rint(np.vstack(descriptors) * 48), 0, 15).astype(np.uint8)
    np.savez_compressed(
        output,
        keys=keys,
        points=np.rint(np.vstack(points) * 8).astype(np.uint16),
        owners=np.uint16(owners),
        descriptors=(quantized[:, ::2] << 4) | quantized[:, 1::2],
        signatures=signatures
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--output", type=Path, default=PACK)
    args = parser.parse_args()
    build(args.directory, args.output)
