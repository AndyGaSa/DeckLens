"""Measure label-blind quantity experiments against a frozen scanner trace."""
import argparse
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
import csv
import hashlib
import json
import os
from pathlib import Path
import resource
import statistics
import sys
import time

ARMS=("A_rectified","B_edges","C_ncc","D_symbols","E_groups","digital","digital_corner_exploratory","BCD_consensus")
KNOWN_FLAGS=("DECKLENS_COUNT_V2","DECKLENS_QUAD_V3","DECKLENS_SEPARATE_REGIONS",
             "DECKLENS_MICROPRINT_REPEAT","DECKLENS_ALT_PRINT_REPEAT",
             "DECKLENS_COMMUNITY","DECKLENS_COMMUNITY_V2")
CTX={}


def import_context(repo,cache,photos):
    for k in list(os.environ):
        if k.startswith("DECKLENS_"):os.environ.pop(k)
    os.environ.update(DECKLENS_COUNT_V2="off",DECKLENS_DIGITAL_MULTIPLIER_V4="shadow")
    sys.path.insert(0,str(repo))
    import cv2 as cv
    import vision
    from physical_count_v4 import apply_physical,vote
    from digital_multiplier_v4 import apply as digital
    from digital_corner_v4 import apply_corner
    from deck_rules import allowed_copies
    cv.setNumThreads(1)
    vision.ROOT=cache
    vision.CARDS=cache/"cards"
    CTX.update(cv=cv,photos=photos,catalog=vision.catalog(),physical=apply_physical,
               vote=vote,digital=digital,corner=apply_corner,limit=allowed_copies)


def read_items(case):
    items=[]
    for p in case["per_code"]:
        for g in p["regions"]:
            items.append(g.copy())
    got=count_items(items)
    actual={k:v for k,v in case["detected"].items() if v}
    if got!=actual:
        raise ValueError(f"{case['id']}: trace does not reproduce the baseline output")
    return items


def count_items(items):
    got=Counter()
    for x in items:
        if not x.get("excluded") and x["qty"]>0:
            got[x["id"]]+=x["qty"]
    return dict(got)


def eligible(row,group,hint,limit):
    return (len(group)==1 and not row.get("excluded") and not row.get("die")
            and row.get("rawQty") is None and (row.get("matches") or 0)>=7
            and hint==row["qty"]+1 and hint<=limit(row["id"]))


