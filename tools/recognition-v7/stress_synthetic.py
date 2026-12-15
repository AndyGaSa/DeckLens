"""Measure compression and scale with fixed known quads; not a detection test."""
import argparse
import json
from pathlib import Path
import sys
import cv2 as cv

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT),str(ROOT/"tests")]
from test_digital_quantity_v7 import sample,reader


def stress():
    frame, scan, cards=sample()
    rows=[]
    for scale in (1.0,.8,.6,.5,.4):
        for jpeg_quality in (92,72,48):
            small=cv.resize(frame,None,fx=scale,fy=scale,interpolation=cv.INTER_AREA)
            jpg=cv.imencode(".jpg",small,[cv.IMWRITE_JPEG_QUALITY,jpeg_quality])[1]
            restored=cv.imdecode(jpg,cv.IMREAD_COLOR)
            layout,picked=reader.project(restored,scan,cards)
            rows.append(dict(scale=scale,jpeg_quality=jpeg_quality,layout=layout,
                             read=len(picked),abstained=12-len(picked),
                             wrong=sum(e["quantity"]!=i%4+1 for i,e in picked.items())))
    return dict(scope="1 synthetic gold-pill fixture, fixed quads, no model tuning or selection",
                opencv=cv.__version__,variants=rows)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    with a.out.open("x") as f:
        json.dump(stress(),f,indent=2);f.write("\n")
