"""Audit duplicate identities using only development scenes already in the benchmark."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import cv2 as cv
import numpy as np


def audit(rows,photos):
    measured=[]
    for row in rows:
        path=photos/Path(row["image"]).name
        if hashlib.sha256(path.read_bytes()).hexdigest()!=row["sha256"]:
            raise ValueError("Frozen development image mismatch")
        if row["scan"].get("mode")!="photo":
            continue
        grouped=defaultdict(list)
        for item in row["scan"]["items"]:
            if not item.get("excluded") and item.get("quad") is not None:
                grouped[item["id"]].append(item)
        pairs=[(code,rs) for code,rs in grouped.items() if len(rs)==2]
        if not pairs:
            continue
        im=cv.imread(str(path))
        scale=np.float32(im.shape[:2][::-1] if row["scan"]["rotation"]%2==0 else im.shape[:2])
        for code,regions in pairs:
            p,q=[np.float32(r["quad"])*scale for r in regions]
            w=min(np.linalg.norm(x[1]-x[0]) for x in (p,q))
            overlap=cv.intersectConvexConvex(p,q)[0]/max(1,min(cv.contourArea(p),cv.contourArea(q)))
            dist=np.linalg.norm(p.mean(0)-q.mean(0))/w if w else 0
            qtys=[r["qty"] for r in regions]
            measured.append(dict(alias=row["alias"],code=code,estimated=qtys,registered=row["expected"].get(code),
                                 overlap_fraction=round(float(overlap),3),center_distance_card_widths=round(float(dist),3),
                                 geometry="separate" if overlap<.1 and dist>1 else "potential_double_observation"))
    return dict(scope="same-code pairs in frozen 25 historical development photos; inspection only; no change in counts",
                observations=measured)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("manifest","photos","out"):
        p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args()
    with a.out.open("x") as f:
        json.dump(audit(json.loads(a.manifest.read_text()),a.photos),f,indent=2);f.write("\n")
