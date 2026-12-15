"""Recheck URLs explicitly recorded in the frozen 92-row gap inventory."""
import argparse
import concurrent.futures
import csv
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import urlparse
import cv2 as cv
import numpy as np


def sha(b):
    return hashlib.sha256(b).hexdigest()


def attempt(row,out):
    key,url=row["print_key"],row["source_url"]
    u=urlparse(url)
    if not re.fullmatch(r"[A-Z0-9-]+(?:_[A-Za-z0-9]+)?",key) or u.scheme!="https" or u.hostname!="optcgapi.com" or not u.path.startswith("/media/static/Card_Images/") or u.username:
        raise ValueError(f"unapproved mapping for {key}")
    temp=out/"raw"/f"{key}.tmp"
    rec=dict(code=row["code"],print_key=key,url=url,source="OPTCG API frozen mapping",edition_claim="not_independently_verified")
    try:
        job=subprocess.run(["curl","-sS","--connect-timeout","4","--max-time","8","--max-filesize","2500000",
                            "-w","%{http_code}",url,"-o",str(temp)],capture_output=True,timeout=10)
        rec["http_status"]=job.stdout.decode(errors="replace").strip()
        rec["curl_exit"]=job.returncode
        if job.returncode or rec["http_status"]!="200":
            rec["status"]="http_failure"
            return rec
        raw=temp.read_bytes()
        img=cv.imdecode(np.frombuffer(raw,np.uint8),cv.IMREAD_COLOR)
        if img is None or min(img.shape[:2])<145 or not .63<=img.shape[1]/img.shape[0]<=.80:
            rec.update(status="not_valid_card_image",sha256=sha(raw))
            return rec
        ok, jpg=cv.imencode(".jpg",cv.resize(img,(210,294),interpolation=cv.INTER_AREA),[cv.IMWRITE_JPEG_QUALITY,91])
        if not ok:
            rec["status"]="encoding_failed"
            return rec
        ready=jpg.tobytes()
        (out/"raw"/key).write_bytes(raw)
        (out/"normalized"/f"{key}.jpg").write_bytes(ready)
        rec.update(status="mapped_image",sha256=sha(raw),normalized_sha256=sha(ready),
                   dimensions=[img.shape[1],img.shape[0]],raw_bytes=len(raw))
        return rec
    except subprocess.TimeoutExpired:
        rec["status"]="process_timeout"
        return rec
    finally:
        temp.unlink(missing_ok=True)


def run(inventory,out,jobs):
    cv.setNumThreads(1)
    rows=list(csv.DictReader(inventory.open()))
    assert len(rows)==92 and len({r["print_key"] for r in rows})==92
    for d in ("raw","normalized"):
        (out/d).mkdir(parents=True,exist_ok=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool, (out/"attempts.jsonl").open("w") as log:
        for i,rec in enumerate(pool.map(lambda row:attempt(row,out),rows),1):
            log.write(json.dumps(rec,ensure_ascii=False)+"\n")
            log.flush()
            print(i,rec["print_key"],rec["status"],rec.get("http_status"),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("inventory",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("--jobs",type=int,choices=(1,2,3),default=3)
    a=p.parse_args()
    run(**vars(a))
