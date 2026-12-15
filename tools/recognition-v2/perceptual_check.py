"""Offline cross-check. Identity requires authoritative hashes on both sides."""
import argparse
import csv
import hashlib
import io
import json
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

SIZE = (256, 360)


def verified_blob(roots, name, wanted):
    mismatches = set()
    for root in roots:
        p = root / name
        if p.is_file():
            blob = p.read_bytes()
            digest = hashlib.sha256(blob).hexdigest()
            if digest == wanted:
                return blob, sorted(mismatches)
            mismatches.add(digest)
    return None, sorted(mismatches)


def pixels(blob):
    with Image.open(io.BytesIO(blob)) as image:
        rgb = ImageOps.exif_transpose(image).convert("RGB")
        aspect = rgb.width / rgb.height
        return np.asarray(rgb.resize(SIZE, Image.Resampling.LANCZOS), dtype=np.float32), aspect


def compare_pixels(a, b):
    try:
        x, ax = pixels(a)
        y, ay = pixels(b)
    except (OSError, ValueError, Image.DecompressionBombError):
        return "ambiguous", {"reason": "decode_failed"}
    diff = np.abs(x - y).mean(axis=2)
    patches = diff.reshape(12, 30, 8, 32).mean(axis=(1, 3))
    mae = float(diff.mean())
    worst = float(patches.max())
    changed = float((diff > 25).mean())
    aspect = abs(ax / ay - 1)
    if aspect <= 0.01 and mae <= 5 and worst <= 11 and changed <= 0.01:
        label = "visually_same_or_reencoded"
    elif (mae >= 18 and changed >= 0.16) or (mae >= 9 and worst >= 38 and changed >= 0.08):
        label = "materially_different"
    else:
        label = "ambiguous"
    return label, dict(mae=mae, worst_patch_mae=worst, changed_fraction=changed, aspect_change=aspect)


def run(rows, manifest, candidates, dot_roots):
    out = []
    for row in rows:
        path, codex, dot = (row[k].strip() for k in ("archivo", "Codex_5472", "Dot_5444"))
        name = Path(path)
        if name.suffix.lower() != ".jpg":
            continue
        if name.parts != ("cards", name.name) or name.suffix.lower() != ".jpg":
            raise ValueError(f"Unexpected image path: {path}")
        if not codex or not dot or codex == dot:
            continue
        if manifest.get(path) != codex:
            raise ValueError(f"Codex manifest and CSV disagree for {path}")
        a, seen_a = verified_blob(candidates, name, codex)
        b, seen_b = verified_blob(dot_roots, name, dot)
        label, metrics = compare_pixels(a, b) if a is not None and b is not None else ("missing_comparator_bytes", {})
        out.append(dict(path=path, result=label, codex_sha256=codex, dot_sha256=dot,
                        codex_verified=a is not None, dot_verified=b is not None,
                        other_candidate_digests=seen_a, other_dot_digests=seen_b, **metrics))
    return {"counts": dict(Counter(x["result"] for x in out)), "pairs": out}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hashes", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--candidate-root", type=Path, action="append", default=[])
    parser.add_argument("--dot-root", type=Path, action="append", required=True)
    args = parser.parse_args()
    with args.hashes.open(encoding="utf-8-sig", newline="") as src:
        result = run(csv.DictReader(src), json.loads(args.manifest.read_text())["assets"],
                     args.candidate_root, args.dot_root)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
