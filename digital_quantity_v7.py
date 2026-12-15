"""Experimental, layout-gated reader for explicit digital card quantities."""
from collections import Counter
from functools import lru_cache
import os
import re
import subprocess

import cv2 as cv
import numpy as np


def _components(mask):
    _, labels, stats, centers = cv.connectedComponentsWithStats(mask.astype(np.uint8))
    return labels, stats[1:], centers[1:]


def _normalize(mask):
    x, y, w, h = cv.boundingRect(mask.astype(np.uint8))
    if w < 1 or h < 3:
        return None
    return cv.resize(mask[y:y+h, x:x+w].astype(np.float32), (20, 32),
                     interpolation=cv.INTER_AREA), w/h


@lru_cache(maxsize=1)
def _templates():
    from PIL import Image, ImageDraw, ImageFont
    masks = []
    for family in ("DejaVuSans", "DejaVuSans-Bold", "LiberationSans-Regular",
                   "LiberationSans-Bold", "Lato-Bold", "Lato-Heavy"):
        try:
            font = ImageFont.truetype(family + ".ttf", 42)
        except OSError:
            continue
        for label in "0123456789xX×":
            im = Image.new("L", (58, 60))
            ImageDraw.Draw(im).text((3, 0), label, font=font, fill=255)
            glyph = _normalize(np.asarray(im) >= 128)
            if glyph is not None:
                masks.append((label, *glyph))
    return masks


def _rank(mask):
    value = _normalize(mask)
    if value is None:
        return []
    glyph, ratio = value
    best = {}
    for char, template, aspect in _templates():
        label = "x" if char in "xX×" else char
        loss = np.mean(np.abs(glyph-template)) + .12*abs(np.log(ratio/aspect))
        best[label] = min(best.get(label, float("inf")), float(loss))
    return sorted((loss, char) for char, loss in best.items())


def _match(mask, allowed, maximum=.29, margin=.025):
    ranked = _rank(mask)
    if not ranked:
        return None
    err, char = ranked[0]
    if char not in allowed or err > maximum or ranked[1][0]-err < margin:
        return None
    return char


def _ocr(mask, pattern):
    """Read the isolated badge, not card-face text. Never a required dependency."""
    if mask.size == 0:
        return None
    tile = cv.resize((~mask).astype(np.uint8)*255, None, fx=4, fy=4,
                     interpolation=cv.INTER_NEAREST)
    tile = cv.copyMakeBorder(tile, 12, 12, 12, 12, cv.BORDER_CONSTANT, value=255)
    config = ["tesseract", "stdin", "stdout", "--psm", "7", "-c",
              "tessedit_char_whitelist=xX×0123456789", "tsv"]
    try:
        text = subprocess.run(config, input=cv.imencode(".png", tile)[1].tobytes(),
                              timeout=1.2, capture_output=True, check=True).stdout.decode()
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    words = [line.split("\t") for line in text.splitlines()[1:] if line.count("\t")==11]
    words = [w for w in words if w[-1].strip() and float(w[-2]) >= 60]
    token = "".join(w[-1].strip().lower().replace("×", "x") for w in words)
    return int(re.fullmatch(pattern, token)[1]) if re.fullmatch(pattern, token) else None


S = 2


def _roi(frame, q):
    # Fixed raster puts the actual top right at (87,28). The space *outside*
    # the face matters for docked circular badges.
    dst = np.float32([[17, 28], [87, 28], [87, 126], [17, 126]])
    h = cv.getPerspectiveTransform(q.astype(np.float32), dst*S)
    return cv.warpPerspective(frame, h, (113*S, 56*S), borderValue=(127,127,127))


def _blob(mask, family):
    labels, stats, _ = _components(mask)
    good = []
    for i, (x, y, w, h, area) in enumerate(stats, 1):
        cx, cy = (x+w/2)/S, (y+h/2)/S
        ww, hh = w/S, h/S
        if family == "pill":
            ok = 13<=ww<=27 and 8<=hh<=17 and 1.25<=w/h<=2.9 and 68<=cx<=81 and 29<=cy<=39
        else:
            ok = 13<=ww<=32 and 13<=hh<=32 and .76<=w/h<=1.30 and 79<=cx<=98 and 20<=cy<=34
        if not ok or not .53 <= area/(w*h) <= .94:
            continue
        good.append((int(x),int(y),int(w),int(h)))
    return good[0] if len(good)==1 else None


