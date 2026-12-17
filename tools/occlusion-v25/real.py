"""Measure public photos already normalized by sources.post, without storing images."""

import hashlib, json, sys
from pathlib import Path
from unittest.mock import patch
import cv2 as cv
import app, idle_training, instances

cv.setNumThreads(1)
print("post,exact,missing_codes,extra_codes,wrong_counts,instance_searches")
for name in ["eu25.json", "eu22.json"]:
    for r in json.load(open(name)):
        pid = r["url"].split("/")[-1]
        path = next(
            p
            for p in Path(sys.argv[1]).glob(pid + "-*.jpg")
            if hashlib.sha256(p.read_bytes()).hexdigest() == r["sha256"]
        )
        with patch.object(
            instances, "candidates", wraps=instances.candidates
        ) as detect:
            scan = app.read_print(cv.imread(str(path)), "auto")
        print(
            pid,
            *idle_training.score_scan(scan, r["truth"]),
            detect.call_count,
            sep=",",
            flush=True,
        )
