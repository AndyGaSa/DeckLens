"""Read-only two-post replay with actual recognition and hypothetical V4 circle quantities."""
import argparse
from copy import deepcopy
import csv
import hashlib
import json
import os
from pathlib import Path
import platform
import resource
import subprocess
import sys
import time

from circular_replay import LOCKS, ROOT, sha, apply_corner, cv, np

sys.path.insert(0,str(ROOT / "tools/recognition-v2"))
from bench import asset_paths


def counts(rows):
    totals={}
    for row in rows:
        totals[row["id"]] = totals.get(row["id"],0) + row["qty"]
    return dict(sorted(totals.items()))


def score(got, expected):
    return dict(exact=got == expected, omitted=sorted(expected.keys()-got.keys()),
                extras=sorted(got.keys()-expected.keys()), quantity_errors=sorted(
                    k for k in expected.keys() & got.keys() if expected[k]!=got[k]))


def box(q):
    xy=np.asarray(q)
    if xy.shape != (4,2) or not np.isfinite(xy).all():
        return None
    return (*xy.min(0),*xy.max(0))


def iou(a,b):
    if a is None or b is None:
        return 0.
    I=max(0,min(a[2],b[2])-max(a[0],b[0]))*max(0,min(a[3],b[3])-max(a[1],b[1]))
    union=(a[2]-a[0])*(a[3]-a[1])+(b[2]-b[0])*(b[3]-b[1])-I
    return I/union if union>0 else 0.


def geometry(rows,cards,rotation):
    # Oracle boxes are not passed to either engine.
    orig = lambda q: [[y,1-x] for x,y in q]
    coords=[]
    for r in rows:
        q=r.get("quad")
        if box(q) is not None:
            for j in range(rotation):q=orig(q)
        coords.append(box(q))
    pairs=sorted(((iou(box(c["quad"]),b),i,j) for i,c in enumerate(cards) for j,b in enumerate(coords)),
                 reverse=True)
    by_tile={}; used=set()
    for overlap,i,j in pairs:
        if overlap<.45: break
        if i not in by_tile and j not in used:by_tile[i]=j;used.add(j)
    return dict(unmatched_tiles=[c["code"] for i,c in enumerate(cards) if i not in by_tile],
                wrong_identity=[dict(expected=cards[i]["code"], detected=rows[j]["id"])
                                for i,j in sorted(by_tile.items()) if rows[j]["id"]!=cards[i]["code"]],
                detections_off_annotated_tiles=[r["id"] for j,r in enumerate(rows) if j not in used])


def run(cache, media, manifest):
    import vision
    import digital_corner_v4 as corner
    from unittest.mock import patch
    for key in list(os.environ):
        if key.startswith("DECKLENS_"):del os.environ[key]
    cv.setNumThreads(1)
    vision.ROOT=cache;vision.CARDS=cache/"cards"
    keys={}
    rolling=hashlib.sha256()
    for p in sorted(asset_paths(cache)):
        k=p.relative_to(cache).as_posix()
        d=sha(p.read_bytes())
        rolling.update(f"{k}:{d}\n".encode())
        if len(p.relative_to(cache).parts)==1:keys[k]=d
    for name,digest in LOCKS.items():
        if sha((ROOT/name).read_bytes())!=digest:raise ValueError("V4 lock drift: "+name)
    rows=[]
    for case in manifest:
        jpeg=(media/(case["sha256"]+".jpg")).read_bytes()
        if sha(jpeg)!=case["sha256"]:raise ValueError("JPEG drift")
        im=cv.imdecode(np.frombuffer(jpeg,np.uint8),cv.IMREAD_COLOR)
        t=time.perf_counter()
        scan=vision.analyze(im)
        ms=1000*(time.perf_counter()-t)
        t=time.perf_counter()
        with patch.object(corner,"is_grid",wraps=corner.is_grid) as grid_spy, patch.object(
                corner,"read_disk",wraps=corner.read_disk) as disk_spy:
            shadow=apply_corner(im,deepcopy(scan),vision.catalog())
        # Measure unchanged call chain, then repeat the deterministic gate for diagnostics.
        gate_boxes = grid_spy.call_args.args[0] if grid_spy.called else []
        gate = dict(candidate_boxes=len(gate_boxes),
                    accepted=corner.is_grid(gate_boxes) if grid_spy.called else False,
                    disk_rois_checked=disk_spy.call_count)
        corner_ms=1000*(time.perf_counter()-t)
        live=lambda result:[r for r in result["items"] if not r.get("excluded")
                           and vision.catalog().get(r["id"],{}).get("kind")!="Leader"]
        reference={c["code"]:c["qty"] for c in case["cards"]}
        before=live(scan);after=live(shadow)
        evidence=[]
        for r in after:
            h=r.get("digitalCornerV4")
            if h is None:continue
            evidence.append(dict(code=r["id"],prior_qty=r["qty"],**h))
            if h["eligible"]:r["qty"]=h["quantity"]
        base=counts(before);got=counts(after)
        changes=[dict(code=k,expected=reference.get(k,0),baseline=base.get(k,0),
                      projected=got.get(k,0)) for k in sorted(base.keys()|got.keys())
                 if base.get(k,0)!=got.get(k,0)]
        rows.append(dict(post=case["post"],image_sha256=case["sha256"],mode=scan["mode"],
                         detector_ms=round(ms,2),shadow_ms=round(corner_ms,2),
                         baseline=score(base,reference),projection=score(got,reference),
                         baseline_map=base,shadow_map=got,expected_main=reference,
                         geometry=geometry(before,case["cards"],scan["rotation"]),
                         evidence=evidence,changes=changes,circular_gate=gate))
    return dict(engine_commit=subprocess.check_output(["git","-C",str(ROOT),"rev-parse","HEAD"],text=True).strip(),
                vision_sha256=sha((ROOT/"vision.py").read_bytes()),
                primary_assets=keys, complete_index_inventory_sha256=rolling.hexdigest(),
                flag_policy="all DECKLENS_* unset; frozen circular shadow replay only",
                arch=platform.machine(), python=platform.python_version(), opencv=cv.__version__,numpy=np.__version__,
                peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                scope="originals only; recognition auto; compare main quantities only, unknown leaders omitted; IoU 0.45",
                posts=rows)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("cache","media","manifest","output","csv"):
        parser.add_argument("--"+name,type=Path,required=True)
    options=parser.parse_args()
    result=run(options.cache,options.media,json.loads(options.manifest.read_text()))
    with options.output.open("x") as fp:json.dump(result,fp,indent=2)
    with options.csv.open("x",newline="") as fp:
        names=("post","mode","baseline_exact","shadow_exact","baseline_qty_errors","shadow_qty_errors",
               "code_omissions","code_extras","unmatched_tiles","wrong_identity","changed_codes")
        writer=csv.DictWriter(fp,fieldnames=names);writer.writeheader()
        for row in result["posts"]:
            a,b,g=row["baseline"],row["projection"],row["geometry"]
            writer.writerow(dict(zip(names,(row["post"],row["mode"],a["exact"],b["exact"],
                len(a["quantity_errors"]),len(b["quantity_errors"]),len(a["omitted"]),len(a["extras"]),
                len(g["unmatched_tiles"]),len(g["wrong_identity"]),len(row["changes"])))))


if __name__=="__main__":main()
