"""Recover missing public card art in an isolated cache, without touching baseline."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import urlparse

import cv2 as cv
import numpy as np

PRIORITY = {"EB05-034_p1","OP13-043_p1_jp","OP16-056_p1","ST21-003_p3"}
KEY = re.compile(r"[A-Z0-9]+-\d{3}(?:_[A-Za-z0-9]+)*")
ART_HOSTS = {"optcgapi.com","en.onepiece-cardgame.com","www.onepiece-cardgame.com","cdn.tcg-m.com"}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def networks(key, original):
    base = key.removesuffix("_jp")
    official = f"/images/cardlist/card/{base}.png"
    en, jp = ["https://"+host+official for host in ("en.onepiece-cardgame.com","www.onepiece-cardgame.com")]
    is_jp=key.endswith("_jp") or urlparse(original).hostname=="www.onepiece-cardgame.com"
    language="jp" if is_jp else "en"
    mirror = f"https://cdn.tcg-m.com/onepiece_{language}/card/{base}.png"
    # Same-language only in non-hash-verified candidates. Keep the opposite
    # official locale as an exact-hash recovery probe.
    preferred, alternate=(jp,en) if is_jp else (en,jp)
    return list(dict.fromkeys([(original,True),(preferred,True),(mirror,False),(alternate,False)]))


def fetch(url):
    address=urlparse(url)
    if address.scheme!="https" or address.hostname not in ART_HOSTS or address.username or address.password:
        raise ValueError("unapproved artwork URL")
    r=subprocess.run(["curl","-fsS","--max-time","12","--max-filesize","14000000",url],
                     capture_output=True,timeout=14)
    if r.returncode:
        return None, r.stderr.decode("utf-8","replace").strip()[-160:]
    return r.stdout, ""


def encodings(raw):
    im=cv.imdecode(np.frombuffer(raw,np.uint8),cv.IMREAD_COLOR)
    if im is None or im.shape[0]<150 or not .62<im.shape[1]/im.shape[0]<.8:
        return None,None
    ready=cv.resize(im,(210,294),interpolation=cv.INTER_AREA)
    ok,encoded=cv.imencode(".jpg",ready,[cv.IMWRITE_JPEG_QUALITY,91])
    return (raw if im.shape[:2]==(294,210) and raw.startswith(b"\xff\xd8") else None,
            encoded.tobytes() if ok else None)


def attempt(row,out):
    key, expected=row["clave"], row["SHA256"]
    if not KEY.fullmatch(key) or not re.fullmatch(r"[a-f0-9]{64}",expected):
        raise ValueError("invalid catalog delta row")
    attempts=[]
    for url, official_or_original in networks(key,row["url_catalogo"]):
        raw,error=fetch(url)
        if raw is None:
            attempts.append({"url":url,"status":error});continue
        direct, canonical=encodings(raw)
        if canonical is None:
            attempts.append({"url":url,"status":"invalid card image"});continue
        for data in (direct,canonical):
            if data is not None and sha(data)==expected:
                (out/"exact"/f"{key}.jpg").write_bytes(data)
                return dict(key=key,status="codex_exact",url=url,sha256=expected,attempts=attempts)
        category="official_unverified" if official_or_original else "alternate_unverified"
        group=out/category/key
        group.mkdir(parents=True,exist_ok=True)
        imsha=sha(canonical)
        (group/f"{imsha}.jpg").write_bytes(canonical)
        attempts.append({"url":url,"status":category,"sha256":imsha})
    return dict(key=key,status="not_hash_verified",expected_sha256=expected,attempts=attempts)


def recover(delta, manifest, out, jobs):
    ref=json.loads(manifest.read_text())["assets"]
    rows=[r for r in csv.DictReader(delta.open(encoding="utf-8-sig",newline="")) if r["en_indice"]=="Codex"]
    if len({r["clave"] for r in rows})!=len(rows): raise ValueError("duplicate key")
    for r in rows:
        if ref.get(f'cards/{r["clave"]}.jpg')!=r["SHA256"]: raise ValueError("Codex delta/manifest disagree")
    (out/"exact").mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(max_workers=jobs) as pool:
        return list(pool.map(lambda row:attempt(row,out),sorted(rows,key=lambda row:(row["clave"] not in PRIORITY,row["clave"]))))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("delta","manifest","out"):p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--jobs",type=int,default=10)
    a=p.parse_args()
    cv.setNumThreads(1)
    results=recover(a.delta,a.manifest,a.out,a.jobs)
    (a.out/"recovery.json").write_text(json.dumps(results,indent=2,ensure_ascii=False)+"\n")
    print(sum(r["status"]=="codex_exact" for r in results),"/",len(results),flush=True)
