"""Development-only exact brute-force SIFT match against frozen reference art."""
import argparse
import hashlib
import json
from pathlib import Path

import cv2 as cv
import numpy as np


def sift(gray):
    pts,desc=cv.SIFT_create(1500,contrastThreshold=.015).detectAndCompute(gray,None)
    if desc is None:
        return np.empty((0,2),"f"),None
    return np.float32([p.pt for p in pts]),np.sqrt(desc/np.maximum(desc.sum(1,keepdims=True),1))


def evaluate(query, reference):
    p,d=sift(cv.resize(reference,(300,420)))
    q,e=query
    if d is None or e is None or len(e)<2:
        return {"inliers":0}
    pairs=[m for m,n in cv.BFMatcher().knnMatch(d,e,k=2) if m.distance<.79*n.distance and m.distance<.52]
    unique={}
    for m in sorted(pairs,key=lambda m:m.distance):
        unique.setdefault(m.trainIdx,m.queryIdx)
    if len(unique)<4:
        return {"inliers":0}
    source=p[list(unique.values())]
    target=q[list(unique)]
    matrix,mask=cv.findHomography(source,target,cv.RANSAC,4.0,maxIters=3000)
    if matrix is None:
        return {"inliers":0}
    dst=cv.perspectiveTransform(np.float32([[[0,0],[300,0],[300,420],[0,420]]]),matrix)[0]
    inside=mask[:,0]>0
    span=np.ptp(source[inside],axis=0)/[300,420]
    if not np.isfinite(dst).all() or not cv.isContourConvex(dst) or cv.contourArea(dst)<500:
        return {"inliers":0}
    return {"inliers":int(inside.sum()),"source_span":span.round(3).tolist(),
            "quad":dst.round(2).tolist()}


def run(manifest, review, photos, refs, codes, output):
    cv.setNumThreads(2)
    rows={r["id"]:r for r in json.loads(manifest.read_text()) if r["split"]=="development"}
    annotations=json.loads(review.read_text())
    out=[]
    for rid,cards in annotations.items():
        if rid not in rows:
            continue
        for code,anno in cards.items():
            if code not in codes or not anno.get("rect"):
                continue
            photo=photos/rows[rid]["image"]
            im=cv.imread(str(photo),0)
            h,w=im.shape
            x0,y0,x1,y1=np.float32(anno["rect"])*[w,h,w,h]
            dx=.18*(x1-x0)
            dy=.18*(y1-y0)
            x0,y0,x1,y1=int(max(x0-dx,0)),int(max(y0-dy,0)),int(min(x1+dx,w)),int(min(y1+dy,h))
            crop=im[y0:y1,x0:x1]
            fixed=cv.resize(crop,None,fx=1.5,fy=1.5,interpolation=cv.INTER_CUBIC)
            query=sift(fixed)
            scores=[]
            for dirname in refs:
                for asset in sorted(dirname.glob(f"*{code}*")):
                    ref=cv.imread(str(asset),0)
                    if ref is None:
                        continue
                    cv.setRNGSeed(20261215)
                    scores.append(dict(asset=asset.name,source_bucket=dirname.name,
                                       sha256=hashlib.sha256(asset.read_bytes()).hexdigest(),
                                       **evaluate(query,ref)))
            out.append(dict(id=rid,code=code,sha256=hashlib.sha256(photo.read_bytes()).hexdigest(),
                            rectangle=[x0,y0,x1,y1], results=sorted(scores,key=lambda a:-a["inliers"])))
    output.write_text(json.dumps(out,indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("manifest","review","photos","output"):
        p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--refs",type=Path,nargs="+",required=True)
    p.add_argument("--codes",nargs="+",required=True)
    a=p.parse_args()
    run(**vars(a))
