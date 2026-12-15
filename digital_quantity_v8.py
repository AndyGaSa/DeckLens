"""Alternative digital quantity evidence. Observes only, never writes live counts."""
from collections import Counter
import os

import cv2 as cv
import numpy as np

from deck_rules import allowed_copies
from digital_quantity_v7 import _badge as _v7_badge, _grid, _match, _roi

KINDS={"Character","Stage","Event"}


def _glyphs(mask, *, require_prefix=False, bare_only=False):
    """Read one/two explicit digits; no probability smoothing or deck priors."""
    h,w=mask.shape
    if not mask.any() or mask.mean()>.46 or any((mask[0].any(),mask[-1].any(),
                                               mask[:,0].any(),mask[:,-1].any())):
        return None
    _,labels,stats,centers=cv.connectedComponentsWithStats(mask.astype(np.uint8))
    ranked=sorted((x,i) for i,(x,y,a,b,area) in enumerate(stats[1:],1)
        if area>=max(4,.011*h*w) and .30*h<=b<=.95*h and .09*w<=a<=.83*w)
    if not 1<=len(ranked)<=3:
        return None
    out=[]
    for _,i in ranked:
        token=_match(labels==i,"1234567890x",maximum=.28,margin=.027)
        if token is None:
            return None
        out.append(token)
    prefixed=out[0]=="x"
    if (require_prefix and not prefixed) or (bare_only and prefixed):
        return None
    digits=out[1:] if prefixed else out
    if not 1<=len(digits)<=2 or digits[0]=="0" or not all(c in "0123456789" for c in digits):
        return None
    qty=int("".join(digits))
    return (qty,prefixed) if 1<=qty<=50 else None


