"""Experimental reference-fragment translation consensus; not used by default."""
from collections import Counter
from functools import lru_cache
from pathlib import Path
import re

import cv2 as cv
import numpy as np

W,H=210,294
OX,OY=160,118
SIZE=(530,530)
FRACTIONS=(.67,.43)
KEY=re.compile(r"[A-Z0-9]+-[0-9]+(?:_[A-Za-z0-9_-]+)?\Z")


def rootsift(gray,cap):
    k,d=cv.SIFT_create(nfeatures=cap,contrastThreshold=.024).detectAndCompute(gray,None)
    if d is None:return np.empty((0,2),"f"),np.empty((0,128),"f")
    return np.float32([p.pt for p in k]),np.sqrt(d/np.maximum(d.sum(1,keepdims=True),1))


@lru_cache(maxsize=256)
def load_reference(root,key):
    p=Path(root)/(key+".jpg")
    if not KEY.fullmatch(key) or not p.is_file():return None
    raw=cv.imread(str(p),cv.IMREAD_GRAYSCALE)
    if raw is None:return None
    xy,d=rootsift(cv.resize(raw,(W,H),interpolation=cv.INTER_AREA),380)
    bounded=(xy[:,0]>=7)&(xy[:,0]<=W-7)&(xy[:,1]>=22)&(xy[:,1]<=246)
    # Reject the central SAMPLE watermark and common layout line in reference.
    bounded &= (xy[:,1]<115)|(xy[:,1]>167)
    d=np.ascontiguousarray(d[bounded])
    return xy[bounded],d


def reference_keys(root,code,chosen):
    files=sorted(p.stem for p in Path(root).glob(code+"*.jpg")
                 if p.stem.split("_")[0]==code and KEY.fullmatch(p.stem))
    return list(dict.fromkeys(([chosen] if chosen in files else [])+
                              ([code] if code in files else [])+files))[:6]


def fit_clusters(query, reference, dist, query_ids, key):
    # Translation hypotheses enumerate all matches once; clusters are bounded
    # by physical overlap and track source/target support independently.
    deltas=query-reference-[OX,OY]
    seeds=[]
    if not len(deltas):return seeds
    outer=(np.abs(deltas[:,0])<=146)&(np.abs(deltas[:,1])<=105)
    query,reference,dist,query_ids,deltas=(v[outer] for v in (query,reference,dist,query_ids,deltas))
    if not len(deltas):return seeds
    for i in np.argsort(dist,kind="stable"):
        pick=np.flatnonzero(np.max(np.abs(deltas-deltas[i]),axis=1)<=7)
        if len(pick)<4:continue
        origin=np.median(deltas[pick],axis=0)
        if any(np.linalg.norm(origin-r["point"])<=11 for r in seeds):continue
        # Different orientations at the same coordinate must not inflate votes.
        keep=[];seen_query=[];seen_ref=[]
        for j in sorted(pick,key=lambda j:float(dist[j])):
            if (any(np.linalg.norm(query[j]-q)<4 for q in seen_query)
                    or any(np.linalg.norm(reference[j]-r)<4 for r in seen_ref)):
                continue
            seen_query.append(query[j]);seen_ref.append(reference[j]);keep.append(j)
        if not keep:continue
        q=np.asarray(seen_query);src=np.asarray(seen_ref)
        anchor=np.max(np.abs(origin))<=11
        primary=int(abs(origin[1])>abs(origin[0]))
        span=np.ptp(src,axis=0)
        residual=float(np.max(np.abs(deltas[keep]-origin),axis=1).mean())
        if len(q)<(7 if anchor else 5) or span[1-primary]<(50 if anchor else 45) or residual>4.0:
            continue
        if not anchor:
            if abs(origin[primary])<17 or abs(origin[1-primary])>max(12,.25*abs(origin[primary])):
                continue
            # Repeated matches must be primarily in the exposed margin of a hidden face.
            sign=int(origin[primary]>0)
            plane=(W,H)[primary]
            exposed=(src[:,primary]>=plane-abs(origin[primary])-10
                     if sign else src[:,primary]<=abs(origin[primary])+10)
            if np.mean(exposed)<.75:continue
        seeds.append(dict(point=origin.tolist(),votes=len(q),span=[float(s) for s in span],
                          distance=float(np.median(dist[keep])),residual=residual,key=key,
                          witnesses=[int(x) for x in query_ids[keep]],anchor=bool(anchor)))
        if len(seeds)>=8:break
    return seeds


