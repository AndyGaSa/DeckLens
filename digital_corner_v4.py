"""Exploratory corner-overlaid disk OCR for regular digital deck grids."""
from collections import Counter

import cv2 as cv
import numpy as np

from deck_rules import allowed_copies
from digital_multiplier_v4 import _normalize, _read_badge, _templates, is_grid


def read_disk(frame,q):
    # Include the margin: digital UI badges can straddle the card's face.
    target=np.float32([[25,40],[235,40],[235,334],[25,334]])
    matrix=cv.getPerspectiveTransform(q,target)
    tile=cv.warpPerspective(frame,matrix,(270,365),borderValue=255)
    lx,ly=194,6
    area=tile[ly:83,lx:269]
    mask=np.uint8(area<75)*255
    mask=cv.morphologyEx(mask,cv.MORPH_CLOSE,np.ones((3,3),np.uint8))
    contours,_=cv.findContours(mask,cv.RETR_EXTERNAL,cv.CHAIN_APPROX_SIMPLE)
    candidates=[]
    for c in contours:
        x,y,w,h=cv.boundingRect(c)
        if min(w,h)<13 or max(w,h)>50 or not .72<=w/h<=1.4:
            continue
        a,per=cv.contourArea(c),cv.arcLength(c,True)
        if per<=0 or 4*np.pi*a/(per*per)<.62 or a/(w*h)<.50:
            continue
        mx,my=x+(w-1)/2,y+(h-1)/2
        dist=np.hypot(mx+lx-235,my+ly-40)
        if dist>22 or (mx+lx<235-w*.36 and my+ly>40+h*.36):
            continue
        roi=area[y:y+h,x:x+w].copy()
        yy,xx=np.indices(roi.shape)
        ellipse=((xx-(w-1)/2)/(.45*w))**2+((yy-(h-1)/2)/(.45*h))**2
        roi[ellipse>1]=int(np.median(roi[ellipse<=1]))
        # A proven circular background lets us OCR a smaller bare digit;
        # use only pixels inside the disk and preserve abstention.
        match=_read_badge(roi)
        if not match:
            mask=(roi>=max(130,int(np.median(roi))+75))&(ellipse<=1)
            glyph=_normalize(mask)
            if glyph is not None and .012<=mask.mean()<=.30:
                norm,ratio=glyph
                ranking=sorted((min(float(np.mean(norm != a))+.12*abs(np.log(ratio/r))
                                   for a,r in _templates()[str(n)]),n) for n in (2,3,4))
                error,n=ranking[0]
                if error<=.26 and ranking[1][0]-error>=.06:
                    match=(n,False,.98-error*.40)
        if not match:
            continue
        qty,prefixed,score=match
        candidates.append((qty,score,dist,(mx+lx,my+ly),prefixed))
    return max(candidates,key=lambda x:(x[1]-.003*x[2])) if len({x[0] for x in candidates})==1 else None


def apply_corner(image,scan,catalog):
    if scan["mode"]!="digital":return scan
    im=np.ascontiguousarray(np.rot90(image,-scan["rotation"]))
    frame=cv.cvtColor(im,cv.COLOR_BGR2GRAY) if im.ndim==3 else im
    size=np.float32(frame.shape[:2][::-1])
    rows=[row for row in scan["items"] if not row.get("excluded")]
    codes=Counter(row["id"] for row in rows)
    quads=[]; boxes=[]; selected=[]
    for row in rows:
        if catalog.get(row["id"],{}).get("kind") not in {"Character","Stage","Event"}:continue
        if row.get("quad") is None:continue
        q=np.float32(row["quad"])*size
        if q.shape!=(4,2) or not np.isfinite(q).all() or not cv.isContourConvex(q):continue
        a,b=q.min(0),q.max(0)
        quads.append(q); boxes.append([*a,*(b-a)]);selected.append(row)
    if not is_grid(boxes):return scan
    reads={i:value for i,q in enumerate(quads) if (value:=read_disk(frame,q)) and value[1]>=.87}
    # Repeated disk anchors, not isolated printed numbers. Compare the
    # position within the rectified cell to reject label formats that drift.
    for i,(qty,score,dist,center,prefixed) in reads.items():
        peers=[v for j,v in reads.items() if j!=i and np.linalg.norm(np.array(center)-v[3])<=11]
        if len(peers)<2 and not (prefixed and peers):continue
        r=selected[i]
        eligible=r["qty"]==1 and codes[r["id"]]==1 and not r.get("die") and r.get("rawQty") is None and qty<=allowed_copies(r["id"])
        r["digitalCornerV4"]=dict(quantity=qty,score=score,center=[float(x) for x in center],eligible=eligible)
    return scan
