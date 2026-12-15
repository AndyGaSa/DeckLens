"""Generate unverified UI proposals from one frozen scanner trace."""
import argparse
import hashlib
import json
from pathlib import Path


def source_quad(q, quarter_turns):
    points=[]
    for x,y in q:
        for _ in range(quarter_turns % 4):
            x,y=y,1-x
        points.append([float(x),float(y)])
    if len(points)!=4 or not all(0<=v<=1 for p in points for v in p):
        return None
    # Keep clockwise handedness, start approximately top-left in source axes.
    k=min(range(4),key=lambda i: sum(points[i]))
    return points[k:]+points[:k]


def convert(doc, photo, case):
    r=next((r for r in doc["results"] if r["id"]==case),None)
    if r is None or r["status"]!="scanned" or photo.name!=r["image"]:
        raise ValueError("case/image mismatch or scan unavailable")
    digest=hashlib.sha256(photo.read_bytes()).hexdigest()
    if doc["lock"]["images"].get(photo.name)!=digest:
        raise ValueError("photo SHA differs from original scan")
    q=[]
    q.extend(o["quad"] for c in r["per_code"] for o in c["regions"]
             if o.get("quad") and not o.get("excluded"))
    q.extend(o["quad"] for o in r.get("quadV3",[])
             if o["gate"]!="protected_baseline")
    normalized=[source_quad(o,r["rotation"]) for o in q]
    return {"sha256":digest,"quads":[o for o in normalized if o is not None][:200]}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--trace",type=Path,required=True)
    p.add_argument("--photo",type=Path,required=True)
    p.add_argument("--case",required=True)
    a=p.parse_args()
    print(json.dumps(convert(json.loads(a.trace.read_text()),a.photo,a.case),indent=2))
