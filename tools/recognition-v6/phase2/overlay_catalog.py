"""Append verified catalogue print references without changing frozen index prefixes."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

import cv2 as cv
import faiss
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
import geometry
import vision

ASSETS = ("catalog.json", "index.npz", "points.npz", "local.ivf", "model.onnx")
KEY = re.compile(r"(?:OP|EB|ST|PRB)\d{2}-\d{3}|P-\d{3}")
PRINT = re.compile(r"((?:OP|EB|ST|PRB)\d{2}-\d{3}|P-\d{3})(?:_[A-Za-z0-9_-]+)?")
EVIDENCE = {"catalog_exact_url", "official_exact_print", "verified_equivalent_print"}


def file_sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def validate(rows, corpus, folder, keys):
    seen = set()
    for r in rows:
        key, code = r["key"], r["code"]
        match = PRINT.fullmatch(key)
        if not (match and match[1] == code and KEY.fullmatch(code) and r["evidence"] in EVIDENCE):
            raise ValueError(f"{key}: missing exact-print evidence or mismatched code")
        if key in seen or key in keys:
            raise ValueError(f"{key}: duplicate or already indexed")
        if code not in corpus or corpus[code]["id"] != code:
            raise ValueError(f"{key}: code not in frozen catalogue")
        if key in corpus and corpus[key]["id"] != code:
            raise ValueError(f"{key}: inconsistent frozen metadata")
        relative = Path(r["file"])
        if relative.is_absolute() or ".." in relative.parts:
            raise ValueError("Asset paths must stay inside the staging directory")
        local = (folder / relative).resolve(strict=True)
        if not local.is_relative_to(folder) or local.stat().st_size > 10 * 1024 * 1024:
            raise ValueError(f"{key}: unexpected asset path or size")
        if file_sha(local) != r["sha256"]:
            raise ValueError(f"{key}: bytes do not match receipt")
        seen.add(key)
        yield r, local


def build(base, destination, rows, folder, before):
    if not rows:
        raise ValueError("At least one evidenced addition is required")
    expected = before["assets"]
    for k in ASSETS:
        if file_sha(base / k) != expected[k]:
            raise ValueError(f"Frozen input checksum differs: {k}")
    with np.load(base / "index.npz", allow_pickle=False) as g:
        keys, vectors = g["keys"], g["vectors"]
    with np.load(base / "points.npz", allow_pickle=False) as g:
        pointkeys, points, owners = g["keys"], g["points"], g["owners"]
    if not np.array_equal(keys, pointkeys):
        raise ValueError("Index and SIFT metadata key mismatch")
    meta = json.loads((base / "catalog.json").read_bytes())
    staged = list(validate(rows, meta, folder, set(keys)))
    cv.setNumThreads(2)
    faiss.omp_set_num_threads(2)
    ivf = faiss.read_index(str(base / "local.ivf"))
    if ivf.ntotal != len(points) or len(owners) != len(points):
        raise ValueError("Frozen IVF and point counts differ")
    dst = destination
    dst.mkdir()
    for name in ("model.onnx", "regional-v1"):
        path = base / name
        if path.exists():
            (dst / name).symlink_to(path)
    (dst / "cards").mkdir()
    for p in (base / "cards").glob("*.jpg"):
        (dst / "cards" / p.name).symlink_to(p)
    new_points, new_vecs, new_ids, images, receipt = [], [], [], [], []
    old_root = vision.ROOT
    vision.ROOT = dst
    vision.net.cache_clear()
    try:
        for i, (row, local) in enumerate(staged, len(keys)):
            key, code = row["key"], row["code"]
            image = cv.imread(str(local), cv.IMREAD_COLOR)
            if image is None or min(image.shape[:2]) < 90:
                raise ValueError(f"{key}: unreadable or undersized image")
            norm = cv.resize(image, (210, 294), interpolation=cv.INTER_AREA)
            jpg = dst / "cards" / f"{key}.jpg"
            if jpg.exists():
                raise ValueError(f"{key}: would overwrite frozen artwork")
            if not cv.imwrite(str(jpg), norm, [cv.IMWRITE_JPEG_QUALITY, 96]):
                raise OSError("Normalized output could not be written")
            p, d = geometry.extract(cv.imread(str(jpg), 0), 330)
            keep = (p[:, 1] < 237) & ((p[:, 1] < 118) | (p[:, 1] > 166))
            p, d = p[keep][:165], d[keep][:165]
            if len(d) < 4:
                raise ValueError(f"{key}: insufficient geometric features")
            new_points.append(p); new_vecs.append(d); new_ids.extend([i] * len(d))
            images.append(cv.imread(str(jpg)))
            meta[key] = {**meta.get(key, meta[code]), "id": code, "url": row["url"]}
            receipt.append({k: row[k] for k in ("key", "code", "url", "sha256", "evidence")} |
                           {"normalized_jpg_sha256": file_sha(jpg), "sift_descriptors": len(d)})
        # Bound inference batch memory for larger addition sets.
        embedding = np.vstack([vision.features(images[i:i+16]) for i in range(0, len(images), 16)])
    finally:
        vision.ROOT = old_root
        vision.net.cache_clear()
    expanded_keys = np.concatenate((keys, [r["key"] for r in rows]))
    ivf.add(np.vstack(new_vecs))
    np.savez(dst / "index.npz", keys=expanded_keys, vectors=np.vstack((vectors, embedding)))
    np.savez(dst / "points.npz", keys=expanded_keys, points=np.vstack((points, *new_points)),
             owners=np.r_[owners, np.int32(new_ids)])
    faiss.write_index(ivf, str(dst / "local.ivf"))
    (dst / "catalog.json").write_text(json.dumps(meta))
    return {"base_indexed": len(keys), "candidate_indexed": len(expanded_keys),
            "old_prefix_unchanged": True, "platform": sys.platform, "added": receipt,
            "assets": {k: file_sha(dst / k) for k in ASSETS},
            "opencv": cv.__version__, "numpy": np.__version__, "faiss": faiss.__version__}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "out", "plan", "files", "base-lock", "receipt"):
        parser.add_argument("--" + name, type=Path, required=True)
    opt = parser.parse_args()
    base, dest = (p.resolve() for p in (opt.base, opt.out))
    if dest.is_relative_to(base):
        parser.error("Use a fresh destination outside the frozen base")
    with opt.receipt.open("x") as f:
        report = build(base, dest, json.loads(opt.plan.read_bytes()), opt.files.resolve(),
                       json.loads(opt.base_lock.read_bytes()))
        json.dump(report, f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main()
