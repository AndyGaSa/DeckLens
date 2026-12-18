import json
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse

import cv2 as cv
import faiss
import numpy as np


PACK = Path(__file__).with_name("print_index.npz")


@lru_cache(maxsize=1)
def sources():
    path = PACK.parent / "tools" / "print_sources.json"
    hosts = {"cdn.tcg-m.com", "tcgplayer-cdn.tcgplayer.com", "product-images.tcgplayer.com"}
    urls = {}
    for entry in json.loads(path.read_text()):
        url = urlparse(entry["url"])
        if url.scheme == "https" and url.netloc in hosts:
            urls[entry["key"]] = entry["url"]
    return urls


def signature(tile):
    gray = cv.cvtColor(tile, cv.COLOR_BGR2GRAY)
    art = np.vstack((gray[39:112, 16:194], gray[168:211, 16:194]))
    return cv.resize(art, (24, 16), interpolation=cv.INTER_AREA)


def similarity(observed, expected):
    a = observed.astype(np.float32) - observed.mean()
    b = expected.astype(np.float32) - expected.mean()
    return float(np.sum(a * b) / max(np.linalg.norm(a) * np.linalg.norm(b), 1))


@lru_cache(maxsize=1)
def load(base):
    with np.load(PACK, allow_pickle=False) as archive:
        packed = archive["descriptors"]
        vectors = np.empty((len(packed), 128), np.float32)
        vectors[:, ::2] = packed >> 4
        vectors[:, 1::2] = packed & 15
        vectors /= np.maximum(np.linalg.norm(vectors, axis=1, keepdims=True), 1)
        index = faiss.IndexIVFFlat(faiss.clone_index(base.quantizer), 128, base.nlist)
        index.nprobe = base.nprobe
        index.add(vectors)
        keys = archive["keys"].tolist()
        data = dict(keys=keys, points=archive["points"].astype(np.float32) / 8,
                    owners=archive["owners"].astype(np.int32))
        references = dict(zip(keys, archive["signatures"], strict=True))
        return data, index, references


def accepts(votes, score):
    return votes >= 8 and (score >= 0.45 or (votes >= 12 and score >= 0.25))


def conflicts(hits, votes, key, quad, score):
    from geometry import aligned

    center = quad.mean(0)
    width = np.linalg.norm(quad[0] - quad[1])
    occupied = (
        (count, name, other) for count, name, other in hits
        if np.linalg.norm(other.mean(0) - center) < width * 0.48 and aligned(quad, other)
    )
    best = max(occupied, key=lambda match: match[0], default=None)
    if best is None:
        return False
    previous, other_key, other = best
    offset = np.linalg.norm(other.mean(0) - center)
    if offset >= np.linalg.norm(other[0] - other[1]) * 0.48:
        return True
    if key.split("_")[0] == other_key.split("_")[0]:
        return offset < width * 0.12 or score < 0.8 or votes < previous * 2
    return score < 0.65 or votes <= previous * 1.4


def recover(image, hits, base, points, descriptors, scale, nearest):
    from geometry import _vote
    from vision import catalog, warp

    data, index, references = load(base)
    height, width = image.shape[:2]
    candidates, _ = _vote(
        data, index, points, descriptors, scale, width, height, 0, False, nearest
    )
    recovered = []
    for votes, key, quad in candidates:
        if key.split("_")[0] not in catalog():
            continue
        observed = signature(warp(image, quad))
        score = similarity(observed, references[key])
        if accepts(votes, score) and not conflicts(hits, votes, key, quad, score):
            recovered.append((votes, key, quad))
    return recovered
