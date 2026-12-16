"""Offline evaluation. Uses local X images and existing V14 cache, never production."""
import csv
import json
from pathlib import Path
import shutil
import sys
import tempfile
import time
from unittest.mock import patch

import cv2 as cv
import examples
import idle_training as w
import learning
import quantity
import sources
import vision


def evaluate(base, posts, analyze=w.analyze_photo):
    def fetch(url):
        _, pid = sources.parse_url(url)
        shutil.copyfile(posts/(pid+"-0.jpg"), sources.POSTS/(pid+"-0.jpg"))
        return json.loads((posts/(pid+".json")).read_text())

    report = {}
    catalog = vision.catalog()
    now = int(time.time()) - 100
    with tempfile.TemporaryDirectory() as tmp, patch.object(w,"ROOT",Path(tmp)), \
         patch.object(w,"DB",Path(tmp)/"worker.db"), patch.object(sources,"post",fetch), \
         patch.object(w,"analyze_photo",analyze):
        with w.database() as db:
            for i,e in enumerate(examples.examples()):
                scan = json.loads((base/(e["scan_key"]+".json")).read_text())
                im = cv.imread(str(base/"posts"/f'{e["id"]}-{e["index"]}.jpg'))
                labels = w.labels_for(learning.describe(im,scan),e["deck"],catalog,seed=True)
                w.store(db,"seed:"+e["scan_key"],e["author"],labels,now+i,e["url"])
        for arm in ["baseline","expanded"]:
            if arm == "expanded":
                for i,row in enumerate(w.development()):
                    with w.database() as db:
                        assert w.try_development(db, now+20+i, vision.catalog)
            diag = {}
            cases = w.cases()
            quantity.train(cases,report=diag)
            report[arm] = dict(labels=len(cases),**diag)
        with w.database() as db:
            rows = db.execute("""SELECT q.id,exact,missing,extra,quantities,count(l.code),
                sum(case when guessed<>truth then 1 else 0 end)
                FROM quality q LEFT JOIN labels l ON q.id=l.id GROUP BY q.id ORDER BY q.id""").fetchall()
            assert len(rows)==len(w.development())
            with open(Path(__file__).with_name("matrix.csv"),"w") as f:
                out = csv.writer(f,lineterminator="\n")
                out.writerow(["case","exact","missing","extra","quantity_errors","eligible","disagreements"])
                out.writerows(rows)
            report["development"] = w.quality_snapshot(db)
    Path(__file__).with_name("results.json").write_text(json.dumps(report,indent=2)+"\n")
    print(report)

if __name__ == "__main__":
    if len(sys.argv)==2:
        with tempfile.TemporaryDirectory() as tmp, patch.object(sources,"POSTS",Path(tmp)):
            for row in w.development():
                sources.post(row["url"])
            evaluate(Path(sys.argv[1]),Path(tmp))
    else:
        evaluate(Path(sys.argv[1]), Path(sys.argv[2]))
