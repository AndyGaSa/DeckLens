"""One real scanner call per known-public V5 diagnostic. Never opens V6 holdback."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time

import cv2 as cv
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))

def sha_file(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()

def analyze(cache,media):
    import vision
    from digital_grid_v6 import geometry
    from digital_corner_v4 import apply_corner
    from copy import deepcopy
    manifest=json.loads((ROOT/"tools/recognition-v5/circular_manifest.json").read_text())
    for key in list(os.environ):
        if key.startswith("DECKLENS_"):del os.environ[key]
    os.environ["DECKLENS_DIGITAL_GRID_V6"]="shadow"
    cv.setNumThreads(1)
    vision.ROOT=cache;vision.CARDS=cache/"cards"
    records=[]
    for case in manifest:
        jpeg=media/(case["sha256"]+".jpg")
        if sha_file(jpeg)!=case["sha256"]:raise ValueError("known diagnostic image digest mismatch")
        image=cv.imread(str(jpeg))
        t=time.perf_counter(); scan=vision.analyze(image);elapsed=1000*(time.perf_counter()-t)
        cards=vision.catalog()
        baseline=Counter()
        for row in scan["items"]:
            if not row.get("excluded") and cards.get(row["id"],{}).get("kind")!="Leader":
                baseline[row["id"]]+=row["qty"]
        frozen=apply_corner(image,deepcopy(scan),cards)
        projected=dict(baseline)
        diag=scan.get("digitalGridV6",{})
        projected.update(diag.get("projection",{}))
        expected={r["code"]:r["qty"] for r in case["cards"]}
        diff=lambda c:{k:[expected.get(k,0),c.get(k,0)] for k in sorted(expected.keys()|c.keys())
                       if expected.get(k,0)!=c.get(k,0)}
        frozen_hints=[r["id"] for r in frozen["items"] if r.get("digitalCornerV4")]
        records.append(dict(post=case["post"],image_sha256=case["sha256"],mode=scan["mode"],
                            scan_ms_including_shadow=round(elapsed,2),expected_codes=len(expected),
                            base_exact=baseline==expected,shadow_exact=projected==expected,
                            baseline_errors=diff(baseline),shadow_errors=diff(projected),
                            frozen_circular_hints=frozen_hints,diagnostic=diag))
    return dict(records=records,arch=platform.machine(),opencv=cv.__version__,numpy=np.__version__,
                peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                assets={f:sha_file(cache/f) for f in ("catalog.json","index.npz","local.ivf","points.npz","model.onnx")},
                sources={f:sha_file(ROOT/f) for f in ("vision.py","digital_grid_v6.py","digital_corner_v4.py","digital_multiplier_v4.py")})

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for flag in ("media","cache","out"):p.add_argument("--"+flag,type=Path,required=True)
    opt=p.parse_args()
    result=analyze(opt.cache,opt.media)
    with opt.out.open("x") as f:json.dump(result,f,indent=2)
