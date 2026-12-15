"""One-time evaluation of the two frozen V6 reservations; never tune candidates."""
import argparse
import csv
import hashlib
import json
import os
import platform
from pathlib import Path
import statistics
import subprocess
import sys


SHAS={"v4":"dbbfe49342182d30c1cd1948d01bd0189be34fa4",
      "v51":"c698d666f0192ebdd1e7b3b35bcab2b2a8d77db4"}
SEALED_SHA="b9ea568758af35c82254316f045eac0a4080d3e1dd7e80f3519dceb09a54989c"
PHOTO_SHA=["a479eb1167fe57192cbcfc38b66c179c41e2e99b24b33f4fd81a420e20be6e17",
           "03f6a4c0882d5dc4ca56e0fd97432b3993403f3dbb2ddbcb4a3e560fa5acd10c"]
VISIBILITY=["Digital: full capture; registered quantities judged as visible.",
            "Physical: strong glare, prizes and opaque piles; only registered-list agreement, not visual count accuracy."]


def read(p):
    return json.loads(p.read_bytes())


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def emit(sealed, work, out):
    out.mkdir(mode=0o700,parents=True,exist_ok=False)
    if sha(sealed)!=SEALED_SHA:
        raise ValueError("Registered reference differs from sealed artifact")
    frozen=read(sealed)
    runs={label:read(work/(label+"-trace.json")) for label in SHAS}
    matrix=[]; codes=[]
    for arm,run in runs.items():
        lock=run["lock"]
        assert len(run["results"])==2 and sorted(lock["images"].values())==sorted(PHOTO_SHA)
        for i,row in enumerate(run["results"]):
            e,d=row["expected"],row["detected"]
            assert e==frozen[i]["expected"] and lock["images"][row["image"]]==PHOTO_SHA[i]
            assert row["id"]==f"reserve-{i+1}" and row["status"]=="scanned"
            errors={"missing":0,"extra":0,"wrong_qty":0,"abs_error":0}
            for code in sorted(e.keys()|d.keys()):
                n,q=e.get(code,0),d.get(code,0)
                bad=("correct" if n==q else "missing" if not q else "extra" if not n else "wrong_qty")
                if bad!="correct":
                    errors[bad]+=1
                errors["abs_error"]+=abs(n-q)
                codes.append(dict(case=row["id"],arm=arm,code=code,registered=n,detected=q,error=bad))
            matrix.append(dict(case=row["id"],arm=arm,media=frozen[i]["domain"],scanner_mode=row["mode"],
                               photo_sha256=PHOTO_SHA[i],exact=int(e==d),expected_cards=sum(e.values()),
                               detected_cards=sum(d.values()),seconds=row["seconds"],**errors))
    receipt=dict(scope="two prior reservations, one authorized frozen evaluation; no selection or tuning",
                 sealed_file_sha256=sha(sealed),platform=platform.machine(),python=platform.python_version(),run_flags={"v4":{},"v51":{"DECKLENS_STABLE_SPAN_RETRY_V51":"1"}},
                 comparability="Serial two-core affinity, diagnostics off; 4 GB not hard-enforced; n=2 timings illustrative.",
                 transparency={"physical":"registered-list agreement only; opaque/glare/prize photo",
                               "digital":"registered list and complete digital capture"},
                 matrix=matrix, arms={})
    for arm,run in runs.items():
        summaries=[x for x in matrix if x["arm"]==arm]
        receipt["arms"][arm]=dict(
            commit=SHAS[arm],trace_sha256=sha(work/(arm+"-trace.json")),
            lock_sha256=sha(work/(arm+"-lock.json")),
            catalog_sha256=run["lock"]["assets"]["catalog.json"],
            model_sha256=run["lock"]["assets"]["model.onnx"],
            index_sha256={k:run["lock"]["assets"][k] for k in ("index.npz","points.npz","local.ivf")},
            opencv=run["opencv"],numpy=run["numpy"],
            exact=sum(x["exact"] for x in summaries),
            median_seconds=statistics.median(x["seconds"] for x in summaries),
            max_seconds=max(x["seconds"] for x in summaries),
            peak_rss_kib=run["measurements"]["process_peak_rss_kib"])
    (out/"summary.json").write_text(json.dumps(receipt,indent=2)+"\n")
    for name,rows in (("matrix.csv",matrix),("per-code.csv",codes)):
        with (out/name).open("w",newline="") as f:
            w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)


