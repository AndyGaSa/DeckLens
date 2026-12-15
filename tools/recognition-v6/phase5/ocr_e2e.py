"""Frozen OCR E2E comparison (never apply hypothetical hints to live output)."""
import argparse
from collections import Counter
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
import tempfile
import time

PIN={"digital_grid_v6.py":"1407a0a948e015ef510e741694e641ea08fef7d5b34d0b28c8e6abb1179dc772",
     "vision.py":"d49afc800c2b53b279ecc4443ce6f8470b7d5e6e7298ffcc5c4b433b6e77776b"}
BASE="47fc2f868e35eb3fc2ea7556b0efe00b7e66aa7a"


def read(p):
    return json.loads(p.read_bytes())


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def counts(scan):
    result=Counter()
    for row in scan["items"]:
        if not row.get("excluded"):
            result[row["id"]]+=row["qty"]
    return dict(result)


def project(base, projection):
    result=dict(base)
    for code,qty in projection.items():
        if code not in base or base[code]!=1 or type(qty)!=int or qty<2:
            raise ValueError("Invalid shadow-only quantity projection")
        result[code]=qty
    return result


def detect(a):
    import cv2 as cv
    import numpy as np
    if digest(a.inputs)!=a.input_sha256 or digest(a.lock)!=a.lock_sha256:
        raise ValueError("Frozen input/index hash differs")
    rows=read(a.inputs); lock=read(a.lock)
    if not rows or len({r["alias"] for r in rows})!=len(rows) or any(set(r)!={"alias","layout","file","sha256"} for r in rows):
        raise ValueError("Input must be nonempty and contain no labels/provenance")
    for path,sha in PIN.items():
        if digest(a.repo/path)!=sha:
            raise ValueError("Frozen OCR candidate hash mismatch")
    git=lambda *parts:subprocess.check_output(["git","-C",str(a.repo),*parts],text=True).strip()
    if git("rev-parse","HEAD^")!=BASE or git("status","--porcelain"):
        raise ValueError("Clean frozen OCR checkout required")
    if set(git("diff","--name-only",BASE,"HEAD").splitlines())!=set(PIN):
        raise ValueError("Frozen evaluation checkout has unexpected diffs")
    for k in list(os.environ):
        if k.startswith("DECKLENS_"):del os.environ[k]
    # Frozen V6 artwork base and V5.1 span retry, both identical in off/on.
    os.environ["DECKLENS_STABLE_SPAN_RETRY_V51"]="1"
    cv.setNumThreads(2)
    sys.path.insert(0,str(a.repo))
    results=[]
    with tempfile.TemporaryDirectory(prefix="v6-circ-e2e-") as tmp:
        tmp=Path(tmp)
        for key,hash_value in lock["assets"].items():
            relative=Path(key)
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError("Unsafe index asset")
            frozen=a.cache/relative
            if digest(frozen)!=hash_value:
                raise ValueError("Frozen index asset differs")
            target=tmp/"cache"/relative
            target.parent.mkdir(parents=True,exist_ok=True)
            target.symlink_to(frozen)
        old=os.getcwd();os.chdir(tmp)
        try:
            import vision
            from digital_corner_v4 import apply_corner
            catalogue=vision.catalog()
            for row in rows:
                name=Path(row["file"])
                if name.parts!=(name.name,) or digest(a.media/name)!=row["sha256"]:
                    raise ValueError("Frozen specimen SHA mismatch")
                image=cv.imread(str(a.media/name))
                if image is None:
                    raise ValueError("Unreadable frozen specimen")
                os.environ.pop("DECKLENS_DIGITAL_GRID_V6",None)
                cv.setRNGSeed(20261215)
                t=time.perf_counter();off=vision.analyze(image);base_ms=(time.perf_counter()-t)*1000
                t=time.perf_counter()
                legacy=apply_corner(image,deepcopy(off),catalogue)
                legacy_rows=Counter(r["id"] for r in off["items"] if not r.get("excluded"))
                previous=dict()
                for r in legacy["items"]:
                    h=r.get("digitalCornerV4")
                    if h and h.get("eligible") and legacy_rows[r["id"]]==1:
                        previous[r["id"]]=int(h["quantity"])
                old_ms=(time.perf_counter()-t)*1000
                cv.setRNGSeed(20261215)
                os.environ["DECKLENS_DIGITAL_GRID_V6"]="shadow"
                t=time.perf_counter();on=vision.analyze(image);shadow_ms=(time.perf_counter()-t)*1000
                remaining={k:v for k,v in on.items() if k!="digitalGridV6"}
                if json.dumps(off,sort_keys=True)!=json.dumps(remaining,sort_keys=True):
                    raise ValueError("Shadow changed the underlying live result")
                legacy_counts=project(counts(off),previous)
                evidence=on.get("digitalGridV6",dict(state="unsupported_mode",projection={},hints=[]))
                candidate=project(counts(off),evidence["projection"])
                results.append(dict(alias=row["alias"],layout=row["layout"],image_sha256=row["sha256"],
                     mode=off["mode"],base_ms=base_ms,legacy_ocr_ms=old_ms,shadow_ms=shadow_ms,
                     live_unchanged=True,base=counts(off),legacy=legacy_counts,candidate=candidate,**evidence))
                print(row["alias"],evidence["state"],flush=True)
        finally:
            os.chdir(old)
    a.out.write_text(json.dumps(dict(commit=git("rev-parse","HEAD"),base_commit=BASE,files=PIN,
        input_sha256=a.input_sha256,index_lock_sha256=a.lock_sha256,
        index_sha256={k:lock["assets"][k] for k in ("catalog.json","index.npz","points.npz","local.ivf","model.onnx")},
        flags={"both":{"DECKLENS_STABLE_SPAN_RETRY_V51":"1"},"shadow":{"DECKLENS_DIGITAL_GRID_V6":"shadow"}},
        arch=platform.machine(),affinity_count=len(os.sched_getaffinity(0)),python=platform.python_version(),
        opencv=cv.__version__,numpy=np.__version__,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        results=results),indent=2))
    a.out.chmod(0o600)


