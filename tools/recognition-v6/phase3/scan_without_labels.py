"""Offline inference entrypoint. This command has no label/URL input."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import tempfile
import time

ALLOWED={"alias","staged","image_sha256","domain"}


def stream_sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f,"sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def scan(args):
    import cv2 as cv
    import numpy as np
    if stream_sha(args.input)!=args.input_sha256 or stream_sha(args.lock)!=args.lock_sha256:
        raise ValueError("Manifest or asset-lock SHA mismatch")
    rows=read(args.input)
    if not rows or any(set(row)!=ALLOWED for row in rows) or len({r["alias"] for r in rows})!=len(rows):
        raise ValueError("Only a nonempty image-only manifest is allowed")
    lock=read(args.lock)
    pin=subprocess.check_output(["git","-C",str(args.repo),"rev-parse","HEAD"],text=True).strip()
    if pin!=args.commit or subprocess.check_output(["git","-C",str(args.repo),"status","--porcelain"],text=True).strip():
        raise ValueError("Unpinned or dirty scanner checkout")
    for row in rows:
        path=Path(row["staged"])
        if path.parts!=(path.name,) or stream_sha(args.images/path)!=row["image_sha256"]:
            raise ValueError("Image identity failed")
    cv.setNumThreads(2)
    cv.setRNGSeed(20261215)
    sys.path.insert(0,str(args.repo))
    results=[]
    with tempfile.TemporaryDirectory(prefix="v6-blind-scan-") as temp:
        cache=Path(temp)/"cache"
        for name,digest in lock["assets"].items():
            path=Path(name)
            if path.is_absolute() or ".." in path.parts:
                raise ValueError("Unsafe index lock path")
            frozen=args.cache/path
            if stream_sha(frozen)!=digest:
                raise ValueError("Index asset SHA mismatch")
            link=cache/path;link.parent.mkdir(parents=True,exist_ok=True);link.symlink_to(frozen)
        old=os.getcwd();os.chdir(temp)
        try:
            import vision
            vision.catalog()
            for row in rows:
                t=time.monotonic(); predicted={}
                try:
                    im=cv.imread(str(args.images/row["staged"]))
                    result=vision.analyze(im)
                    counts=Counter()
                    for item in result["items"]:
                        if not item.get("excluded"):
                            counts[item["id"]]+=item["qty"]
                    predicted=dict(status="scanned",counts=dict(counts),mode=result["mode"])
                except Exception as e:
                    predicted=dict(status="error",error_type=type(e).__name__)
                results.append(dict(alias=row["alias"],seconds=time.monotonic()-t,**predicted))
        finally:
            os.chdir(old)
    args.output.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with args.output.open("x") as f:
        json.dump(dict(input_sha256=args.input_sha256,index_lock_sha256=args.lock_sha256,
                       commit=pin,opencv=cv.__version__,numpy=np.__version__,
                       rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                       flags={k:v for k,v in os.environ.items() if k.startswith("DECKLENS_")},
                       results=results),f,indent=2)
    args.output.chmod(0o600)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("input","images","repo","cache","lock","output"):
        p.add_argument("--"+n,type=lambda x:Path(x).resolve(),required=True)
    for n in ("input-sha256","lock-sha256","commit"):
        p.add_argument("--"+n,required=True)
    scan(p.parse_args())
