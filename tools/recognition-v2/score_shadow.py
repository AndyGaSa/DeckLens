"""Offline proxy evaluation against deck truth; does not activate a model.

Only eligible codes with one detected region are included. A separate visible
group of that same code may have been missed; this is not region-labelled truth.
"""
import argparse
import json
from pathlib import Path
import re
import sys

import cv2 as cv
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from quantity_model_v2 import _load, crop_gray, predict_patch  # noqa: E402


def apply_candidate(base, pred):
    n = pred.get("quantity")
    return n if n in (1,2,3,4) and not pred.get("abstained") and abs(n-base)==1 else base


def metrics(values):
    matrix = [[0]*4 for _ in range(4)]
    for truth, legacy, candidate in values:
        matrix[truth-1][candidate-1] += 1
    return {
        "n":len(values),
        "correct":sum(t==v for t,_,v in values),
        "baseline_correct":sum(t==b for t,b,_ in values),
        "corrected":sum(b!=t and v==t for t,b,v in values),
        "regressions":sum(b==t and v!=t for t,b,v in values),
        "confusion_truth_rows_pred_cols":matrix,
    }


def score(report, photos, weights):
    cfg = _load(str(weights),weights.stat().st_mtime_ns)
    vals={}
    for r in report["results"]:
        if r["status"]!="scanned" or r.get("mode")!="photo":
            continue
        name=r["image"]
        if not re.fullmatch(r"[0-9]{10,22}-[0-3]\.jpg",name):
            raise ValueError("not a public post filename")
        im=cv.imread(str(photos/name),cv.IMREAD_GRAYSCALE)
        if im is None:
            continue
        frame=np.ascontiguousarray(np.rot90(im,-r["rotation"]))
        scale=np.float32(frame.shape[:2][::-1])
        for c in r["per_code"]:
            active=[q for q in c["regions"] if not q["excluded"]]
            truth,base=c["expected_quantity"],c["detected_quantity"]
            if len(active)!=1 or not 1<=truth<=4 or not 1<=base<=4:
                continue
            q=active[0]
            if not q.get("quantityV2") or q.get("quad") is None:
                # Match exactly the actual runtime shadow eligibility.
                continue
            patch=crop_gray(frame,np.float32(q["quad"])*scale)
            if patch is None:
                continue
            bucket=vals.setdefault(r["split"],{k:[] for k in ("legacy","linear","cnn","fusion")})
            bucket["legacy"].append((truth,base,base))
            for mode in ("linear","cnn","fusion"):
                candidate=apply_candidate(base,predict_patch(patch,cfg,mode))
                bucket[mode].append((truth,base,candidate))
    return {split:{m:metrics(x) for m,x in y.items()} for split,y in vals.items()}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--after",required=True,type=Path)
    p.add_argument("--photos",required=True,type=Path)
    p.add_argument("--weights",required=True,type=Path)
    a=p.parse_args()
    print(json.dumps(score(json.loads(a.after.read_text()),a.photos,a.weights),indent=2))