def compare(expected, detected):
    return dict(exact=expected==detected,missing=len(expected.keys()-detected.keys()),
                extra=len(detected.keys()-expected.keys()),wrong_qty=sum(
                    expected[k]!=detected[k] for k in expected.keys()&detected.keys()),
                absolute_error=sum(abs(expected.get(k,0)-detected.get(k,0)) for k in expected.keys()|detected.keys()))


def score(a):
    if digest(a.labels)!=a.labels_sha256 or digest(a.predictions)!=a.predictions_sha256:
        raise ValueError("Committed prediction/label SHA mismatch")
    labels={x["alias"]:x for x in read(a.labels)}
    run=read(a.predictions);rows=[];changes=[]
    if labels.keys()!={r["alias"] for r in run["results"]}:
        raise ValueError("Scored cohort differs from frozen labels")
    for r in run["results"]:
        label=labels[r["alias"]]; truth=label["expected"]
        stats={k:compare(truth,r[k]) for k in ("base","legacy","candidate")}
        projections=Counter()
        for code in sorted(r["base"].keys()|r["candidate"].keys()):
            prior,after,e=(r["base"].get(code,0),r["candidate"].get(code,0),truth.get(code,0))
            if prior==after:
                continue
            relation=("corrected" if after==e else "worsened" if abs(after-e)>abs(prior-e)
                      else "closer" if abs(after-e)<abs(prior-e) else "changed_equal_error")
            projections[relation]+=1
            changes.append(dict(alias=r["alias"],code=code,registered=e,live=prior,projected=after,
                                previous_shadow=r["legacy"].get(code,0),effect=relation))
        row={k:r[k] for k in ("alias","layout","image_sha256","mode","live_unchanged","state","base_ms","shadow_ms","legacy_ocr_ms")}
        row.update(qualification=label["qualification"],dropped_slots=len(r.get("dropped_slots",[])),
                   hints=len(r.get("hints",[])),projected_codes=len(r["projection"]),
                   eligible_hints=sum(x["eligible"] for x in r.get("hints",[])),
                   # All present code quantities without candidate replacement.
                   unchanged_codes=len(r["base"].keys()-r["projection"].keys()),
                   publication_abstained=int(not r["projection"]),
                   corrected=projections["corrected"],worsened=projections["worsened"],closer=projections["closer"])
        row.update({f"{k}_{n}":v for k,d in stats.items() for n,v in d.items()})
        rows.append(row)
    result={k:v for k,v in run.items() if k!="results"}
    result.update(scope="Whole deck incl leader; current/live vs original OCR shadow vs hypothetical new shadow; no promotion",
                  labels_sha256=a.labels_sha256,predictions_sha256=a.predictions_sha256,rows=rows)
    a.out.mkdir(mode=0o700,parents=True,exist_ok=False)
    (a.out/"summary.json").write_text(json.dumps(result,indent=2)+"\n")
    for name,data,header in (("matrix.csv",rows,list(rows[0])),
           ("changes.csv",changes,["alias","code","registered","live","projected","previous_shadow","effect"])):
        with (a.out/name).open("w",newline="") as f:
            w=csv.DictWriter(f,fieldnames=header);w.writeheader();w.writerows(data)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest="action",required=True)
    for name,paths,digests in (("detect",("repo","cache","lock","media","inputs","out"),("input-sha256","lock-sha256")),
                               ("score",("predictions","labels","out"),("predictions-sha256","labels-sha256"))):
        s=sub.add_parser(name)
        for n in paths:s.add_argument("--"+n,type=lambda x:Path(x).resolve(),required=True)
        for n in digests:s.add_argument("--"+n,required=True)
    a=p.parse_args()
    globals()[a.action](a)
