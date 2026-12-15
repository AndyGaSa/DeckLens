"""Look for a second same-print start when SIFT anchored the rear copy.

Uses the indexed print as evidence rather than a cost badge or a sleeve
alone. Never changes the scanner output; this is a bounded counterfactual.
"""
from collections import Counter
from pathlib import Path
import re
from time import perf_counter

import cv2 as cv
import numpy as np


VALID_KEY=re.compile(r"[A-Z0-9]+-[0-9]+(?:_[A-Za-z0-9_-]+)?")
PLANE=np.float32([[228,25],[438,25],[438,319],[228,319]])
ANCHOR=228
BANDS=((38,74),(79,116),(166,203),(207,238))
DX=10
TW=21


def correlation(frame, printed):
    maps=[]
    for y0,y1 in BANDS:
        rgb=printed[y0:y1,DX:DX+TW]
        if rgb.shape!=(y1-y0,TW,3) or np.linalg.norm(rgb.std(axis=(0,1)))<17:
            return None
        section=frame[25+y0-10:25+y1+10]
        maps.append(cv.matchTemplate(section,rgb,cv.TM_CCOEFF_NORMED))
    stack=np.clip(np.array(maps),-1,1)
    # A single excellent line cannot compensate for absent art/text elsewhere.
    return stack,np.mean(np.sort(stack,axis=0)[1:],axis=0)


def inspect(frame,row,boxes,reference_root):
    q=np.asarray(row.get("quad"),np.float32)
    if q.shape!=(4,2) or not np.isfinite(q).all() or not cv.isContourConvex(q):
        return None
    h,w=frame.shape[:2]
    q*=np.float32([w,h])
    edge=q[1]-q[0]
    width=float(np.linalg.norm(edge))
    if width<65 or abs(edge[1])>width*.16:
        return None
    key=row.get("key")
    if not isinstance(key,str) or not VALID_KEY.fullmatch(key) or key.split("_",1)[0]!=row["id"]:
        return None
    image=cv.imread(str(Path(reference_root)/(key+".jpg")),cv.IMREAD_COLOR)
    if image is None:
        return None
    print_image=cv.resize(image,(210,294),interpolation=cv.INTER_AREA)
    hmat=cv.getPerspectiveTransform(q,PLANE)
    warp=cv.warpPerspective(frame,hmat,(450,345))
    data=correlation(warp,print_image)
    if data is None:
        return None
    votes,summary=data
    acuity=summary.max(0)
    # Only use a catalogue print whose own evidence is present at the
    # originally detected start. On a mismatched variant decline recovery.
    if float(acuity[ANCHOR+DX-5:ANCHOR+DX+6].max())<.78:
        return None
    edges=[]
    for code,other in boxes:
        if code==row["id"]:
            continue
        try:
            pq=cv.perspectiveTransform(np.asarray(other,np.float32)[None]*np.float32([w,h]),hmat)[0]
        except cv.error:
            continue
        if not np.isfinite(pq).all() or abs(pq[0,1]-25)>28:
            continue
        x=(pq[0,0]+pq[3,0])/2
        if x>ANCHOR:
            edges.append(float(x))
    right_limit=min(edges,default=405)
    candidates=[]
    for col in range(ANCHOR+DX+24,min(ANCHOR+DX+94,int(right_limit)-25)):
        if float(acuity[col])<.76 or acuity[col]!=acuity[col-9:col+10].max():
            continue
        shift=int(np.argmax(summary[:,col]))
        strongest=votes[:,max(0,shift-2):shift+3,col].max(1)
        if sum(strongest>=.71)<3 or min(strongest)<.57:
            continue
        x=col-DX
        gray=cv.cvtColor(warp,cv.COLOR_BGR2GRAY).astype(np.float32)
        lines=np.abs(np.diff(gray[54:288,x-8:x+9],axis=1))
        spine=[float(np.percentile(part,65,axis=0).max()) for part in np.array_split(lines,3)]
        if sum(v>=15 for v in spine)<2:
            continue
        candidates.append(dict(offset_px=x-ANCHOR,vertical_offset_px=shift-10,
                             support=[round(float(v),3) for v in strongest],
                             seam=[round(v,1) for v in spine]))
    if len(candidates)!=1:
        return None
    # If equally strong evidence lies on the left this is not the isolated
    # right-peer failure mode. Let the independent stack reader handle it.
    if float(acuity[ANCHOR+DX-94:ANCHOR+DX-22].max())>=.76:
        return None
    return candidates[0]


def propose(image,scan,cards,reference_root):
    started=perf_counter()
    if scan.get("mode")!="photo":
        return {"offers":{},"projection":{},"seconds":0}
    items=[r for r in scan["items"] if not r.get("excluded")]
    ids=Counter(r["id"] for r in items)
    if len(items)<8 or sum(bool(r.get("die")) for r in items)>=3:
        return {"offers":{},"projection":{},"seconds":0}
    frame=np.ascontiguousarray(np.rot90(image,-scan["rotation"]))
    boxes=[(r["id"],r["quad"]) for r in items if r.get("quad") is not None]
    offers={}
    for r in items:
        if (r.get("qty")!=1 or ids[r["id"]]!=1 or r.get("die") or r.get("rawQty") is not None
            or r.get("reason") or (r.get("matches") or 0)<5
            or cards.get(r["id"],{}).get("kind") not in {"Character","Stage","Event"}
            or r.get("quad") is None):
            continue
        result=inspect(frame,r,boxes,reference_root)
        if result is not None:
            offers[r["id"]]=result
    return {"offers":offers,"projection":{code:2 for code in offers},"seconds":perf_counter()-started}
