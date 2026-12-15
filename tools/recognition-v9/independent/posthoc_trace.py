"""Read-only, post-seal diagnostic replay of selected failures; no metric updates.

Case selection affects only what gets traced, not vision.analyze. Results are
private. An unmatched replay is not evidence about the sealed decision.
"""
import argparse
from collections import Counter
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

from paired_score import demand, read, sha


def run():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("seal","freeze","labels","predictions","manifest","images","repo","cache","cache-lock","out"):
        p.add_argument("--"+name,required=True,type=lambda s:Path(s).resolve())
    p.add_argument("--alias",action="append",required=True)
    a=p.parse_args()
    seal=read(a.seal)
    demand(seal["freeze_sha256"]==sha(a.freeze),"Freeze did not match seal")
    f=read(a.freeze)
    demand(sha(a.predictions)==seal["arms"]["v9-combined"]["prediction_sha256"],"Prediction drift")
    demand(sha(a.manifest)==f["v8_intake"]["image_manifest_sha256"],"Manifest drift")
    demand(sha(a.cache_lock)==f["index_lock_sha256"],"Cache lock drift")
    arm=f["arms"]["v9-combined"]
    git=lambda *parts:subprocess.check_output(["git","-C",str(a.repo),*parts],text=True).strip()
    demand(git("rev-parse","HEAD")==arm["commit"] and not git("status","--porcelain"),"Scanner drift")
    for k in list(os.environ):
        if k.startswith("DECKLENS_"): del os.environ[k]
    os.environ.update(arm["flags"])
    demand(sha(a.labels)==f["v8_intake"]["label_commitment_sha256"],"Register drift")
    known={x["alias"]:x["counts"] for x in read(a.predictions)["results"] if x["status"]=="ok"}
    rows={x["alias"]:x for x in read(a.manifest)}
    labels=read(a.labels)
    sys.path.insert(0,str(a.repo))
    import cv2 as cv
    import numpy as np
    cv.setNumThreads(2)
    a.out.mkdir(mode=0o700,parents=True,exist_ok=False)
    with tempfile.TemporaryDirectory() as work:
        here=Path.cwd()
        try:
            os.chdir(work)
            for name,digest in read(a.cache_lock)["assets"].items():
                leaf=Path(name)
                demand(not leaf.is_absolute() and ".." not in leaf.parts and sha(a.cache/leaf)==digest,"Cache asset drift")
                target=Path("cache")/leaf
                target.parent.mkdir(parents=True,exist_ok=True)
                target.symlink_to(a.cache/leaf)
            from vision import analyze,catalog
            from omission_trace import sink
            cards=catalog()
            with np.load("cache/index.npz") as archive:
                global_codes={str(k).split("_")[0] for k in archive["keys"]}
            with np.load("cache/points.npz") as archive:
                local_codes={str(k).split("_")[0] for k in archive["keys"]}
            for alias in a.alias:
                frozen=known[alias]
                expected=labels[alias]["expected"]
                relevant={k for k in frozen.keys()|expected.keys() if frozen.get(k)!=expected.get(k)}
                sections=[]
                for image in rows[alias]["images"]:
                    filename=image["file"]
                    demand(Path(filename).parts==(filename,),"Unsafe filename")
                    path=a.images/filename
                    demand(sha(path)==image["sha256"],"Image drift")
                    im=cv.imread(str(path))
                    demand(im is not None,"Image decode failed")
                    events=[]
                    def on_event(stage, detail):
                        code=detail.get("code") or detail.get("id") or detail.get("key","").split("_")[0]
                        ranked=detail.get("ranked") or []
                        if code in relevant or relevant.intersection(str(x[0]).split("_")[0] for x in ranked):
                            events.append({"stage":stage,**detail})
                    token=sink.set(on_event)
                    try:
                        cv.setRNGSeed(20261215)
                        pred=analyze(im)
                    finally:
                        sink.reset(token)
                    sections.append(dict(sha256=image["sha256"],rotation=pred["rotation"],mode=pred["mode"],
                        items=pred["items"],events=events,physical=pred.get("physicalV9"),
                        visible_leader=pred.get("visibleLeaderV9"),local_omission=pred.get("localOmissionV9")))
                    if any(cards[i["id"]]["kind"]=="Leader" and not i.get("excluded") for i in pred["items"]):
                        break
                items=[i for i in sections[0]["items"] if not i.get("excluded")]
                if len(sections)>1:
                    lead=next((x for x in sections[1]["items"] if not x.get("excluded") and cards[x["id"]]["kind"]=="Leader"),None)
                    if lead:items.append(lead)
                seen=Counter()
                for x in items:seen[x["id"]]+=x["qty"]
                output=dict(alias=alias,proof="same final counts" if dict(seen)==frozen else "nonmatching replay",
                            sections=sections,assets={k:dict(index=k in global_codes,geometry=k in local_codes)
                                 for k in sorted(relevant)})
                with (a.out/(alias+".private.json")).open("x") as fp:
                    json.dump(output,fp,default=lambda v:v.item() if np.isscalar(v) else v.tolist())
        finally:
            os.chdir(here)


if __name__=="__main__":
    run()
