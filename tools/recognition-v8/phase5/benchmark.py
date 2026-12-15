"""Hash-pinned image-only scanner and separate registered-list evaluator."""
import argparse
from collections import Counter
import csv
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import tempfile
import time


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def write(path,data):
    with path.open("x") as f:
        json.dump(data,f,indent=2)
        f.write("\n")


def validate(rows,root):
    seen=set()
    for r in rows:
        if set(r)!={"alias","slice","images"} or r["alias"] in seen or len(r["images"]) not in {1,2}:
            raise ValueError("Invalid image-only manifest")
        seen.add(r["alias"])
        for im in r["images"]:
            if set(im)!={"file","sha256"} or Path(im["file"]).parts!=(im["file"],) or sha(root/im["file"])!=im["sha256"]:
                raise ValueError("Staged image hash mismatch")


def scan(a):
    rows=read(a.manifest)
    if sha(a.manifest)!=a.manifest_sha256 or sha(a.cache_lock)!=a.cache_lock_sha256:
        raise ValueError("Manifest or cache lock changed")
    validate(rows,a.images)
    pin=subprocess.check_output(["git","-C",str(a.repo),"rev-parse","HEAD"],text=True).strip()
    if pin!=a.commit or subprocess.check_output(["git","-C",str(a.repo),"status","--porcelain"],text=True).strip():
        raise ValueError("Repo not clean at pinned SHA")
    import cv2 as cv
    import numpy as np
    cv.setNumThreads(2)
    sys.path.insert(0,str(a.repo))
    if not any(r["slice"].startswith("historical34") for r in rows):
        cv.setRNGSeed(20261215)
    observed=[]
    with tempfile.TemporaryDirectory(prefix="v8-infer-") as tmp:
        runtime=Path(tmp)/"cache"
        for k,digest in read(a.cache_lock)["assets"].items():
            leaf=Path(k)
            if leaf.is_absolute() or ".." in leaf.parts or sha(a.cache/leaf)!=digest:
                raise ValueError("Cache asset hash mismatch")
            path=runtime/leaf
            path.parent.mkdir(parents=True,exist_ok=True)
            path.symlink_to(a.cache/leaf)
        old=Path.cwd()
        os.chdir(tmp)
        try:
            from vision import analyze,catalog
            cards=catalog()
            for n,r in enumerate(rows,1):
                print(f"{n}/{len(rows)}",file=sys.stderr,flush=True)
                t=time.perf_counter()
                report={k:r[k] for k in ("alias","slice")}
                try:
                    image=cv.imread(str(a.images/r["images"][0]["file"]))
                    result=analyze(image)
                    items=[i for i in result["items"] if not i.get("excluded")]
                    if len(r["images"])==2 and not any(cards[i["id"]]["kind"]=="Leader" for i in items):
                        other=cv.imread(str(a.images/r["images"][1]["file"]))
                        leader=next((i for i in analyze(other)["items"] if not i.get("excluded")
                                     and cards[i["id"]]["kind"]=="Leader"),None)
                        if leader:
                            items.append(leader)
                    counts=Counter()
                    for i in items:
                        counts[i["id"]]+=i["qty"]
                    v8=result.get("digitalQuantityV8",{})
                    poster=result.get("digitalPromoV8",{})
                    proposal=v8.get("projection",{})
                    if proposal.keys()-counts.keys():
                        raise ValueError("Quantity reader invented an identity")
                    report.update(status="ok",counts=dict(counts),projected=dict(counts)|proposal,
                                  poster=poster.get("proposed_counts") or None,
                                  mode=result["mode"],layout=v8.get("layout"),
                                  poster_state=poster.get("state"))
                except Exception as e:
                    report.update(status="error",error_type=type(e).__name__)
                report.update(seconds=time.perf_counter()-t)
                observed.append(report)
        finally:
            os.chdir(old)
    write(a.out,dict(commit=pin,manifest_sha256=a.manifest_sha256,
        index_lock_sha256=a.cache_lock_sha256,opencv=cv.__version__,numpy=np.__version__,
        cpu_affinity=len(os.sched_getaffinity(0)),peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        flags={k:v for k,v in os.environ.items() if k.startswith("DECKLENS_")},results=observed))


