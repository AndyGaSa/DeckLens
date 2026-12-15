"""Private offline single baseline scan plus bounded local shadow, no label input."""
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

import cv2 as cv
from omission_recovery_v9 import inspect


def digest(path):
    with open(path,"rb") as f:return hashlib.file_digest(f,"sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def live(result):
    c=Counter()
    for r in result["items"]:
        if not r.get("excluded"):c[r["id"]]+=int(r["qty"])
    return dict(c)


def run(a):
    rows=read(a.inputs); lock=read(a.lock)
    chosen=[r for r in rows if r["alias"] in a.case and "development" in r["slice"]]
    if set(a.case)!={r["alias"] for r in chosen} or any(len(r["images"])!=1 for r in chosen):
        raise ValueError("Selected rows must be explicit signed historical/dev single-photo records")
    if any("expected" in r for r in chosen):
        raise ValueError("No truth in inference input")
    if any(k.startswith("DECKLENS_") for k in os.environ):
        raise ValueError("Holdout runner needs clean experiment flags")
    settings={"DECKLENS_STABLE_SPAN_RETRY_V51":"1","DECKLENS_DIGITAL_QUANTITY_V7":"candidate",
              "DECKLENS_DIGITAL_QUANTITY_V8":"shadow","DECKLENS_DIGITAL_PROMO_V8":"shadow"}
    os.environ.update(settings)
    import numpy as np
    if a.weak and not a.reuse_scan:
        raise ValueError("Weak local test requires retained frozen regions; no repeat global scan")
    retained={r["case"]:r for r in read(a.reuse_scan)["rows"]} if a.reuse_scan else {}
    cv.setNumThreads(2)
    sys.path.insert(0,str(a.repo))
    summary=[]
    with tempfile.TemporaryDirectory(prefix="v9-local-omission-") as work:
        work=Path(work)
        for key,d in lock["assets"].items():
            src=a.cache/key
            if digest(src)!=d:raise ValueError("frozen cache mismatch")
            dest=work/"cache"/key
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.symlink_to(src)
        old=os.getcwd();os.chdir(work)
        try:
            import vision
            from geometry import library
            catalogue=vision.catalog()
            for row in chosen:
                x=row["images"][0]
                path=a.photos/x["file"]
                if digest(path)!=x["sha256"]:raise ValueError("frozen development photo SHA mismatch")
                im=cv.imread(str(path))
                cv.setRNGSeed(20261215)
                if retained:
                    old_case=retained[row["alias"]]
                    if old_case["photo_sha256"]!=x["sha256"]:raise ValueError("Stored geometry/image mismatch")
                    scan=dict(mode=old_case["mode"],rotation=old_case["rotation"],items=old_case["regions"])
                    if live(scan)!=old_case["base"]:raise ValueError("Stored geometry/live count mismatch")
                else:
                    scan=vision.analyze(im)
                before=live(scan);t=time.monotonic()
                if not a.weak:
                    proposals=inspect(im,scan,catalogue,library,a.cache/"cards",vision.copies)
                else:
                    from weak_pose_v9 import inspect_weak
                    oriented=np.ascontiguousarray(np.rot90(im,-scan["rotation"]))
                    dims=np.float32(oriented.shape[:2][::-1])
                    uses_dice=sum(bool(vision.die(oriented,np.float32(item["quad"])*dims))
                                  for item in scan["items"] if item.get("quad") and not item.get("excluded"))>=3
                    def estimate(frame,q,code):
                        if uses_dice:
                            dice=vision.recover_die(frame,q)
                            if dice and dice<=vision.allowed_copies(code):
                                return int(dice)
                        return int(vision.copies(frame,q,code))
                    proposals=inspect_weak(im,scan,catalogue,library,a.cache/"cards",estimate,vision.identify)
                elapsed=time.monotonic()-t
                if before!=live(scan):raise ValueError("live mutation")
                summary.append(dict(case=row["alias"],photo_sha256=x["sha256"],mode=scan["mode"],rotation=int(scan["rotation"]),
                                    base=before,regions=[{k:r.get(k) for k in ("id","qty","quad","excluded","matches")} for r in scan["items"]],
                                    ms=elapsed*1000,**proposals))
                print(row["alias"],proposals["state"],proposals["rois_tested"],flush=True)
        finally:os.chdir(old)
    a.out.write_text(json.dumps(dict(commit=subprocess.check_output(["git","-C",str(a.repo),"rev-parse","HEAD"],text=True).strip(),
      flags=settings,opencv=cv.__version__,index_lock_sha256=digest(a.lock),images_manifest_sha256=digest(a.inputs),
      shadow_engine_sha256=digest(Path(__file__).with_name("weak_pose_v9.py" if a.weak else "omission_recovery_v9.py")),
      reused_baseline_sha256=digest(a.reuse_scan) if a.reuse_scan else None,
      peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,rows=summary),indent=2))
    a.out.chmod(0o600)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("inputs","photos","repo","cache","lock","out"):
        p.add_argument("--"+n,type=lambda x:Path(x).resolve(),required=True)
    p.add_argument("--case",action="append",required=True)
    p.add_argument("--reuse-scan",type=lambda x:Path(x).resolve())
    p.add_argument("--weak",action="store_true")
    run(p.parse_args())
