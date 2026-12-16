"""Known development labels from inspection and reference metadata, before EXIF correction."""
from collections import Counter
import json
from pathlib import Path
import sys
from PIL import Image
from examples import examples

counts = Counter()
def add(path,kind):
    with Image.open(path) as im:
        shape = "wide" if im.width>im.height else "tall" if im.width<im.height else "square"
    counts[kind,shape]+=1

for i,e in enumerate(examples()):
    add(Path(sys.argv[1])/f"{e['id']}-{e['index']}.jpg", "digital" if i in (0,1,4,10) else "photo")
for r in json.loads(Path("development15.json").read_text()):
    add(Path(sys.argv[2])/(r['url'].split('/')[-1]+"-0.jpg"),"photo")
for pid in ["2079061680676311426","2081372116172075488"]:
    add(Path(sys.argv[2])/(pid+"-0.jpg"),"digital")
for f,k in [("2132985272514076858-1","digital"),("2133106568329928782-0","digital"),("2133098855126479260-1","photo")]:
    add(Path("cache/posts")/(f+".jpg"),k)
print(counts)