def measure(got,want,previous=None):
    if got is None:
        return dict(total=1,exact=0,errors=1,missing=0,extras=0,wrong_qty=0,changed=0,worse=0)
    return dict(total=1,exact=int(got==want),errors=0,
        missing=len(want.keys()-got.keys()),extras=len(got.keys()-want.keys()),
        wrong_qty=sum(got[k]!=want[k] for k in got.keys()&want.keys()),
        changed=int(previous is not None and previous!=got),
        worse=sum(abs(got.get(k,0)-want.get(k,0))>abs(previous.get(k,0)-want.get(k,0))
                  for k in got.keys()|previous.keys()|want.keys()) if previous is not None else 0)


def score(a):
    if sha(a.predictions)!=a.predictions_sha256 or sha(a.labels)!=a.labels_sha256:
        raise ValueError("Score file hash mismatch")
    result=read(a.predictions)
    labels=read(a.labels)
    if {r["alias"] for r in result["results"]}!=labels.keys():
        raise ValueError("Every result must have its separately committed reference")
    summary={}
    matrix=[]
    for r in result["results"]:
        key=r["alias"]
        want=labels[key]["expected"]; frozen=labels[key].get("v7")
        if "counts" in r:
            arms={"scanned":r["counts"],"quantity_projection":r["projected"],"poster_projection":r["poster"] or r["counts"]}
        else:
            arms={"scanned":None,"quantity_projection":None,"poster_projection":None}
        if frozen is not None:
            arms["v7"]=frozen
        for arm,got in arms.items():
            facts=measure(got,want,frozen if arm=="scanned" else arms["scanned"] if arm!="v7" else None)
            matrix.append(dict(alias=key,slice=r["slice"],arm=arm,mode=r.get("mode"),
                               layout=r.get("layout"),poster_state=r.get("poster_state"),**facts))
            for group in ("all",r["slice"]):
                summary.setdefault(group,{}).setdefault(arm,Counter()).update(facts)
    meta={k:v for k,v in result.items() if k!="results"}
    a.out.mkdir(exist_ok=False,parents=True)
    write(a.out/"summary.json",meta|dict(summary=summary,labels_sha256=a.labels_sha256,
                                         predictions_sha256=a.predictions_sha256))
    with (a.out/"deck-matrix.csv").open("x",newline="") as f:
        w=csv.DictWriter(f,fieldnames=matrix[0],lineterminator="\n");w.writeheader();w.writerows(matrix)


def join_shards(a):
    rows=read(a.manifest)
    remaining={r["alias"]:r["slice"] for r in rows}
    keys=("commit","index_lock_sha256","flags","numpy","opencv","cpu_affinity")
    facts=None
    combined={}
    receipts=[]
    peak=0
    for manifest,receipt in a.shard:
        r=read(receipt)
        m=read(manifest)
        if sha(manifest)!=r["manifest_sha256"]:
            raise ValueError("Shard manifest digest mismatch")
        if facts is None:
            facts={k:r[k] for k in keys}
        if any(facts[k]!=r[k] for k in keys):
            raise ValueError("Shard scanner inputs differ")
        claimed={x["alias"]:x["slice"] for x in m}
        if len(claimed)!=len(m) or claimed!={x["alias"]:x["slice"] for x in r["results"]}:
            raise ValueError("Shard result aliases differ")
        for x in r["results"]:
            if remaining.pop(x["alias"],None)!=x["slice"]:
                raise ValueError("Unknown or repeated result")
            combined[x["alias"]]=x
        receipts.append(dict(image_subset_sha256=sha(manifest),prediction_sha256=sha(receipt),cases=len(m)))
        peak=max(peak,r["peak_rss_kib"])
    if remaining:
        raise ValueError("Cannot score partial shards")
    write(a.out, facts|dict(manifest_sha256=sha(a.manifest),peak_rss_kib=peak,shards=receipts,
            results=[combined[x["alias"]] for x in rows]))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    for name,paths,digests in [
        ("scan",("manifest","repo","images","cache","cache-lock","out"),
         ("manifest-sha256","cache-lock-sha256","commit")),
        ("score",("predictions","labels","out"),("predictions-sha256","labels-sha256"))]:
        q=sub.add_parser(name)
        for k in paths:q.add_argument("--"+k,type=lambda x:Path(x).resolve(),required=True)
        for k in digests:q.add_argument("--"+k,required=True)
    j=sub.add_parser("join")
    j.add_argument("--manifest",type=Path,required=True)
    j.add_argument("--out",type=Path,required=True)
    j.add_argument("--shard",type=Path,nargs=2,action="append",required=True,
                   metavar=("IMAGE_SUBSET","PRIVATE_PREDICTIONS"))
    a=p.parse_args()
    {"scan":scan,"score":score,"join":join_shards}[a.action](a)
