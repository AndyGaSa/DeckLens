"""One fixed robustness transform per positive (not a new independent sample)."""
import argparse
import hashlib
import json
from pathlib import Path

import cv2 as cv


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cohort",nargs=2,action="append",required=True,
                   metavar=("IMAGE_ONLY_MANIFEST","SEALED_LABELS"))
    p.add_argument("--media",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    a.out.mkdir(mode=0o700,parents=True,exist_ok=False)
    images=[];labels=[];receipt=[]
    for manifest,private_labels in a.cohort:
        media=json.loads(Path(manifest).read_bytes())
        truth={r["alias"]:r for r in json.loads(Path(private_labels).read_bytes())}
        for row in media:
            if row["layout"]!="circle":
                continue
            name=Path(row["file"])
            if name.parts!=(name.name,):
                raise ValueError("Unsafe image basename")
            src=a.media/name
            if hashlib.sha256(src.read_bytes()).hexdigest()!=row["sha256"]:
                raise ValueError("Unauthenticated source")
            pixels=cv.imread(str(src))
            if pixels is None:
                raise ValueError("Cannot decode positive")
            variant=cv.resize(pixels,None,fx=.60,fy=.60,interpolation=cv.INTER_AREA)
            ok,encoded=cv.imencode(".jpg",variant,[cv.IMWRITE_JPEG_QUALITY,70])
            if not ok:
                raise ValueError("JPEG encoding failed")
            alias=row["alias"]+"-resize60-q70"
            dest=a.out/(alias+".jpg")
            dest.write_bytes(encoded.tobytes());dest.chmod(0o600)
            digest=hashlib.sha256(dest.read_bytes()).hexdigest()
            images.append(dict(alias=alias,layout="circle_derived",file=dest.name,sha256=digest))
            labels.append(dict(alias=alias,expected=truth[row["alias"]]["expected"],
                               qualification="Derived stress variant only, 60% INTER_AREA then JPEG q70; not independent."))
            receipt.append(dict(alias=alias,source_sha256=row["sha256"],derived_sha256=digest,
                                source_shape=list(pixels.shape),derived_shape=list(variant.shape),
                                scale=.60,interpolation="INTER_AREA",quality=70))
    for name,value in (("inputs.private.json",images),("labels.private.json",labels),("transform.json",receipt)):
        fp=a.out/name;fp.write_text(json.dumps(value,indent=2));fp.chmod(0o600)
    print("Fixed transform, derived cases:",len(images))


if __name__=="__main__":
    main()
