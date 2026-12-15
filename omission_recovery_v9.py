"""Conservative, label-free local missing-face proposals. Does not alter live items."""
from collections import Counter
import math
import os

import cv2 as cv
import numpy as np


MAX_ROIS=14
MAX_KEYS=12
SIZE=np.float32([210,294])
CARD=np.float32([[0,0],[210,0],[210,294],[0,294]])


def area(q):
    return abs(float(cv.contourArea(np.float32(q))))


def overlap(a,b):
    if not cv.isContourConvex(np.float32(a)) or not cv.isContourConvex(np.float32(b)):
        return 0.
    common=cv.intersectConvexConvex(np.float32(a),np.float32(b))[0]
    return common/max(1,min(area(a),area(b)))


def ordered(q):
    q=np.float32(q).reshape(4,2)
    c=q.mean(0)
    q=q[np.argsort(np.arctan2(q[:,1]-c[1],q[:,0]-c[0]))]
    return np.roll(q,-int(np.argmin(q.sum(1))),axis=0)


def supported(q):
    return (q.shape==(4,2) and np.isfinite(q).all() and cv.isContourConvex(q)
            and area(q)>100 and np.linalg.norm(q[1]-q[0])>8)


def layout(items, shape):
    dims=np.float32(shape[:2][::-1])
    q=[]
    for r in items:
        if r.get("excluded") or r.get("quad") is None:
            continue
        p=np.float32(r["quad"])*dims
        if supported(p):
            q.append(p)
    return q


def seed_slots(frame, boxes, limit=MAX_ROIS):
    """Infer full-card-size slots; never look beyond a bounded neighborhood."""
    if len(boxes)<7:
        return []
    widths=np.array([np.linalg.norm(q[1]-q[0]) for q in boxes])
    w=float(np.median(widths))
    if w<20:
        return []
    h0=float(np.median([np.linalg.norm(q[3]-q[0]) for q in boxes]))
    unit=np.median([(q[1]-q[0])/wi for q,wi in zip(boxes,widths)],axis=0)
    unit=unit/max(.001,np.linalg.norm(unit))
    across=np.float32([-unit[1],unit[0]])
    centers=np.asarray([q.mean(0) for q in boxes])
    U,V=centers@unit,centers@across
    W,H=frame.shape[1],frame.shape[0]
    outline=np.float32([[-w/2,-h0/2],[w/2,-h0/2],[w/2,h0/2],[-w/2,h0/2]])
    seeds=[]
    def add(c,kind,rank,q=None):
        c=np.float32(c)
        r=(outline@np.float32([unit,across])+c) if q is None else np.float32(q)
        if not supported(r) or (r<-2).any() or (r>np.float32([W+2,H+2])).any():
            return
        if any(overlap(r,existing)>.35 for existing in boxes):
            return
        if any(np.linalg.norm(c-t[2])<w*.40 for t in seeds):
            return
        seeds.append((rank,kind,c,r))
    # Row intersections from widely spaced adjacent items, not a presumed deck size.
    pitches=[]
    for i,c in enumerate(centers):
        dif=(U-U[i])
        candidates=dif[(abs(V-V[i])<h0*.42)&(dif>w*.84)&(dif<2.8*w)]
        if candidates.size:
            pitches.append(float(candidates.min()))
    pitch=float(np.median(pitches)) if pitches else w*1.35
    for i,c in enumerate(centers):
        row=np.where((abs(V-V[i])<h0*.46)&(U>U[i]+.84*w))[0]
        if len(row):
            j=min(row,key=lambda t:U[t])
            dist=U[j]-U[i]
            if max(1.65*pitch,1.9*w)<=dist<=min(2.55*pitch,5.1*w):
                add((c+centers[j])/2,"between_aligned_cards",0)
        # Extrapolation only if another row has a known face near inferred column.
        for sign in (-1,1):
            if np.any((np.abs(V-V[i])<h0*.46)&(sign*(U-U[i])>.72*w)):
                continue
            for scale in (1.,.78,1.22):
                cu=U[i]+sign*pitch*scale
                support=np.sum((np.abs(U-cu)<.48*w)&(np.abs(V-V[i])>h0*.62)&(np.abs(V-V[i])<2*h0))
                if not support:
                    continue
                add(c+unit*sign*pitch*scale,"row_end_supported_by_column",2-.17*min(support,3)+abs(scale-1.))
    # Full-face rectangle proposals from local-size contours, not a whole-image
    # SIFT scan. Edges remain useful where a gap is absent at a table boundary.
    small=min(1.,1400/max(H,W))
    g=cv.cvtColor(frame,cv.COLOR_BGR2GRAY)
    g=cv.resize(g,None,fx=small,fy=small,interpolation=cv.INTER_AREA) if small<1 else g
    e=cv.Canny(g,45,115)
    e=cv.morphologyEx(e,cv.MORPH_CLOSE,np.ones((3,3),np.uint8))
    contours,_=cv.findContours(e,cv.RETR_LIST,cv.CHAIN_APPROX_SIMPLE)
    for contour in sorted(contours,key=cv.contourArea,reverse=True)[:350]:
        a=abs(cv.contourArea(contour))/(small*small)
        if not .48*w*h0<=a<=1.65*w*h0:
            continue
        x=cv.approxPolyDP(contour,.026*cv.arcLength(contour,True),True)
        if len(x)!=4 or not cv.isContourConvex(x):
            continue
        q=ordered(x)/small
        wi,he=np.linalg.norm(q[1]-q[0]),np.linalg.norm(q[3]-q[0])
        if not (.67*w<=wi<=1.37*w and .67*h0<=he<=1.37*h0):
            continue
        if min(np.linalg.norm(q.mean(0)-x) for x in centers)>3.3*w:
            continue
        add(q.mean(0),"visible_contour",1,q)
    return [(kind,q) for _,kind,_,q in sorted(seeds,key=lambda s:s[0])[:limit]]


