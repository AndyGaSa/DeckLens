"""Diagnostic using previously located fronts, not ground truth polygons."""

import json, sys
from pathlib import Path
import cv2 as cv
import numpy as np
import pose_net

cv.setNumThreads(1)
print("case,matched,admitted,other_code_admitted")
for p in sorted(Path(sys.argv[1]).glob("*.json")):
    f, t, s = json.loads(p.read_text())
    gray = np.rot90(cv.imread(f, 0), -s["rotation"])
    rows = [
        r
        for r in s["items"]
        if not r["excluded"]
        and r.get("quad")
        and r["id"] in t
        and r.get("matches", 0) >= 12
        and pose_net.reference(r["key"]) is not None
    ]
    positives = negatives = 0
    for i, r in enumerate(rows):
        q = np.float32(r["quad"]) * np.float32(gray.shape[::-1])
        other = next(j for j in rows[i:] + rows[:i] if j["id"] != r["id"])
        positives += int(pose_net.score(pose_net.evidence(gray, r["key"], q)) >= 0.90)
        negatives += int(
            pose_net.score(pose_net.evidence(gray, other["key"], q)) >= 0.90
        )
    print(p.stem, len(rows), positives, negatives, sep=",")
