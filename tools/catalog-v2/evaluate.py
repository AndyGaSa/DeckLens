"""Controlled A/B/C benchmark: same commit/photos, added art and print flags only."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import json
import os
from pathlib import Path
import subprocess
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"recognition-v2"))
from bench import read, rev, score, verify_inputs, write

PRINT_FLAGS={"DECKLENS_MICROPRINT_REPEAT":"1","DECKLENS_ALT_PRINT_REPEAT":"1"}


def validate_locks(a,b):
    if (a["images"]!=b["images"] or a["manifest_sha256"]!=b["manifest_sha256"] or
        a["missing_images"]!=b["missing_images"] or a["missing_images"]):
        raise ValueError("A/B/C must use identical complete photo inputs and reference manifest")
    change_allowed={"index.npz","points.npz","local.ivf"}
    for key,value in a["assets"].items():
        if key not in change_allowed and b["assets"].get(key)!=value:
            raise ValueError(f"baseline asset changed in B: {key}")
    added=set(b["assets"])-set(a["assets"])
    if not added or any(not key.startswith("cards/") or not key.endswith(".jpg") for key in added):
        raise ValueError("expansion has to add real jpg card assets only")
    return sorted(added)


def summarize(reports, out, commit, asset_additions):
    rows={}
    versions={}
    case_sets=[{r["id"] for r in v["results"]} for v in reports.values()]
    if any(s!=case_sets[0] for s in case_sets):
        raise ValueError("variants evaluated different row IDs")
    for v,data in reports.items():
        modes={}
        for mode in ("photo","digital","unknown","all"):
            detail=[r for r in data["results"] if mode=="all" or r.get("mode","unknown")==mode]
            modes[mode]=score({"results":detail})
            for r in detail:
                if mode=="all":
                    rows.setdefault(r["id"],{})[v]=r
        versions[v]={"by_media":modes,"measurements":data["measurements"]}
    write(out/"abc.json",{"engine":commit,"added":asset_additions,"versions":versions})
    with (out/"abc-per-code.csv").open("w",newline="") as file:
        w=csv.writer(file,lineterminator="\n")
        w.writerow(["case","split","photo","code","expected","A","B","C","A_status","B_status","C_status"])
        for case, versions in rows.items():
            a,b,c=(versions[x] for x in "ABC")
            want=next((x.get("expected") for x in (a,b,c) if x.get("expected") is not None),{})
            codes=set(want)
            for x in (a,b,c):
                codes.update(x.get("detected",{}))
            for code in sorted(codes):
                w.writerow([case,a["split"],a["image"],code,want.get(code,0),
                            *(x["detected"].get(code,0) if x["status"]=="scanned" else "" for x in (a,b,c)),
                            *(x["status"] for x in (a,b,c))])
    with (out/"abc-summary.csv").open("w",newline="") as file:
        w=csv.writer(file,lineterminator="\n")
        w.writerow(["variant","media","split","submitted","scanned","exact","omissions","extra_codes","wrong_quantity"])
        for v,data in reports.items():
            for mode in ("all","photo","digital"):
                selected=[r for r in data["results"] if mode=="all" or r.get("mode")==mode]
                buckets=score({"results":selected})
                for k, s in list(buckets.items())+[("all",{
                    "submitted":sum(s["submitted"] for s in buckets.values()),
                    "exact":sum(s["exact"] for s in buckets.values()),
                    "status":{"scanned":sum(s["status"].get("scanned",0) for s in buckets.values())},
                    "error_categories":{key:sum(s["error_categories"].get(key,0) for s in buckets.values()) for key in ("missing_code","extra_code","wrong_quantity")}
                })]:
                    if not s["submitted"]:continue
                    w.writerow([v,mode,k,s["submitted"],s["status"].get("scanned",0),s["exact"],
                                *(s["error_categories"].get(e,0) for e in ("missing_code","extra_code","wrong_quantity"))])


def run(a):
    al=read(a.a_lock)
    bl=read(a.b_lock) if a.start_at=="B" else None
    added=validate_locks(al,bl) if bl is not None else []
    verify_inputs(al,a.manifest,a.a_cache,a.photos)
    if bl is not None: verify_inputs(bl,a.manifest,a.b_cache,a.photos)
    engine=rev(a.repo)
    if not engine: raise ValueError("clean committed engine checkout required")
    a.out.mkdir(parents=True,exist_ok=True)
    env={k:v for k,v in os.environ.items() if not k.startswith("DECKLENS_")}
    env.update(OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1",PYTHONHASHSEED="0",DECKLENS_COUNT_V2="off")
    bench=Path(__file__).resolve().parents[1]/"recognition-v2/bench.py"
    if a.start_at=="B":
        prior=read(a.out/"A.json")
        if prior["lock"]!=al or read(a.out/"A-receipt.json")!=dict(engine=engine,trace=bool(a.trace),flags={}):
            raise ValueError("cached A does not match this matrix")
    def evaluate(v):
        cache,lock,lockpath=(a.a_cache,al,a.a_lock) if v=="A" else (a.b_cache,bl,a.b_lock)
        flags=PRINT_FLAGS if v=="C" else {}
        cmd=[sys.executable,str(bench),"_worker",*map(str,(a.repo,cache,a.photos,a.manifest,lockpath,"all",a.out/(v+".json")))]
        if a.trace:cmd.append("--trace")
        subprocess.run(cmd,env=env|flags,timeout=5400,check=True)
        verify_inputs(lock,a.manifest,cache,a.photos)
        write(a.out/(v+"-receipt.json"),dict(engine=engine,trace=bool(a.trace),flags=flags))
    if a.start_at=="B" and not a.sequential:
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(evaluate,("B","C")))
    else:
        for v in ("B","C") if a.start_at=="B" else ("A",):
            evaluate(v)
    if a.start_at=="B":
        reports={v:read(a.out/(v+".json")) for v in "ABC"}
        if len({(d["opencv"],d["numpy"]) for d in reports.values()})!=1: raise ValueError("dependency drift")
        summarize(reports,a.out,engine,added)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("repo","a-cache","b-cache","a-lock","b-lock","manifest","photos","out"):
        p.add_argument("--"+n,type=lambda s:Path(s).resolve(),required=(n not in ("b-cache","b-lock")))
    p.add_argument("--trace",action="store_true")
    p.add_argument("--sequential",action="store_true",help="Run B and C without overlap; recommended for limited RAM")
    p.add_argument("--start-at",choices=("A","B"),default="A")
    a=p.parse_args()
    run(a)
