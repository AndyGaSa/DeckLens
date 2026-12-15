"""Append hash-verified public art to the frozen recognizer; preserve original ID order/IVF."""
import argparse
import json
import os
from pathlib import Path
import shutil
import sys

import cv2 as cv
import faiss
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import geometry
import vision

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"recognition-v2"))
from bench import verify_inputs, sha

FILES=("catalog.json","model.onnx","index.npz","points.npz","local.ivf")


def plan_additions(keys, recovered, ref, catalog):
    additions={}
    for file in sorted(recovered.glob("*.jpg")):
        name=file.stem
        if name in keys or name not in catalog:
            raise ValueError(f"{name}: existing key or missing local catalog metadata")
        if ref.get(f"cards/{file.name}")!=sha(file):
            raise ValueError(f"{file.name}: Codex SHA mismatch")
        additions[name]=file.resolve()
    if not additions: raise ValueError("no verified additions; cannot run expanded-catalog evaluation")
    return additions


def extend(source, dest, recovered, base_lock, codex_lock, manifest, photos):
    verify_inputs(base_lock,manifest,source,photos)
    assets=base_lock["assets"]
    if dest.exists() or source.resolve() in dest.resolve().parents:
        raise ValueError("use a new folder outside the baseline cache")
    with np.load(source/"index.npz",allow_pickle=False) as data:
        keys, vectors=data["keys"],data["vectors"]
    with np.load(source/"points.npz",allow_pickle=False) as data:
        pts, owners, point_keys=data["points"],data["owners"],data["keys"]
    if not np.array_equal(keys,point_keys):
        raise ValueError("baseline vision and geometry keys differ")
    index=faiss.read_index(str(source/"local.ivf"))
    if index.ntotal!=len(pts) or len(pts)!=len(owners):
        raise ValueError("baseline FAISS and geometry points differ")
    catalog=json.loads((source/"catalog.json").read_text())
    additions=plan_additions(set(map(str,keys)),recovered,codex_lock["assets"],catalog)
    cards=dest/"cards"
    cards.mkdir(parents=True)
    for name in assets:
        if name not in FILES:
            target=dest/name
            target.parent.mkdir(parents=True,exist_ok=True)
            target.symlink_to((source/name).resolve(strict=True))
    for name in ("model.onnx","catalog.json"):
        shutil.copyfile(source/name,dest/name)
    images=[]
    new_points,desc,new_owners=[],[],[]
    for i,(name,file) in enumerate(additions.items(),len(keys)):
        out=cards/f"{name}.jpg"
        shutil.copyfile(file,out)
        im=cv.imread(str(out))
        if im is None or im.shape[:2]!=(294,210):
            raise ValueError(f"{name}: invalid normalized card")
        images.append(im)
        # Match the production geometry's grayscale imread and reference mask.
        p,d=geometry.extract(cv.imread(str(out),0),330)
        mask=(p[:,1]<237)&((p[:,1]<118)|(p[:,1]>166))
        p,d=p[mask][:165],d[mask][:165]
        new_points.append(p)
        desc.append(d)
        new_owners.extend([i]*len(d))
    vision.ROOT=dest
    new_vectors=np.vstack([vision.features(images[i:i+16]) for i in range(0,len(images),16)])
    new_keys=np.concatenate((keys,list(additions)))
    faiss.omp_set_num_threads(2)
    if new_owners: index.add(np.vstack(desc))
    np.savez(dest/"index.npz",keys=new_keys,vectors=np.vstack((vectors,new_vectors)))
    np.savez(dest/"points.npz",keys=new_keys,points=np.vstack((pts,*new_points)),
             owners=np.concatenate((owners,np.int32(new_owners))))
    faiss.write_index(index,str(dest/"local.ivf"))
    verify_inputs(base_lock,manifest,source,photos)
    return dict(baseline=len(keys),expanded=len(new_keys),added=list(additions),
                old_geometry_descriptors=len(pts),new_geometry_descriptors=index.ntotal,
                design="append with frozen IVF centroids, ids and base vision vectors")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("source","dest","recovered","base-lock","codex-lock","manifest","photos"):
        p.add_argument("--"+n,type=lambda s:Path(s).resolve(),required=True)
    a=p.parse_args()
    cv.setNumThreads(2)
    print(json.dumps(extend(a.source,a.dest,a.recovered,json.loads(a.base_lock.read_text()),
                 json.loads(a.codex_lock.read_text()),a.manifest,a.photos),indent=2))
