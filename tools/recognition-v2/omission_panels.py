"""Generate private QA contact sheets from the public benchmark snapshot only.

Reference-guided candidates here are for diagnostics, never scanner predictions.
A candidate is not a human label or a confirmed location.
"""
import argparse
import csv
import json
from pathlib import Path
import re

import cv2 as cv
import numpy as np
from PIL import Image, ImageDraw

from bench import CODE, PHOTO, validate_manifest

CAUSES = ("arte_alternativo_ausente", "ilustracion_japonesa", "parcialmente_oculta", "reflejo",
          "separada", "rotacion", "clasificacion_lider", "seleccion_foto",
          "sin_evidencia_suficiente")


def fit_card(detector, matcher, imgpts, imgdesc, ref, shape):
    gray=cv.cvtColor(ref,cv.COLOR_BGR2GRAY)
    refpts, refdesc=detector.detectAndCompute(gray,None)
    if refdesc is None or imgdesc is None:
        return None
    good=[pair[0] for pair in matcher.knnMatch(refdesc,imgdesc,k=2)
          if len(pair)==2 and pair[0].distance<.74*pair[1].distance]
    if len(good)<10:
        return None
    h,w=gray.shape
    src=np.float32([refpts[m.queryIdx].pt for m in good])
    dst=np.float32([imgpts[m.trainIdx].pt for m in good])
    transform,mask=cv.findHomography(src,dst,cv.RANSAC,4)
    if transform is None:
        return None
    quad=cv.perspectiveTransform(np.float32([[[0,0],[w,0],[w,h],[0,h]]]),transform)[0]
    ih,iw=shape
    if (not np.isfinite(quad).all() or not cv.isContourConvex(quad) or
        not .001*iw*ih<cv.contourArea(quad)<.16*iw*ih or
        quad[:,0].min()<-.10*iw or quad[:,1].min()<-.10*ih or
        quad[:,0].max()>1.10*iw or quad[:,1].max()>1.10*ih):
        return None
    support=int(mask.sum())
    geom=src[mask[:,0].astype(bool)]
    if support<10 or support/len(good)<.44 or cv.contourArea(cv.convexHull(geom))<.055*w*h:
        return None
    return support,quad


def variants(cache,code):
    paths=[]
    for d in ("regional-v1","cards"):
        for p in (cache/d).glob(code+"*"):
            if p.stem==code or p.stem.startswith(code+"_"):
                paths.append(p)
    return sorted(paths)


