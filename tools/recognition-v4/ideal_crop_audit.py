"""Rank expert-drawn development-only crops without giving the ranker expected IDs."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys

import cv2 as cv
import numpy as np


def audit(rows, manifest, lock, repo, cache, photos, out):
    sys.path.insert(0,str(repo))
    sys.path.insert(0,str(repo/"tools/recognition-v2"))
    import vision
    from bench import asset_paths,sha
    if {str(f.relative_to(cache)):sha(f) for f in asset_paths(cache)}!=lock["assets"]:
        raise ValueError("the index or cache changed")
    vision.ROOT=cache
    vision.CARDS=cache/"cards"
    refs={r["image"]:r for r in manifest if r["split"]=="development"}
    blocks=[]
    for row in rows:
        photo=row["image"]
        if photo not in refs or row["code"] not in refs[photo]["expected"]:
            raise ValueError("audit must only use registered development rows")
        fp=photos/photo
        if hashlib.sha256(fp.read_bytes()).hexdigest()!=lock["images"].get(photo):
            raise ValueError("frozen photo differs")
        image=cv.imread(str(fp))
        q=np.float32(row["quad_px"])
        if q.shape!=(4,2) or not np.isfinite(q).all() or not cv.isContourConvex(q):
            raise ValueError("invalid manually placed quad")
        if (q<0).any() or (q>list(image.shape[:2][::-1])).any():
            raise ValueError("quad lies outside the photograph")
        blocks.append(vision.warp(image,q))
    # Neither a code nor the expected card list is supplied here.
    diagnostics=[]
    vision.identify(blocks,diagnostics=diagnostics)
    _,keys=vision.library()
    index=sorted(map(str,keys))
    output=[]
    out.mkdir(parents=True,exist_ok=True)
    for row,ranks,tile in zip(rows,diagnostics,blocks):
        code=row["code"]
        pos=next((i for i,(k,_) in enumerate(ranks,1) if k.split("_")[0]==code),None)
        indexed=[key for key in index if key.split("_")[0]==code]
        detect=dict(row,position=pos,top1=bool(pos is not None and pos<=1),top5=bool(pos is not None and pos<=5),
                    top10=bool(pos is not None and pos<=10),catalog_code_present=bool(indexed),indexed_keys=indexed,
                    ranks=ranks)
        cv.imwrite(str(out/(Path(row["image"]).stem+"-"+code+".jpg")),tile)
        output.append(detect)
    (out/"ranked-crops.json").write_text(json.dumps(output,indent=2,ensure_ascii=False)+"\n")
    with (out/"ranked-crops.csv").open("w",newline="") as file:
        fields=["image","code","art_match_status","catalog_code_present","position","top1","top5","top10","top_scoring_key","indexed_keys"]
        w=csv.writer(file,lineterminator="\n");w.writerow(fields)
        for r in output:w.writerow([r["image"],r["code"],r["art_match_status"],r["catalog_code_present"],r["position"],
                                     r["top1"],r["top5"],r["top10"],r["ranks"][0][0],"|".join(r["indexed_keys"])])
    return output


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("quads","manifest","lock","repo","cache","photos","out"):
        p.add_argument("--"+n,type=lambda s:Path(s).resolve(),required=True)
    a=p.parse_args()
    output=audit(*(json.loads(x.read_text()) for x in (a.quads,a.manifest,a.lock)),a.repo,a.cache,a.photos,a.out)
    print({k:sum(r[k] for r in output) for k in ("top1","top5","top10","catalog_code_present")})
