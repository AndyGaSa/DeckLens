"""Private development-only full-image fixed-index art perturbation."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import cv2 as cv
import faiss
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import geometry
import vision

ASSETS=("catalog.json","index.npz","points.npz","local.ivf","model.onnx")


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def overlay(source,dest,additions):
    dest.mkdir()
    with np.load(source/"index.npz") as f:
        keys,vectors=f["keys"],f["vectors"]
    with np.load(source/"points.npz") as f:
        pointkeys,points,owners=f["keys"],f["points"],f["owners"]
    assert np.array_equal(keys,pointkeys)
    faiss.omp_set_num_threads(2)
    index=faiss.read_index(str(source/"local.ivf"))
    assert index.ntotal==len(points)==len(owners)
    metadata=json.loads((source/"catalog.json").read_text())
    (dest/"model.onnx").symlink_to(source/"model.onnx")
    (dest/"regional-v1").symlink_to(source/"regional-v1")
    (dest/"cards").mkdir()
    for path in (source/"cards").glob("*.jpg"):
        (dest/"cards"/path.name).symlink_to(path)
    all_points,all_desc,all_owners,images=[],[],[],[]
    old=os.getcwd()
    os.chdir(dest.parent)
    vision.ROOT=dest
    try:
        for i,(new_key,code,art) in enumerate(additions,len(keys)):
            if new_key in metadata or code not in metadata or metadata[code]["id"]!=code:
                raise ValueError(f"unusable index pair {new_key} {code}")
            image=cv.resize(cv.imread(str(art)),(210,294),interpolation=cv.INTER_AREA)
            path=dest/"cards"/f"{new_key}.jpg"
            cv.imwrite(str(path),image,[cv.IMWRITE_JPEG_QUALITY,96])
            images.append(cv.imread(str(path)))
            p,d=geometry.extract(cv.imread(str(path),0),330)
            good=(p[:,1]<237)&((p[:,1]<118)|(p[:,1]>166))
            p,d=p[good][:165],d[good][:165]
            all_points.append(p);all_desc.append(d);all_owners.extend([i]*len(d))
            metadata[new_key]={**metadata[code],"id":code}
        vectors=np.vstack((vectors,vision.features(images)))
    finally:
        os.chdir(old)
    keys=np.concatenate((keys,[k for k,_,_ in additions]))
    index.add(np.vstack(all_desc))
    np.savez(dest/"index.npz",keys=keys,vectors=vectors)
    np.savez(dest/"points.npz",keys=keys,points=np.vstack((points,*all_points)),owners=np.r_[owners,np.int32(all_owners)])
    faiss.write_index(index,str(dest/"local.ivf"))
    (dest/"catalog.json").write_text(json.dumps(metadata))


def worker(cache,photos,rows):
    from omission_trace import sink
    cv.setNumThreads(2)
    vision.ROOT=geometry.ROOT=cache
    vision.CARDS=cache/"cards"
    import regional
    regional.ROOT=cache/"regional-v1"
    geometry.CARDS=vision.CARDS
    out=[]
    for row in rows:
        wanted=set(row["audit_codes"])
        ev=[]
        def record(stage,fields):
            if stage in {"geometry_selection","candidate_region","final"}:
                key=fields.get("key") or fields.get("id","")
                if key.split("_")[0] in wanted:
                    ev.append(dict(stage=stage,**fields))
        token=sink.set(record)
        try:
            cv.setRNGSeed(20261215)
            result=vision.analyze(cv.imread(str(photos/row["image"])))
        finally:
            sink.reset(token)
        from collections import Counter
        counts=Counter()
        for item in result["items"]:
            if not item.get("excluded"):
                counts[item["id"]]+=item["qty"]
        out.append(dict(id=row["id"],counts=dict(counts), art=[{k:x.get(k) for k in ("id","key","qty","matches","quad","excluded","reason")} for x in result["items"] if x["id"] in wanted],
                        exact=counts==row["expected"],events=ev))
    return out


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("cache","photos","cases","out"):
        p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--additions",type=Path)
    p.add_argument("--reverse",action="store_true")
    a=p.parse_args()
    cv.setNumThreads(2)
    rows=json.loads(a.cases.read_text())
    if not rows or any(r["split"]!="development" for r in rows):
        raise SystemExit("use a non-empty development-only case file")
    cache,photos,out=a.cache.resolve(),a.photos.resolve(),a.out.resolve()
    if a.additions:
        additions=[(key,code,Path(image).resolve()) for key,code,image in json.loads(a.additions.read_text())]
        if a.reverse:
            additions.reverse()
        with tempfile.TemporaryDirectory() as tmp:
            dest=Path(tmp)/"cache"
            overlay(cache,dest,additions)
            call=[sys.executable,__file__,"--cache",str(dest),"--photos",str(photos),"--cases",str(a.cases.resolve()),"--out",str(out)]
            subprocess.run(call,check=True)
            data=json.loads(out.read_text())
            data["added"]=[{"key":k,"code":c,"source_sha256":digest(img)} for k,c,img in additions]
            out.write_text(json.dumps(data,indent=2)+"\n")
    else:
        data={"index_hashes":{f:digest(cache/f) for f in ASSETS},"rows":worker(cache,photos,rows)}
        out.write_text(json.dumps(data,indent=2)+"\n")