def make_panels(results, manifest, photos, cache, out, annotations=None):
    rows={r["id"]:r for r in validate_manifest(manifest)}
    annotations=annotations or {}
    out.mkdir(parents=True,exist_ok=True)
    catalog=json.loads((cache/"catalog.json").read_text())
    detector=cv.SIFT_create(nfeatures=2200)
    matcher=cv.BFMatcher()
    index=[]
    for r in results["results"]:
        rid=r["id"]
        omissions=[c for c,(seen,want) in r.get("differences",{}).items() if not seen and want]
        if not omissions:
            continue
        row=rows[rid]
        if not PHOTO.fullmatch(row["image"]):
            raise ValueError("unsafe public image filename")
        image=cv.imread(str(photos/row["image"]))
        if image is None:
            continue
        scale=min(1.,1400/max(image.shape[:2]))
        image=cv.resize(image,None,fx=scale,fy=scale,interpolation=cv.INTER_AREA)
        imgpts,imgdesc=detector.detectAndCompute(cv.cvtColor(image,cv.COLOR_BGR2GRAY),None)
        for code in omissions:
            if not CODE.fullmatch(code):
                raise ValueError("unsafe card code")
            candidates=variants(cache,code)
            best=None
            refs=[]
            for path in candidates[:14]:
                ref=cv.imread(str(path))
                if ref is None:
                    continue
                ref=cv.resize(ref,(225,320),interpolation=cv.INTER_AREA)
                refs.append((path,ref))
                fit=fit_card(detector,matcher,imgpts,imgdesc,ref,image.shape[:2])
                if fit and (best is None or fit[0]>best[0]):
                    best=(*fit,path,ref)
            verdict=annotations.get(rid,{}).get(code,{})
            cause=verdict.get("cause","sin_evidencia_suficiente")
            if cause not in CAUSES:
                raise ValueError("unknown omission class")
            rect=verdict.get("rect")
            context=image.copy()
            crop=None
            location="sin_region_confirmada"
            if rect:
                ih,iw=image.shape[:2]
                if len(rect)!=4 or not 0<=rect[0]<rect[2]<=1 or not 0<=rect[1]<rect[3]<=1:
                    raise ValueError("invalid review rectangle")
                x,y,x2,y2=(int(v*z) for v,z in zip(rect,(iw,ih,iw,ih)))
                crop=image[y:y2,x:x2]
                cv.rectangle(context,(x,y),(x2,y2),(0,185,0),3)
                location="recorte_revisado"
            elif best:
                quad=np.int32(best[1])
                cv.polylines(context,[quad],True,(0,180,255),3)
                ih,iw=image.shape[:2]
                x,y=quad.min(axis=0)
                x2,y2=quad.max(axis=0)
                margin=max(8,int(.12*max(x2-x,y2-y)))
                crop=image[max(0,y-margin):min(ih,y2+margin),max(0,x-margin):min(iw,x2+margin)]
                location="propuesta_no_verificada"
            if best:
                refs=[(best[2],best[3])]+[(p,ref) for p,ref in refs if p!=best[2]]
            panel=Image.new("RGB",(1120,700),"white")
            draw=ImageDraw.Draw(panel)
            draw.text((10,8),f'{row["image"]}   {code} | esperado {row["expected"][code]}, detectado 0 | {location}',fill="black")
            def paste(data,x,y,w,h):
                tile=Image.fromarray(cv.cvtColor(data,cv.COLOR_BGR2RGB))
                tile.thumbnail((w,h),Image.Resampling.LANCZOS)
                panel.paste(tile,(x,y))
                return tile.height
            paste(context,10,35,705,420)
            if crop is not None and crop.size:
                paste(crop,10,465,690,210)
            for i,(path,ref) in enumerate(refs[:4]):
                x,y=722+(i%2)*195,35+(i//2)*300
                size=paste(ref,x,y,185,248)
                draw.text((x,y+size+4),str(path.relative_to(cache)),fill="black")
            if not refs:
                draw.text((720,60),"Sin referencia local. Ver catálogo oficial.",fill="black")
            name=f'{Path(row["image"]).stem}__{code}.jpg'
            panel.save(out/name,quality=83)
            index.append(dict(id=rid,image=row["image"],split=row["split"],code=code,
                expected=row["expected"][code],is_leader=catalog.get(code,{}).get("kind")=="Leader",
                indexed_refs=len(candidates),regional_ref=any(p.parent.name=="regional-v1" for p in candidates),
                fit_inliers=best[0] if best else "",proposal=location,cause=cause,
                evidence=verdict.get("evidence","Revisar imagen y referencias; el candidato no prueba la causa."),
                panel=name))
    fields=("id","image","split","code","expected","is_leader","indexed_refs","regional_ref",
            "fit_inliers","proposal","cause","evidence","panel")
    with (out/"omissions.csv").open("w",newline="") as file:
        w=csv.DictWriter(file,fieldnames=fields)
        w.writeheader()
        w.writerows(index)
    return index


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("after","manifest","photos","cache","out"):
        p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--annotations",type=Path)
    a=p.parse_args()
    cv.setNumThreads(1)
    annotations=json.loads(a.annotations.read_text()) if a.annotations else None
    print(json.dumps(make_panels(json.loads(a.after.read_text()),json.loads(a.manifest.read_text()),
                        a.photos,a.cache,a.out,annotations),ensure_ascii=False))


if __name__=="__main__":
    main()
