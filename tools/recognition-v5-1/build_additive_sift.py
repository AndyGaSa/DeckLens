"""Build only new SIFT vectors from a small explicit list of normalized JPGs."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

import cv2 as cv
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from geometry import extract


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prints",type=Path,required=True,help="JSON map of stable variant key to source JPEG")
    parser.add_argument("--output",type=Path,required=True)
    opt = parser.parse_args()
    prints = json.loads(opt.prints.read_text())
    if not isinstance(prints,dict) or not 1 <= len(prints) <= 128:
        raise ValueError("Expected 1..128 additional references")
    points,descs,owners,keys,receipts=[],[],[],[],{}
    for uid,(key,file) in enumerate(prints.items()):
        if not re.fullmatch(r"[A-Z0-9]+-[0-9]+(?:_[A-Za-z0-9_-]+)?",key):
            raise ValueError("Invalid print key")
        jpeg=Path(file).read_bytes()
        img=cv.imdecode(np.frombuffer(jpeg,np.uint8),cv.IMREAD_GRAYSCALE)
        if img is None or img.shape != (294,210):
            raise ValueError(f"{key}: expected canonical 210×294 crop")
        p,d=extract(img,330)
        mask=(p[:,1]<237)&((p[:,1]<118)|(p[:,1]>166))
        p,d=p[mask][:165],d[mask][:165]
        if len(p)<4:
            raise ValueError(f"{key}: insufficient descriptors")
        points.append(p);descs.append(d);owners.extend([uid]*len(p));keys.append(key)
        receipts[key]=dict(sha256=hashlib.sha256(jpeg).hexdigest(),descriptors=len(p))
    with opt.output.open("xb") as fp:
        np.savez(fp,points=np.vstack(points),vectors=np.vstack(descs),
                 owners=np.int32(owners),keys=np.array(keys))
    print(json.dumps({"prints":receipts,"delta_sha256":hashlib.sha256(
        opt.output.read_bytes()).hexdigest()},indent=2))


if __name__=="__main__":main()
