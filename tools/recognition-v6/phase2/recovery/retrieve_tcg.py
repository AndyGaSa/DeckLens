"""Conservative edition fallback: exact numeric code + unique exact product title."""
import argparse
from collections import defaultdict, Counter
import concurrent.futures
import csv
import hashlib
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import urlparse
import cv2 as cv
import numpy as np


def norm(s):
    return "".join(c for c in s.casefold().replace("&","and") if c.isalnum())


def load(path):
    return json.loads(path.read_text())


def map_requests(rows,metadata,tpg):
    by_key=defaultdict(list)
    by_url=defaultdict(list)
    for row in metadata:
        by_key[row.get("card_image_id")].append(row)
        if row.get("card_image"):by_url[row["card_image"]].append(row)
    products=defaultdict(dict)
    for r in tpg:
        number=next((x["value"] for x in r.get("extendedData",[]) if x.get("name")=="Number"),"")
        products[number,norm(r["name"])][r["productId"]]=r
    for gap in rows:
        key,code,url=gap["print_key"],gap["code"],gap["source_url"]
        records=(by_url.get(url) or by_key.get(key) or [])
        titles=sorted({r["card_name"] for r in records if r["card_set_id"]==code})
        all_hits={}
        for title in titles:
            all_hits.update(products.get((code,norm(title)),{}))
        rec=dict(print_key=key,code=code,inventory_url=url,exact_titles=titles)
        if len(titles)!=1 or len(all_hits)!=1:
            yield dict(rec,status="no_unique_exact_edition",matching_product_ids=sorted(all_hits))
            continue
        p=next(iter(all_hits.values()))
        yield dict(rec,status="mapped",product_id=p["productId"],source_url=p["imageUrl"],
                   source_product=p["url"],source_title=p["name"],
                   evidence="exact code and unique exact normalized edition title mapped through source metadata")


def fetch(rec,out):
    if rec["status"]!="mapped":return rec
    src=rec["source_url"]
    url=urlparse(src)
    allowed = ((url.hostname=="tcgplayer-cdn.tcgplayer.com" and
                re.fullmatch(fr'/product/{rec["product_id"]}_[0-9]+w\.jpg',url.path))
               or (url.hostname=="product-images.tcgplayer.com" and
                   url.path==f'/fit-in/400x400/{rec["product_id"]}.jpg'))
    if url.scheme!="https" or not allowed or url.username:
        return dict(rec,status="unapproved_image_url")
    key=rec["print_key"]
    if not re.fullmatch(r"[A-Z0-9-]+(?:_[A-Za-z0-9]+)?",key):raise ValueError(key)
    f=out/"raw"/f"{key}.tmp"
    try:
        job=subprocess.run(["curl","-sS","--connect-timeout","4","--max-time","8","--max-filesize","2500000",
                            "-w","%{http_code}",src,"-o",str(f)],capture_output=True,timeout=10)
        rec.update(http_status=job.stdout.decode(errors="replace").strip(),curl_exit=job.returncode)
        if job.returncode or rec["http_status"]!="200":
            return dict(rec,status="http_failure")
        raw=f.read_bytes()
        img=cv.imdecode(np.frombuffer(raw,np.uint8),cv.IMREAD_COLOR)
        if img is None or min(img.shape[:2])<145 or not .63<=img.shape[1]/img.shape[0]<=.80 or img.std()<15:
            return dict(rec,status="not_valid_card_image",sha256=hashlib.sha256(raw).hexdigest())
        ok,jpg=cv.imencode(".jpg",cv.resize(img,(210,294),interpolation=cv.INTER_AREA),[cv.IMWRITE_JPEG_QUALITY,91])
        if not ok:return dict(rec,status="encoding_failed")
        payload=jpg.tobytes()
        (out/"raw"/key).write_bytes(raw)
        (out/"normalized"/f"{key}.jpg").write_bytes(payload)
        return dict(rec,status="mapped_image",sha256=hashlib.sha256(raw).hexdigest(),normalized_sha256=hashlib.sha256(payload).hexdigest(),dimensions=[img.shape[1],img.shape[0]],raw_bytes=len(raw))
    except subprocess.TimeoutExpired:
        return dict(rec,status="process_timeout")
    finally:
        f.unlink(missing_ok=True)


def run(inventory,meta,out,jobs):
    cv.setNumThreads(1)
    rows=list(csv.DictReader(inventory.open()))
    entries=[]
    for group in ("allSetCards","allSTCards","allPromos"):
        entries.extend(load(meta/f"{group}.json"))
    mapped=list(map_requests(rows,entries,load(meta/"tcg-promos.json")["results"]))
    for d in ("raw","normalized"):
        (out/d).mkdir(parents=True,exist_ok=True)
    (out/"mapped.json").write_text(json.dumps(mapped,indent=2)+"\n")
    print(Counter(r["status"] for r in mapped),flush=True)
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as pool, (out/"attempts.jsonl").open("w") as log:
        for i,rec in enumerate(pool.map(lambda row:fetch(row,out),mapped),1):
            log.write(json.dumps(rec,ensure_ascii=False)+"\n");log.flush()
            print(i,rec["print_key"],rec["status"],rec.get("http_status"),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("inventory","meta","out"):p.add_argument(name,type=Path)
    p.add_argument("--jobs",type=int,choices=(1,2,3),default=2)
    run(**vars(p.parse_args()))
