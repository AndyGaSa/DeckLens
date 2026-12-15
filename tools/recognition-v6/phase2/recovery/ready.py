"""Audit duplicate / placeholder image bytes and emit text-only index receipts."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
from pathlib import Path
import cv2 as cv
import numpy as np


def sha(b):
    return hashlib.sha256(b).hexdigest()


def read(path):
    if not path.exists():return {}
    rows=[]
    for line in path.read_text().splitlines():
        try:rows.append(json.loads(line))
        except json.JSONDecodeError:pass  # bounded in-flight writer
    return {r["print_key"]:r for r in rows}


def run(staged,baseline,out,inventory):
    cv.setNumThreads(1)
    src=read(staged/"first/attempts.jsonl")
    catalog=read(staged/"edition/attempts.jsonl")
    follow=read(staged/"follow/attempts.jsonl")
    gaps=list(csv.DictReader(inventory.open()))
    base={}
    for path in (baseline/"cards").glob("*.jpg"):
        base[sha(path.read_bytes())]=path.stem
    observed=defaultdict(set)
    for stream in (src,catalog,follow):
        for rec in stream.values():
            if rec["status"]=="mapped_image":
                observed[rec["normalized_sha256"]].add(rec["code"])
    ready=[]
    rows=[]
    for g in gaps:
        k=g["print_key"]
        m=src.get(k)
        t=catalog.get(k)
        z=follow.get(k)
        row=dict(key=k,code=g["code"],declared_url=g["source_url"],direct=m,edition=t,followup=z)
        if m and m["status"]=="mapped_image":
            directory,rec="first",m
            evidence="verified_mapped_mirror_print"
        elif t and t["status"]=="mapped_image":
            directory,rec="edition",t
            evidence="verified_equivalent_print"
        elif z and z["status"]=="mapped_image":
            directory,rec="follow",z
            evidence="verified_equivalent_print"
        else:
            row["decision"]="not_retrieved" if m is not None and t is not None else "pending"
            rows.append(row)
            continue
        file=Path(directory)/"normalized"/f"{k}.jpg"
        data=(staged/file).read_bytes()
        img=cv.imdecode(np.frombuffer(data,np.uint8),cv.IMREAD_COLOR)
        if sha(data)!=rec["normalized_sha256"] or img is None or img.shape[:2]!=(294,210) or img.std()<15:
            row["decision"]="invalid_or_low_information_image"
        elif rec["normalized_sha256"] in base:
            row.update(decision="byte_duplicate_of_frozen_asset",duplicate_key=base[rec["normalized_sha256"]])
        elif len(observed[rec["normalized_sha256"]])>1:
            row["decision"]="cross_code_image_collision"
        else:
            row["decision"]="index_ready"
            ready.append(dict(key=k,code=g["code"],file=str(file),url=rec.get("source_url",rec.get("url")),sha256=sha(data),
                source_sha256=rec["sha256"],evidence=evidence,product_id=rec.get("product_id"),
                product_url=rec.get("source_product"),frozen_print_titles=rec.get("exact_titles"),
                retrieved_edition_title=rec.get("source_title"),source_dimensions=rec["dimensions"]))
        rows.append(row)
    out.mkdir(parents=True,exist_ok=True)
    (out/"index-ready.json").write_text(json.dumps(ready,indent=2,ensure_ascii=False)+"\n")
    (out/"attempts.json").write_text(json.dumps(rows,indent=2,ensure_ascii=False)+"\n")
    print(Counter(r["decision"] for r in rows))
    print("index-ready",len(ready))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("staged","baseline","out","inventory"):p.add_argument(n,type=Path)
    run(**vars(p.parse_args()))
