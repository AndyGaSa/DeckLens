"""Reproduce the offline V5 overlays and optional four development cases."""
import argparse
import hashlib
import json
from pathlib import Path

from art_full_photo import overlay
from check_freeze import RECEIPT, require_equal


PLAN = Path(__file__).parent / "reports" / "art-catalog-plan.json"


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read(path):
    return json.loads(path.read_bytes())


def make_trial(opts):
    plan, freeze = read(PLAN), read(RECEIPT)
    manifest, lock = opts.manifest.resolve(), opts.lock.resolve()
    cache, art, dest = opts.cache.resolve(), opts.art.resolve(), opts.out.resolve()
    require_equal(digest(manifest), freeze["manifest_sha256"], "frozen manifest")
    require_equal(digest(lock), freeze["cache_lock_sha256"], "frozen lock")
    assets, photos = (read(lock)[k] for k in ("assets", "images"))
    for rel, sha in assets.items():
        require_equal(digest(cache / rel), sha, rel)
    addition_rows = []
    for key in plan["arms"][opts.variant]:
        r = plan["sources"][key]
        path = (cache if r["from_catalog"] else art) / r["file"]
        require_equal(digest(path), r["sha256"], key)
        addition_rows.append((key, r["code"], path))
    if opts.reverse:
        addition_rows.reverse()
    if opts.case_list:
        cases = []
        pending = dict(plan["dev_hash_to_code"])
        for row in read(manifest):
            if row["split"] != "development":
                continue
            code = pending.pop(photos[row["image"]], None)
            if code:
                cases.append(row | {"audit_codes": [code]})
        if pending or len(cases) != len(plan["dev_hash_to_code"]):
            raise ValueError("Not all locked development rows were found")
        if opts.case_list.exists():
            raise ValueError("Refusing to overwrite an existing case list")
    if len(addition_rows) != len(set(k for k, _, _ in addition_rows)):
        raise ValueError("Duplicate print keys")
    overlay(cache, dest, addition_rows)
    if opts.case_list:
        with opts.case_list.open("x") as f:
            json.dump(cases, f, indent=2)
            f.write("\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for n in ("manifest", "lock", "cache", "art", "out"):
        p.add_argument("--" + n, type=Path, required=True)
    p.add_argument("--variant", choices=("initial", "corrected", "control"), required=True)
    p.add_argument("--reverse", action="store_true")
    p.add_argument("--case-list", type=Path)
    make_trial(p.parse_args())
