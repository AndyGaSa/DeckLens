"""Publish anonymous paired outcomes; reject input/label drift."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import statistics

from evaluate_development import measure, read, sha, write


def compare(before,after):
    if any(before[k]!=after[k] for k in ("lock","opencv","numpy","diagnostics_enabled")):
        raise ValueError("Historical arms used different bytes or runtime")
    first=before["results"]; second=after["results"]
    if len(first)!=34 or len(second)!=34 or len({r["id"] for r in first})!=34:
        raise ValueError("Expected 34 primary paired cases")
    matrix=[];diffs=[];summary={};times={}
    for i,(base,test) in enumerate(zip(first,second),1):
        for k in ("id","image","split","expected"):
            if base.get(k)!=test.get(k):
                raise ValueError("Pair order, images, or labels changed")
        row={"alias":f"h{i:02d}","split":base["split"],"mode":base.get("mode","unknown")}
        for name,value in (("base",base),("candidate",test)):
            state=value["status"]
            row[name+"_status"]=state
            stat=dict(cases=1,failed=int(state!="scanned"))
            if state=="scanned":
                stat.update(measure(value["detected"],value["expected"]))
                times.setdefault(name,[]).append(value["seconds"])
            summary.setdefault(name,Counter()).update(stat)
            row.update({name+"_"+k:v for k,v in stat.items() if k!="cases"})
        a,b=base.get("detected",{}),test.get("detected",{})
        truth=base.get("expected",{})
        changes=sorted(k for k in a.keys()|b.keys() if a.get(k,0)!=b.get(k,0))
        for k in changes:
            old,new,want=a.get(k,0),b.get(k,0),truth.get(k,0)
            diffs.append(dict(alias=row["alias"],code=k,base=old,candidate=new,expected=want,
                              regress=int(abs(new-want)>abs(old-want))))
        row["changed_codes"]=len(changes)
        row["regressions"]=sum(r["regress"] for r in diffs if r["alias"]==row["alias"])
        matrix.append(row)
    summary=dict(arms={k:dict(v) for k,v in summary.items()},
        cases_changed=sum(r["changed_codes"]>0 for r in matrix),
        codes_regressed=sum(r["regress"] for r in diffs),
        statuses_changed=sum(r["base_status"]!=r["candidate_status"] for r in matrix),
        times={k:dict(median_s=statistics.median(v),p95_s=sorted(v)[(95*len(v)+99)//100-1])
               for k,v in times.items()},
        measurements={"base":before["measurements"],"candidate":after["measurements"]},
        versions={"opencv":before["opencv"],"numpy":before["numpy"]})
    return summary,matrix,diffs


def csv_out(path,rows,keys=None):
    if keys is None:
        keys=list(dict.fromkeys(k for r in rows for k in r))
    with path.open("x",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=keys,lineterminator="\n");writer.writeheader();writer.writerows(rows)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("base","candidate","out"):
        p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args()
    base,test=read(a.base),read(a.candidate)
    report,matrix,diffs=compare(base,test)
    a.out.mkdir(parents=True,exist_ok=False)
    write(a.out/"historical-34-summary.json",report|{
        "historical_manifest_sha256":base["lock"]["manifest_sha256"],
        "historical_asset_lock_semantic_sha256":__import__("hashlib").sha256(
             json.dumps(base["lock"],sort_keys=True,separators=(",",":")).encode()).hexdigest(),
        "raw_results_sha256":{"base":sha(a.base),"candidate":sha(a.candidate)}})
    csv_out(a.out/"historical-34-matrix.csv",matrix)
    csv_out(a.out/"historical-34-changes.csv",diffs,["alias","code","base","candidate","expected","regress"])
