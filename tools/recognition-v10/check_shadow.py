"""Offline diagnostic only. Run against the pinned digital-v7 release."""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import sys

import cv2 as cv
import numpy as np
from gold_reference import DIGEST, EXPECTED

sys.path.insert(0, sys.argv[1])
import vision

raw = (Path(sys.argv[2]) / "new-001.jpg").read_bytes()
if hashlib.sha256(raw).hexdigest() != DIGEST:
    raise SystemExit("Unexpected image")
image = cv.imdecode(np.frombuffer(raw, np.uint8), cv.IMREAD_COLOR)
os.environ["DECKLENS_DIGITAL_QUANTITY_V7"] = "off"
base = vision.analyze(image)
os.environ["DECKLENS_DIGITAL_QUANTITY_V7"] = "shadow"
shadow = vision.analyze(image)
before, projected = Counter(), Counter()
proposals = changed = 0
for row in shadow["items"]:
    badge = row.pop("digitalQuantityV7", None)
    if badge:
        if badge["layout"] != "pill" or row["excluded"]:
            raise SystemExit("Unexpected proposal")
        proposals += 1
        changed += badge["quantity"] != row["qty"]
    if not row["excluded"]:
        before[row["id"]] += row["qty"]
        projected[row["id"]] += badge["quantity"] if badge else row["qty"]
if shadow != base or base["mode"] != "digital":
    raise SystemExit("Shadow parity or mode failure")
codes = set(EXPECTED) | set(projected)
regressions = sum(abs(projected[k]-EXPECTED.get(k,0)) > abs(before[k]-EXPECTED.get(k,0))
                  for k in codes)
print(json.dumps(dict(proposals=proposals, changes=changed, base_exact=before==EXPECTED,
                      projection_exact=projected==EXPECTED, regressions=regressions,
                      missing=len(set(EXPECTED)-set(projected)),
                      extra=len(set(projected)-set(EXPECTED)),
                      wrong_quantity=sum(projected[k]!=EXPECTED[k] for k in set(EXPECTED)&set(projected)))))
if projected != EXPECTED or regressions or not proposals:
    sys.exit(1)
