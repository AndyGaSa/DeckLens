"""Build from official Bandai PNG files in the supplied directory."""
import sys
import hashlib
from pathlib import Path
import cv2 as cv
import numpy as np
from supplemental import descriptor, entries

keys, vectors = [], []
for key,entry in entries().items():
    path = Path(sys.argv[1])/(key+".png")
    print(hashlib.sha256(path.read_bytes()).hexdigest(),entry["url"])
    keys.append(key)
    vectors.append(descriptor(cv.imread(str(path))))
np.savez_compressed("supplemental.npz",keys=keys,descriptors=np.stack(vectors))
