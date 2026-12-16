"""One fixed public development image. No writes or inference overrides."""

import hashlib
import json
import os
import sys
from collections import Counter
from pathlib import Path

import cv2 as cv
import numpy as np
from gold_reference import DIGEST, EXPECTED

sys.path.insert(0, sys.argv[1])
import digital_quantity_v7 as reader

import vision

raw = (Path(sys.argv[2]) / "new-001.jpg").read_bytes()
if hashlib.sha256(raw).hexdigest() != DIGEST:
    sys.exit("Unexpected image")
image = cv.imdecode(np.frombuffer(raw, np.uint8), cv.IMREAD_COLOR)
os.environ["DECKLENS_DIGITAL_QUANTITY_V7"] = "off"
scan = vision.analyze(image)
cards = vision.catalog()
layout, proposals = reader.project(image, scan, cards)
if layout != "pill":
    sys.exit("Unexpected layout")
frame = np.ascontiguousarray(np.rot90(image, -scan["rotation"]))
dims = np.float32(frame.shape[1::-1])
rows = scan["items"]
counts = Counter()
records = []
for slot, (key, expected) in enumerate(EXPECTED.items()):
    indexes = [i for i, r in enumerate(rows) if r["id"] == key and not r["excluded"]]
    if len(indexes) != 1:
        records.append({"slot": slot, "active": len(indexes)})
        continue
    i = indexes[0]
    row = rows[i]
    q = np.float32(row["quad"]) * dims
    value = proposals.get(i, {}).get("quantity")
    counts[key] = value or row["qty"]
    record = {
        "slot": slot,
        "expected": expected,
        "base": row["qty"],
        "proposal": value,
        "top_right": np.round(q[1], 2).tolist(),
        "die": bool(row.get("die")),
    }
    # Sensitivity to one-pixel translations, outside the decision path.
    votes = Counter()
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            patch = reader._roi(frame, q + np.float32([dx, dy]))
            badge = reader._badge(patch, "pill")
            digit = reader._match(badge[0], "123456789") if badge else None
            votes[digit or ("reject" if badge else "absent")] += 1
            if dx == dy == 0:
                record["roi_hash"] = hashlib.sha256(patch.tobytes()).hexdigest()[:16]
                if badge:
                    record["top2"] = [
                        [round(loss, 5), char]
                        for loss, char in reader._rank(badge[0])[:2]
                    ]
    record["local_votes"] = votes
    records.append(record)
print(
    json.dumps(
        {
            "proposals": len(proposals),
            "unexpected": sum(
                not row["excluded"] and row["id"] not in EXPECTED for row in rows
            ),
            "slots": records,
        },
        indent=2,
    )
)
