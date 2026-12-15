"""Measure region polygons on an explicitly reviewed, complete scope only."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import sys
import time

import cv2 as cv
import numpy as np


def convex(quad):
    points=np.float32(quad)
    if points.shape!=(4,2) or not np.isfinite(points).all() or not cv.isContourConvex(points):
        raise ValueError("invalid convex quadrilateral")
    return points


def iou(a,b):
    a,b=convex(a),convex(b)
    area,_=cv.intersectConvexConvex(a,b)
    combined=cv.contourArea(a)+cv.contourArea(b)-area
    return max(0.,min(1.,area/combined)) if combined>0 else 0.


def match(reference,proposals,threshold=.5):
    """Deterministic maximum-cardinality one-to-one matching (IoU preference)."""
    scores=[[iou(r,p) for p in proposals] for r in reference]
    edges=[sorted((j for j,s in enumerate(row) if s>=threshold),key=lambda j:(-row[j],j))
           for row in scores]
    owners={}
    def add(i,touched):
        for j in edges[i]:
            if j in touched:continue
            touched.add(j)
            if j not in owners or add(owners[j],touched):
                owners[j]=i
                return True
        return False
    for i in sorted(range(len(edges)),key=lambda i:(len(edges[i]),i)):
        add(i,set())
    return [(i,j,scores[i][j]) for j,i in sorted(owners.items())]


def evaluate(reference,proposals,threshold):
    pairs=match(reference,proposals,threshold)
    n=len(pairs)
    return dict(gt=len(reference),pred=len(proposals),true_positive=n,
                false_positive=len(proposals)-n,false_negative=len(reference)-n,
                precision=n/len(proposals) if proposals else None,recall=n/len(reference) if reference else None,
                mean_iou=sum(p[2] for p in pairs)/n if pairs else None,
                matches=[dict(label=i,proposal=j,iou=overlap) for i,j,overlap in pairs])


def read_rows(path, agent_reviewed):
    rows=[json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    usable=[]
    for r in rows:
        subjects=r.get("regions",())
        if not r.get("reviewed_complete") or not subjects:continue
        def verified(o):
            return o.get("visually_verified") is True or (agent_reviewed and o.get("agent_reviewed") is True)
        if not all(map(verified,subjects)):continue
        if not re.fullmatch(r"[0-9]{10,22}-[0-9]\.jpg",r["image"]):
            raise ValueError("unexpected QA image name")
        if not all(np.min(convex(o["quad"]))>=0 and np.max(convex(o["quad"]))<=1 for o in subjects):
            raise ValueError("expected normalized annotation coordinates")
        usable.append(r)
    if not usable: raise ValueError("no exhaustive verified photos eligible for precision")
    if len({r["sha256"] for r in usable})!=len(usable):
        raise ValueError("duplicate QA photograph")
    return usable


def run(a):
    rows=read_rows(a.annotations,a.allow_agent_reviewed)
    sys.path.insert(0,str(a.repo))
    from quad_detector import detect_quads
    import geometry
    cv.setNumThreads(2)
    geometry.ROOT=a.cache
    outputs=[]
    for row in rows:
        f=a.photos/row["image"]
        if hashlib.sha256(f.read_bytes()).hexdigest()!=row["sha256"]:
            raise ValueError(f"{row['image']} differs from review")
        image=cv.imread(str(f))
        if image is None: raise ValueError("reviewed photo unreadable")
        h,w=image.shape[:2]
        size=np.float32([w,h])
        gt=[r["quad"] for r in row["regions"]]
        for name,run_model in (("SIFT",lambda: [q for _,_,q in geometry.locate(image)]),
                               ("classical",lambda: [p["quad"] for p in detect_quads(image)])):
            start=time.perf_counter()
            regions=run_model()
            elapsed=1000*(time.perf_counter()-start)
            normal=[(np.float32(q)/size).tolist() for q in regions]
            for t in (0.50,0.75):
                metrics=evaluate(gt,normal,t)
                outputs.append(dict(image=row["image"],domain=row.get("domain"),split=row["split"],
                    review_state=row.get("review_state"),method=name,iou_threshold=t,elapsed_ms=elapsed,
                    proposals=normal,**metrics))
    a.out.mkdir(parents=True,exist_ok=True)
    (a.out/"regions.json").write_text(json.dumps(outputs,indent=2)+"\n")
    fields=("image","domain","split","review_state","method","iou_threshold","elapsed_ms","gt","pred","true_positive",
            "false_positive","false_negative","precision","recall","mean_iou")
    with (a.out/"regions.csv").open("w",newline="") as fp:
        w=csv.DictWriter(fp,fieldnames=fields,extrasaction="ignore",lineterminator="\n")
        w.writeheader();w.writerows(outputs)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("repo","cache","photos","annotations","out"):
        p.add_argument("--"+n,type=lambda x:Path(x).resolve(),required=True)
    p.add_argument("--allow-agent-reviewed",action="store_true",help="Exploratory only; never training or independent gold")
    run(p.parse_args())
