"""Report hints separately from final card counts and audited region overlaps."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
import statistics

CORROBORATED="independently_corroborated_shadow_only"


def percentile(values, p):
    s=sorted(values)
    i=(len(s)-1)*p
    low=int(i)
    return s[low]+(s[min(low+1,len(s)-1)]-s[low])*(i-low)


def evaluate(a,b):
    if a["lock"]!=b["lock"] or (a["opencv"],a["numpy"])!=(b["opencv"],b["numpy"]):
        raise ValueError("frozen datasets/dependencies differ")
    A={r["id"]:r for r in a["results"]}
    B={r["id"]:r for r in b["results"]}
    if len(A)!=len(a["results"]) or len(B)!=len(b["results"]) or A.keys()!=B.keys():
        raise ValueError("same unique case IDs required")
    info=Counter({"output_changes":0,"shadow_photos":0,"raw_proposals":0})
    counts=Counter()
    gates=Counter()
    rows=[]
    examples=[]
    ms=[]
    geom=[]
    for ident,base in A.items():
        current=B[ident]
        if (base["image"],base["split"])!=(current["image"],current["split"]):
            raise ValueError("case metadata differs between runs")
        info["cases"]+=1
        for label,row in (("A",base),("B",current)):
            info[label+"_scanned"]+=row["status"]=="scanned"
            if row["status"]=="scanned":
                info[label+"_exact"]+=not row["differences"]
        if (base["status"],base.get("detected"))!=(current["status"],current.get("detected")):
            info["output_changes"]+=1
        if current["status"]!="scanned":continue
        proposed=current.get("quadV3",[])
        if isinstance(proposed,dict):
            info["shadow_diagnostic_errors"]+=1
            proposed=[]
        if "quadV3Meta" in current:
            info["shadow_photos"]+=1
            ms.append(1000*current["quadV3Meta"]["duration_seconds"])
        info["raw_proposals"]+=len(proposed)
        have=current["detected"]
        expected=current["expected"]
        missing={code for code,q in expected.items() if q and not have.get(code)}
        rank_by_code={}
        corroborated=set()
        for i,p in enumerate(proposed):
            gate=p["gate"]
            gates[gate]+=1
            code=p.get("code")
            if code:
                counts["classified"]+=1
                counts["top1_expected_missing"]+=code in missing
                counts["top1_outside_reference"]+=code not in expected
                counts["top1_code_already_present"]+=bool(have.get(code))
            for rank,k in enumerate(p.get("top10",[]),1):
                key=k[0].split("_")[0]
                rank_by_code[key]=min(rank,rank_by_code.get(key,100))
            if code and gate==CORROBORATED:
                counts["corroborated"]+=1
                counts["corroborated_outside_reference"]+=code not in expected
                if code in missing:
                    corroborated.add(code)
            examples.append({"case":ident,"image":current["image"],"split":current["split"],"index":i,
               "gate":gate,"top1":code or "", "top1_expected_missing":int(code in missing) if code else "",
               "top1_outside_reference":int(code not in expected) if code else "",
               "visual_score":p.get("visual_score"),"margin":p.get("margin"),
               "ocr":json.dumps(p.get("ocr")),"quad":json.dumps(p["quad"])})
        for code in sorted(missing):
            best=rank_by_code.get(code)
            rows.append(dict(case=ident,image=current["image"],split=current["split"],media=current["mode"],
                missing_code=code,expected_quantity=expected[code],
                best_shadow_rank=best,corroborated=code in corroborated,final_detected_quantity=have.get(code,0),
                hint_requires_position_verification=best is not None))
            counts["omitted_codes"]+=1
            for k in (1,3,5,10):
                counts[f"omitted_top{k}_unverified"]+=best is not None and best<=k
            counts["omitted_corroborated"]+=code in corroborated
    timing={"n":len(ms),"median_ms":statistics.median(ms) if ms else None,"p95_ms":percentile(ms,.95) if ms else None,
            "a_peak_rss_kib":a["measurements"]["process_peak_rss_kib"],
            "b_peak_rss_kib":b["measurements"]["process_peak_rss_kib"],
            "a_wall_s":a["measurements"]["wall_seconds_including_diagnostics"],
            "b_wall_s":b["measurements"]["wall_seconds_including_diagnostics"]}
    return dict(info=dict(info),counts=dict(counts),proposal_gates=dict(gates),timing=timing),rows,examples


def write_csv(path,rows):
    with path.open("w",newline="") as fp:
        if not rows:return
        w=csv.DictWriter(fp,fieldnames=list(rows[0]),lineterminator="\n")
        w.writeheader();w.writerows(rows)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("before","shadow","out"):
        p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args()
    m,r,e=evaluate(json.loads(a.before.read_text()),json.loads(a.shadow.read_text()))
    a.out.mkdir(parents=True,exist_ok=True)
    (a.out/"shadow-summary.json").write_text(json.dumps(m,indent=2)+"\n")
    write_csv(a.out/"shadow-omissions.csv",r)
    write_csv(a.out/"shadow-proposals.csv",e)
