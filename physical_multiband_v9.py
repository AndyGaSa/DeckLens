"""Bounded multiband print and edge-owner checks, disabled unless called."""
from functools import lru_cache
import re
from collections import Counter
import cv2 as cv
import numpy as np
from deck_rules import allowed_copies
from front_strip_v9 import propose as right_propose

@lru_cache(maxsize=256)
def variants(cards, code):
    if not re.fullmatch(r"[A-Z0-9]{1,8}-[0-9]{3}", code):
        return ()
    out = []
    for path in sorted(cards.glob(code+"*.jpg")):
        if not re.fullmatch(re.escape(code)+r"(?:_[A-Za-z0-9]+)?", path.stem):
            continue
        ref = cv.imread(str(path), cv.IMREAD_GRAYSCALE)
        if ref is not None:
            out.append((path.stem, cv.resize(ref, (210,294))))
    return tuple(out)


def matrix(q):
    return cv.getPerspectiveTransform(np.float32(q), np.float32([[290,60],[500,60],[500,354],[290,354]]))


def strip_evidence(im, q, code, cards):
    g = cv.cvtColor(cv.warpPerspective(im,matrix(q),(500,400)), cv.COLOR_BGR2GRAY)
    rows = []
    for key, ref in variants(cards, code):
        scores = []
        for y in range(10,265,24):
            target = ref[y:y+24,6:26]
            if target.std() < 12:
                continue
            field = cv.matchTemplate(g[60+y-7:60+y+24+8,86:326], target, cv.TM_CCOEFF_NORMED)
            scores.append(np.max(field, axis=0))
        if len(scores) < 7:
            continue
        scores = np.asarray(scores)
        signal = np.quantile(scores,.47,axis=0)
        for i in range(6,len(signal)-6):
            x = 80+i
            if not (125 <= x <= 271) or signal[i] < .58 or signal[i] != max(signal[i-6:i+7]):
                continue
            support = np.flatnonzero(scores[:,i] >= .65)
            rows.append((x,round(float(signal[i]),3),key,int(len(support)),int(np.ptp(support)) if len(support) else 0))
    peaks = []
    for row in sorted(rows,key=lambda a:-a[1]):
        if all(abs(row[0]-other[0]) >= 14 for other in peaks):
            peaks.append(row)
    return sorted(peaks, reverse=True)


def print_run(peaks):
    strong = sorted(p[0] for p in peaks if p[1]>=.73 and p[3]>=6 and p[4]>=6)
    if not strong:
        return None
    gaps = np.diff(strong + [290])
    return len(strong)+1 if min(gaps)>=16 and max(gaps)<=66 else None


def neighbor_owns_edge(x, left_of_code, neighbor_groups):
    """Match both ends of a different identified face's near-facing side."""
    for ident, matches, quad in neighbor_groups:
        if ident == left_of_code or matches < 8:
            continue
        a = np.asarray(quad)[[1,2]]
        if np.max(abs(a[:,0]-x)) <= 10 and np.max(abs(a[:,1]-[60,354])) <= 24:
            return ident
    return None


def lower_if_collision(base, offsets, scores, peaks, code, neighbor_groups):
    if base != 4 or len(offsets) != 3 or min(scores[:2]) < .90 or not (.55 <= scores[2] <= .73):
        return None
    target = 290-offsets[2]
    witnesses = [p for p in peaks if abs(p[0]-target)<=11 and p[1]>=.58 and p[3]>=4 and p[4]>=6]
    if witnesses:
        return None
    return neighbor_owns_edge(target,code,neighbor_groups)


def propose(image, scan, cards, references, counter):
    """Return local geometry proposals; conflicting arms abstain."""
    if scan.get("mode") != "photo":
        return {"projection":{},"evidence":{}}
    rows=[r for r in scan["items"] if not r.get("excluded")]
    if not 8<=len(rows)<=30 or sum(bool(r.get("die")) for r in rows)>=3:
        return {"projection":{},"evidence":{}}
    right=right_propose(image,scan,cards,references)
    frame=np.ascontiguousarray(np.rot90(image,-scan["rotation"]))
    scale=np.float32(frame.shape[:2][::-1])
    ids=Counter(r["id"] for r in rows)
    geom=[]
    for r in rows:
        try:q=np.asarray(r.get("quad"),np.float32)*scale
        except (ValueError,TypeError):continue
        if q.shape==(4,2) and cv.isContourConvex(q) and np.isfinite(q).all():
            geom.append((r,q))
    projection=right["projection"].copy()
    observations={k:{"method":"right_visible_print","observed":v} for k,v in right["offers"].items()}
    for r,q in geom:
        code=r["id"]
        qty=r["qty"]
        if (qty not in {1,4} or ids[code]!=1 or r.get("die") or r.get("rawQty") is not None
            or allowed_copies(code)!=4 or (r.get("matches") or 0)<5
            or cards.get(code,{}).get("kind") not in {"Character","Stage","Event"}):
            continue
        p=strip_evidence(frame,q,code,references)
        after=None
        detail={}
        if qty==1:
            estimate=print_run(p)
            if estimate and 1<estimate<=allowed_copies(code):
                after=estimate
                detail={"method":"mixed_print_left","strips":p}
        else:
            record={}
            found=counter(frame,q,code,evidence_sink=record)
            if found==qty and "offsets" in record:
                mat=matrix(q)
                neighbors=[(rr["id"],int(rr.get("matches") or 0),cv.perspectiveTransform(n[None],mat)[0])
                           for rr,n in geom if rr is not r]
                collision=lower_if_collision(qty,record["offsets"],record["scores"],p,code,neighbors)
                if collision:
                    after=qty-1
                    detail={"method":"neighbor_edge_ownership","neighbor":collision,"print_strips":p,
                            "legacy":record}
        if after is not None and after!=qty:
            if code in projection:
                # Evidence on both sides without explicit instance matching
                # is ambiguous even if both arms suggest the same number.
                observations[code]={"method":"conflicting_arms","state":"abstain"}
                projection.pop(code)
            else:
                projection[code]=after
                observations[code]=detail
    return {"projection":projection,"evidence":observations}
