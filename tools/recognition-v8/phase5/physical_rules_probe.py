"""Non-training comparison of the existing V4 physical rule variants on development only."""
import argparse
from collections import Counter
import copy
from pathlib import Path
import tempfile
import os
import sys
import cv2 as cv

from benchmark import measure, read, sha, write, validate


def probe(a):
    rows=read(a.manifest)
    if sha(a.manifest)!=a.manifest_sha256:
        raise ValueError("Manifest drift")
    old=read(a.previous)["results"]
    validate([r for r,o in zip(rows[:34],old) if r["slice"]=="historical34_development"
              and o.get("mode")=="photo"],a.images)
    if len(old)!=34:
        raise ValueError("Expected complete old trace")
    sys.path.insert(0,str(a.repo))
    from vision import catalog
    from physical_count_v4 import apply_physical
    cv.setNumThreads(2)
    summary={}
    exercised=0
    with tempfile.TemporaryDirectory(prefix="v8-rules-probe-") as tmp:
        (Path(tmp)/"cache").symlink_to(a.cache,target_is_directory=True)
        before=Path.cwd()
        os.chdir(tmp)
        try:
            cards=catalog()
            for row,ref in zip(rows[:34],old):
                if row["slice"]!="historical34_development" or ref["split"]!="development" or ref["mode"]!="photo":
                    continue
                im=cv.imread(str(a.images/row["images"][0]["file"]))
                regions=[region for item in ref["per_code"] for region in item["regions"]]
                if not regions:
                    continue
                initial=Counter()
                for r in regions:
                    if not r.get("excluded"):initial[r["id"]]+=r["qty"]
                if dict(initial)!=ref["detected"]:
                    raise ValueError("Frozen scan regions no longer describe actual counts")
                exercised+=1
                values={"base":dict(initial)}
                raw=dict(mode="photo",rotation=ref["rotation"],items=regions)
                for name,signals in (("ABC_E","ABCE"),("ABD_E","ABDE"),("ABCD_E","ABCDE")):
                    shadow=apply_physical(im,copy.deepcopy(raw),cards,mode="fuse",signals=signals)
                    found=Counter()
                    for r in shadow["items"]:
                        if not r.get("excluded"):found[r["id"]]+=r["qty"]
                    values[name]=dict(found)
                for arm,got in values.items():
                    summary.setdefault(arm,Counter()).update(measure(got,ref["expected"],initial))
        finally:
            os.chdir(before)
    write(a.out,dict(scope="Existing V4 rule variants replayed on the 25 historical development photos only. "
          "Offline copy of rows; no activation, no training or reserved images.",cases=exercised,results=summary,
          manifest_sha256=sha(a.manifest),trace_sha256=sha(a.previous)))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("manifest","images","previous","repo","cache","out"):
        p.add_argument("--"+n,type=lambda x:Path(x).resolve(),required=True)
    p.add_argument("--manifest-sha256",required=True)
    probe(p.parse_args())