def estimate(frame,quad,prints):
    q=np.float32(quad)
    if (q.shape!=(4,2) or not np.isfinite(q).all() or not cv.isContourConvex(q)
            or cv.contourArea(q)<1000):
        return dict(state="unsupported_geometry",count=None)
    dest=np.float32([[OX,OY],[OX+W,OY],[OX+W,OY+H],[OX,OY+H]])
    matrix=cv.getPerspectiveTransform(q,dest)
    if not np.isfinite(matrix).all():
        return dict(state="unsupported_geometry",count=None)
    gray=cv.cvtColor(frame,cv.COLOR_BGR2GRAY) if frame.ndim==3 else frame
    rect=cv.warpPerspective(gray,matrix,SIZE)
    coords,desc=rootsift(rect,960)
    if len(coords)<12:return dict(state="no_query_features",count=None)
    matcher=cv.BFMatcher(cv.NORM_L2)
    raw=[]
    for key,bank in prints:
        if bank is None:continue
        xy,reference=bank
        if len(xy)<5:continue
        neighbors=matcher.knnMatch(desc,reference,k=2)
        accepted=[a for pair in neighbors if len(pair)==2 for a,b in [pair]
                  if a.distance<=.44 and a.distance<.82*b.distance]
        if len(accepted)<5:continue
        qi=np.asarray([a.queryIdx for a in accepted],dtype=int)
        ri=np.asarray([a.trainIdx for a in accepted],dtype=int)
        distances=np.asarray([a.distance for a in accepted])
        raw.extend(fit_clusters(coords[qi],xy[ri],distances,qi,key))
    anchor=[a for a in raw if a["anchor"]]
    if not anchor:return dict(state="no_verified_anchor",count=None,proposals=raw)
    # One physical offset is one copy, irrespective of matching print aliases.
    kept=[]
    for h in sorted([a for a in raw if not a["anchor"]],
                    key=lambda r:(-r["votes"],r["distance"],r["residual"],r["key"])):
        if any(np.linalg.norm(np.asarray(h["point"])-a["point"])<=13
               or len(set(h["witnesses"])&set(a["witnesses"]))>=3 for a in kept):continue
        kept.append(h)
    if not kept:return dict(state="single_or_insufficient",count=None,proposals=raw)
    directions=[int(abs(p["point"][1])>abs(p["point"][0])) for p in kept]
    if len(set(directions))!=1 or len(kept)>3:
        return dict(state="ambiguous_offsets",count=None,proposals=raw)
    return dict(state="corroborated_offsets",count=1+len(kept),proposals=kept,
                anchor=max(anchor,key=lambda r:r["votes"]))


def inspect(frame,row,reference_root):
    code=row["id"]
    if not KEY.fullmatch(code) or row.get("quad") is None:
        return dict(state="unsupported_row",count=None)
    keys=reference_keys(str(reference_root),code,row.get("key"))
    if not keys:return dict(state="missing_print",count=None)
    q=np.float32(row["quad"])*np.float32(frame.shape[1::-1])
    return estimate(frame,q,[(k,load_reference(str(reference_root),k)) for k in keys])


def apply(image,scan,reference_root,mode="shadow",*,catalog=None):
    if mode not in ("shadow","project"):raise ValueError("expected shadow or project")
    if scan["mode"]!="photo":return dict(diagnostics={},candidate_projection={},projection={})
    from deck_rules import allowed_copies
    frame=np.ascontiguousarray(np.rot90(image,-scan["rotation"]))
    active=[r for r in scan["items"] if not r.get("excluded")]
    codes=Counter(r["id"] for r in active)
    result={};project={}
    for r in active:
        if catalog is not None and catalog.get(r["id"],{}).get("kind") not in {"Character","Event","Stage"}:
            continue
        if (codes[r["id"]]!=1 or allowed_copies(r["id"]) != 4
                or r.get("die") or r.get("rawQty") is not None or not 1<=r.get("qty",0)<4
                or r.get("matches",0)<6):
            continue
        out=inspect(frame,r,reference_root)
        result[r["id"]]=out
        if out.get("count")==r["qty"]+1:
            project[r["id"]]=out["count"]
    return dict(diagnostics=result,candidate_projection=project,projection=project if mode=="project" else {},
                requested_mode=mode,applies_to_live_items=False)
