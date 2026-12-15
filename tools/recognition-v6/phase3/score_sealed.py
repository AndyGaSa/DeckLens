"""Score frozen blind predictions only after all compared arms are immutable."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path

from scan_without_labels import read,stream_sha


def run(media,truth,arms):
    ids=set(media)
    if ids!=set(truth) or any(set(pred)!=ids for pred in arms.values()):
        raise ValueError("Truth/prediction membership differs from frozen images")
    matrix=[]; summaries={}; diffs=[]
    for arm, predictions in arms.items():
        by_type={}
        for case,row in media.items():
            label,want=truth[case],truth[case]["expected"]
            record=predictions[case]
            if record["status"]!="scanned":
                result=dict(exact=0,scanner_errors=1,missing=0,extras=0,wrong_qty=0,absolute_error=0)
            else:
                got=record["counts"]
                result=dict(exact=int(got==want),scanner_errors=0,missing=0,extras=0,wrong_qty=0,absolute_error=0)
                for code in sorted(got.keys()|want.keys()):
                    a,b=want.get(code,0),got.get(code,0)
                    if a!=b:
                        k="missing" if not b else "extras" if not a else "wrong_qty"
                        result[k]+=1;result["absolute_error"]+=abs(a-b)
                        diffs.append(dict(arm=arm,case=case,code=code,registered=a,detected=b,error=k))
            for bucket in ("all",row["domain"],label["visibility"]):
                by_type.setdefault(bucket,Counter()).update(dict(cases=1,**result))
            matrix.append(dict(arm=arm,case=case,domain=row["domain"],visibility=label["visibility"],**result))
        summaries[arm]={k:dict(v) for k,v in by_type.items()}
    return summaries,matrix,diffs


def indexed(rows):
    out={x["alias"]:x for x in rows}
    if len(out)!=len(rows):
        raise ValueError("Duplicate case")
    return out


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("images","labels","out"):
        p.add_argument("--"+n,type=Path,required=True)
    for n in ("labels-sha256",):
        p.add_argument("--"+n,required=True)
    p.add_argument("--arm",nargs=3,action="append",required=True,metavar=("NAME","PREDICTIONS","SHA256"))
    a=p.parse_args()
    digest=stream_sha(a.images);arms={}; receipts={}
    for name,file,wanted in a.arm:
        if name in arms or stream_sha(Path(file))!=wanted:
            raise ValueError("Arm name or previously committed prediction hash failed")
        result=read(Path(file))
        if result["input_sha256"]!=digest:
            raise ValueError("Arms did not see same frozen image-only input")
        arms[name]=indexed(result["results"])
        receipts[name]={k:v for k,v in result.items() if k!="results"}|{"predictions_sha256":wanted}
    if stream_sha(a.labels)!=a.labels_sha256:
        raise ValueError("Sealed label digest mismatch")
    summary,matrix,diffs=run(indexed(read(a.images)),indexed(read(a.labels)),arms)
    a.out.mkdir(mode=0o700,parents=True,exist_ok=False)
    (a.out/"score-summary.json").write_text(json.dumps(
        dict(scope="No model selection on blind; exact/quantities use registered list; scanner errors separate",
             arms=summary,input_sha256=digest,labels_sha256=a.labels_sha256,receipts=receipts),indent=2))
    for filename,rows in (("deck-matrix.csv",matrix),("errors.private.csv",diffs)):
        if rows:
            with (a.out/filename).open("w",newline="") as f:
                w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
