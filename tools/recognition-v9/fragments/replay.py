"""Offline fragment-geometric replay. Only a separate 25-development manifest is accepted."""
from collections import Counter
import argparse
import hashlib
import json
from pathlib import Path
import platform
import re
import resource
import sys
import time

import cv2 as cv
import numpy as np

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from fragment_offsets_v9 import apply


def sha(path):
    with path.open("rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()


def replay(manifest,images,cache):
    j=json.loads(manifest.read_text())
    if (len(j)!=25 or len(set(r.get("alias") for r in j))!=25 or any(
        not re.fullmatch(r"h[0-9]{2}",r.get("alias","")) or r["scan"]["mode"]!="photo" for r in j)):
        raise ValueError("use only isolated 25 historical DEVELOPMENT photos")
    cv.setNumThreads(1)
    catalog={c["id"]:c for c in json.loads((cache/"catalog.json").read_text()).values()}
    out=[]
    shifts=[]
    for r in j:
        file=images/r["image"]
        if file.resolve().parent!=images.resolve() or sha(file)!=r["sha256"]:
            raise ValueError("image receipt mismatch")
        start=time.perf_counter()
        o=apply(cv.imread(str(file)),r["scan"],cache/"cards",mode="project",catalog=catalog)
        elapsed=1000*(time.perf_counter()-start)
        shifts.append(elapsed)
        base=Counter()
        for row in r["scan"]["items"]:
            if not row.get("excluded"):base[row["id"]]+=row["qty"]
        expected=Counter(r["expected"])
        if dict(base)!=r["detected"]:raise ValueError("frozen scan drift")
        projected=base.copy();projected.update({k:v-base[k] for k,v in o["projection"].items()})
        corrections=sum(abs(expected[k]-v)<abs(expected[k]-base[k]) for k,v in o["projection"].items())
        regressions=sum(abs(expected[k]-v)>abs(expected[k]-base[k]) for k,v in o["projection"].items())
        to_errors=lambda d:sum(d[k]!=expected[k] for k in d.keys()|expected.keys())
        diagnosed={}
        for code,data in sorted(o["diagnostics"].items()):
            # Avoid carrying reference pixels or activation maps. Compact geometry only.
            projections=[{k:v for k,v in hit.items() if k!="witnesses"} for hit in data.get("proposals",[])]
            diagnosed[code]=dict(state=data["state"],count=data["count"],proposals=projections)
        out.append(dict(id=r["alias"],base_exact=base==expected,projected_exact=projected==expected,
            base_code_errors=to_errors(base),projected_code_errors=to_errors(projected),
            corrections=corrections,regressions=regressions,
            changes=[dict(code=k,base=base[k],projected=v,expected=expected[k]) for k,v in o["projection"].items()],
            diagnostics=diagnosed,ms=round(elapsed,2)))
    return dict(cases=len(out),base_exact=sum(r["base_exact"] for r in out),
        projected_exact=sum(r["projected_exact"] for r in out),base_code_errors=sum(r["base_code_errors"] for r in out),
        projected_code_errors=sum(r["projected_code_errors"] for r in out),
        corrections=sum(r["corrections"] for r in out),regressions=sum(r["regressions"] for r in out),
        median_ms=round(float(np.median(shifts)),2),p95_ms=round(float(np.quantile(shifts,.95)),2),
        peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        versions=dict(platform=platform.machine(),python=platform.python_version(),opencv=cv.__version__,numpy=np.__version__),
        source_sha256=sha(ROOT/"fragment_offsets_v9.py"),manifest_sha256=sha(manifest),catalog_sha256=sha(cache/"catalog.json"),
        scope="25 historical development photos only; decode+fragment projection over frozen geometry, not full scan",
        rows=out)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("manifest","images","cache","output"):p.add_argument("--"+arg,type=Path,required=True)
    p.add_argument("--manifest-sha256",required=True)
    opt=p.parse_args()
    if sha(opt.manifest)!=opt.manifest_sha256:raise ValueError("development manifest digest mismatch")
    with opt.output.open("x") as f:json.dump(replay(opt.manifest,opt.images,opt.cache),f,indent=2)
