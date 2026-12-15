"""Cross-check the expanded lock against full Muse SHA-256 manifest or QA CSV excerpt."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import sys

HEX=re.compile(r"[a-fA-F0-9]{64}")


def compare(dot,other,complete):
    keys=set(other)
    if complete: keys.update(dot)
    for path in sorted(keys):
        left,right=dot.get(path),other.get(path)
        if right is not None and (not isinstance(right,str) or not HEX.fullmatch(right)):
            raise ValueError(f"{path}: not a SHA-256")
        status=("only_muse" if left is None else "only_expanded" if right is None
                else "equal" if left.lower()==right.lower() else "different")
        yield [path,status,left or "",right or ""]


def canonical_assets(manifest):
    if "assets" in manifest:
        return manifest["assets"]
    entries={}
    for section in ("cards","regional_v1"):
        for row in manifest[section]:
            key=row["file"]
            if key in entries:
                raise ValueError(f"duplicate canonical path: {key}")
            entries[key]=row
    for name in ("catalog.json","index.npz","local.ivf","points.npz","model.onnx"):
        entries[name]=manifest["catalog_files"][name]
    lines="".join(f"{p}\0{r['sha256']}\0{r['size']}\n" for p,r in sorted(entries.items()))
    digest=hashlib.sha256(lines.encode()).hexdigest()
    if digest!=manifest.get("manifest_id"):
        raise ValueError("canonical Muse manifest ID mismatch")
    return {p:r["sha256"] for p,r in entries.items()}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--expanded-lock",type=Path,required=True)
    other=p.add_mutually_exclusive_group(required=True)
    other.add_argument("--cross-csv",type=Path)
    other.add_argument("--muse-manifest",type=Path)
    a=p.parse_args()
    mine=json.loads(a.expanded_lock.read_text())["assets"]
    if a.muse_manifest:
        muse=json.loads(a.muse_manifest.read_text())
        theirs=canonical_assets(muse)
        mine=mine | {"photo/"+k:v for k,v in json.loads(a.expanded_lock.read_text()).get("images",{}).items() if "images" in muse}
        theirs=theirs | {"photo/"+k:v for k,v in muse.get("images",{}).items()}
    else:
        with a.cross_csv.open(encoding="utf-8-sig",newline="") as file:
            theirs={r["archivo"]:r["Muse_5476"] for r in csv.DictReader(file) if r["Muse_5476"]}
    w=csv.writer(sys.stdout,lineterminator="\n")
    w.writerow(["asset","status","expanded_sha256","muse_sha256"])
    w.writerows(compare(mine,theirs,complete=bool(a.muse_manifest)))
