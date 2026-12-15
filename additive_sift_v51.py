"""Small exact add-on SIFT index. The immutable base never sees delta neighbors."""
from functools import lru_cache
import os

import faiss
import numpy as np


@lru_cache(maxsize=2)
def load(path):
    with np.load(path, allow_pickle=False) as store:
        p, d, owners, keys = (store[name] for name in ("points","vectors","owners","keys"))
    if (p.ndim != 2 or p.shape[1] != 2 or d.shape != (len(p),128)
            or not 1 <= len(p) <= 165*128 or owners.shape != (len(p),)
            or owners.dtype.kind not in "iu" or not 1 <= len(keys) <= 128
            or keys.ndim != 1 or keys.dtype.kind != "U" or len(set(keys)) != len(keys)
            or not np.isfinite(d).all() or not np.isfinite(p).all()
            or owners.min() < 0 or owners.max() >= len(keys)):
        raise ValueError("Invalid additive SIFT index")
    index = faiss.IndexFlatL2(128)
    index.add(np.ascontiguousarray(d,dtype=np.float32))
    return dict(points=p,owners=owners,keys=keys),index


def eligible_additions(dist, indices, base_dist, maxdist, ratio):
    # Compare additions against the fourth nearest across both pools.
    # This gate never modifies which BASE correspondences are selected.
    base = np.asarray(base_dist)
    denom = np.partition(np.concatenate([dist,base],1),3,axis=1)[:,3:4]
    return np.where((indices >= 0) & (dist < maxdist) & (dist < denom*ratio))


def matches(desc, base_dist, base_keys, maxdist, ratio):
    path = os.getenv("DECKLENS_ADDITIVE_SIFT_V51_INDEX","")
    if os.getenv("DECKLENS_ADDITIVE_SIFT_V51") != "1":
        return None
    if not path:
        raise ValueError("Experimental additive route requires an explicit index")
    data,index = load(path)
    if set(data["keys"]) & set(base_keys):
        raise ValueError("Delta must not replace an immutable reference key")
    distances, indices = index.search(desc,4)
    ii,jj = eligible_additions(distances,indices,base_dist,maxdist,ratio)
    return data,ii,indices[ii,jj]
