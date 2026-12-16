"""Rebuild ST38 compact fallback from Bandai metadata and official PNGs."""
import hashlib
import json
from pathlib import Path
import sys
import cv2 as cv
import numpy as np
from catalog_sync import parse
from supplemental import descriptor

root = Path(sys.argv[1])
rows = parse((root/"st").read_text(),"ST38")
assert len(rows)==17
vectors=[]
for key,entry in rows.items():
    path = root/(key+".png")
    entry["sha256"]=hashlib.sha256(path.read_bytes()).hexdigest()
    vectors.append(descriptor(cv.imread(str(path))))
np.savez_compressed("st38.npz",keys=list(rows),descriptors=np.stack(vectors))
Path("st38.json").write_text(json.dumps(rows,indent=2)+"\n")