def _shape_mask(roi, family):
    b,g,r = np.moveaxis(roi.astype(np.int16),-1,0)
    if family == "pill":
        return (r>=165) & (g>=125) & (r-g>=10) & (g-b>=23) & (r-b>=53)
    return (np.maximum(np.maximum(b,g),r)<56) & (np.maximum(np.maximum(b,g),r)-np.minimum(np.minimum(b,g),r)<27)


def _badge(roi, family, source="color", anchor=None):
    gray = cv.cvtColor(roi, cv.COLOR_BGR2GRAY)
    if source == "color":
        mask = _shape_mask(roi, family)
    elif family == "pill":
        # Contrast-only experimental arm: avoid clipping by following the
        # brightest tightly bounded component inside the pill's search zone.
        mask = gray >= 171
        mask[:, :57*S] = False
        mask[:, 89*S:] = False
        mask[:26*S] = False
        mask[45*S:] = False
    else:
        mask = gray < 54
    box = anchor if anchor is not None else _blob(mask, family)
    if box is None:
        return None
    x,y,w,h = box
    if anchor is not None:
        # Peer badge geometry supplies the search window, not the value.
        # Require the expected flat background locally before reading.
        basin = mask[y:y+h,x:x+w]
        stencil = cv.getStructuringElement(cv.MORPH_ELLIPSE,(w,h)).astype(bool)
        if basin[stencil].mean()<.63:
            return None
    crop = gray[y:y+h,x:x+w]
    left = max(1, round(w*.09)); top = max(1,round(h*.14))
    core = crop[top:h-top,left:w-left]
    if core.size == 0:
        return None
    if np.percentile(core, 90)-np.percentile(core, 12)<52:
        return None
    ink = core < 125 if family == "pill" else core > 135
    if not .05 <= ink.mean() <= .56:
        return None
    labels, stats, centers = _components(ink)
    minimum = max(2, round(core.size*.019))
    if family=="pill":
        components=[(int(x),i) for i,(x,y,w,h,area) in enumerate(stats,1)
                    if area>=minimum and h>=max(3,core.shape[0]*.37)]
        components.sort()
        if not 2 <= len(components) <= 3:
            return None
        # x and digit may be very close but they must be disconnected.
        selected=[labels==i for _,i in components]
        if len(components)==3 and components[1][0] <= components[0][0]+2:
            selected=[selected[0]|selected[1],selected[2]]
        if len(selected)!=2:
            return None
        pref,digit=selected
        ocr_mask=pref|digit
        single = _match(pref,"x",.39,.018)
        # In a pill segmentation, the prefix must be a width-vs-height
        # glyph like a cross, not the card's printed cost.
        if single is None:
            return None
    else:
        cy,cx = (np.array(core.shape)-1)*.5
        eligible = [(np.hypot(u-cx,v-cy),i) for i,((x,y,w,h,a),(u,v)) in enumerate(zip(stats,centers),1)
                    if a>=minimum and .33*core.shape[0]<=h<=.88*core.shape[0]
                    and abs(u-cx)<.27*core.shape[1] and abs(v-cy)<.24*core.shape[0]]
        if not eligible:
            return None
        digit=labels==min(eligible)[1]
        ocr_mask=digit
    dx,dy,dw,dh=cv.boundingRect(digit.astype(np.uint8))
    raw = core[max(dy-1,0):dy+dh+1, max(dx-1,0):dx+dw+1].copy()
    return digit, ocr_mask, box, raw


