"""Recount an inherited frozen V4 trace offline; optionally verify rerun parity."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from math import ceil
from pathlib import Path
from statistics import median


def recount(payload):
    rows = payload["results"]
    counts = defaultdict(Counter)
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("duplicate case IDs")
    for row in rows:
        wanted, actual = row["expected"], row["detected"]
        bucket = Counter(cases=1, exact=int(row["status"]=="scanned" and wanted==actual),
                         scan_errors=int(row["status"]!="scanned"),
                         omissions=len(wanted.keys()-actual.keys()),
                         extras=len(actual.keys()-wanted.keys()),
                         qty_errors=sum(wanted[k]!=actual[k] for k in wanted.keys()&actual.keys()))
        counts["all"].update(bucket)
        counts[row["split"]].update(bucket)
    timing = sorted(row["seconds"] for row in rows if row["status"]=="scanned")
    return {"by_split": {split: dict(metrics) for split,metrics in sorted(counts.items())},
            "median_seconds": median(timing) if timing else None,
            "p95_seconds_nearest_rank": timing[ceil(.95*len(timing))-1] if timing else None,
            "measurements": payload["measurements"],
            "opencv": payload["opencv"], "numpy": payload["numpy"]}


def compare(archive, rerun):
    if archive["lock"] != rerun["lock"]:
        raise ValueError("rerun does not use the inherited frozen inputs")
    def index(data):
        return {r["id"]:r for r in data["results"]}
    a,b=index(archive),index(rerun)
    if a.keys()!=b.keys():
        raise ValueError("rerun case coverage differs")
    inputs=("image","split","expected")
    outputs=("status","detected","mode","rotation")
    def same(k, columns):
        return all(a[k].get(x)==b[k].get(x) for x in columns)
    if not all(same(k,inputs) for k in a):
        raise ValueError("rerun case references differ")
    return dict(cases_compared=len(a), cases_with_changed_scan_output=sum(not same(k,outputs) for k in a))


def read(p):
    data = p.read_bytes()
    return json.loads(data),hashlib.sha256(data).hexdigest()


def published(k, matrix):
    if k["by_split"]["all"]["scan_errors"]:
        raise ValueError("archived trace contains scan errors")
    rows = [r for r in matrix if r["media"]=="all" and r["variant"]=="baseline"]
    if {r["split"] for r in rows}!=set(k["by_split"]):
        raise ValueError("published split coverage differs")
    for r in rows:
        counts=k["by_split"][r["split"]]
        for label in ("cases","exact","omissions","extras","qty_errors"):
            if counts[label]!=int(r[label]):
                raise ValueError(f"published metric mismatch: {r['split']} {label}")


def main():
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--archive",required=True,type=Path)
    cli.add_argument("--matrix",required=True,type=Path)
    cli.add_argument("--rerun",type=Path)
    a=cli.parse_args()
    original,h=read(a.archive)
    result={"scope":"Archived V4 Dot 34-deck full detector trace (not Oracle D or new sealed holdout)",
            "archive_trace_sha256":h, "frozen_manifest_sha256":original["lock"]["manifest_sha256"],
            "frozen_index_sha256":{k:v for k,v in original["lock"]["assets"].items() if "/" not in k},
            "frozen_images":len(original["lock"]["images"]), "archive":recount(original)}
    with a.matrix.open(newline="") as src:
        published(result["archive"],csv.DictReader(src))
    result["published_counts_match"]=True
    if a.rerun:
        rerun,h=read(a.rerun)
        result["fresh_rerun"]={**recount(rerun),**compare(original,rerun),"trace_sha256":h}
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
