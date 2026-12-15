"""Score completed private inference without publishing development truth lists."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import statistics


def compare(before,after,expected):
    a=b=0
    better=worse=0
    for code in before.keys()|after.keys()|expected.keys():
        w=expected.get(code,0)
        e0=abs(before.get(code,0)-w);e1=abs(after.get(code,0)-w)
        a+=e0;b+=e1
        better+=e1<e0;worse+=e1>e0
    return dict(base_exact=int(before==expected),shadow_exact=int(after==expected),base_abs=a,shadow_abs=b,
                code_improvements=better,code_regressions=worse,
                base_omissions=len(expected.keys()-before.keys()),
                shadow_omissions=len(expected.keys()-after.keys()),
                base_extras=len(before.keys()-expected.keys()),shadow_extras=len(after.keys()-expected.keys()))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("inference","truth","archived","out"):
        p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args()
    inference_raw=a.inference.read_bytes();truth_raw=a.truth.read_bytes()
    inference=json.loads(inference_raw);truth=json.loads(truth_raw)
    archived={r["alias"]:r for r in json.loads(a.archived.read_bytes())["results"]}
    scores=[]; changes=[]; decisions=Counter()
    for r in inference["rows"]:
        row_id=r["case"];before=r["base"];known=archived[row_id]
        if "development" not in known["slice"] or before!=known["counts"]:
            raise ValueError(f"{row_id}: current baseline does not replay known dev result")
        desired=truth[row_id]["expected"]
        hypothetic=dict(before)
        for proposal in r["proposals"]:
            code=proposal["id"]
            if code in hypothetic:raise ValueError("Unexpected change to existing card")
            want=desired.get(code,0);got=proposal["qty"]
            hypothetic[code]=got
            changes.append(dict(case=row_id,code=code,expected=want,base=0,hypothetic=got,
                                inliers=proposal["inliers"],runner_up=proposal["runner_up"],slot=proposal["slot"],
                                effect=("corrected" if want==got else "closer" if abs(want-got)<want else
                                        "worsened" if abs(want-got)>want else "equal_error")))
        decisions.update(x["reason"] for x in r["decisions"])
        score=compare(before,hypothetic,desired)
        scores.append(dict(case=row_id,photo_sha256=r["photo_sha256"],mode=r["mode"],state=r["state"],
                           rois=r["rois_tested"],shadow_ms=r["ms"],**score))
    totals={key:sum(r[key] for r in scores) for key in ("base_exact","shadow_exact","base_abs","shadow_abs",
         "code_improvements","code_regressions","base_omissions","shadow_omissions","base_extras","shadow_extras")}
    report={k:v for k,v in inference.items() if k!="rows"}
    report.update(scope="selected authorized historical/known physical development only; no configured holdouts",
                  cases=len(scores),totals=totals,decision_reasons=dict(decisions),
                  inference_sha256=hashlib.sha256(inference_raw).hexdigest(),
                  truth_inventory_sha256=hashlib.sha256(truth_raw).hexdigest(),
                  incremental_median_ms=statistics.median(r["shadow_ms"] for r in scores),
                  incremental_max_ms=max(r["shadow_ms"] for r in scores))
    a.out.mkdir(mode=0o700,parents=True,exist_ok=False)
    (a.out/"summary.json").write_text(json.dumps(report,indent=2)+"\n")
    for filename, rows, columns in (
        ("matrix.csv",scores,list(scores[0])),
        ("hypothetical-changes.csv",changes,["case","code","expected","base","hypothetic","inliers","runner_up","slot","effect"])):
        with (a.out/filename).open("w",newline="") as f:
            w=csv.DictWriter(f,fieldnames=columns);w.writeheader();w.writerows(rows)
    print(json.dumps(report,indent=2))


if __name__=="__main__":
    main()
