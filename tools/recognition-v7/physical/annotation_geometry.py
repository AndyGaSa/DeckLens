"""Export anonymized coarse bounds; raw pixels and code maps stay local."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
from PIL import Image

FIELDS=("alias","photo_sha256","row","column","x0","y0","x1","y1",
        "visible_qty","registered_qty","label_type","training_allowed")


def export(manifest, directory, registered):
    cases=[]
    for item in manifest:
        name=Path(item["image"])
        if name.parts!=(name.name,):
            raise ValueError("Photo must be within the local fixture directory")
        path=directory/name
        with path.open("rb") as f:
            if hashlib.file_digest(f,"sha256").hexdigest()!=item["image_sha256"]:
                raise ValueError("Unexpected photo bytes")
        with Image.open(path) as im:
            w,h=im.size
        for row in item["annotations"]:
            x0,y0,x1,y1=row["pixel_stack_bbox"]
            if not (0<=x0<x1<=w and 0<=y0<y1<=h):
                raise ValueError("Annotation extends outside photo")
            is_registered=item["id"] in registered
            cases.append(dict(alias=item["id"],photo_sha256=item["image_sha256"],
                row=row["visual_row"],column=row["visual_column"],
                x0=round(x0/w,6),y0=round(y0/h,6),x1=round(x1/w,6),y1=round(y1/h,6),
                visible_qty=row["visible_qty"],registered_qty=row["reference_qty"] if is_registered else "",
                label_type="manual_visible_count_coarse_rectangle",training_allowed=False))
    return cases


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("manifest","photos","out"):
        p.add_argument("--"+n,type=Path,required=True)
    p.add_argument("--registration-receipt",type=Path,action="append",default=[])
    a=p.parse_args()
    registered={case["alias"] for receipt in a.registration_receipt for case in json.loads(receipt.read_text())["cases"]
                if case["verified_official_reference"]}
    rows=export(json.loads(a.manifest.read_text()),a.photos,registered)
    with a.out.open("x",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=FIELDS,lineterminator="\n");writer.writeheader();writer.writerows(rows)
