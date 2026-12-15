"""Summarize a paired public benchmark and offline quantity shadow predictions."""
import argparse
from collections import Counter, defaultdict
import csv
import json
import math
from pathlib import Path


def load(path):
    return json.loads(path.read_text())


def errors(expected, seen):
    for code in sorted(expected.keys() | seen.keys()):
        a, b = expected.get(code,0), seen.get(code,0)
        if a != b:
            yield code, a, b, ("omission" if b == 0 else "false_positive" if a == 0 else "quantity")


def add(stats, model, dims, r, seen):
    changes = list(errors(r.get("expected", {}), seen))
    for group in dims:
        rec = stats[model, group]
        rec["decks"] += 1
        if r["status"] != "scanned":
            rec["unscanned"] += 1
            continue
        rec["exact"] += not changes
        rec["errors"] += len(changes)
        for _, _, _, kind in changes:
            rec[kind] += 1
    return changes


def write_csv(out, name, rows, fields):
    with (out / name).open("w", newline="") as file:
        w = csv.DictWriter(file, fieldnames=fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def run(before, after, manifest, out, weight_config=None):
    out.mkdir(parents=True, exist_ok=True)
    by_id={r["id"]:r for r in manifest}
    stats=defaultdict(Counter)
    predictions=defaultdict(list)
    fields=("variant","id","split","media","code","expected","detected","error","image","rotation","regions")
    differences=[]
    confidence=[]
    calls=("linear","cnn","fusion")
    for mode, doc in (("743fffe",before),("print",after)):
        for r in doc["results"]:
            meta=by_id[r["id"]]
            media=r.get("mode","unknown")
            dims=("all",r["split"],media,f'{r["split"]}/{media}')
            actual=r.get("detected",{})
            outputs={mode:actual}
            if mode=="print":
                outputs.update({f"{name}_shadow_proxy":dict(actual) for name in calls})
                for c in r.get("per_code",[]):
                    for region in c["regions"]:
                        q=region.get("quantityV2")
                        if not q or region.get("excluded"):
                            continue
                        truth, legacy=c["expected_quantity"],c["detected_quantity"]
                        prob=q["algorithm_probabilities"] | {"fusion":q["probabilities"]}
                        for name in calls:
                            p=prob[name]
                            ranked=sorted(p,reverse=True)
                            model_qty=p.index(ranked[0])+1
                            if weight_config is not None:
                                ok=(ranked[0]>=weight_config[name+"_threshold"] and
                                    ranked[0]-ranked[1]>=weight_config[name+"_margin"])
                                if name=="fusion":
                                    ok=not q["abstained"]
                            else:
                                ok=name=="fusion" and not q["abstained"]
                            applied=ok and abs(model_qty-legacy)==1
                            code=c["detected_code"]
                            if applied:
                                outputs[f"{name}_shadow_proxy"][code]=model_qty
                            if not 1<=truth<=4:
                                continue
                            for group in dims:
                                predictions[name,group].append((truth,legacy,model_qty,ok,applied,p))
                            if ranked[0]>=.90 and model_qty!=truth:
                                confidence.append(dict(algorithm=name,id=r["id"],split=r["split"],
                                    image=meta["image"],code=code,expected=truth,prior=legacy,predicted=model_qty,
                                    confidence=ranked[0],accepted=int(ok),would_change=int(applied),
                                    probabilities=json.dumps(p),quad=json.dumps(region.get("quad"))))
            for variant,seen in outputs.items():
                change=add(stats,variant,dims,r,seen)
                region_lookup={c["detected_code"]:c["regions"] for c in r.get("per_code",[]) if c["detected_code"]}
                for code,a,b,kind in change:
                    regions=[z.get("quad") for z in region_lookup.get(code,[]) if not z.get("excluded")]
                    differences.append(dict(variant=variant,id=r["id"],split=r["split"],media=media,code=code,
                        expected=a,detected=b,error=kind,image=meta["image"],rotation=r.get("rotation",""),
                        regions=json.dumps(regions)))
    keys=("decks","exact","errors","omission","false_positive","quantity","unscanned")
    summary=[dict(variant=m,group=g,**{key:s[key] for key in keys}) for (m,g),s in stats.items()]
    write_csv(out,"comparison.csv",summary,("variant","group",*keys))
    write_csv(out,"errors.csv",differences,fields)
    write_csv(out,"high-confidence-errors.csv",confidence,("algorithm","id","split","image","code","expected","prior",
        "predicted","confidence","accepted","would_change","probabilities","quad"))
    calibration=[]
    for (m,g),records in sorted(predictions.items()):
        n=len(records)
        bins=[[] for _ in range(10)]
        for t,_,k,_,_,p in records:
            bins[min(9,int(10*max(p)))].append((max(p),t==k))
        reliability=[{"lower":i/10,"n":len(b),"confidence":sum(p for p,_ in b)/len(b),
                      "accuracy":sum(ok for _,ok in b)/len(b)}
                     for i,b in enumerate(bins) if b]
        calibration.append(dict(algorithm=m,group=g,n=n,
            accepted=sum(ok for _,_,_,ok,_,_ in records),
            accepted_correct=sum(ok and t==k for t,_,k,ok,_,_ in records),
            applied=sum(a for _,_,_,_,a,_ in records),
            rescued=sum(a and t==k!=legacy for t,legacy,k,_,a,_ in records),
            harmed=sum(a and t==legacy!=k for t,legacy,k,_,a,_ in records),
            correct=sum(t==k for t,_,k,_,_,_ in records),
            high_conf_wrong=sum(max(p)>=.9 and t!=k for t,_,k,_,_,p in records),
            ece=sum(b["n"]*abs(b["accuracy"]-b["confidence"]) for b in reliability)/n,
            nll=-sum(math.log(max(p[t-1],1e-12)) for t,_,_,_,_,p in records)/n,
            brier=sum(sum((px-(j==t))**2 for j,px in enumerate(p,1)) for t,_,_,_,_,p in records)/n,
            bins=reliability))
    (out/"calibration.json").write_text(json.dumps(calibration,indent=2)+"\n")
    return summary


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--before",type=Path,required=True)
    p.add_argument("--after",type=Path,required=True)
    p.add_argument("--manifest",type=Path,required=True)
    p.add_argument("--weights",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    import hashlib
    import numpy as np
    sig=load(a.after.parent/"comparison.json")["feature_settings"]["after"].get("DECKLENS_COUNT_V2_WEIGHTS")
    if not sig or sig["sha256"] != hashlib.sha256(a.weights.read_bytes()).hexdigest():
        p.error("weights do not match the paired benchmark")
    with np.load(a.weights,allow_pickle=False) as data:
        weight_config={k:float(data[k]) for k in data if k.endswith(("_threshold","_margin"))}
    run(load(a.before),load(a.after),load(a.manifest),a.out,weight_config)


if __name__=="__main__":
    main()