def _contained(shape, layout):
    h,w=shape
    canvas=np.zeros((h,w),np.uint8)
    if layout=="circle":
        cv.ellipse(canvas,((w-1)//2,(h-1)//2),(max(1,int(.41*w)),max(1,int(.41*h))),
                   0,0,360,1,-1)
    else:
        yl,xl=max(2,round(.13*h)),max(2,round(.10*w))
        canvas[yl:h-yl,xl:w-xl]=1
    return canvas.astype(bool)


def _badge_shape(roi, layout, anchor):
    # Stable, near-gray black or genuinely flat colored/white panels. Pixels
    # must create their own tightly bounded background, not just a bright digit.
    gray=cv.cvtColor(roi,cv.COLOR_BGR2GRAY)
    chroma=np.ptp(roi.astype(np.int16),axis=2)
    if layout=="circle":
        masks=[(gray<67)&(chroma<32)]
    else:
        masks=[(gray<70)&(chroma<34), (gray>187)&(chroma<20)]
    options=[]
    for binary in masks:
        m=binary.astype(np.uint8)
        m=cv.morphologyEx(m,cv.MORPH_CLOSE,np.ones((3,3),np.uint8))
        cont,_=cv.findContours(m,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)
        for c in cont:
            x,y,w,h=cv.boundingRect(c)
            if not (16<=w<=78 and 14<=h<=52):
                continue
            center=(x+w/2,y+h/2)
            if abs(center[0]-anchor[0])>39 or abs(center[1]-anchor[1])>25:
                continue
            area=cv.contourArea(c)
            if layout=="circle":
                per=cv.arcLength(c,True)
                if not (.73<=w/h<=1.28 and per and 4*np.pi*area/(per*per)>=.66
                        and .53<=area/(w*h)<=.88 and
                        np.hypot(center[0]-anchor[0],center[1]-anchor[1])<=31):
                    continue
            elif not (1.3<=w/h<=3.7 and area/(w*h)>=.78 and
                      len(cv.approxPolyDP(c,.055*cv.arcLength(c,True),True))==4):
                continue
            stencil=_contained((h,w),layout)
            crop=gray[y:y+h,x:x+w]
            if not stencil.any():
                continue
            level=np.median(crop[stencil])
            contrast=crop.astype(np.int16)-level
            ink=((contrast>85) if level<110 else (contrast < -92))&stencil
            digit=_glyphs(ink,bare_only=layout=="circle")
            if digit:
                qty,prefix=digit
                options.append((qty,prefix,center,(x,y,w,h),float(np.hypot(center[0]-anchor[0],center[1]-anchor[1]))))
    if len({x[0] for x in options})!=1:
        return None
    return min(options,key=lambda x:x[-1])


def _bottom_roi(frame,q):
    # Bottom right is (174,38) in this rectification; let badges overhang.
    dst=np.float32([[34,-158],[174,-158],[174,38],[34,38]])
    h=cv.getPerspectiveTransform(q,dst)
    return cv.warpPerspective(frame,h,(226,83),borderValue=(127,127,127))


def _naked(roi):
    """Digit in a flat *outside-face* footer; never read costs/power on a card."""
    gray=cv.cvtColor(roi[42:75,140:203],cv.COLOR_BGR2GRAY)
    rim=np.r_[gray[0],gray[-1],gray[:,0],gray[:,-1]].astype(float)
    bg=float(np.median(rim))
    if bg<175 or np.quantile(abs(rim-bg),.95)>18:
        return None
    ink=(bg-gray.astype(float)>=90)
    result=_glyphs(ink,bare_only=True)
    if result is None:
        return None
    x,y,w,h=cv.boundingRect(ink.astype(np.uint8))
    if not 9<=h<=26 or not .33<=w/h<=1.2:
        return None
    return (result[0],False,(140+x+w/2,42+y+h/2),(140+x,42+y,w,h),0)


def _circle(roi):
    direct=_badge_shape(roi,"circle",(174,56))
    if direct:
        return direct
    # The validated V7 corner mask handles docked disks joined to card art.
    old=_v7_badge(roi,"circle")
    if old is None:
        return None
    x,y,w,h=old[2]
    digit=old[0]
    label=_match(digit,"123456789",maximum=.24,margin=.034)
    return (int(label),False,(x+w/2,y+h/2),(x,y,w,h),0) if label else None


def _circle_at_peer(roi, box):
    """Peers suggest a window, never a glyph, colour, or quantity."""
    x,y,w,h=box
    if min(x,y)<0 or x+w>roi.shape[1] or y+h>roi.shape[0]:
        return None
    local=cv.cvtColor(roi[y:y+h,x:x+w],cv.COLOR_BGR2GRAY)
    stencil=_contained((h,w),"circle")
    if float((local[stencil]<67).mean())<.76:
        return None
    ink=(local>145)&stencil
    label=_glyphs(ink,bare_only=True)
    if label is None:
        return None
    return (label[0],False,(x+w/2,y+h/2),box,0)


def _layout_reads(reads, n, family):
    # Compare anchor location and source shape, not digit quantity; each
    # projection must come from its independently decoded local glyph.
    good=[(i,r) for i,r in reads.items() if r]
    if len(good)<max(5,int(np.ceil(.60*n))):
        return {}
    mid=np.median([r[2] for _,r in good],axis=0)
    dims=np.median([r[3][2:] for _,r in good],axis=0)
    peers={i:r for i,r in good if np.linalg.norm(np.asarray(r[2])-mid)<=12
           and max(abs(np.asarray(r[3][2:])/dims-1))<=.44}
    if len(peers)<max(5,int(np.ceil(.60*n))):
        return {}
    # Repeated arbitrary numbers of one value in a bare/footer layout are
    # common card-body false positives. Require visible varied glyphs and
    # tighter coverage for an unframed candidate.
    unique=len({r[0] for r in peers.values()})
    if family=="bare_footer" and (unique<2 or len(peers)<int(np.ceil(.75*n))):
        return {}
    if family.startswith("rectangle") and not any(r[1] for r in peers.values()) and unique<2:
        return {}
    return peers


def inspect(image, scan, cards):
    result={"state":"unsupported_mode","layout":None,"evidence":[],"projection":{}}
    if scan.get("mode")!="digital":
        return result
    frame=np.ascontiguousarray(np.rot90(image,-scan["rotation"]))
    if frame.ndim!=3 or frame.shape[2]!=3:
        return {**result,"state":"unsupported_frame"}
    w,h=frame.shape[1],frame.shape[0]
    items=scan["items"]
    unique=Counter(row["id"] for row in items if not row.get("excluded"))
    rows=[]
    for i,row in enumerate(items):
        if (row.get("excluded") or row.get("die") or row.get("rawQty") is not None
            or unique[row["id"]]!=1 or cards.get(row["id"],{}).get("kind") not in KINDS):
            continue
        q=np.asarray(row.get("quad"),np.float32)*[w,h] if row.get("quad") is not None else None
        q=q.astype(np.float32) if q is not None else None
        if q is not None and q.shape==(4,2) and np.isfinite(q).all() and cv.isContourConvex(q):
            rows.append((i,q))
    if len(rows)>70 or not _grid([q for _,q in rows]):
        return {**result,"state":"grid_unverified"}
    families={name:{} for name in ("black_disc","rectangle_upper","rectangle_lower","bare_footer")}
    upper={i:_roi(frame,q) for i,q in rows}
    for i,q in rows:
        top=upper[i]
        lower=_bottom_roi(frame,q)
        families["black_disc"][i]=_circle(top)
        families["rectangle_upper"][i]=_badge_shape(top,"rectangle",(164,65))
        families["rectangle_lower"][i]=_badge_shape(lower,"rectangle",(164,36))
        families["bare_footer"][i]=_naked(lower)
    modes={n:r for n,v in families.items() if (r:=_layout_reads(v,len(rows),n))}
    if len(modes)!=1:
        return {**result,"state":"layout_conflict" if modes else "layout_unverified"}
    layout,reads=next(iter(modes.items()))
    result.update(state="shadow_hints",layout=layout)
    original_reads=set(reads)
    if layout=="black_disc":
        # Strong independent shapes establish geometry. A neighbouring cell
        # can attach to dark artwork yet retain a clean local badge + glyph.
        box=tuple(np.rint(np.median([r[3] for r in reads.values()],axis=0)).astype(int))
        for i in upper.keys()-original_reads:
            if (value:=_circle_at_peer(upper[i],box)):
                reads[i]=value
    for i,(qty,prefix,_center,box,_dist) in reads.items():
        row=items[i]
        eligible=qty<=allowed_copies(row["id"])
        result["evidence"].append({"slot":i,"quantity":qty,"box":[int(x) for x in box],
                                   "prefixed":prefix,"eligible":eligible,
                                   "peer_window":i not in original_reads})
        if eligible and qty!=row["qty"]:
            result["projection"][row["id"]]=qty
    return result


def apply(image,scan,cards):
    mode=os.getenv("DECKLENS_DIGITAL_QUANTITY_V8","off")
    if mode not in {"shadow","candidate"} or scan.get("mode")!="digital":
        return scan
    try:
        diagnostic=inspect(image,scan,cards)
    except (ValueError,TypeError,cv.error) as error:
        scan["digitalQuantityV8"]=dict(state="invalid_input",projection={},
                                       error=type(error).__name__)
        return scan
    scan["digitalQuantityV8"]=diagnostic
    if mode=="candidate":
        counts=Counter(r["id"] for r in scan["items"] if not r.get("excluded"))
        applied={}
        for row in scan["items"]:
            code=row["id"]
            qty=diagnostic["projection"].get(code)
            if (type(qty) is not int or qty<1 or qty>allowed_copies(code)
                or row.get("excluded") or row.get("die") or row.get("rawQty") is not None
                or counts[code]!=1 or cards.get(code,{}).get("kind") not in KINDS):
                continue
            row.update(qty=qty, priorQty=row["qty"], review=True)
            applied[code]=qty
        diagnostic["applied"]=applied
    return scan