def compute(task):
    # No expected quantity or test identity is used by this stage.
    case, photodigest=task
    start=time.perf_counter()
    if case["status"]!="scanned":raise ValueError("unscanned reference cannot be replayed")
    photo=CTX["photos"]/case["image"]
    if hashlib.sha256(photo.read_bytes()).hexdigest()!=photodigest:raise ValueError("frozen photo SHA mismatch")
    im=CTX["cv"].imread(str(photo))
    if im is None:raise ValueError("unreadable photograph")
    items=read_items(case)
    template={"mode":case["mode"],"rotation":case["rotation"],"items":items}
    groups=defaultdict(list)
    for i,x in enumerate(items):
        if not x.get("excluded"):
            groups[x["id"]].append(i)
    byarm={}
    durations={}
    evidence={}
    observations={}
    for name in ARMS:
        if name=="BCD_consensus":continue
        obs={"items":items}
        start_arm=time.perf_counter()
        if case["mode"]=="photo" and not name.startswith("digital"):
            obs=CTX["physical"](im,deepcopy(template),CTX["catalog"],mode="shadow",signals=name[0])
        elif case["mode"]=="digital" and name=="digital":
            obs=CTX["digital"](im,deepcopy(template),lambda:CTX["catalog"])
        elif case["mode"]=="digital" and name=="digital_corner_exploratory":
            obs=CTX["corner"](im,deepcopy(template),CTX["catalog"])
        durations[name]=1000*(time.perf_counter()-start_arm)
        result=deepcopy(items)
        notes=[]
        for i,row in enumerate(obs["items"]):
            if "physicalV4" in row:
                h=row["physicalV4"]
                observations.setdefault(i,{})[name]=h
                if name in ("B_edges","C_ncc","D_symbols"):
                    candidates=[(d,x[name[0]]) for d,x in h.get("directions",{}).items() if x.get(name[0])]
                    if len(candidates)==1:
                        direction,pick=candidates[0]
                        qty=pick["quantity"]
                        accepted=eligible(row,groups[row["id"]],qty,CTX["limit"])
                        notes.append(dict(code=row["id"],before=row["qty"],proposed=qty,accepted=accepted,direction=direction))
                        if accepted:result[i]["qty"]=qty
            elif name.startswith("digital"):
                h=row.get("digitalMultiplierV4") or row.get("digitalCornerV4")
                if h is None:continue
                notes.append(dict(code=row["id"],before=row["qty"],proposed=h["quantity"],accepted=h["eligible"]))
                if h["eligible"]:result[i]["qty"]=h["quantity"]
        if name=="E_groups" and case["mode"]=="photo":
            # Use only isolated visually identical groups. Distinct located
            # copies retain their measured counts; no synthetic extra region.
            for code,indexes in groups.items():
                usable=[i for i in indexes if items[i].get("quad") is not None]
                h=next((observations[i][name].get("E") for i in usable if name in observations.get(i,{})),None)
                if h is None or h.get("deduplicated_group_total") is None:continue
                for p in h.get("duplicate_pairs",[]):
                    k=usable[p["drop"]]
                    result[k]["excluded"]=True
                    notes.append(dict(code=code,before=items[k]["qty"],proposed=0,accepted=True,reason="same_print_same_pose_duplicate"))
        byarm[name]=count_items(result)
        evidence[name]=notes
    start_vote=time.perf_counter()
    combined=deepcopy(items)
    notes=[]
    for i,obs in observations.items():
        directions=defaultdict(dict)
        for arm in ("B_edges","C_ncc","D_symbols"):
            for name,d in obs.get(arm,{}).get("directions",{}).items():
                directions[name].update(d)
        chosen=CTX["vote"](directions,"BCD")
        if chosen is None:continue
        direction,qty=chosen
        r=items[i]
        ok=eligible(r,groups[r["id"]],qty,CTX["limit"])
        notes.append(dict(code=r["id"],before=r["qty"],proposed=qty,accepted=ok,direction=direction))
        if ok:combined[i]["qty"]=qty
    evidence["BCD_consensus"]=notes
    durations["BCD_consensus_policy"]=1000*(time.perf_counter()-start_vote)
    durations["BCD_consensus"]=sum(durations[arm] for arm in ("B_edges","C_ncc","D_symbols"))+durations["BCD_consensus_policy"]
    byarm["BCD_consensus"]=count_items(combined)
    a_valid=sum(bool(arms.get("A_rectified",{}).get("A",{}).get("valid")) for arms in observations.values())
    observed={str(i):{"code":items[i]["id"],"quad":items[i].get("quad"),"by_signal":d} for i,d in observations.items()}
    return dict(id=case["id"],image=case["image"],split=case["split"],mode=case["mode"],
                baseline=count_items(items),arm=byarm,evidence=evidence,observations=observed,valid_rectifications=a_valid,
                latency_ms=durations,wall_ms=1000*(time.perf_counter()-start),peak_worker_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


def tally(actual,expected):
    data=Counter({"omissions":0,"extras":0,"qty_errors":0})
    for k in actual.keys()|expected.keys():
        a,b=actual.get(k,0),expected.get(k,0)
        if a!=b:data["omissions" if not a else "extras" if not b else "qty_errors"]+=1
    data["exact"]=int(not sum(data.values()))
    return data


def metric(rows,truth,name):
    out=Counter({"cases":0,"omissions":0,"extras":0,"qty_errors":0,"exact":0,
                 "code_regressions":0,"exact_decks_lost":0,"code_corrections":0,"altered_codes":0})
    for row in rows:
        expected=truth[row["id"]]
        base=row["baseline"]
        got=base if name=="baseline" else row["arm"][name]
        status=tally(got,expected)
        out.update(status)
        out["cases"]+=1
        out["exact_decks_lost"]+=base==expected and got!=expected
        for code in base.keys()|got.keys()|expected.keys():
            a,b,e=base.get(code,0),got.get(code,0),expected.get(code,0)
            out["altered_codes"]+=a!=b
            out["code_regressions"]+=abs(b-e)>abs(a-e)
            out["code_corrections"]+=abs(b-e)<abs(a-e)
    return dict(out)


def choose_on_development(rows,truth):
    d=[x for x in rows if x["split"]=="development"]
    baseline=metric(d,truth,"baseline")
    primary=[]
    for name in ARMS:
        if name=="digital_corner_exploratory":
            # Added after visually auditing the validation UI. Measure but
            # never select this arm based on that already seen format.
            continue
        m=metric(d,truth,name)
        if (m["qty_errors"]<baseline["qty_errors"] and m["exact_decks_lost"]==0 and
                m["code_regressions"]==0 and m["omissions"]==baseline["omissions"] and m["extras"]==baseline["extras"]):
            primary.append((m["qty_errors"],name))
    if not primary:return {"chosen":["baseline"],"basis":"development only; no arm strictly better without regression"}
    physical=[x for x in primary if x[1]!="digital"]
    selected=([min(physical)[1]] if physical else [])+(["digital"] if any(x[1]=="digital" for x in primary) else [])
    return {"chosen":selected,"basis":"development only; one physical arm plus non-overlapping digital arm when qualified"}


def summarized(rows,baseline):
    truth={r["id"]:r["expected"] for r in baseline["results"]}
    chosen=choose_on_development(rows,truth)
    for row in rows:
        selectors=[arm for arm in chosen["chosen"] if arm!="baseline" and (arm=="digital")== (row["mode"]=="digital")]
        row["arm"]["selected"]=row["arm"][selectors[0]] if selectors else row["baseline"]
    output=[]
    names=("baseline",*ARMS,"selected")
    for mode in ("all","photo","digital"):
        for split in ("all","development","validation","test"):
            sub=[r for r in rows if (mode=="all" or r["mode"]==mode) and (split=="all" or r["split"]==split)]
            if sub:
                for name in names:
                    t=[r["latency_ms"].get(name,0) for r in sub]
                    output.append(dict(media=mode,split=split,variant=name,median_ms_incremental=round(statistics.median(t),3),
                                       **metric(sub,truth,name)))
    changes=[]
    for row in rows:
        want=truth[row["id"]]
        for name in ("selected",*ARMS):
            a,b=row["baseline"],row["arm"][name]
            for code in sorted(a.keys()|b.keys()):
                x,y,e=a.get(code,0),b.get(code,0),want.get(code,0)
                if x!=y:changes.append(dict(case=row["id"],image=row["image"],split=row["split"],mode=row["mode"],
                    variant=name,code=code,baseline=x,proposed=y,expected=e,regression=abs(y-e)>abs(x-e)))
    report={"selection":chosen,"rows":output,"a_valid_rectifications":sum(r["valid_rectifications"] for r in rows),
            "peak_worker_rss_kib":max(row["peak_worker_rss_kib"] for row in rows),
            "baseline_engine_peak_rss_kib":baseline["measurements"]["process_peak_rss_kib"],
            "scope":"frozen V3/expanded Dot baseline, independent post-processing only; same 34 case IDs",
            "timing_scope":"extra pass only, over decoded photos; BCD includes three independent computations as conservative bound"}
    return report,changes


def write_csv(path,rows,fields=None):
    if fields is None:
        if not rows:return
        fields=list(rows[0])
    with path.open("w",newline="") as fp:
        w=csv.DictWriter(fp,fieldnames=fields,lineterminator="\n");w.writeheader();w.writerows(rows)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("repo","baseline","cache","photos","out"):
        p.add_argument("--"+n,type=lambda s:Path(s).resolve(),required=True)
    p.add_argument("--jobs",type=int,default=3)
    a=p.parse_args()
    base=json.loads(a.baseline.read_text())
    sys.path.insert(0,str(a.repo/"tools/recognition-v2"))
    from bench import asset_paths,sha
    assets={str(f.relative_to(a.cache)):sha(f) for f in asset_paths(a.cache)}
    if base["lock"]["assets"]!=assets or base["lock"].get("missing_images"):
        raise ValueError("frozen complete snapshot mismatch")
    tasks=[]
    for r in base["results"]:
        blind={k:r[k] for k in ("id","image","status","mode","rotation","split","detected","per_code")}
        blind["per_code"]=[{"regions":p["regions"]} for p in blind["per_code"]]
        tasks.append((blind,base["lock"]["images"][r["image"]]))
    a.out.mkdir(parents=True,exist_ok=False)
    t=time.monotonic()
    with ProcessPoolExecutor(max_workers=a.jobs,initializer=import_context,initargs=(a.repo,a.cache,a.photos)) as pool:
        rows=[]
        for row in pool.map(compute,tasks):
            rows.append(row)
            print(f"{len(rows)}/{len(tasks)}",file=sys.stderr,flush=True)
    report,changes=summarized(rows,base)
    report["wall_seconds_variants"]=time.monotonic()-t
    (a.out/"summary.json").write_text(json.dumps(report,indent=2)+"\n")
    (a.out/"evidence.json").write_text(json.dumps(rows,ensure_ascii=False,indent=2,allow_nan=False)+"\n")
    write_csv(a.out/"matrix.csv",report["rows"])
    write_csv(a.out/"changes.csv",changes,["case","image","split","mode","variant","code","baseline","proposed","expected","regression"])


if __name__=="__main__":
    main()
