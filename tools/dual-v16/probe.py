"""Probe the second pass with a deliberately weak wrong image match."""
import sys
import json
from pathlib import Path
import cv2 as cv
import printed_code
import vision

cards = vision.catalog()
for f in sorted(Path(sys.argv[1]).glob("OP*.png")):
    image = cv.imread(str(f))
    expected = f.stem.split("_")[0]
    for width in (600,480,400,320,240):
        im = cv.resize(image,(width,round(width*838/600)),interpolation=cv.INTER_AREA)
        for jpeg in [None,75]:
            frame = cv.imdecode(cv.imencode(".jpg",im,[cv.IMWRITE_JPEG_QUALITY,jpeg])[1],1) if jpeg else im
            row = dict(id="OP01-006",matches=3,qty=1,excluded=False,quad=[[0,0],[1,0],[1,1],[0,1]])
            printed_code.verify(frame,dict(items=[row]),cards)
            print(json.dumps(dict(print=f.stem,width=width,jpeg=jpeg,
                                  result="skip" if not row.get("printedCode") else
                                  "correct" if row["id"]==expected else "wrong")))
