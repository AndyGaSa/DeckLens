"""Private queue of SHA-bound draft proposals, with no automatic truth labels."""
import argparse
import hashlib
import json
from pathlib import Path

from annotation_proposals import convert


def run(trace, manifest, photos, folder):
    """Only development photos; never propagate code, quantity or truth."""
    expected={r["id"]:r for r in manifest}
    folder.mkdir(parents=True,exist_ok=False)
    images={}
    for result in trace["results"]:
        m=expected[result["id"]]
        if result["split"]!="development" or m["split"]!="development" or result["status"]!="scanned":
            continue
        name=result["image"]
        if m["image"]!=name or Path(name).name!=name:
            raise ValueError("unapproved image path")
        doc=convert(trace,photos/name,result["id"])
        sha=doc["sha256"]
        if sha not in images:
            group=hashlib.sha256(m["player"].strip().casefold().encode()).hexdigest()[:16]
            images[sha]=dict(image=name,sha256=sha,source=m["url"],player_group=group,
                             split="development_only",proposals=[],visually_verified=False)
        row=images[sha]
        row["proposals"].extend(q for q in doc["quads"] if q not in row["proposals"])
    coverage=[]
    for sha,row in sorted(images.items()):
        qs=row.pop("proposals")
        (folder/f"{sha}.json").write_text(json.dumps({"sha256":sha,"quads":qs[:200]},indent=2)+"\n")
        coverage.append({**row,"candidate_count":len(qs[:200]),"independently_verified_regions":0,
                         "training_permission":False})
    (folder/"index.json").write_text(json.dumps(coverage,indent=2)+"\n")
    return coverage


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("trace","manifest","photos","out"):
        p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args()
    r=run(json.loads(a.trace.read_text()),json.loads(a.manifest.read_text()),a.photos,a.out)
    print(json.dumps({"photos":len(r),"draft_regions":sum(x["candidate_count"] for x in r)}))
