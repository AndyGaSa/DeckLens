import argparse
import json
import os
from collections import Counter
from pathlib import Path
from unittest.mock import patch

import cv2 as cv
import numpy as np

from geometry import locate
from tools.build_print_index import load_image


def sheet(records, directory, distorted):
    frame = np.full((1600, 1175, 3), 23, dtype=np.uint8)
    centers = []
    for position, record in enumerate(records):
        tile = load_image(directory / record["key"], record["sha256"])
        x = position % 5 * 235 + 12
        y = position // 5 * 320 + 13
        frame[y:y + 294, x:x + 210] = tile
        centers.append((x + 105, y + 147))
    centers = np.float32(centers)
    if distorted:
        matrix = cv.getRotationMatrix2D((587.5, 800), -2.8, 0.85)
        frame = cv.warpAffine(frame, matrix, (1175, 1600))
        frame = cv.convertScaleAbs(frame, alpha=0.77, beta=25)
        encoded = cv.imencode(".jpg", frame, [cv.IMWRITE_JPEG_QUALITY, 74])[1]
        frame = cv.imdecode(encoded, cv.IMREAD_COLOR)
        centers = cv.transform(centers[None], matrix)[0]
    return frame, centers


def score(records, centers, hits):
    results = Counter()
    for record, center in zip(records, centers, strict=True):
        expected = record["key"].split("_")[0]
        found = next(
            (key.split("_")[0] for _, key, quad in hits if np.linalg.norm(quad.mean(0) - center) < 54),
            None
        )
        if found is None:
            results["missing"] += 1
        elif found == expected:
            results["correct"] += 1
        else:
            results["wrong"] += 1
    return results


def compare(directory):
    records = json.loads(Path(__file__).with_name("print_sources.json").read_text())
    for distorted in (False, True):
        for enabled in (False, True):
            totals = Counter(correct=0, missing=0, wrong=0)
            with patch.dict(os.environ, DECKLENS_PRINT_INDEX=str(int(enabled))):
                for start in range(0, len(records), 25):
                    batch = records[start:start + 25]
                    frame, centers = sheet(batch, directory, distorted)
                    totals.update(score(batch, centers, locate(frame)))
            yield dict(distorted=distorted, enabled=enabled, **totals)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    for result in compare(parser.parse_args().directory):
        print(json.dumps(result), flush=True)
