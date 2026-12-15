"""Private Oracle-D error panels with explicitly separate Dot V3 overlays."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re

import cv2 as cv
import numpy as np
from PIL import Image,ImageDraw

TARGET=np.float32([[80,80],[200,80],[200,248],[80,248]])
LABELS={"solapadas","separadas","reflejos","bordes_falsos","digital_multiplicador","duplicados","otros"}


def thumb(a,w,h):
    a=Image.fromarray(cv.cvtColor(a,cv.COLOR_BGR2RGB))
    a.thumbnail((w,h),Image.Resampling.LANCZOS)
    return a


def inset(photo, region):
    h,w=photo.shape[:2]
    pts=np.float32(region["quad"])*np.float32([w,h])
    matrix=cv.getPerspectiveTransform(pts,TARGET)
    patch=cv.warpPerspective(photo,matrix,(280,328))
    cv.polylines(patch,[np.int32(TARGET)],True,(65,205,255),1,cv.LINE_AA)
    ev=region.get("edge_and_cost_evidence") or {}
    for direction,peaks in ev.get("edges",{}).items():
        for offset,strength,_ in peaks:
            if direction in ("left","right"):
                x=80-offset if direction=="left" else 200+offset
                a,b=(x,88),(x,238)
            else:
                y=80-offset if direction=="up" else 248+offset
                a,b=(88,y),(194,y)
            cv.line(patch,a,b,(65,169,252) if strength>=18 else (194,118,100),1,cv.LINE_AA)
    for direction,peaks in ev.get("cost_icon",{}).items():
        dx,dy={"left":(-1,0),"right":(1,0),"up":(0,-1),"down":(0,1)}[direction]
        for offset,_ in peaks:
            cv.circle(patch,(94+dx*offset,95+dy*offset),2,(105,224,70),-1)
    return patch


def run(oracle,frozen,trace,photos,out,manual):
    locked=frozen["photos_sha256"]
    if {k:trace["lock"]["images"].get(k) for k in locked}!=locked:
        raise ValueError("the Oracle and Dot trace input photograph bytes differ")
    byid={r["id"]:r for r in trace["results"]}
    out.mkdir(parents=True,exist_ok=True)
    records=[]
    for case,variants in sorted(oracle["per_deck"].items()):
        result=variants["D"]
        name=result["image"]
        if not re.fullmatch(r"[0-9]{10,22}-[0-9]\.jpg",name):raise ValueError("unexpected photo")
        local=byid[case]
        if local["image"]!=name or local["split"]!=result["split"]:
            raise ValueError("Oracle and Dot identify a different image or split")
        needs=[(code,actual,expected) for code,(actual,expected) in sorted(result["differences"].items()) if actual and expected]
        if not needs:continue
        p=photos/name
        if hashlib.sha256(p.read_bytes()).hexdigest()!=locked[name]:
            raise ValueError(f"{name}: frozen photo mismatch")
        src=cv.imread(str(p))
        if src is None:raise ValueError("frozen photo unreadable")
        image=np.ascontiguousarray(np.rot90(src,-local["rotation"]))
        h,w=image.shape[:2]
        for code,actual,expected in needs:
            refs=next((x for x in local["per_code"] if code in (x["expected_code"],x["detected_code"])),None)
            regions=[x for x in (refs or {}).get("regions",[]) if x.get("quad")]
            opinion=manual.get(name+"|"+code,{})
            classification=opinion.get("primary","otros")
            if classification not in LABELS:raise ValueError("unknown audit category")
            rendered=thumb(image,825,510)
            canvas=Image.new("RGB",(1370,675),"#181a1d")
            canvas.paste(rendered,(15,96))
            rw,rh=rendered.size
            d=ImageDraw.Draw(canvas)
            d.text((16,12),f"{name}  {code}  Oracle D: detectadas {actual} / esperadas {expected}",fill="#ffffff",font_size=21)
            d.text((16,46),f"{result['split']} | {classification} | {opinion.get('basis','por revisar')}",fill="#ffdb88",font_size=18)
            d.text((16,70),"Marcas y huella de bordes/iconos de Dot V3 en la misma foto, NO traza de Oracle.",fill="#cccccc",font_size=16)
            for i,region in enumerate(regions[:3]):
                coords=[(15+x*rw,96+y*rh) for x,y in region["quad"]]
                color="#ff595e" if region.get("excluded") else "#ffd166"
                d.line(coords+coords[:1],fill=color,width=3)
                if i<2:
                    view=thumb(inset(image,region),240,370)
                    canvas.paste(view,(850+250*i,118))
                    d.text((850+250*i,100),f"Dot: {region['qty']} ; {'excl.' if region['excluded'] else 'activa'}",
                           fill=color,font_size=15)
            d.text((850,490),"Amarillo: región · Naranja/azul: bordes",fill="#cccccc",font_size=15)
            d.text((850,510),"Verde: coincidencias del icono de coste",fill="#cccccc",font_size=15)
            import textwrap
            for i,line in enumerate(textwrap.wrap(opinion.get("note","Sin atribución causal: no se dispone de la geometría ni los votos de Oracle D."),56)[:6]):
                d.text((850,535+i*19),line,fill="#eeeeee",font_size=14)
            output=f"{len(records)+1:02d}-{code}.jpg"
            canvas.save(out/output,quality=88)
            records.append(dict(case=case,split=result["split"],image=name,code=code,oracle_d=actual,expected=expected,
                percent_sha_same=100,dot_v3=local["detected"].get(code,0),dot_regions=len(regions),
                dot_trace_has_lines=any(bool(x.get("edge_and_cost_evidence")) for x in regions),
                primary=classification,basis=opinion.get("basis","not_reviewed"),secondary=opinion.get("secondary",""),
                observed=opinion.get("note",""),oracle_mechanism="no_traza_de_Oracle_D",panel=output))
    with (out/"quantity-errors.csv").open("w",newline="") as fp:
        u=csv.DictWriter(fp,fieldnames=list(records[0]),lineterminator="\n");u.writeheader();u.writerows(records)
    return records


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("oracle","freeze","trace","photos","out"):
        p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--manual",type=Path)
    a=p.parse_args()
    args=[json.loads(path.read_text()) for path in (a.oracle,a.freeze,a.trace)]
    records=run(*args,a.photos,a.out,json.loads(a.manual.read_text()) if a.manual else {})
    print(len(records))
