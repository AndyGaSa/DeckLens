"""Run from repo root with PYTHONPATH=. and the original local scan cache."""
import json
from collections import Counter
from pathlib import Path
import cv2 as cv
import numpy as np

from examples import examples
from front_search import rank_front
import vision

root = Path("cache")
results = Counter()
for example in examples():
    scan = json.loads((root / (example["scan_key"] + ".json")).read_text())
    path = root / "posts" / f'{example["id"]}-{example["index"]}.jpg'
    im = np.rot90(cv.imread(str(path)), -scan["rotation"])
    for row in scan["items"]:
        if row.get("excluded") or not row.get("quad") or row["id"] not in example["deck"]:
            continue
        q = np.array(row["quad"]) * im.shape[1::-1]
        for margin in (0, .10):
            delta = np.ptp(q,axis=0)*margin
            x,y = np.maximum(0,q.min(0)-delta).astype(int)
            u,v = (q.max(0)+delta).astype(int)
            crop = cv.resize(im[y:v,x:u],(210,294))
            front = cv.imdecode(cv.imencode(".jpg",crop,[cv.IMWRITE_JPEG_QUALITY,95])[1],1)
            ids = [k.split("_")[0] for k,_ in vision.identify([front])[0]]
            reranked = rank_front(front,ids)
            expected = row["id"]
            results[margin,"crops"] += 1
            for name,ranking in (("base",ids),("geometry",reranked)):
                results[margin,name,1] += ranking[0]==expected
                results[margin,name,6] += expected in ranking
            results[margin,"lost_top1"] += ids[0]==expected and reranked[0]!=expected
for k,v in results.items():
    print(*k,v)
