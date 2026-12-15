"""Development-only scanner index ablation for one supplied photo."""
import argparse
from collections import Counter
import csv
from functools import lru_cache
import hashlib
import json
from pathlib import Path
import sys
import time

import cv2 as cv
import faiss
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import geometry
import regional
import vision
from omission_trace import sink


def read(path):
    with np.load(path) as a:
        return dict(a)


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def run(args):
    if args.stable:
        module=Path(geometry.__file__)
        source=module.read_text().replace("np.argsort(owners)","np.argsort(owners,kind='stable')")
        exec(compile(source,str(module),"exec"),geometry.__dict__)
    cv.setNumThreads(2); faiss.omp_set_num_threads(2)
    base,full=args.base,args.expanded
    bv,fv=(read(p/"index.npz") for p in (base,full))
    bg,fg=(read(p/"points.npz") for p in (base,full))
    for before,after in [(bv,fv),(bg,fg)]:
        assert all(np.array_equal(before[k],after[k][:len(v)]) for k,v in before.items())
    bi,fi=(faiss.read_index(str(p/"local.ivf")) for p in (base,full))
    assert len(bv["keys"])+4==len(fv["keys"]) and len(fg["points"])==fi.ntotal
    fi.nprobe=bi.nprobe=10
    tail=fi.reconstruct_n(bi.ntotal)
    original_extract=geometry.extract
    @lru_cache(maxsize=20)
    def cached_extract(shape,raw,n):
        return original_extract(np.frombuffer(raw,np.uint8).reshape(shape),n)
    geometry.extract=lambda g,n: cached_extract(g.shape,g.tobytes(),n)

    vision.ROOT=full; vision.CARDS=geometry.CARDS=full/"cards"
    regional.ROOT=full/"regional-v1"
    frame=cv.imread(str(args.photo))
    args.out.mkdir(parents=True,exist_ok=True)
    records=[]; saved={}
    for mask in args.masks:
        start=time.monotonic()
        add=[j for j in range(4) if mask>>j&1]
        orders=[add]
        if mask in args.reverse and len(add)>1:orders.append(add[::-1])
        for order in orders:
            ordered_keys=[str(fv["keys"][len(bv["keys"])+a]) for a in order]
            suffix="-reverse" if order!=add else ""
            index=bi if not order else fi if order==list(range(4)) else faiss.clone_index(bi)
            picks=np.concatenate([np.flatnonzero(fg["owners"][bi.ntotal:]==len(bv["keys"])+j) for j in order]) if order else np.array([],int)
            keys=np.r_[bv["keys"],ordered_keys] if order else bv["keys"]
            vectors=np.vstack([bv["vectors"],fv["vectors"][np.array(order)+len(bv["keys"])]]) if order else bv["vectors"]
            added_owners=np.concatenate([np.full(np.count_nonzero(fg["owners"][bi.ntotal:]==len(bv["keys"])+j),len(bv["keys"])+i,dtype=np.int32) for i,j in enumerate(order)]) if order else np.array([],np.int32)
            pts=np.vstack([bg["points"],fg["points"][bi.ntotal+picks]])
            owners=np.r_[bg["owners"],added_owners]
            if index is not bi and index is not fi:index.add(tail[picks])
            traces=[]; neighbor=[]
            class IndexProbe:
                def search(self,ds,k):
                    d,i=index.search(ds,k)
                    neighbor.append((ds,d,i))
                    return d,i
            geometry.library=lambda: ({"keys":keys,"owners":owners,"points":pts},IndexProbe())
            vision.library=lambda:(vectors,keys)
            token=sink.set(lambda stage,e: traces.append(dict(stage=stage,**e)) if stage=="geometry_search" or (e.get("key") or e.get("id","")).split("_")[0]==args.code else None)
            try:
                cv.setRNGSeed(20261215)
                scan=vision.analyze(frame)
            finally:sink.reset(token)
            qty=sum(i["qty"] for i in scan["items"] if i["id"]==args.code and not i.get("excluded"))
            result={"mask":mask,"order":suffix[1:] or "forward","additions":ordered_keys,"quantity":qty,
                    "seconds":round(time.monotonic()-start,3),"trace":traces,
                    "rows":[{k:i.get(k) for k in ("id","qty","key","quad","excluded","matches","reason")} for i in scan["items"] if i["id"]==args.code]}
            records.append(result)
            if mask in (0,15) and suffix=="":
                saved[mask]=neighbor
            (args.out/"arms.json").write_text(json.dumps(records,indent=2,default=lambda x:x.item())+"\n")
            print(mask,suffix,qty,[(e["stage"],e.get("gate"),e.get("inliers"),e.get("votes")) for e in traces if e["stage"] not in ("geometry_search",)],flush=True)
            if not args.stable and len(records)==2 and args.masks[:2]==[0,15] and [r["quantity"] for r in records]!=[1,0]:
                raise SystemExit("frozen endpoints did not reproduce; stop attribution")
            del index
        if set(saved)=={0,15} and not (args.out/"neighbors.json").exists():
            exact_neighbors(saved,bi,fi,bg,fg,args)