def run(a):
    if sha(a.sealed)!=SEALED_SHA:
        raise ValueError("Registered reference differs from sealed artifact")
    rows=read(a.sealed)
    assert len(rows)==2
    private=a.private
    private.mkdir(mode=0o700,parents=True,exist_ok=False)
    manifest=private/"manifest.json"
    frozen=[]
    for i,x in enumerate(rows):
        if not x["no_train"] or x.get("scored") or sum(x["expected"].values())!=51:
            raise ValueError("Not a sealed 50+leader reservation")
        if Path(x["image"]).parts!=(x["image"],) or sha(a.photos/x["image"])!=PHOTO_SHA[i] or x["image_sha256"]!=PHOTO_SHA[i]:
            raise ValueError("Original reserved photo SHA failed")
        frozen.append(dict(id=f"reserve-{i+1}",url=x["public_post"],image=x["image"],split="test",
                           exposed=False,licence="public-post-reference",player=x["player_group"],expected=x["expected"]))
    manifest.write_text(json.dumps(frozen,indent=2))
    cores=sorted(os.sched_getaffinity(0))[:2]
    for arm,commit in SHAS.items():
        repo=getattr(a,arm+"_repo");cache=getattr(a,arm+"_cache")
        if subprocess.check_output(["git","rev-parse","HEAD"],cwd=repo,text=True).strip()!=commit:
            raise ValueError("Use exact pinned experimental code")
        if subprocess.check_output(["git","status","--porcelain"],cwd=repo,text=True).strip():
            raise ValueError("Use clean experimental checkouts")
        env={k:os.environ[k] for k in ("HOME","PATH") if k in os.environ}
        env.update(DECKLENS_STABLE_SPAN_RETRY_V51="1" if arm=="v51" else "0",
                   OPENBLAS_NUM_THREADS="1",OMP_THREAD_LIMIT="1",MKL_NUM_THREADS="1",
                   PYTHONHASHSEED="0",PYTHONDONTWRITEBYTECODE="1")
        lock=private/(arm+"-lock.json")
        cmd=[sys.executable,"tools/recognition-v2/bench.py"]
        subprocess.run(cmd+["freeze","--cache",str(cache),"--photos",str(a.photos),"--manifest",str(manifest),
                            "--lock",str(lock)],cwd=repo,env=env,check=True)
        reference=read(getattr(a,arm+"_reference"))
        expected_assets=reference.get("lock",reference)["assets"]
        if read(lock)["assets"]!=expected_assets:
            raise ValueError("Index/model/catalog/art differs from the frozen baseline assets")
        output=private/(arm+"-trace.json")
        subprocess.run(["taskset","-c",",".join(map(str,cores)),*cmd,"_worker",str(repo),str(cache),str(a.photos),
                        str(manifest),str(lock),"test",str(output)],cwd=repo,env=env,check=True)
    emit(a.sealed,private,a.out)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--score-existing", action="store_true")
    for n in ("sealed","private","out","photos","v4-repo","v51-repo","v4-cache","v51-cache","v4-reference","v51-reference"):
        p.add_argument("--"+n,type=lambda x:Path(x).resolve(),required=n in ("sealed","private","out"))
    a=p.parse_args()
    if a.score_existing:
        emit(a.sealed,a.private,a.out)
    else:
        if not all(getattr(a,n) for n in ("photos","v4_repo","v51_repo","v4_cache","v51_cache","v4_reference","v51_reference")):
            p.error("Full reproduction requires photos, both checkout/cache/archive references")
        run(a)