def sift(gray):
    p,d=cv.SIFT_create(500,contrastThreshold=.022).detectAndCompute(gray,None)
    if d is None:
        return np.empty((0,2),"f"),np.empty((0,128),"f")
    return np.float32([x.pt for x in p]),np.sqrt(d/np.maximum(d.sum(1,keepdims=True),1))


def patch(frame,quad):
    c=quad.mean(0)
    q=np.float32(c+(quad-c)*1.36)
    target=np.float32([[0,0],[286,0],[286,400],[0,400]])
    M=cv.getPerspectiveTransform(q,target)
    photo=cv.warpPerspective(frame,M,(286,400),borderMode=cv.BORDER_CONSTANT)
    return cv.cvtColor(photo,cv.COLOR_BGR2GRAY),M


def features(gray):
    for scale,boost in ((1.,False),(1.,True),(1.4,True)):
        g=cv.resize(gray,None,fx=scale,fy=scale,interpolation=cv.INTER_CUBIC) if scale!=1 else gray
        if boost:g=cv.createCLAHE(clipLimit=2.2,tileGridSize=(8,8)).apply(g)
        p,d=sift(g)
        yield p/scale,d


def shortlist(d,index,owners,cap=MAX_KEYS):
    if len(d)<6:return []
    D,I=index.search(d,4)
    unique=Counter()
    for i in range(len(d)):
        found=set()
        for dist,idx in zip(D[i],I[i]):
            if idx<0 or dist>.42:
                continue
            j=int(owners[idx]);found.add(j)
        unique.update(found)
    return [k for k,n in sorted(unique.items(),key=lambda x:(-x[1],x[0]))[:cap] if n>=4]


def fit(ref_p,ref_d,p,d):
    if min(len(ref_d),len(d))<7:
        return None
    good={}
    for pair in cv.BFMatcher(cv.NORM_L2).knnMatch(ref_d,d,k=2):
        if len(pair)!=2:
            continue
        a,b=pair
        if a.distance<.36**.5 and a.distance<.82*b.distance:
            if a.trainIdx not in good or a.distance<good[a.trainIdx].distance:
                good[a.trainIdx]=a
    if len(good)<7:
        return None
    ordered_matches=sorted(good.values(),key=lambda x:(x.queryIdx,x.trainIdx))
    a=np.float32([ref_p[x.queryIdx] for x in ordered_matches]); b=np.float32([p[x.trainIdx] for x in ordered_matches])
    fit,mask=cv.estimateAffine2D(a,b,method=cv.RANSAC,ransacReprojThreshold=4.,maxIters=600)
    if fit is None or mask is None or np.linalg.det(fit[:,:2])<=0 or np.linalg.cond(fit[:,:2])>1.55:
        return None
    mask=mask.ravel().astype(bool)
    n=int(mask.sum())
    if n<7 or n/len(a)<.43:
        return None
    spread=np.ptp(a[mask],axis=0)
    if spread[0]<38 or spread[1]<52 or cv.contourArea(cv.convexHull(a[mask]))<1850:
        return None
    q=cv.transform(CARD.reshape(1,4,2),fit)[0]
    return n, q, spread


