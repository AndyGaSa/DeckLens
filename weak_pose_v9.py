"""Experimental local pose proposals. Three/four correspondences alone never produce a card."""
from collections import Counter

import cv2 as cv
import numpy as np

from omission_recovery_v9 import CARD, MAX_ROIS, area, deck_membership, features, layout, overlap, patch, seed_slots, sift, supported


def fit_weak(ref_p,ref_d,p,d):
    if min(len(ref_d),len(d))<4:
        return None
    good={}
    for pair in cv.BFMatcher(cv.NORM_L2).knnMatch(ref_d,d,k=2):
        if len(pair)!=2:
            continue
        a,b=pair
        if a.distance<.65 and a.distance<.87*b.distance:
            if a.trainIdx not in good or a.distance<good[a.trainIdx].distance:
                good[a.trainIdx]=a
    if len(good)<3:
        return None
    matches=sorted(good.values(),key=lambda x:(x.queryIdx,x.trainIdx))
    a=np.float32([ref_p[x.queryIdx] for x in matches]);b=np.float32([p[x.trainIdx] for x in matches])
    M,m=cv.estimateAffinePartial2D(a,b,method=cv.RANSAC,ransacReprojThreshold=4.,maxIters=500)
    if M is None or m is None or np.linalg.det(M[:,:2])<=0:
        return None
    mask=m.ravel().astype(bool)
    n=int(mask.sum());inlier=a[mask]
    if n<3 or n/len(a)<.43:
        return None
    span=np.ptp(inlier,axis=0)
    if span[0]<38 or span[1]<52 or cv.contourArea(cv.convexHull(inlier))<1200:
        return None
    q=cv.transform(CARD.reshape(1,4,2),M)[0]
    return n,q,span


def frame_crop(im,q):
    M=cv.getPerspectiveTransform(np.float32(q),CARD)
    return cv.warpPerspective(im,M,(210,294))


def inspect_weak(image,scan,catalog,geometry_library,reference_dir,estimate_quantity,identify):
    result=dict(state="unsupported_mode",rois_tested=0,proposals=[],decisions=[])
    if scan["mode"]!="photo":return result
    frame=np.ascontiguousarray(np.rot90(image,-scan["rotation"]))
    H,W=frame.shape[:2]; dims=np.float32([W,H])
    base=layout(scan["items"],frame.shape)
    rois=seed_slots(frame,base,limit=MAX_ROIS)
    if not rois:
        result["state"]="no_eligible_slot";return result
    data,index=geometry_library();refs={}
    present={r["id"] for r in scan["items"] if not r.get("excluded")}
    for kind,seed in rois:
        gray,M=patch(frame,seed)
        # Multiple scales preserve high-resolution evidence; require exact
        # correspondence and independent code-specific embedding on the fitted face.
        transforms=list(features(gray))
        seedboard=frame_crop(frame,seed)
        ref_input=[seedboard]
        priors=identify(ref_input)[0]
        result["rois_tested"]+=1
        best={}
        for p,d in transforms:
            if len(d)<5:continue
            ds,ii=index.search(d,4)
            votes=Counter()
            for a,b in zip(ds,ii):
                votes.update({int(data["owners"][j]) for dist,j in zip(a,b) if j>=0 and dist<.48})
            candidate_keys=list(dict.fromkeys([str(data["keys"][i]) for i,n in votes.most_common(14) if n>=3]
                                  +[k for k,_ in priors[:4]]))
            for key in candidate_keys:
                code=catalog.get(key,{}).get("id",key.split("_",1)[0])
                if key not in refs:
                    im=cv.imread(str(reference_dir/(key+".jpg")),0)
                    if im is None:
                        refs[key]=None
                    else:
                        p0,d0=sift(cv.resize(im,(210,294)));mask=p0[:,1]<237
                        refs[key]=(p0[mask],d0[mask])
                ref=refs[key]
                if not ref or (m:=fit_weak(*ref,p,d)) is None:continue
                n,qq,span=m
                q=cv.perspectiveTransform(qq.reshape(1,4,2),np.linalg.inv(M))[0]
                if (not supported(q) or (q<-4).any() or (q>dims+4).any()
                    or overlap(q,seed)<.60 or not .58<=area(q)/area(seed)<=1.58
                    or any(overlap(q,t)>.31 for t in base)):
                    continue
                prior=best.get(code)
                if prior is None or n>prior[0]:
                    best[code]=(n,key,q,span)
        ranked=sorted(best.items(),key=lambda t:(-t[1][0],t[0]))[:4]
        record=dict(slot=kind,seed_quad=np.round(seed/dims,5).tolist(),ranked=[])
        if ranked:
            votes=identify([frame_crop(frame,x[1][2]) for x in ranked])
            for i,(code,(n,key,q,span)) in enumerate(ranked):
                witness=votes[i];tkey,score=witness[0] if witness else ("",0)
                tc=catalog.get(tkey,{}).get("id",tkey.split("_",1)[0])
                top=(tc,(tkey,score))
                runner=witness[1][1] if len(witness)>1 else 0
                membership=deck_membership(scan,catalog,code)
                accepted=(not membership and n>=4 and top[0]==code and top[1][1]>=.74 and top[1][1]-runner>=.065 and code not in present)
                item=dict(id=code,key=key,inliers=n,source_span=span.tolist(),embedding_code=top[0],embedding_score=top[1][1],
                          embedding_margin=round(top[1][1]-runner,4),quad=np.round(q/dims,5).tolist(),
                          reason="independent_visual_witness" if accepted else membership or "weak_or_conflicting_witness")
                record["ranked"].append(item)
                if accepted:
                    qty=estimate_quantity(frame,q,code)
                    if type(qty) is int and qty>=1:
                        result["proposals"].append(dict(item,qty=qty,slot=kind,runner_up=0))
                        present.add(code);base.append(q)
                        break
        result["decisions"].append(dict(record,reason="witness_checked" if ranked else "no_pose"))
    result["state"]="proposed" if result["proposals"] else "abstained"
    return result