def _grid(quads):
    if len(quads)<7:
        return False
    qw=np.array(quads)
    wide=qw[:,1,0]-qw[:,0,0]
    height=qw[:,3,1]-qw[:,0,1]
    w,h=np.median(wide),np.median(height)
    if min(w,h)<24 or not .59<=w/h<=.83:
        return False
    good=(abs(wide/w-1)<.12)&(abs(height/h-1)<.13)
    # A very weak perspective/rotation test, followed by repeated row and
    # column positions. A photo must also pass badge-layout consensus.
    good &= abs(qw[:,1,1]-qw[:,0,1]) <= .043*w
    good &= abs(qw[:,3,0]-qw[:,0,0]) <= .053*w
    if good.mean()<.85:
        return False
    counts=[]
    for axis, scale in [(0,w),(1,h)]:
        points = sorted(qw[good,0,axis] / scale)
        groups=[]
        for p in points:
            if not groups or p-np.median(groups[-1])>.16:
                groups.append([p])
            else:
                groups[-1].append(p)
        groups=[np.median(g) for g in groups if len(g)>=2]
        if len(groups)<2 or min(np.diff(groups))<.87:
            return False
        counts.append(len(groups))
    return counts[0]>=3


def project(image, scan, cards, method="template", source="color", model=None, peer=True):
    """Return layout and index->evidence. Never mutates the scanner output."""
    if scan["mode"] != "digital":
        return None, {}
    frame=np.ascontiguousarray(np.rot90(image,-scan["rotation"]))
    coords=np.array(frame.shape[:2][::-1],np.float32)
    rows=[]
    ids=Counter(r["id"] for r in scan["items"] if not r.get("excluded"))
    from deck_rules import allowed_copies
    for i,r in enumerate(scan["items"]):
        if r.get("excluded") or r.get("die") or ids[r["id"]]!=1 or cards.get(r["id"],{}).get("kind") not in {"Character","Event","Stage"}:
            continue
        q=np.asarray(r.get("quad"),dtype=np.float32)
        if q.shape!=(4,2) or not np.isfinite(q).all():
            continue
        rows.append((i,q*coords,allowed_copies(r["id"])))
    if not _grid([q for _,q,_ in rows]):
        return None, {}
    rois=[_roi(frame,q) for _,q,_ in rows]
    families={name:[_badge(roi,name,source) for roi in rois] for name in ("pill","circle")}
    if source=="color" and peer:
        for family in families:
            # Infer only the search window from repeated peer shapes.
            # A local background and local glyph are still mandatory.
            good=[b[2] for b in families[family] if b is not None]
            floor=max(4,int(np.ceil(.25*len(rois))))
            if len(good)<floor:
                continue
            median=np.median(good,axis=0)
            cluster=[v for v in good if np.max(np.abs(v-median))<=3*S]
            if len(cluster)<floor:
                continue
            anchor=tuple(np.rint(np.median(cluster,axis=0)).astype(int))
            families[family]=[_badge(roi,family,source,anchor) or b for roi,b in zip(rois,families[family])]
    qualified=[name for name,bs in families.items() if sum(b is not None for b in bs)>=max(5,int(np.ceil(.67*len(bs))))]
    if len(qualified)!=1:
        return None, {}
    name=qualified[0]
    bs=families[name]
    out={}
    for (i,q,limit), badge in zip(rows,bs):
        if badge is None:
            continue
        digit, ocr_mask, box, raw = badge
        label=_match(digit,"123456789")
        qty=int(label) if label else None
        if method=="ocr":
            qty=_ocr(ocr_mask,r"x([1-9])" if name=="pill" else r"([1-9])")
        elif method=="consensus":
            ocr=_ocr(ocr_mask,r"x([1-9])" if name=="pill" else r"([1-9])")
            qty = qty if qty==ocr else None
        elif method=="cnn" and model is not None:
            from digit_cnn_v7 import predict
            qty=predict(raw,model)["quantity"]
        if qty is None or qty>limit:
            continue
        out[i]={"quantity":int(qty),"layout":name,"badge_box":box}
    return name,out


def apply(image, scan, cards):
    # Enter the existing scanner only when explicitly selected. The shipping
    # default is untouched and shadow mode annotates but cannot write counts.
    mode=os.getenv("DECKLENS_DIGITAL_QUANTITY_V7","off")
    if mode not in {"shadow","candidate"}:
        return scan
    _, proposed=project(image,scan,cards)
    for i,e in proposed.items():
        row=scan["items"][i]
        row["digitalQuantityV7"]=e
        # Standalone digits are supported in shadow, not in the
        # candidate: some older circular interfaces give mixed evidence.
        if mode=="candidate" and e["layout"]=="pill" and row["qty"]!=e["quantity"]:
            row.update(priorQty=row["qty"],qty=e["quantity"],review=True)
    return scan
