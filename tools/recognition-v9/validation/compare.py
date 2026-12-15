"""Score V9 actual candidate against the executable digital-only arm."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import statistics


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def metrics(got,want):
    if got is None:
        return dict(cases=1,exact=0,scanner_errors=1,missing=0,extra=0,qty=0,abs_error=0)
    return dict(cases=1,exact=int(got==want),scanner_errors=0,
                missing=len(want.keys()-got.keys()),extra=len(got.keys()-want.keys()),
                qty=sum(got[k]!=want[k] for k in got.keys()&want.keys()),
                abs_error=sum(abs(got.get(k,0)-want.get(k,0)) for k in got.keys()|want.keys()))


def index(r):
    cases={row["alias"]:row for row in r["results"]}
    if len(cases)!=53 or len(r["results"])!=53:
        raise ValueError("Expected the same 53 committed V8 cases")
    return cases


def compare(digital, full, truth):
    for k in ("manifest_sha256","index_lock_sha256","opencv","numpy","cpu_affinity"):
        if digital[k]!=full[k]:
            raise ValueError(f"Different arm input: {k}")
    x,y=index(digital),index(full)
    if x.keys()!=y.keys() or x.keys()!=truth.keys():
        raise ValueError("Arm coverage or reference drift")
    mismatches=[]
    exact_losses=0
    code_regressions=0
    by_slice={}
    matrix=[]
    for alias,a in x.items():
        b=y[alias]
        before=a.get("counts"); after=b.get("counts"); gold=truth[alias]["expected"]
        if a["slice"]!=b["slice"]:
            raise ValueError("Case split mismatch")
        m=metrics(before,gold); n=metrics(after,gold)
        exact_losses+=int(m["exact"]>n["exact"])
        for arm,v in (("digital_only",m),("combined",n)):
            by_slice.setdefault("all",{}).setdefault(arm,Counter()).update(v)
            by_slice.setdefault(a["slice"],{}).setdefault(arm,Counter()).update(v)
            matrix.append(dict(alias=alias,slice=a["slice"],arm=arm,**v))
        if before is None or after is None:
            continue
        for code in sorted(before.keys()|after.keys()):
            p,c,t=before.get(code,0),after.get(code,0),gold.get(code,0)
            if p==c:
                continue
            reg=abs(c-t)>abs(p-t)
            mismatches.append(dict(alias=alias,code=code,digital_only=p,combined=c,expected=t,regression=int(reg)))
            code_regressions+=reg
    passed=(exact_losses==0 and code_regressions==0 and by_slice["all"]["combined"]["exact"]>=43
            and by_slice["all"]["combined"]["scanner_errors"]==0)
    return dict(arms=by_slice,exact_losses=exact_losses,individual_code_regressions=code_regressions,
                min_exact_required=43,ambitious_exact_required=45,passes_minimum=passed,
                passes_ambition=passed and by_slice["all"]["combined"]["exact"]>=45),matrix,mismatches


def output_csv(path,fields,rows):
    with path.open("x",newline="") as f:
        w=csv.DictWriter(f,fieldnames=fields,lineterminator="\n");w.writeheader();w.writerows(rows)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("digital","combined","truth","out"):p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args()
    x,y,want=read(a.digital),read(a.combined),read(a.truth)
    tally, rows, changes=compare(x,y,want)
    receipt={}
    for role,arm in (("digital_only",x),("combined",y)):
        t=sorted(r["seconds"] for r in arm["results"])
        m={k:v for k,v in arm.items() if k!="results"}
        receipt[role]=m | {"median_s":round(statistics.median(t),3),"p95_nearest_rank_s":round(t[(len(t)*95+99)//100-1],3)}
    a.out.mkdir(exist_ok=False,parents=True)
    with (a.out/"summary.json").open("x") as f:
        json.dump(tally|dict(receipts=receipt,truth_commitment=digest(a.truth),
               prediction_commitments={"digital_only":digest(a.digital),"combined":digest(a.combined)},
               reserved44_scanned=False,timing_caveat="Separate process batches can share the cloud host; this is not ARM64 production."),f,indent=2)
        f.write("\n")
    output_csv(a.out/"matrix.csv",list(rows[0]),rows)
    output_csv(a.out/"changes.csv",["alias","code","digital_only","combined","expected","regression"],changes)
