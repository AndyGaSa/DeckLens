"""Full automatic scan of a local upper multiplier image and JPEG derivatives."""
import sys
from pathlib import Path
from collections import Counter
import cv2 as cv
import app

ref = {s.split("x")[1]: int(s.split("x")[0]) for s in Path(__file__).with_name("Luffy.txt").read_text().splitlines()}
image = cv.imread(sys.argv[1])
print("width,quality,mode,missing,extra,wrong_counts,total")
for width,quality in [(image.shape[1],0),(1024,75),(768,60),(600,75)]:
    frame = image
    if quality:
        frame = cv.resize(image,(width,round(width*image.shape[0]/image.shape[1])),interpolation=cv.INTER_AREA)
        frame = cv.imdecode(cv.imencode(".jpg",frame,[cv.IMWRITE_JPEG_QUALITY,quality])[1],1)
    s = app.read_print(frame,"auto")
    actual = Counter()
    for c in s["items"]:
        if not c["excluded"]:
            actual[c["id"]] += c["qty"]
    print([(k,actual[k],ref.get(k)) for k in set(actual)|set(ref) if actual[k]!=ref.get(k)],file=sys.stderr)
    print(width,quality,s["mode"],len(ref.keys()-actual.keys()),len(actual.keys()-ref.keys()),
          sum(ref[k]!=actual[k] for k in ref.keys() & actual.keys()),sum(actual.values()),sep=",",flush=True)
