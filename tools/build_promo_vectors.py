from pathlib import Path
import cv2 as cv
import numpy as np
import vision

files = sorted(Path("cache/promos").glob("*.webp"))
keys = ["_p".join(f.stem.rsplit("-", 1)) for f in files]
images = [cv.imread(str(f)) for f in files]
np.savez_compressed("promo_vectors.npz", keys=keys, vectors=vision.features(images))
