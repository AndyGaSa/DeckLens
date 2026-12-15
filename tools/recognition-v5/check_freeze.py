"""Verify the frozen baseline corpus and code before running any V5 experiment."""
import argparse
import collections
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
RECEIPT = Path(__file__).parent / "reports" / "freeze.json"


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def require_equal(actual, expected, description):
    if actual != expected:
        raise ValueError(f"{description}: mismatch")


def check_code(root, freeze):
    for name, sha in freeze["code"].items():
        require_equal(digest(root / name), sha, name)


def check_inputs(root, freeze, manifest, lock, cache, photos):
    # Check manifest and lock bytes before inspecting image paths. Never consult
    # a directory listing or decode, touch, or hash any of the held-out photos.
    require_equal(digest(manifest), freeze["manifest_sha256"], "manifest")
    require_equal(digest(lock), freeze["cache_lock_sha256"], "lock")
    plan = json.loads(manifest.read_bytes())
    frozen = json.loads(lock.read_bytes())
    held_out = json.loads((root / "tools/detection-v3/reports/holdout-reservation.json").read_bytes())
    locked = set(frozen["images"])
    planned = {r[k] for r in plan for k in ("image", "leader_image") if r.get(k)}
    require_equal(planned, locked, "image set")
    require_equal(not locked.intersection(r["image"] for r in held_out), True, "holdout exclusion")
    require_equal(
        not set(frozen["images"].values()).intersection(r["image_sha256"] for r in held_out),
        True,
        "holdout content exclusion",
    )
    require_equal(collections.Counter(r["split"] for r in plan), freeze["splits"], "splits")
    require_equal(len(locked), freeze["photo_count"], "photo count")
    for folder, entries in [(cache, frozen["assets"]), (photos, frozen["images"])]:
        for name, sha in entries.items():
            require_equal(digest(folder / name), sha, name)
    return len(frozen["assets"]), len(locked)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    for name in ("manifest", "lock", "cache", "photos"):
        parser.add_argument("--" + name, type=Path)
    args = parser.parse_args()
    freeze = json.loads(RECEIPT.read_bytes())
    check_code(args.root, freeze)
    inputs = [args.manifest, args.lock, args.cache, args.photos]
    if any(inputs) and not all(inputs):
        parser.error("provide all four baseline inputs or none for code-only check")
    result = {"code_verified": len(freeze["code"]), "input_bytes_verified": False}
    if all(inputs):
        assets, images = check_inputs(args.root, freeze, *inputs)
        result.update(input_bytes_verified=True, cache_assets=assets, benchmark_photos=images, holdouts_read=0)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    main()
