"""Score V4, V5 corrected and V5.1 with paired absolute per-code errors."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
import statistics
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"recognition-v5"))
from compare_catalog import compare_inputs, failure, percentile

HISTORICAL_MANIFEST_SHA256 = "4294e7c60f7900458fa911766e137d7dc021c1499b60484d238ad7bb8604a848"


def read(path):
    return json.loads(path.read_bytes())


def submit(run,base):
    fields=("manifest_sha256","images","missing_images")
    if any(run["lock"][f]!=base["lock"][f] for f in fields):
        raise ValueError("Noncatalog lock differs")
    if any(run[k]!=base[k] for k in ("opencv","numpy")):
        raise ValueError("Evaluation libraries differ")
    r={x["id"]:x for x in run["results"]}
    if list(r)!=[x["id"] for x in base["results"]] or len(r)!=len(run["results"]):
        raise ValueError("Case membership/order differs or duplicate case IDs")
    for x in base["results"]:
        other=r[x["id"]]
        if any(other[k]!=x[k] for k in ("expected","image","split")):
            raise ValueError("Photo, label or split mismatch")
    return r


def score(base, corrected, candidate, published_changes, additions, *, sidecar=None):
    if len(base["results"])!=34 or Counter(x["split"] for x in base["results"])!={"development":31,"validation":1,"test":2}:
        raise ValueError("Expected historical frozen 34 (31/1/2), no new holdouts")
    if len(additions)!=4 or len(set(additions))!=4:
        raise ValueError("Exactly four distinct catalog additions required")
    compare_inputs(base,corrected,additions)
    if sidecar is None:
        compare_inputs(base,candidate,additions)
    elif candidate["lock"]!=base["lock"]:
        raise ValueError("A sidecar candidate must use the unchanged V4 cache")
    groups={"v4":submit(base,base),"v5_corrected":submit(corrected,base),"candidate":submit(candidate,base)}
    for arm in groups.values():
        if any(r["status"]!="scanned" for r in arm.values()):
            raise ValueError("Scan failure prevents a comparable gate")
    aliases={key:f"case-{i:02}" for i,key in enumerate(groups["v4"],1)}
    affected={x["case"] for x in published_changes}
    recovered={(x["case"],x["code"]) for x in published_changes if x["baseline_result"]=="missing" and x["candidate_result"]=="correct"}
    if len(affected)!=7 or len(recovered)!=4:
        raise ValueError("Expected seven changed cases and four complete recoveries")
    rows=[]; per_deck=[]
    for key, alias in aliases.items():
        first=groups["v4"][key]; truth=first["expected"]; split=first["split"]
        decks={a:d[key]["detected"] for a,d in groups.items()}
        rec={"case":alias,"split":split,"changed_subset":alias in affected}
        for arm, deck in decks.items():
            f=Counter(failure(truth.get(k,0),deck.get(k,0)) for k in truth.keys()|deck.keys())
            rec.update({f"{arm}_{c}":f[c] for c in ("quantity","missing","extra")})
            rec.update({f"{arm}_mode":groups[arm][key].get("mode"), f"{arm}_exact":int(deck==truth),
                        f"{arm}_abs_error":sum(abs(deck.get(k,0)-truth.get(k,0)) for k in truth.keys()|deck.keys())})
        per_deck.append(rec)
        for code in sorted(set(truth).union(*(d.keys() for d in decks.values()))):
            e=truth.get(code,0); counts={arm:deck.get(code,0) for arm,deck in decks.items()}
            if len(set(counts.values())|{e})==1:
                continue
            row=dict(case=alias,split=split,changed_subset=alias in affected,code=code,expected=e,**counts)
            row.update({f"{arm}_abs_error":abs(q-e) for arm,q in counts.items()})
            row["required_recovery"]=(alias,code) in recovered
            rows.append(row)
    projected={(r["case"],r["code"],r["expected"],r["v4"],r["v5_corrected"]) for r in rows if r["v4"]!=r["v5_corrected"]}
    past={(r["case"],r["code"],int(r["expected"]),int(r["baseline"]),int(r["candidate"])) for r in published_changes}
    if projected!=past:
        raise ValueError("V4 versus V5 corrected does not reproduce the published deltas")
    def totals(decks,fields):
        return {arm:{f:sum(x[f"{arm}_{f}"] for x in decks) for f in fields} for arm in groups}
    fields=("exact","quantity","missing","extra","abs_error")
    all_totals=totals(per_deck,fields)
    bad=[r for r in rows if r["candidate_abs_error"]>r["v4_abs_error"]]
    lost=[r for r in rows if r["required_recovery"] and r["candidate_abs_error"]]
    decisions=dict(exact_21=all_totals["candidate"]["exact"]>=21,zero_code_regressions=not bad,retains_four_recoveries=not lost)
    effect_lost=[dict(case=r["case"],code=r["code"],v4=r["v4"],v5_corrected=r["v5_corrected"],candidate=r["candidate"],expected=r["expected"])
                 for r in rows if r["v5_corrected_abs_error"]<r["v4_abs_error"] and r["candidate_abs_error"]>r["v5_corrected_abs_error"]]
    summary=dict(scope="historical 34 only; seven changed cases inspected first; no promotion or holdout open",
                 all=all_totals,changed_seven=totals([x for x in per_deck if x["changed_subset"]],fields),
                 code_regressions=len(bad),lost_required_recoveries=len(lost),benefits_lost=effect_lost,
                 gates=decisions,eligible_to_propose_independent_evaluation=all(decisions.values()))
    split_totals={s:totals([x for x in per_deck if x["split"]==s],fields) for s in ("development","validation","test")}
    summary["splits"]=split_totals
    summary["exact_flips_against_v4"]={
        arm:dict(gained=sum(not r["v4_exact"] and r[f"{arm}_exact"] for r in per_deck),
                 lost=sum(r["v4_exact"] and not r[f"{arm}_exact"] for r in per_deck))
        for arm in ("v5_corrected","candidate")}
    return summary,per_deck,rows


def timing(runs):
    values={}
    for arm,run in runs.items():
        times=[r["seconds"] for r in run["results"]]
        values[arm]={"median_seconds":statistics.median(times),"p95_seconds":percentile(times,.95),
                     "rss_kib":run["measurements"]["process_peak_rss_kib"]}
    return values


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("base","corrected","candidate","changes","out"):
        p.add_argument("--"+key,type=Path,required=True)
    p.add_argument("--addition",action="append",required=True)
    p.add_argument("--candidate-sidecar",type=Path)
    p.add_argument("--candidate-sidecar-sha256")
    p.add_argument("--performance-receipt",type=Path,
                   help="Optional fresh serial no-competitor full-trace receipt; otherwise no comparable runtime claim")
    a=p.parse_args()
    paths={k:getattr(a,k) for k in ("base","corrected","candidate")}
    runs={k:read(v) for k,v in paths.items()}
    if runs["base"]["lock"]["manifest_sha256"]!=HISTORICAL_MANIFEST_SHA256:
        raise ValueError("This runner accepts only the existing 34, never a new holdout manifest")
    digests={k:hashlib.sha256(v.read_bytes()).hexdigest() for k,v in paths.items()}
    with a.changes.open(newline="") as src:
        changes=list(csv.DictReader(src))
    sidecar=None
    if a.candidate_sidecar:
        sidecar=hashlib.sha256(a.candidate_sidecar.read_bytes()).hexdigest()
        if sidecar!=a.candidate_sidecar_sha256:
            raise ValueError("Sidecar digest mismatch")
    summary,decks,codes=score(*runs.values(),changes,a.addition,sidecar=sidecar)
    summary["candidate_sidecar_sha256"]=sidecar
    summary.update(trace_sha256=digests,manifest_sha256=runs["base"]["lock"]["manifest_sha256"],
                   catalog_lock_sha256={k:hashlib.sha256(json.dumps(run["lock"],sort_keys=True).encode()).hexdigest()
                                         for k,run in runs.items()},performance_status="not evaluated comparably")
    if a.performance_receipt:
        receipt=read(a.performance_receipt)
        if receipt.get("trace_sha256")!=digests or receipt.get("serialized") is not True or receipt.get("no_competing_scans") is not True:
            raise ValueError("Performance receipt does not attest matching serialized noncompeting traces")
        if receipt.get("candidate_sidecar_sha256")!=sidecar:
            raise ValueError("Receipt candidate sidecar mismatch")
        summary.update(performance_status="operator-attested serial/no competing scanner",performance=timing(runs),
                       performance_receipt=receipt)
    a.out.mkdir(mode=0o700,parents=True,exist_ok=False)
    (a.out/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
    for name,rows in (("matrix.csv",decks),("code-counts.csv",codes)):
        with (a.out/name).open("w",newline="") as f:
            w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)


if __name__=="__main__":
    main()
