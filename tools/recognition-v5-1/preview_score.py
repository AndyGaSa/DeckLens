"""Summarize exactly the seven formerly changed decks; never score unopened cases."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path

from gate import HISTORICAL_MANIFEST_SHA256, failure, submit


def summary(base, corrected, candidate, published):
    aliases=sorted({r["case"] for r in published})
    if len(aliases)!=7 or len(base["results"])!=7:
        raise ValueError("Expected seven-deck preview")
    if any(r["split"]!="development" for r in base["results"]):
        raise ValueError("Preview is development only")
    if base["lock"]["manifest_sha256"]!=HISTORICAL_MANIFEST_SHA256:
        raise ValueError("Preview must use the historical frozen manifest")
    arms={arm:submit(r,base) for arm,r in (("v4",base),("v5_corrected",corrected),("candidate",candidate))}
    totals={arm:Counter(exact=0,abs_error=0,missing=0,extra=0,quantity=0) for arm in arms}
    by_case={}
    for alias,key in zip(aliases,arms["v4"]):
        expected=arms["v4"][key]["expected"]; reports={}
        for arm, data in arms.items():
            r=data[key]
            if r["status"]!="scanned":
                raise ValueError("The preview failed to scan a case")
            counts=r["detected"]
            totals[arm]["exact"]+=counts==expected
            for code in expected.keys()|counts.keys():
                truth,detection=expected.get(code,0),counts.get(code,0)
                label=failure(truth,detection)
                if label!="correct":
                    totals[arm][label]+=1
                totals[arm]["abs_error"]+=abs(detection-truth)
                reports.setdefault(code,{"expected":truth})[arm]=detection
        for line in reports.values():
            for arm in arms:
                line.setdefault(arm,0)
        by_case[alias]={code:line for code,line in sorted(reports.items()) if any(v!=line["expected"] for v in line.values())}
    actual={(case,code,d["expected"],d["v4"],d["v5_corrected"]) for case,rows in by_case.items()
            for code,d in rows.items() if d["v4"]!=d["v5_corrected"]}
    known={(r["case"],r["code"],int(r["expected"]),int(r["baseline"]),int(r["candidate"])) for r in published}
    if known!=actual:
        raise ValueError("Fresh V4/V5 baseline mismatch: cannot attribute the candidate")
    return dict(scope="7 development-only; no promotion decision or comparable latency",
                totals={arm:dict(v) for arm,v in totals.items()},by_case=by_case)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("base","corrected","candidate","changes"):
        p.add_argument("--"+key,type=Path,required=True)
    a=p.parse_args()
    with a.changes.open(newline="") as src:
        changes=list(csv.DictReader(src))
    print(json.dumps(summary(*(json.loads(getattr(a,k).read_bytes()) for k in ("base","corrected","candidate")),changes),indent=2))
