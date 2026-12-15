"""Show exact additions, omissions and byte changes across two frozen labs."""
import argparse
import json
from pathlib import Path


def compare(mine, other):
    report={}
    for section in ("assets","images"):
        a,b=mine[section],other[section]
        report[section]={
            "only_here": sorted(a.keys()-b.keys()),
            "only_there": sorted(b.keys()-a.keys()),
            "different_sha256": {k: {"here":a[k], "there":b[k]} for k in sorted(a.keys()&b.keys()) if a[k]!=b[k]},
            "identical":sum(a[k]==b[k] for k in a.keys()&b.keys()),
        }
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("here",type=Path)
    p.add_argument("there",type=Path)
    a=p.parse_args()
    print(json.dumps(compare(json.loads(a.here.read_text()),json.loads(a.there.read_text())),indent=2))
