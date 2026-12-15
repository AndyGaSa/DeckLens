"""Spatial overlap diagnostics, not code recognition or causal proof."""
import argparse
import csv
import json
from pathlib import Path

import cv2 as cv
import numpy as np

from annotation_proposals import source_quad


def compare(doc, notes):
    for r in doc["results"]:
        candidates=r.get("quadV3",[])
        if isinstance(candidates,dict):candidates=[]
        for code,(actual,qty) in r.get("differences",{}).items():
            if actual or not qty:continue
            observation=notes.get(r["id"],{}).get(code,{})
            rect=observation.get("rect")
            best=None
            if rect:
                left,top,right,bottom=rect
                quad=np.float32([[left,top],[right,top],[right,bottom],[left,bottom]])
                for c in candidates:
                    poly=source_quad(c["quad"],r["rotation"])
                    if poly is None:continue
                    poly=np.float32(poly)
                    a,_=cv.intersectConvexConvex(quad,poly)
                    denominator=min(cv.contourArea(poly),cv.contourArea(quad))
                    overlap=max(0.,min(1.,a/denominator)) if denominator>0 else 0.
                    if best is None or overlap>best[0]:best=(overlap,c)
            hit=bool(best and best[0]>=.55)
            yield dict(case=r["id"],image=r["image"],split=r["split"],code=code,expected_quantity=qty,
                v2_rect_available=bool(rect),approx_overlap=round(best[0],4) if best else None,
                spatial_proposal_hit=hit,proposal_gate=best[1]["gate"] if hit else "",
                protected_overlap_codes="|".join(best[1]["overlap_codes"]) if hit else "",
                candidate_top1=best[1].get("code","") if hit else "",
                v2_working_hypothesis=observation.get("cause",""))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--shadow",type=Path,required=True)
    p.add_argument("--notes",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    rows=list(compare(json.loads(a.shadow.read_text()),json.loads(a.notes.read_text())))
    with a.out.open("w",newline="") as fp:
        if rows:
            w=csv.DictWriter(fp,fieldnames=list(rows[0]),lineterminator="\n");w.writeheader();w.writerows(rows)
