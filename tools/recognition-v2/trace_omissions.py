"""Replay only frozen omissions; no expected code enters the vision pipeline."""
import argparse
import csv
import json
import os
from collections import defaultdict
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from bench import lock_inputs


def overlaps(rect, quad, rotation=0):
    if not rect or not quad:
        return False
    points = []
    for x, y in quad:
        for _ in range(rotation % 4):
            x, y = y, 1-x
        points.append((x,y))
    xs, ys = zip(*points)
    x0,y0,x1,y1 = rect
    xlo,xhi,ylo,yhi=min(xs),max(xs),min(ys),max(ys)
    area=max(0,min(x1,xhi)-max(x0,xlo))*max(0,min(y1,yhi)-max(y0,ylo))
    return area >= .35 * min((x1-x0)*(y1-y0),(xhi-xlo)*(yhi-ylo)) > 0


def summarize(row, annotation, events, photos, indexed, locked_assets, geo_indexed):
    code = row["code"]
    rect = annotation.get("rect")
    cards = [event for event in events if event["stage"]=="candidate_region" and
             event["photo"]==row["image"] and overlaps(rect,event["quad"],event["rotation"])]
    ranks=[i for e in cards for i,(k,_) in enumerate(e["ranked"],1)
           if k.split("_")[0]==code]
    exact_key = annotation.get("verified_exact_key")
    if not exact_key or exact_key.split("_")[0]!=code or not annotation.get("verification_evidence"):
        asset_status="unknown_print"
    elif f"cards/{exact_key}.jpg" not in locked_assets:
        asset_status="verified_print_missing"
    elif exact_key not in indexed or exact_key not in geo_indexed:
        asset_status="verified_print_present_not_in_both_indexes"
    else:
        asset_status="verified_print_present_and_indexed"
    final=[e for e in events if e["stage"]=="final" and e["id"]==code]
    geometry=[e for e in events if e["stage"] in ("geometry","geometry_selection") and
              e["key"].split("_")[0]==code]
    return dict(row, exact_asset=asset_status, verified_exact_key=exact_key,
                appearance_region="reviewed_not_card_verified" if rect else "unknown",
                candidate_regions=len(cards) if rect else None,
                best_crop_rank=min(ranks,default=None),
                **{f"top{k}":any(x<=k for x in ranks) if cards else None for k in (1,3,5,10)},
                geometry=geometry, regions=cards, photo_selection=photos,
                final=final,
                confidence_gate="not_applied_to_base_crop_ranking" if cards else "unobserved",
                color_gate=("rejected" if any(e["reason"] in
                    ("Color distinto al líder","Líder incompatible con el mazo") for e in final)
                    else "unknown_or_not_rejected_in_final_observations"))


def run(args):
    import cv2 as cv
    import numpy as np
    import vision
    from omission_trace import sink
    cv.setNumThreads(2)
    lock=json.loads(args.lock.read_text())
    actual=lock_inputs(args.manifest,args.cache,args.photos,allow_missing=True)
    if actual!=lock:
        raise SystemExit("Frozen inputs differ from the lock; no replay performed")
    with args.omissions.open(newline="") as stream:
        omissions=defaultdict(list)
        for row in csv.DictReader(stream):
            omissions[row["id"]].append(row)
    manifest={r["id"]:r for r in json.loads(args.manifest.read_text())}
    annotations=json.loads(args.annotations.read_text())
    out=[]
    with tempfile.TemporaryDirectory() as temp:
        for name in lock["assets"]:
            path=Path(temp)/"cache"/name
            path.parent.mkdir(parents=True,exist_ok=True)
            path.symlink_to(args.cache/name)
        initial=Path.cwd()
        try:
            os.chdir(temp)
            indexed=set(np.load("cache/index.npz")["keys"])
            geo_indexed=set(np.load("cache/points.npz")["keys"])
            catalog=vision.catalog()
            for id, rows in omissions.items():
                m=manifest[id]
                if any(r["image"]!=m["image"] or int(r["expected"])!=m["expected"].get(r["code"])
                       for r in rows):
                    raise ValueError(f"Omission does not match frozen manifest: {id}")
                events=[]
                def scan(filename):
                    frame=cv.imread(str(args.photos/filename))
                    if frame is None:
                        raise ValueError(f"unreadable frozen image {filename}")
                    token=sink.set(lambda stage,event:events.append(dict(event,stage=stage,photo=filename)))
                    try:
                        return vision.analyze(frame)["items"]
                    finally:
                        sink.reset(token)
                main=scan(m["image"])
                has_leader=lambda c: not c.get("excluded") and catalog.get(c["id"],{}).get("kind")=="Leader"
                secondary=m.get("leader_image")
                photos={"main":m["image"],"secondary":secondary,"secondary_status":"no_secondary_in_manifest"}
                if secondary:
                    if any(map(has_leader,main)):
                        photos["secondary_status"]="not_scanned_main_has_leader"
                    else:
                        alt=next((c for c in scan(secondary) if has_leader(c)),None)
                        photos.update(secondary_status="leader_only_imported" if alt else "scanned_no_eligible_leader",
                                      imported_code=alt["id"] if alt else None)
                for row in rows:
                    out.append(summarize(row,annotations.get(id,{}).get(row["code"],{}),events,
                               photos,indexed,lock["assets"],geo_indexed))
                print(f"{id}: {len(rows)} omission(s)",file=sys.stderr,flush=True)
        finally:
            os.chdir(initial)
    args.out.parent.mkdir(parents=True,exist_ok=True)
    args.out.write_text(json.dumps(out,ensure_ascii=False,indent=2)+"\n")
    with args.out.with_suffix(".csv").open("w",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=list(out[0]))
        writer.writeheader()
        for row in out:
            writer.writerow({k:json.dumps(v,ensure_ascii=False) if isinstance(v,(dict,list)) else v
                             for k,v in row.items()})


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("manifest","lock","cache","photos","omissions","annotations","out"):
        p.add_argument("--"+name,required=True,type=lambda s:Path(s).resolve())
    run(p.parse_args())
