"""Recheck a visibly isolated non-leader when the scanner found no leader.

The recognized region must contain a supported Leader pose AND the
printed power/title-side layout. No region is created for a hidden leader.
"""
from pathlib import Path
import re
from time import perf_counter

import cv2 as cv
import numpy as np


KEY=re.compile(r"[A-Z0-9]+-[0-9]+(?:_[A-Za-z0-9_-]+)?")
PLANE=np.float32([[0,0],[210,0],[210,294],[0,294]])


def exterior(rows, shape):
    """At most the isolated end slot of an otherwise occupied row layout."""
    h,w=shape
    active=[]
    for r in rows:
        try:q=np.asarray(r.get("quad"),np.float32)*[w,h]
        except (ValueError,TypeError):continue
        if q.shape==(4,2) and np.isfinite(q).all():
            active.append((r,q))
    if len(active)<9:
        return None
    centers=np.asarray([q.mean(0) for _,q in active])
    width=float(np.median([np.linalg.norm(q[1]-q[0]) for _,q in active]))
    i=int(np.argmin(centers[:,0]))
    order=np.sort(centers[:,0])
    # Require a lone side slot and at least three regular positions on
    # approximately its row. Never use an empty region or deck composition
    # to construct a missing leader.
    if width<65 or order[1]-order[0]<.95*width:
        return None
    if sum(abs(centers[:,1]-centers[i,1])<.47*width)<4:
        return None
    r,q=active[i]
    if not .63*width<=np.linalg.norm(q[1]-q[0])<=1.60*width:
        return None
    return r,np.float32(q),width


def agreement(tile, reference, x0,y0,x1,y1):
    tile=cv.cvtColor(tile,cv.COLOR_BGR2GRAY)
    reference=cv.cvtColor(reference,cv.COLOR_BGR2GRAY)
    probe=reference[y0:y1,x0:x1]
    if np.std(probe)<12:
        return 0.
    block=tile[max(0,y0-7):min(294,y1+7),max(0,x0-7):min(210,x1+7)]
    if block.shape[0]<probe.shape[0] or block.shape[1]<probe.shape[1]:
        return 0.
    return float(cv.matchTemplate(block,probe,cv.TM_CCOEFF_NORMED).max())


def inspect(image, scan, cards, references, library, extract):
    start=perf_counter()
    if scan.get("mode")!="photo":
        return None
    rows=[r for r in scan["items"] if not r.get("excluded")]
    if any(cards.get(r["id"],{}).get("kind")=="Leader" for r in rows):
        return None
    frame=np.ascontiguousarray(np.rot90(image,-scan["rotation"]))
    selection=exterior(rows,frame.shape[:2])
    if selection is None:
        return None
    target,q,width=selection
    if cards.get(target["id"],{}).get("kind") not in {"Character","Stage","Event"}:
        return None
    padding=.20*width
    lo=np.maximum([0,0],np.floor(q.min(0)-padding)).astype(int)
    hi=np.minimum(frame.shape[:2][::-1],np.ceil(q.max(0)+padding)).astype(int)
    crop=frame[lo[1]:hi[1],lo[0]:hi[0]]
    if not crop.size or max(crop.shape[:2])>1250:
        return None
    data,index=library()
    xy,des=extract(cv.cvtColor(crop,cv.COLOR_BGR2GRAY),1500)
    if len(des)<12:
        return None
    dist,ids=index.search(des,8)
    ii,jj=np.where((ids>=0)&(dist<.34)&(dist<dist[:,7:8]*.95))
    if len(ii)>4500:
        return None
    owners=data["owners"][ids[ii,jj]]
    candidates=[]
    for owner in np.unique(owners):
        which=np.flatnonzero(owners==owner)
        if len(which)<8:
            continue
        key=str(data["keys"][owner])
        code=key.split("_",1)[0]
        if not KEY.fullmatch(key) or cards.get(code,{}).get("kind")!="Leader":
            continue
        colours=set((cards[code].get("color") or "").split())
        teammates=[r for r in rows if r is not target]
        if sum(bool(colours&set((cards.get(r["id"],{}).get("color") or "").split()))
               for r in teammates)<.80*len(teammates):
            continue
        idx=ids[ii[which],jj[which]]
        source=np.asarray(data["points"][idx],np.float32)
        dest=np.float32(xy[ii[which]]+lo)
        m,mask=cv.estimateAffinePartial2D(source,dest,ransacReprojThreshold=4,maxIters=400)
        if m is None:
            continue
        msk=mask.ravel()>0
        local=source[msk]
        count=len(np.unique(local.round(),axis=0))
        if count<8 or min(np.ptp(local,axis=0))<45 or np.linalg.norm(np.ptp(local,axis=0))<120:
            continue
        pose=cv.transform(PLANE[None],m)[0]
        pwidth=np.linalg.norm(pose[1]-pose[0])
        if (not .74*width<=pwidth<=1.29*width or pose[1,0]<=pose[0,0]
            or np.linalg.norm(pose.mean(0)-q.mean(0))>.52*width
            or cv.intersectConvexConvex(np.float32(pose),q)[0]<.67*cv.contourArea(pose)
            or abs(pose[1,1]-pose[0,1])>.16*width
            or (pose<0).any() or (pose>=frame.shape[:2][::-1]).any()):
            continue
        # Card-role evidence is deliberately taken outside the central art,
        # since a different game role can reuse the same illustration.
        rect=cv.getPerspectiveTransform(np.float32(pose),PLANE)
        norm=cv.warpPerspective(frame,rect,(210,294))
        ref=cv.imread(str(Path(references)/(key+".jpg")),cv.IMREAD_COLOR)
        oldkey=target.get("key")
        if ref is None or not isinstance(oldkey,str) or not KEY.fullmatch(oldkey):
            continue
        old=cv.imread(str(Path(references)/(oldkey+".jpg")),cv.IMREAD_COLOR)
        if old is None:
            continue
        r1=cv.resize(ref,(210,294)); r0=cv.resize(old,(210,294))
        power=agreement(norm,r1,142,5,199,24)
        rival=agreement(norm,r0,142,5,199,24)
        if power<.67 or power-rival<.18:
            continue
        candidates.append(dict(code=code,key=key,former=target["id"],inliers=count,
                          power=round(power,3),nonleader_power=round(rival,3),
                          quad=(pose/np.float32(frame.shape[:2][::-1])).tolist()))
    codes={c["code"] for c in candidates}
    if len(codes)!=1:
        return None
    choice=max(candidates,key=lambda x:(x["inliers"],x["power"],x["key"]))
    return {**choice,"seconds":perf_counter()-start}
