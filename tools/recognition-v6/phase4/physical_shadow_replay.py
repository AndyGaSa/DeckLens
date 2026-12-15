"""Experimental counterfactual only: keep legacy counts on horizontal downgrades."""
import argparse
from collections import Counter
import csv
import functools
import hashlib
import importlib.util
import json
from pathlib import Path
import sys


def keep_before_downgrade(fn):
    @functools.wraps(fn)
    def wrapped(im, result, cards):
        prior = [(item, {k: item[k] for k in ("qty","review","reason") if k in item})
                 for item in result["items"]]
        outcome = fn(im,result,cards)
        for item, before in prior:
            if "qty" in before and item["qty"] < before["qty"]:
                for k in ("qty","review","reason"):
                    if k in before:
                        item[k]=before[k]
                    else:
                        item.pop(k,None)
        return outcome
    return wrapped


def run(args):
    verify_sha = "4294e7c60f7900458fa911766e137d7dc021c1499b60484d238ad7bb8604a848"
    if hashlib.sha256(args.manifest.read_bytes()).hexdigest()!=verify_sha:
        raise ValueError("Only frozen pre-V6 historical cohort permitted")
    base=json.loads(args.baseline.read_bytes())
    wanted={x["id"]:x for x in base["results"] if x["split"]=="development" and x.get("mode")=="photo"}
    if not wanted or base["lock"]["manifest_sha256"]!=verify_sha:
        raise ValueError("Expected physical development trace")
    sys.path.insert(0,str(args.repo))
    import vision
    vision.verify_horizontal_counts=keep_before_downgrade(vision.verify_horizontal_counts)
    runner_path=args.repo/"tools/recognition-v2/bench.py"
    spec=importlib.util.spec_from_file_location("frozen_bench_v6_physical",runner_path)
    bench=importlib.util.module_from_spec(spec);spec.loader.exec_module(bench)
    check=bench.validate_manifest

    def filter_cases(*a,**k):
        return [r for r in check(*a,**k) if r["split"]=="development" and r["id"] in wanted]

    args.out.mkdir(exist_ok=False)
    bench.validate_manifest=filter_cases
    raw=args.out/"candidate.private.json"
    bench.worker(args.repo,args.cache,args.photos,args.manifest,json.loads(args.lock.read_bytes()),
                 "all",raw,trace=False)
    after=json.loads(raw.read_bytes())
    if set(wanted)!={r["id"] for r in after["results"]}:
        raise ValueError("Changed case set")
    changes=[]; totals={name:Counter() for name in ("base","counterfactual")}
    alias={r["id"]:f"case-{i:02}" for i,r in enumerate(base["results"],1)}
    for c in after["results"]:
        b=wanted[c["id"]]
        if c["status"]!="scanned" or b["status"]!="scanned":
            raise ValueError("Scan failure in candidate cohort")
        if c["expected"]!=b["expected"]:
            raise ValueError("Changed references")
        gold=b["expected"]
        bq,cq=b["detected"],c["detected"]
        for name,x in (("base",bq),("counterfactual",cq)):
            m=totals[name];m["exact"]+=x==gold
            for k in gold.keys()|x.keys():
                q,e=x.get(k,0),gold.get(k,0)
                if q==e:continue
                m["absolute"]+=abs(q-e)
                m["quantity" if q and e else "missing" if not q else "extra"]+=1
        for k in bq.keys()|cq.keys():
            e=gold.get(k,0); before=bq.get(k,0); cand=cq.get(k,0)
            if before!=cand:
                changes.append(dict(case=alias[c["id"]],code=k,expected=e,base=before,candidate=cand,
                                    absolute_difference=abs(cand-e)-abs(before-e)))
    summary=dict(scope="development physical only; do not activate or tune on validation/test",
        cases=len(wanted), totals={k:dict(v) for k,v in totals.items()},
        regressions=sum(r["absolute_difference"]>0 for r in changes), improvements=sum(r["absolute_difference"]<0 for r in changes),
        counts_changed=len(changes), validation_or_blind_used=0,
        raw_trace_sha256=hashlib.sha256(raw.read_bytes()).hexdigest(),
        rss_kib=after["measurements"]["process_peak_rss_kib"])
    (args.out/"summary.json").write_text(json.dumps(summary,indent=2)+"\n")
    with (args.out/"changes.csv").open("w",newline="") as f:
        if changes:
            wr=csv.DictWriter(f,fieldnames=changes[0],lineterminator="\n");wr.writeheader();wr.writerows(changes)
    print(json.dumps(summary,indent=2))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("baseline","repo","cache","photos","manifest","lock","out"):
        p.add_argument("--"+n,type=lambda x:Path(x).resolve(),required=True)
    run(p.parse_args())
