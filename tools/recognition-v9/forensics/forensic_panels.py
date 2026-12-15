"""Generate local evidence panels from a caller-selected private replay JSON + image.
The output contains source artwork; review privately and never commit output.
"""
import argparse
import hashlib
import json
from pathlib import Path
import cv2 as cv
import numpy as np

def upright(xys, rotation):
    q=np.asarray(xys,dtype=float).reshape(-1,2).copy()
    for _ in range(rotation%4): q=np.column_stack((q[:,1],1-q[:,0]))
    return q

def render(raw,image,row,rect,code):
    h,w=image.shape[:2]; ox,oy,ex,ey=(np.asarray(rect)*[w,h,w,h]).astype(int)
    if not (0<=ox<ex<=w and 0<=oy<ey<=h): raise ValueError("invalid crop bounds")
    rotation=int(raw.get("rotation",0))
    if rotation:
        raise ValueError("mixed affine coordinate frames are not certified for rotated inputs")
    def xy(pts,rot=rotation):
        return np.round(upright(pts,rot)*[w,h]-[ox,oy]).astype(np.int32)
    crop=image[oy:ey,ox:ex].copy()
    regions=crop.copy(); rejected=crop.copy(); sift=crop.copy(); votes=crop.copy()
    for obj in raw["items"]:
        if obj.get("quad") is None: continue
        overlap_code=obj.get("id")==code
        cv.polylines(regions,[xy(obj["quad"])],True,(40,225,120) if overlap_code and not obj.get("excluded") else (140,140,130),2,cv.LINE_AA)
    for entry in raw["events"]:
        if entry.get("quad") is None or entry.get("key","").split("_")[0]!=code or entry.get("stage")!="geometry_selection": continue
        taken=entry["gate"]=="proposal"
        cv.polylines(rejected,[xy(entry["quad"])],True,(30,200,30) if taken else (20,80,240),2,cv.LINE_AA)
    for entry in raw["affine"]:
        if entry["key"].split("_")[0]!=code or entry["accepted"] is None: continue
        for p,a in zip(xy(entry["target"]),entry["accepted"]):
            if a: cv.circle(sift,tuple(p),3,(30,250,100),-1,cv.LINE_AA)
            cv.circle(votes,tuple(p),3,(30,250,100) if a else (20,80,250),-1,cv.LINE_AA)
    panels=[]
    for title,im in [("Original crop",crop),("Final detections",regions),("Proposed/rejected SIFT quads",rejected),
                     ("Actual accepted SIFT inliers",sift),("Actual paired points",votes)]:
        factor=min(1.,420/max(im.shape[:2]))
        im=cv.resize(im,None,fx=factor,fy=factor,interpolation=cv.INTER_AREA)
        canvas=np.full((470,440,3),22,np.uint8); ih,iw=im.shape[:2];canvas[35:35+ih,10:10+iw]=im
        cv.putText(canvas,title,(10,24),cv.FONT_HERSHEY_SIMPLEX,.6,(230,230,230),1,cv.LINE_AA)
        panels.append(canvas)
    note=np.full((470,440,3),22,np.uint8)
    lines=[f"{code}: scanned {row['scanned']}, expected {row['expected']}", "Green: target support | red: reject/outlier"]
    lines.extend(row["notes"])
    lines.append("Quantity return values (same ROI):")
    lines.extend(str(dict(value=e["value"],options=e["options"])) for e in raw["quantity"][:4])
    from textwrap import wrap
    y=28
    for line in lines:
        for piece in wrap(line,53):
            if y>=455: break
            cv.putText(note,piece,(10,y),cv.FONT_HERSHEY_SIMPLEX,.47,(230,230,230),1,cv.LINE_AA)
            y+=20
        y+=4
    panels.append(note)
    return np.vstack([np.hstack(panels[:3]),np.hstack(panels[3:])])

def main():
    p=argparse.ArgumentParser(description=__doc__)
    for a in ("trace","image","annotation","out"): p.add_argument("--"+a,type=Path,required=True)
    p.add_argument("--code",required=True)
    a=p.parse_args()
    trace=json.loads(a.trace.read_text())
    row=json.loads(a.annotation.read_text())[a.code]
    sha=hashlib.sha256(a.image.read_bytes()).hexdigest()
    raw=next(x for x in trace["photo"] if x["sha256"]==sha)
    img=cv.imread(str(a.image))
    if img is None or list(img.shape[:2])!=raw["size"]: raise SystemExit("unreadable image or locked dimensions mismatch")
    if a.out.exists(): raise SystemExit("output exists; no overwrite")
    if not cv.imwrite(str(a.out),render(raw,img,row,row["rect"],a.code)): raise SystemExit("encode failed")
    a.out.chmod(0o600)
if __name__=="__main__": main()
