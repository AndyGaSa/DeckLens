"""Conservative duplicate cleanup inside a circular OCR shadow view only."""
from collections import Counter
from copy import deepcopy
import os

import cv2 as cv
import numpy as np

from digital_corner_v4 import apply_corner
from digital_multiplier_v4 import is_grid


KINDS = {"Character","Stage","Event"}


def geometry(rows, catalog, size):
    out=[]
    for i,r in enumerate(rows):
        if r.get("excluded") or catalog.get(r["id"],{}).get("kind") not in KINDS:
            continue
        q=np.float32(r.get("quad"))*size if r.get("quad") is not None else None
        if q is None or q.shape!=(4,2) or not np.isfinite(q).all() or not cv.isContourConvex(q):
            continue
        a,b=q.min(0),q.max(0)
        out.append((i,q,[*a,*(b-a)]))
    return out


def duplicate(q,r):
    a=abs(cv.contourArea(q))
    b=abs(cv.contourArea(r))
    if min(a,b)<=0 or min(a,b)/max(a,b)<.70:
        return False
    overlap,_=cv.intersectConvexConvex(q,r)
    width=min(np.linalg.norm(q[1]-q[0]),np.linalg.norm(r[1]-r[0]))
    return (overlap/(a+b-overlap)>=.65
            and np.linalg.norm(q.mean(0)-r.mean(0))<=.22*width)


def inspect(image, scan, catalog):
    result=dict(state="unsupported_mode", grid_before=False, grid_after=False,
                dropped_slots=[], hints=[], projection={})
    if scan.get("mode")!="digital":
        return result
    rows=scan["items"]
    w,h=image.shape[1::-1]
    if scan["rotation"]%2:w,h=h,w
    geo=geometry(rows,catalog,np.float32([w,h]))
    if len(geo)<6:
        result["state"]="insufficient_geometry"
        return result
    if len(geo)>70:
        result["state"]="geometry_cap"
        return result
    base_good=is_grid([b for _,_,b in geo])
    result["grid_before"]=bool(base_good)
    dropped=set()
    ambiguous=set()
    if not base_good:
        neighbors={i:set() for i,_,_ in geo}
        for p,(i,q,_) in enumerate(geo):
            for j,r,_ in geo[p+1:]:
                if duplicate(q,r):
                    if rows[i]["id"]!=rows[j]["id"]:
                        result["state"]="conflicting_overlapping_codes"
                        return result
                    neighbors[i].add(j)
                    neighbors[j].add(i)
        visited=set()
        for i in neighbors:
            if i in visited or not neighbors[i]:
                continue
            group=set([i]); queue=[i]
            while queue:
                current=queue.pop()
                for other in neighbors[current]-group:
                    group.add(other);queue.append(other)
            visited |= group
            if any(not (group-{j}) <= neighbors[j] for j in group):
                result["state"]="ambiguous_overlap_chain"
                return result
            winner=max(group,key=lambda j:(rows[j].get("matches") or 0,
                                         not rows[j].get("review",True),-j))
            dropped |= group-{winner}
            ambiguous.add(rows[i]["id"])
        if not dropped:
            # One much smaller enclosed detection can fail global scale
            # regularity while still identifying the exact same tile.
            med=np.median([b[2:] for _,_,b in geo],axis=0)
            outliers=[(i,q) for i,q,b in geo if np.max(np.abs(b[2:]/med-1))>.10]
            if len(outliers)==1 and len(geo)-1>=.90*len(geo):
                i,small=outliers[0]
                a=abs(cv.contourArea(small))
                parents=[]
                for j,q,_ in geo:
                    if i==j or not 0<a<=.70*abs(cv.contourArea(q)):
                        continue
                    overlap,_=cv.intersectConvexConvex(q,small)
                    if overlap/a>=.85:
                        parents.append(j)
                if (len(parents)==1 and rows[i]["id"]==rows[parents[0]]["id"]):
                    dropped.add(i)
                    ambiguous.add(rows[i]["id"])
            if not dropped:
                result["state"]="no_strong_duplicate"
                return result
    result["dropped_slots"]=sorted(dropped)
    result["grid_after"]=bool(is_grid([b for i,_,b in geo if i not in dropped]))
    if not result["grid_after"]:
        result["state"]="still_not_grid"
        return result
    replay={"mode":"digital","rotation":scan["rotation"],
            "items":[deepcopy(r) for i,r in enumerate(rows) if i not in dropped]}
    for r in replay["items"]:r.pop("digitalCornerV4",None)
    apply_corner(image,replay,catalog)
    counts=Counter(r["id"] for r in rows if not r.get("excluded"))
    for row in replay["items"]:
        hint=row.get("digitalCornerV4")
        if hint is None:
            continue
        code=row["id"]
        eligible=bool(hint.get("eligible") and code not in ambiguous and counts[code]==1)
        result["hints"].append(dict(code=code,quantity=hint["quantity"],eligible=eligible))
        if eligible and hint["quantity"]!=row["qty"]:
            result["projection"][code]=int(hint["quantity"])
    result["state"]=("rescue_hints" if result["projection"] else "rescue_abstained") if dropped else (
        "legacy_grid_hints" if result["projection"] else "legacy_grid_abstained")
    return result


def apply_shadow(image, scan, get_catalog):
    if os.getenv("DECKLENS_DIGITAL_GRID_V6")=="shadow" and scan.get("mode")=="digital":
        try:
            scan["digitalGridV6"]=inspect(image,scan,get_catalog())
        except (ValueError,TypeError,cv.error):
            scan["digitalGridV6"]=dict(state="invalid_geometry",projection={})
    return scan
