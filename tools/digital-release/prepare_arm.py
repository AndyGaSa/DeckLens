"""Dot: python3 prepare_arm.py new_development-images.json IMAGES PRIVATE_NEW_DIR
Transfer the output privately to Muse outside Git. Only public QA inputs.
Muse: use the directory as PUBLIC_QA_DIR with the original release SHA
ca267a55be8e93aa1cd03b6cd3f4629b10cc31bb and MUSE-READONLY.md.
Never publish the directory or any images. Do not mount this helper in Oracle.
"""
import hashlib
import json
import sys
from pathlib import Path

# V6 phase3/reports/genuine.json, input_locks.new_development-images
LOCK = "ea340bed7ec23e0770c4b9d9e08c6ca7732f2743e4e31d76128251b90b66ac08"
CASES = [("new-001", "digital"), ("new-017", "digital"), ("new-019", "photo")]

def prepare(manifest, images, output):
    raw = manifest.read_bytes()
    if hashlib.sha256(raw).hexdigest() != LOCK:
        raise ValueError("Expected the frozen V6 development manifest, unchanged")
    rows = {r["alias"]: r for r in json.loads(raw)}
    inputs = []
    for alias, domain in CASES:
        row = rows[alias]
        name = row["staged"]
        if Path(name).name != name or row["domain"] != domain:
            raise ValueError(alias)
        data = (images / name).read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        if digest != row["image_sha256"]:
            raise ValueError("Unexpected image bytes for " + alias)
        inputs.append((dict(staged=name, image_sha256=digest, domain=domain), data))
    output.mkdir(mode=0o700)
    for row, data in inputs:
        (output / row["staged"]).write_bytes(data)
    (output / "cases.json").write_text(json.dumps([r for r, _ in inputs], indent=2)+"\n")
    print("Prepared gold, circle and photo. Keep all four files private.")

if __name__ == "__main__":
    prepare(*map(Path, sys.argv[1:]))
