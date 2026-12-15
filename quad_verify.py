"""Experimental shadow-only verifier; proposals never become deck entries."""
import math
import re
import subprocess

import cv2 as cv
import numpy as np

from quad_detector import detect_quads, intersection


def read_printed_code(tile, catalogue):
    """Recognize only unambiguous exact known codes within the card face."""
    if tile.size==0:
        return None
    h,w=tile.shape[:2]
    band=cv.cvtColor(tile[int(.82*h):h,int(.10*w):w],cv.COLOR_BGR2GRAY)
    band=cv.resize(band,None,fx=3,fy=3,interpolation=cv.INTER_CUBIC)
    band=cv.copyMakeBorder(band,10,10,10,10,cv.BORDER_CONSTANT,value=255)
    ok,encoded=cv.imencode(".png",band)
    if not ok:
        return None
    try:
        job=subprocess.run(["tesseract","stdin","stdout","--psm","11","-c",
                            "tessedit_char_whitelist=0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ-","tsv"],
                           input=encoded.tobytes(),capture_output=True,timeout=1,check=True)
    except (OSError,subprocess.SubprocessError):
        return None
    found={}
    for line in job.stdout.decode(errors="replace").splitlines()[1:]:
        cols=line.split("\t")
        if len(cols)!=12 or not re.fullmatch(r"[A-Z]{1,4}[0-9]{0,2}-[0-9]{3}",cols[-1]):
            continue
        try:
            confidence=float(cols[-2])
        except ValueError:
            continue
        if confidence>=85 and cols[-1] in catalogue:
            found[cols[-1]]=confidence
    if len(found)==1:
        return next(iter(found.items()))
    return None


def verify(frame, items, catalogue, identify, warp, *, ocr=False, budget=10, ocr_budget=3):
    """Score only unoccupied geometry; visual scores are not probabilities."""
    h,w=frame.shape[:2]
    size=np.array([w,h],np.float32)
    active=[i for i in items if not i.get("excluded")]
    occupied=[]
    for i in active:
        if i.get("quad") is None:
            continue
        q=np.float32(i["quad"])*size
        if q.shape==(4,2) and cv.isContourConvex(q):
            occupied.append((i["id"],q))
    seen={i["id"] for i in active}
    leaders={i["id"] for i in active if catalogue.get(i["id"],{}).get("kind")=="Leader"}
    colors=set((catalogue[next(iter(leaders))].get("color") or "").split()) if len(leaders)==1 else set()
    rows=[]
    free=[]
    for p in detect_quads(frame):
        q=p["quad"]
        area=cv.contourArea(q)
        overlaps=[code for code,r in occupied
                  if intersection(q,r)>.31*min(area,cv.contourArea(r))]
        rec={**p,"quad":np.round(q/size,6).tolist(),"overlap_codes":overlaps}
        rows.append(rec)
        if overlaps:
            rec["gate"]="protected_baseline"
        elif len(free)>=budget:
            rec["gate"]="verification_budget"
        else:
            free.append((rec,warp(frame,q)))
    if not free:
        return rows
    ranks=[]
    identify([tile for _,tile in free],diagnostics=ranks)
    ocr_attempts=0
    for (rec,tile),rank in zip(free,ranks):
        rank=[(key,float(score)) for key,score in rank if math.isfinite(score)]
        rec["top10"]=rank
        if not rank:
            rec["gate"]="no_visual_candidates"
            continue
        key,score=rank[0]
        code=key.split("_")[0]
        rec.update(code=code,visual_score=score,margin=round(score-rank[1][1],3) if len(rank)>1 else None)
        color=set((catalogue.get(code,{}).get("color") or "").split())
        rec["color_gate"] = ("compatible" if colors & color else "incompatible") if colors and color else "unknown"
        if code not in catalogue or catalogue[code].get("kind") not in {"Character","Stage","Event"}:
            rec["gate"]="non_playable_or_leader"
        elif code in seen:
            rec["gate"]="existing_code_no_inferred_copies"
        elif rec["color_gate"]!="compatible":
            rec["gate"]="color_not_verified"
        elif score<.73 or rec["margin"] is None or rec["margin"]<.07:
            rec["gate"]="insufficient_visual"
        else:
            # OCR alone, top-k alone, and questionable geometry never promote a row.
            allow_ocr=ocr and ocr_attempts<ocr_budget
            if allow_ocr:
                ocr_attempts+=1
            read=read_printed_code(tile,catalogue) if allow_ocr else None
            rec["ocr_attempted"]=allow_ocr
            rec["ocr"] = read
            rec["gate"] = ("independently_corroborated_shadow_only" if read and read[0]==code
                           else "ocr_conflict" if read else "ocr_unconfirmed")
    return rows
