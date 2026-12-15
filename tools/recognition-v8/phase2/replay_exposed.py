"""Measure shadows on expressly allowed exposure files; no blind manifest discovery."""
from collections import Counter
import hashlib,json,os,sys,time
from pathlib import Path
import cv2 as cv
import numpy as np
from digital_quantity_v8 import apply, inspect


def score(y,b):
    keys=y.keys()|b.keys()
    return dict(exact=y==b,codes_wrong=sum(y.get(k,0)!=b.get(k,0) for k in keys),
                abs_quantity_error=sum(abs(y.get(k,0)-b.get(k,0)) for k in keys))


def measure(alias,img,scan,cards,expected):
    counts=Counter()
    for r in scan["items"]:
        if not r.get("excluded"):
            counts[r["id"]]+=int(r["qty"])
    base=dict(counts)
    items=json.dumps(scan["items"],sort_keys=True,default=lambda v:v.item())
    start=time.monotonic()
    out=apply(img,scan,cards)["digitalQuantityV8"]
    assert json.dumps(scan["items"],sort_keys=True,default=lambda v:v.item())==items
    ms=1000*(time.monotonic()-start)
    predicted=base|out["projection"]
    return dict(alias=alias,layout=out["layout"],state=out["state"],badge_reads=len(out["evidence"]),
                projected=len(out["projection"]),changed_wrong=sum(expected.get(k)!=v for k,v in out["projection"].items()),
                preserved_live=True,reader_ms=round(ms,2),before=score(expected,base),
                after_shadow=score(expected,predicted))


if __name__=="__main__":
    w,v6,genuine,dest=map(lambda x:Path(x).resolve(),sys.argv[1:])
    os.environ["DECKLENS_DIGITAL_QUANTITY_V8"]="shadow"
    cv.setNumThreads(2)
    cards=json.loads((w/"cache/catalog.json").read_text())
    rows=[]
    selected="new-017"
    r=next(x["result"] for line in (w/"initial-traces.private.jsonl").open() if (x:=json.loads(line))["alias"]==selected)
    g=next(x for x in json.loads((genuine/"new_development-images.json").read_text()) if x["alias"]==selected)
    e=next(x["expected"] for x in json.loads((genuine/"new_development-labels.private.json").read_text()) if x["alias"]==selected)
    # This screenshot has no visible leader card, only its heading.
    y={k:qty for k,qty in e.items() if cards.get(k,{}).get("kind")!="Leader"}
    media=genuine/"input-images"/g["staged"]
    assert hashlib.sha256(media.read_bytes()).hexdigest()==g["image_sha256"]
    rows.append(measure(selected,cv.imread(str(media)),r,cards,y))
    print(rows[-1],flush=True)

    # All named V6 phase 5 originals below already exposed in that frozen phase.
    allow={"circle-ja-01","circle-ja-02","rectangle-01","rectangle-02","rectangle-03"}
    os.chdir(w)
    import vision
    for m,l in (("inputs.private.json","labels.private.json"),("second-inputs.private.json","second-labels.private.json")):
        labels={x["alias"]:x["expected"] for x in json.loads((v6/l).read_text())}
        for rec in json.loads((v6/m).read_text()):
            alias=rec["alias"]
            if alias not in allow:continue
            f=v6/"input-media"/rec["file"]
            if not f.exists():
                f=v6/"extra-circle"/"circle-ja-hosted-redacted-02.png" if alias=="circle-ja-02" else f
            assert hashlib.sha256(f.read_bytes()).hexdigest()==rec["sha256"]
            img=cv.imread(str(f));cv.setRNGSeed(20261215)
            scan=vision.analyze(img)
            if scan["mode"]!="digital":
                rows.append(dict(alias=alias,state="unsupported_mode",layout=None,projected=0))
            else:
                rows.append(measure(alias,img,scan,cards,labels[alias]))
            print(rows[-1],flush=True)

    # Older frozen-format demonstration only, separate from V6 positive bank.
    doc=json.loads((v6/"old-diagnostic.json").read_text())
    geom=json.loads((v6/"private-old-geometry.json").read_text())["scan"]
    old=next(x for x in doc["records"] if x.get("expected_codes")==15)
    archive=v6/"diagnostic-media"/f'{old["image_sha256"]}.jpg'
    if archive.exists():
        manifest=w/"work/tools/recognition-v5/circular_manifest.json"
        exposed=next(r for r in json.loads(manifest.read_text())
                     if r["sha256"]==old["image_sha256"])
        target={r["code"]:r["qty"] for r in exposed["cards"]}
        # This older diagnostic was annotated for the visible main deck only.
        img=cv.imread(str(archive)); out=inspect(img,geom,cards)
        b={x["id"]:x["qty"] for x in geom["items"]
           if not x.get("excluded") and x["id"] in target}
        projected={k:v for k,v in out["projection"].items() if k in target}
        rows.append(dict(alias="older-format-diagnostic",state=out["state"],layout=out["layout"],
            projected=len(projected),badge_reads=len(out["evidence"]),
            before=score(target,b),after_shadow=score(target,b|projected),
            changed_wrong=sum(target[k]!=v for k,v in projected.items()),scope="main_deck_only"))
        print(rows[-1],flush=True)
    dest.write_text(json.dumps({"scope":"new-017 development and previously exposed V6 only","cv":cv.__version__,
                                "numpy":np.__version__,"results":rows},indent=2)+"\n")