def exact_neighbors(saved,bi,fi,bg,fg,args):
    b,f=saved[0][0],saved[15][0]
    assert np.array_equal(b[0],f[0])
    def named(rows,data):
        return [str(data["keys"][data["owners"][i]]) if i>=0 else None for i in rows]
    def ordered_search_votes(result,data):
        _,dist,neighbors=result
        ii,jj=np.where((dist<.27)&(dist<dist[:,3:4]*.87))
        ids=neighbors[ii,jj]
        owners=data["owners"][ids]
        ordered=np.argsort(owners,kind="stable") if args.stable else np.argsort(owners)
        return [[int(ii[j]),int(ids[j]),float(dist[ii[j],jj[j]])]
                for j in ordered if str(data["keys"][owners[j]]).split("_")[0]==args.code]
    old=ordered_search_votes(b,bg)
    new=ordered_search_votes(f,fg)
    affected=sorted({v[0] for v in old+new})
    (args.out/"votes.json").write_text(json.dumps({"same_vote_pairs":sorted(v[:2] for v in old)==sorted(v[:2] for v in new),
      "same_order":old==new,"v4":old,"v5":new},indent=2)+"\n")
    rows=[]
    for i in affected:
        rows.append({"feature":i,"v4_approx":[[int(j),str(k),float(d)] for j,k,d in zip(b[2][i],named(b[2][i],bg),b[1][i])],
                     "v5_approx":[[int(j),str(k),float(d)] for j,k,d in zip(f[2][i],named(f[2][i],fg),f[1][i])]})
    if affected:
        # IVF Flat stores original uncompressed descriptors; this is exhaustive L2.
        flat=faiss.IndexFlatL2(128)
        flat.add(fi.reconstruct_n(0,bi.ntotal))
        old_d,old_i=flat.search(b[0][affected],4)
        flat.add(fi.reconstruct_n(bi.ntotal))
        new_d,new_i=flat.search(b[0][affected],4)
        for label,idx,dist,data in [("v4_exact",old_i,old_d,bg),("v5_exact",new_i,new_d,fg)]:
            for j,row in enumerate(rows):
                row[label]=[[int(i),str(k),float(d)] for i,k,d in zip(idx[j],named(idx[j],data),dist[j])]
    (args.out/"neighbors.json").write_text(json.dumps(rows,indent=2)+"\n")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("base","expanded","photo","out"):
        p.add_argument("--"+name,type=lambda s:Path(s).resolve(),required=True)
    p.add_argument("--code",required=True)
    p.add_argument("--masks",type=int,nargs="+",default=[0,15,*range(1,15)])
    p.add_argument("--reverse",type=int,nargs="+",default=[15])
    p.add_argument("--stable",action="store_true")
    run(p.parse_args())
