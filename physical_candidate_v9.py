"""Opt-in projection writer for geometrically evidenced physical V9 changes."""
import os
from collections import Counter

import cv2 as cv

from deck_rules import allowed_copies


def apply_counts(scan, diagnostic, cards, *, write=False):
    scan["physicalV9"]=diagnostic
    if not write:
        return scan
    ids=Counter(r["id"] for r in scan["items"] if not r.get("excluded"))
    for row in scan["items"]:
        code=row["id"]
        qty=diagnostic.get("projection",{}).get(code)
        if (row.get("excluded") or row.get("die") or ids[code]!=1 or type(qty) is not int
            or not 1<=qty<=allowed_copies(code) or row.get("rawQty") is not None
            or cards.get(code,{}).get("kind") not in {"Character","Stage","Event"}):
            continue
        row.update(qty=qty,priorQty=row["qty"],review=True,reason="Evidencia geométrica V9")
    return scan


def apply_role(scan, result, cards, *, write=False):
    scan["visibleLeaderV9"]=result
    if not write or not result:
        return scan
    items=[x for x in scan["items"] if not x.get("excluded")]
    code=result.get("code")
    if cards.get(code,{}).get("kind")!="Leader" or any(cards.get(r["id"],{}).get("kind")=="Leader" for r in items):
        return scan
    matches=[r for r in items if r["id"]==result["former"]]
    if len(matches)!=1:
        return scan
    front=matches[0]
    detail=dict(priorId=front["id"],priorQty=front["qty"],id=code,key=result["key"],
                quad=result["quad"],qty=1,matches=result["inliers"],die=False,
                review=True,reason="Líder visible: coincidencia local y diseño impreso")
    detail["choices"]=list(dict.fromkeys([code,front["id"],*(front.get("choices") or [])]))
    front.update(detail)
    return scan


def apply_omissions(scan, diagnostic, cards, *, write=False):
    scan["localOmissionV9"]=diagnostic
    if not write:
        return scan
    from omission_recovery_v9 import deck_membership
    import numpy as np
    # Reserve prior excluded identities as well. A supplemental crop must
    # not bypass the base leader and color checks or replace active items.
    ids={r["id"] for r in scan["items"]}
    for p in diagnostic.get("proposals",[]):
        code=p["id"]
        qty=p["qty"]
        q=np.float32(p.get("quad"))
        if (code in ids or deck_membership(scan,cards,code) or type(qty) is not int
            or not 1<=qty<=allowed_copies(code) or q.shape!=(4,2) or not np.isfinite(q).all()
            or np.min(q)<-.005 or np.max(q)>1.005 or not cv.isContourConvex(q)):
            continue
        scan["items"].append(dict(id=code,key=p["key"],qty=qty,quad=p["quad"],
                                  matches=p["inliers"],die=False,excluded=False,review=True,
                                  choices=[code],reason="SIFT local V9"))
        ids.add(code)
    return scan


def run(image, scan, cards, references, counter, library, extract):
    if scan["mode"]!="photo":
        return scan
    quantity=os.getenv("DECKLENS_PHYSICAL_V9","off")
    role=os.getenv("DECKLENS_ROLE_V9","off")
    omission=os.getenv("DECKLENS_LOCAL_OMISSION_V9","off")
    if quantity in {"candidate","shadow"}:
        from physical_multiband_v9 import propose
        try:
            diagnostic=propose(image,scan,cards,references,counter)
        except (ValueError,TypeError,cv.error) as error:
            diagnostic={"projection":{},"error":type(error).__name__}
        apply_counts(scan,diagnostic,cards,write=quantity=="candidate")
    if role in {"candidate","shadow"}:
        from local_leader_v9 import inspect
        try:
            decision=inspect(image,scan,cards,references,library,extract)
        except (ValueError,TypeError,cv.error) as error:
            decision=None
            scan["visibleLeaderV9Error"]=type(error).__name__
        apply_role(scan,decision,cards,write=role=="candidate")
    if omission in {"candidate","shadow"}:
        from omission_recovery_v9 import inspect
        try:
            diagnostic=inspect(image,scan,cards,library,references,counter)
        except (ValueError,TypeError,cv.error,ArithmeticError) as error:
            diagnostic={"proposals":[],"error":type(error).__name__}
        apply_omissions(scan,diagnostic,cards,write=omission=="candidate")
    return scan