def deck_membership(scan,catalog,code):
    if any(r["id"]==code and r.get("excluded") for r in scan["items"]):
        return "prior_excluded_code"
    leaders={r["id"] for r in scan["items"] if not r.get("excluded")
             and catalog.get(r["id"],{}).get("kind")=="Leader"}
    card=catalog.get(code,{})
    if len(leaders)!=1 or card.get("kind") not in {"Character","Event","Stage"}:
        return "no_unique_leader_or_main_deck_role"
    color=lambda m:set((m.get("color") or "").split())
    if not color(card)&color(catalog[next(iter(leaders))]):
        return "leader_color_incompatible"
    return None


def inspect(image, scan, catalog, geometry_library, reference_dir, estimate_quantity):
    receipt=dict(state="unsupported_mode",rois_tested=0,proposals=[],decisions=[])
    if scan.get("mode")!="photo":
        return receipt
    frame=np.ascontiguousarray(np.rot90(image,-scan["rotation"]))
    H,W=frame.shape[:2]
    base=layout(scan["items"],frame.shape)
    rois=seed_slots(frame,base)
    if not rois:
        receipt["state"]="no_eligible_slot";return receipt
    data,index=geometry_library()
    known={r["id"] for r in scan["items"] if not r.get("excluded")}
    refs={}
    previous=[]
    for kind,seed in rois:
        gray,M=patch(frame,seed)
        receipt["rois_tested"]+=1
        hits={}
        for p,d in features(gray):
            for ix in shortlist(d,index,data["owners"]):
                key=str(data["keys"][ix]);code=catalog.get(key,{}).get("id",key.split("_",1)[0])
                if key not in refs:
                    im=cv.imread(str(reference_dir/(key+".jpg")),0)
                    if im is None:
                        refs[key]=None
                    else:
                        im=cv.resize(im,(210,294))
                        ref_p,ref_d=sift(im)
                        mask=(ref_p[:,1]<237)&((ref_p[:,1]<118)|(ref_p[:,1]>166))
                        refs[key]=(ref_p[mask],ref_d[mask])
                reference=refs[key]
                if reference is None or (match:=fit(*reference,p,d)) is None:
                    continue
                n,qq,spread=match
                q=cv.perspectiveTransform(qq.reshape(1,4,2),np.linalg.inv(M))[0]
                if (not supported(q) or (q<-4).any() or (q>np.float32([W+4,H+4])).any() or
                    overlap(q,seed)<.56 or not .55<=area(q)/area(seed)<=1.65):
                    continue
                if any(overlap(q,x)>.31 for x in base):
                    continue
                if code not in hits or n>hits[code][0]:
                    hits[code]=(n,key,q,spread)
        ranking=sorted(hits.items(),key=lambda t:(-t[1][0],t[0]))
        if not ranking:
            receipt['decisions'].append(dict(slot=kind,reason="no_local_geometric_match"));continue
        code,(n,key,q,span)=ranking[0]
        runner=ranking[1][1][0] if len(ranking)>1 else 0
        record=dict(slot=kind,id=code,key=key,inliers=n,runner_up=runner,source_span=span.tolist(),
                    quad=np.round(q/np.float32([W,H]),5).tolist())
        membership=deck_membership(scan,catalog,code)
        if membership:
            record.update(reason=membership)
        elif code in known:
            record.update(reason="existing_code_not_a_new_omission")
        elif n<9 or n-runner<4:
            record.update(reason="insufficient_exact_margin")
        elif any(overlap(q,p)>.30 for p in previous):
            record.update(reason="overlap_earlier_proposal")
        else:
            qty=estimate_quantity(frame,q,code)
            if type(qty) is not int or qty<1:
                record.update(reason="no_positive_quantity_evidence")
            else:
                record.update(reason="local_exact_SIFT",qty=qty)
                receipt["proposals"].append(record)
                previous.append(q);known.add(code)
        receipt["decisions"].append(record)
    receipt["state"]="proposed" if receipt["proposals"] else "abstained"
    return receipt


def apply_shadow(image, scan, get_catalog, geometry_library, reference_dir, estimate_quantity):
    """Call after copy limits; never writes to scan.items or accepted counts."""
    if os.getenv("DECKLENS_LOCAL_OMISSION_V9")!="shadow":
        return scan
    try:
        diagnostic=inspect(image,scan,get_catalog(),geometry_library,reference_dir,estimate_quantity)
    except (ValueError,TypeError,cv.error,ArithmeticError) as e:
        diagnostic=dict(state="invalid_input",error_type=type(e).__name__,proposals=[])
    return dict(scan,localOmissionV9=diagnostic)
