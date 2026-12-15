#!/usr/bin/env python3
"""Verify a DeckLens cache against catalog-oracle-full.json, or reproduce it.

verify:   python3 verify_or_download.py verify   --manifest catalog-oracle-full.json --root cache
download: python3 verify_or_download.py download --manifest catalog-oracle-full.json --root cache [--limit N] [--only PRINT_ID ...]

Download replicates production transforms exactly (prepare.py / regional.py):
  cards:       fetch urls_to_try in order -> cv2.imdecode(color) -> resize 210x294
               INTER_AREA -> JPEG quality 91
  regional-v1: fetch JP png -> cv2.imdecode(grayscale) -> resize 96x135
               INTER_AREA -> PNG defaults
A reproduced file is only installed if its SHA256 matches the manifest.
Mismatches are reported (upstream art may have changed) and kept as
<file>.unmatched next to the target for inspection; existing good files
are never overwritten. JPEG bytes depend on the OpenCV build: production
used OpenCV 4.12.0 / NumPy 2.2.6 / Python 3.12.16 (see manifest versions).
index.npz / local.ivf / points.npz are NOT downloaded: rebuild them with
vision.build() + geometry.build() from the verified cards, or copy the
versioned snapshot. catalog.json/model.onnx hashes are verified if present.
"""
import argparse, hashlib, json, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

UA = {"User-Agent": "DeckLens-catalog-verify/1.0"}

def sha256_bytes(b):
    return hashlib.sha256(b).hexdigest()

def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def entries(manifest):
    for c in manifest["cards"]:
        yield c, "card"
    for r in manifest["regional_v1"]:
        yield r, "regional"

def verify(manifest, root):
    ok, missing, mismatch = 0, [], []
    for e, _ in entries(manifest):
        p = root / e["file"]
        if not p.exists():
            missing.append(e["file"])
        elif sha256_file(p) != e["sha256"]:
            mismatch.append(e["file"])
        else:
            ok += 1
    cat = {}
    for name, info in manifest["catalog_files"].items():
        p = root / name
        cat[name] = ("missing" if not p.exists()
                     else "ok" if sha256_file(p) == info["sha256"] else "mismatch")
    expected = {e["file"] for e, _ in entries(manifest)}
    extra = sorted(str(p.relative_to(root)) for d in ("cards", "regional-v1")
                   for p in (root / d).glob("*") if p.is_file()
                   and str(p.relative_to(root)) not in expected) if root.exists() else []
    report = {"manifest_id": manifest["manifest_id"], "ok": ok,
              "missing": missing, "mismatch": mismatch,
              "catalog_files": cat, "extra_files": extra}
    print(json.dumps({k: (len(v) if isinstance(v, list) else v)
                      for k, v in report.items()}, indent=1))
    if missing or mismatch:
        print("missing:", missing[:20], "\nmismatch:", mismatch[:20], file=sys.stderr)
    return 0 if not missing and not mismatch else 1

def fetch(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=25) as r:
        data = r.read(18_000_001)
    if len(data) > 18_000_000:
        raise ValueError("too large")
    return data

def reproduce(e, kind):
    """Return (bytes, url) of first URL whose transform matches, else (best, url, sha)."""
    import cv2, numpy as np
    best = None
    for url in e["urls_to_try"]:
        try:
            raw = fetch(url)
            if kind == "card":
                im = cv2.imdecode(np.frombuffer(raw, np.uint8), 1)
                if im is None or not 0.62 < im.shape[1] / im.shape[0] < 0.8:
                    continue
                ok, buf = cv2.imencode(".jpg", cv2.resize(im, (210, 294),
                                        interpolation=cv2.INTER_AREA), [1, 91])
            else:
                im = cv2.imdecode(np.frombuffer(raw, np.uint8), cv2.IMREAD_GRAYSCALE)
                if im is None or not 0.68 < im.shape[1] / im.shape[0] < 0.75:
                    continue
                ok, buf = cv2.imencode(".png", cv2.resize(im, (96, 135),
                                        interpolation=cv2.INTER_AREA))
            if not ok:
                continue
            data = buf.tobytes()
            if sha256_bytes(data) == e["sha256"]:
                return data, url, e["sha256"]
            if best is None:
                best = (data, url, sha256_bytes(data))
        except Exception as exc:  # network / decode: try next URL
            print("  %s %s -> %s" % (e["print_id"], url, exc), file=sys.stderr)
    return best if best else (None, None, None)

def download(manifest, root, limit, only):
    todo = []
    for e, kind in entries(manifest):
        if only and e["print_id"] not in only:
            continue
        p = root / e["file"]
        if p.exists() and sha256_file(p) == e["sha256"]:
            continue
        todo.append((e, kind))
    if limit:
        todo = todo[:limit]
    print("to reproduce: %d" % len(todo))
    def job(item):
        e, kind = item
        data, url, got = reproduce(e, kind)
        p = root / e["file"]
        if data is not None and got == e["sha256"]:
            p.parent.mkdir(parents=True, exist_ok=True)
            tmp = p.with_suffix(p.suffix + ".tmp")
            tmp.write_bytes(data)
            tmp.replace(p)
            return (e["print_id"], "installed", url)
        if data is not None:
            p.parent.mkdir(parents=True, exist_ok=True)
            Path(str(p) + ".unmatched").write_bytes(data)
            return (e["print_id"], "hash-mismatch got=%s want=%s" % (got, e["sha256"]), url)
        return (e["print_id"], "download-failed", None)
    results = []
    with ThreadPoolExecutor(8) as pool:
        for r in pool.map(job, todo):
            results.append(r)
            print(r)
    bad = [r for r in results if r[1] != "installed"]
    print(json.dumps({"installed": len(results) - len(bad), "failed": len(bad),
                      "failures": bad}, indent=1))
    return 0 if not bad else 1

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=("verify", "download"))
    ap.add_argument("--manifest", default="catalog-oracle-full.json")
    ap.add_argument("--root", default="cache")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--only", nargs="*", default=None)
    a = ap.parse_args()
    manifest = json.loads(Path(a.manifest).read_text())
    if a.mode == "verify":
        return verify(manifest, Path(a.root))
    return download(manifest, Path(a.root), a.limit, set(a.only) if a.only else None)

if __name__ == "__main__":
    sys.exit(main())
