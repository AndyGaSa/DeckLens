"""Recompute the non-mutating proposal pass from a frozen baseline result."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import sys
import time

import cv2 as cv
import numpy as np


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("repo","baseline","cache","photos","out"):
        p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--ocr",action="store_true")
    a=p.parse_args()
    sys.path[:0]=[str(a.repo.resolve()),str(a.repo.resolve()/"tools/recognition-v2")]
    import vision
    from bench import asset_paths,sha,write
    from quad_verify import verify
    locked=json.loads(a.baseline.read_text())
    actual={str(f.relative_to(a.cache)):sha(f) for f in asset_paths(a.cache)}
    if locked["lock"]["assets"] != actual:
        raise ValueError("frozen cache mismatch")
    vision.ROOT=a.cache.resolve()
    vision.CARDS=vision.ROOT/"cards"
    cv.setNumThreads(2)
    start=time.monotonic()
    for r in locked["results"]:
        if r["status"]!="scanned" or r.get("mode")!="photo":
            continue
        path=a.photos/r["image"]
        if hashlib.sha256(path.read_bytes()).hexdigest()!=locked["lock"]["images"].get(path.name):
            raise ValueError("frozen photo mismatch")
        src=cv.imread(str(path))
        frame=np.ascontiguousarray(np.rot90(src,-r["rotation"]))
        items=[]
        for code in r["per_code"]:
            for region in code["regions"]:
                if region.get("reason")!="Segunda imagen":
                    items.append(region)
        t=time.perf_counter()
        r["quadV3"]=verify(frame,items,vision.catalog(),vision.identify,vision.warp,ocr=a.ocr)
        r["quadV3Meta"]={"duration_seconds":time.perf_counter()-t,"coordinate_system":"normalized_rotated",
                       "source_size":[src.shape[1],src.shape[0]],"frame_size":[frame.shape[1],frame.shape[0]],
                       "clockwise_quarter_turns":r["rotation"]}
    usage=resource.getrusage(resource.RUSAGE_SELF)
    locked["measurements"].update(process_peak_rss_kib=usage.ru_maxrss,
        wall_seconds_including_diagnostics=time.monotonic()-start,
        scope="proposal_replay_only_reusing_baseline_items")
    locked["scope"]="proposal_replay_only_reusing_baseline_items"
    write(a.out,locked)


if __name__=="__main__":
    main()
