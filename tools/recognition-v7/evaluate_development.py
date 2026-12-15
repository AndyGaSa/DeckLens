"""Generate offline quantity ablations on V6's 14 development sources only.

The image-only stage never reads the label file. Score its receipt in a
separate invocation; use V6's commitment runner instead for the blind test.
"""
import argparse
from collections import Counter
import csv
import hashlib
import json
import os
from pathlib import Path
import resource
import statistics
import subprocess
import sys
import time

ROOT=Path(__file__).resolve().parents[2]
SCOPE=ROOT/"tools/recognition-v6/phase3/reports/genuine.json"


def read(path):
    return json.loads(Path(path).read_bytes())


def sha(path):
    with open(path,"rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def write(path,payload):
    with Path(path).open("x") as f:
        json.dump(payload,f,indent=2)
        f.write("\n")


def validate(rows):
    if len(rows)!=14 or sum(r["domain"]=="digital" for r in rows)!=12 or len({r["alias"] for r in rows})!=14:
        raise ValueError("Not the committed 14-case development slice")
    if any(set(r)!={"alias","domain","staged","image_sha256"} or Path(r["staged"]).name!=r["staged"] for r in rows):
        raise ValueError("Input must be an image-only development manifest")


def extract(a):
    if sha(a.manifest)!=read(SCOPE)["input_locks"]["new_development-images"]:
        raise ValueError("Unexpected development commitment")
    if sha(a.lock)!=a.lock_sha256:
        raise ValueError("Unexpected asset commitment")
    if os.getenv("DECKLENS_STABLE_SPAN_RETRY_V51")!="1" or os.getenv("DECKLENS_DIGITAL_QUANTITY_V7","off")!="off":
        raise ValueError("Start with the paired V6 flags, V7 reader disabled during base inference")
    if [k for k in os.environ if k.startswith("DECKLENS_") and k not in {
        "DECKLENS_STABLE_SPAN_RETRY_V51","DECKLENS_DIGITAL_QUANTITY_V7"}]:
        raise ValueError("Unexpected DeckLens flags")
    rows=read(a.manifest)
    validate(rows)
    for path, digest in read(a.lock)["assets"].items():
        if Path(path).is_absolute() or ".." in Path(path).parts or sha(a.cache/path)!=digest:
            raise ValueError("Asset digest mismatch")
    for row in rows:
        if sha(a.images/row["staged"])!=row["image_sha256"]:
            raise ValueError("Image digest mismatch")

    import tempfile
    sys.path.insert(0,str(ROOT))
    import cv2 as cv
    import numpy as np
    import digital_quantity_v7 as reader
    import digit_cnn_v7
    from vision import analyze, catalog
    model=digit_cnn_v7.load(ROOT/"tools/recognition-v7/cnn/reports/digit_cnn_v7.json")
    cv.setNumThreads(2)
    cv.setRNGSeed(20261215)
    records=[]
    with tempfile.TemporaryDirectory(prefix="v7-quantity-development-") as directory:
        (Path(directory)/"cache").symlink_to(a.cache,target_is_directory=True)
        old=Path.cwd()
        os.chdir(directory)
        try:
            cards=catalog()
            for row in rows:
                frame=cv.imread(str(a.images/row["staged"]))
                if frame is None:
                    raise ValueError("Invalid image")
                t=time.perf_counter()
                scan=analyze(frame)
                base_seconds=time.perf_counter()-t
                record=dict(alias=row["alias"],domain=row["domain"],mode=scan["mode"],base_seconds=base_seconds,arms={})
                def quantities(proposed):
                    out=Counter()
                    for i,item in enumerate(scan["items"]):
                        if not item.get("excluded"):
                            out[item["id"]]+=proposed.get(i,{}).get("quantity",item["qty"])
                    return dict(out)
                record["arms"]["base"]=dict(counts=quantities({}),reads=0)
                for name,options in (
                    ("color_templates_no_peers",{"peer":False}),
                    ("contrast_templates",{"source":"contrast"}),
                    ("color_templates_peers",{}),
                    ("local_ocr",{"method":"ocr"}),
                    ("template_ocr_agreement",{"method":"consensus"}),
                    ("synthetic_cnn",{"method":"cnn","model":model}),
                ):
                    t=time.perf_counter()
                    layout, proposed=reader.project(frame,scan,cards,**options)
                    data=dict(reads=len(proposed),counts=quantities(proposed),layout=layout,
                              seconds=time.perf_counter()-t)
                    record["arms"][name]=data
                    if name=="color_templates_peers":
                        for family in ("circle","pill"):
                            record["arms"][family+"_only"]=data if layout==family else dict(
                                counts=quantities({}),reads=0,layout=None,seconds=data["seconds"])
                records.append(record)
        finally:
            os.chdir(old)
    try:
        version = subprocess.run(["tesseract","--version"],capture_output=True,check=True,text=True).stdout.splitlines()[0]
    except (OSError,ValueError,subprocess.SubprocessError):
        version=None
    write(a.out,dict(scope="development-only paired geometry; no blind entries",
          input_sha256=sha(a.manifest),index_lock_sha256=sha(a.lock),reader_sha256=sha(ROOT/"digital_quantity_v7.py"),
          vision_sha256=sha(ROOT/"vision.py"),weights_sha256=sha(ROOT/"tools/recognition-v7/cnn/reports/digit_cnn_v7.json"),
          cpu_affinity=len(os.sched_getaffinity(0)),opencv=cv.__version__,numpy=np.__version__,tesseract=version,
          peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,results=records))


def measure(got,want):
    return {
        "exact":int(got==want),
        "omissions":sum(k not in got for k in want),
        "extras":sum(k not in want for k in got),
        "qty_errors":sum(got[k]!=want[k] for k in got.keys()&want.keys()),
        "absolute":sum(abs(got.get(k,0)-want.get(k,0)) for k in got.keys()|want.keys()),
    }


def score(a):
    seal=read(SCOPE)
    receipt=read(a.predictions)
    if sha(a.predictions)!=a.predictions_sha256 or receipt["input_sha256"]!=seal["input_locks"]["new_development-images"]:
        raise ValueError("Prediction commitment failed")
    if sha(a.labels)!=seal["sealed_label_locks"]["new_development-labels.private"]:
        raise ValueError("Development label commitment failed")
    labels={r["alias"]:r["expected"] for r in read(a.labels)}
    rows=receipt["results"]
    if {r["alias"] for r in rows}!=labels.keys() or len(rows)!=len(labels):
        raise ValueError("Unpaired cases")
    matrix=[]; summaries={}; times={}; confusion=Counter()
    for row in rows:
        truth=labels[row["alias"]]
        base=row["arms"]["base"]["counts"]
        for arm,r in row["arms"].items():
            stats=measure(r["counts"],truth)
            changes=r["counts"].keys()|base.keys()
            before=lambda k: abs(base.get(k,0)-truth.get(k,0))
            after=lambda k: abs(r["counts"].get(k,0)-truth.get(k,0))
            detail=dict(alias=row["alias"],domain=row["domain"],arm=arm,layout=r.get("layout") or "",reads=r["reads"],
                        improvements=sum(after(k)<before(k) for k in changes),
                        regressions=sum(after(k)>before(k) for k in changes),**stats)
            matrix.append(detail)
            cell=(row["domain"],arm)
            summaries.setdefault(cell,Counter()).update({k:v for k,v in detail.items() if isinstance(v,int)})
            summaries[cell]["cases"]+=1
            if row["domain"]=="digital":
                for k in truth.keys()|r["counts"].keys():
                    confusion[arm,truth.get(k,0),r["counts"].get(k,0)]+=1
                if "seconds" in r:
                    times.setdefault(arm,[]).append(r["seconds"])
    a.out.mkdir(parents=True,exist_ok=False)
    with (a.out/"development-ablation.csv").open("x",newline="") as f:
        w=csv.DictWriter(f,fieldnames=list(matrix[0]),lineterminator="\n");w.writeheader();w.writerows(matrix)
    with (a.out/"development-quantity-confusion.csv").open("x",newline="") as f:
        w=csv.writer(f,lineterminator="\n");w.writerow(["arm","expected_qty","output_qty","code_count"])
        w.writerows((*k,n) for k,n in sorted(confusion.items()))
    write(a.out/"development-ablation.json",
          {k:v for k,v in receipt.items() if k!="results"}|
          {"predictions_sha256":a.predictions_sha256,"labels_sha256":sha(a.labels),
           "digital_reader_time_s":{arm:{"median":round(statistics.median(vals),4),
                                        "p95_nearest_rank":round(sorted(vals)[-1],4)} for arm,vals in times.items()},
           "summary":{domain:{arm:dict(v) for (d,arm),v in summaries.items() if d==domain} for domain in ("digital","photo")}})


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    sub=p.add_subparsers(dest="action",required=True)
    for name,file_args,str_args in (
        ("extract",("manifest","images","cache","lock","out"),("lock-sha256",)),
        ("score",("predictions","labels","out"),("predictions-sha256",))):
        q=sub.add_parser(name)
        for arg in file_args:q.add_argument("--"+arg,type=lambda x:Path(x).resolve(),required=True)
        for arg in str_args:q.add_argument("--"+arg,required=True)
    args=p.parse_args()
    (extract if args.action=="extract" else score)(args)
