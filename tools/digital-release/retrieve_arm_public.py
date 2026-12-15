"""Reproduce the exact three already-public ARM smoke files outside Oracle."""
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

CASES = (
    ("new-001.jpg", "digital", "3223b6e68274edf79331e7ad81d08a7b529e743c948fbd306632dd1662b31d78",
     "https://chalciporus.us-west.host.bsky.network/xrpc/com.atproto.sync.getBlob?did=did%3Aplc%3Ahw464b5azqkhh4jafel3jukp&cid=bafkreibseo3onatu5x3zgmphvwa5bct3kkphipeur66tazrs3ulgfmy5pa"),
    ("new-017.jpg", "digital", "14b9850223d520c2c7cedef95bda0ee397b05e4cb9afdc1b67f6858a350f341f",
     "https://pbs.twimg.com/media/HY6cXRmWIAAVG0T.jpg?name=orig"),
    ("new-019.jpg", "photo", "304ff477f98c0b1f7dd1f756bf2e7930ac363d8932f2557226b1930a84bfa9d7",
     "https://pbs.twimg.com/media/HTyMCJ3aMAAo2_n.jpg?name=orig"),
)
CIRCLE_ORIGIN = "9dfbfd917eb1a4cb201899d96a77a7f387fbb3ff5174a686377c0eb9e8a64a45"
MANIFEST = "9c2b028c56944ef2a6394cc340fe4da89513d23f83d798c5d2c382a895b937ee"


def prepare(output):
    os.umask(0o077)
    parent = output.parent
    if output.exists():
        raise FileExistsError(output)
    with tempfile.TemporaryDirectory(prefix=".arm-gold-private-", dir=parent) as work:
        staging = Path(work) / "bundle"
        staging.mkdir(mode=0o700)
        rows = []
        for name, domain, expected, url in CASES:
            path = staging / name
            subprocess.run(["curl", "-q", "--fail", "--silent", "--show-error",
                            "--proto", "=https", "--proto-redir", "=https", "--location",
                            "--max-redirs", "2", "--max-time", "25",
                            "--max-filesize", "12000000", "--output", str(path), url],
                           check=True)
            data = path.read_bytes()
            if name == "new-017.jpg":
                # V6 frozen circle is the exact JPEG produced by sources.photo.
                # Header checks pin the known original first; never normalize
                # or silently accept a replacement upload.
                if hashlib.sha256(data).hexdigest() != CIRCLE_ORIGIN:
                    raise ValueError(f"{name}: published original changed; stop")
                from PIL import Image, ImageOps
                out = io.BytesIO()
                with Image.open(io.BytesIO(data), formats=("JPEG",)) as original:
                    if original.size != (828, 1792):
                        raise ValueError(f"{name}: unexpected dimensions; stop")
                    ImageOps.exif_transpose(original).convert("RGB").save(out, format="JPEG", quality=96)
                data = out.getvalue()
                path.write_bytes(data)
            if hashlib.sha256(data).hexdigest() != expected or not data.startswith(b"\xff\xd8"):
                raise ValueError(f"{name}: origin bytes do not match frozen input; stop")
            rows.append(dict(staged=name, image_sha256=expected, domain=domain))
        manifest = (json.dumps(rows, indent=2) + "\n").encode()
        if hashlib.sha256(manifest).hexdigest() != MANIFEST:
            raise ValueError("Unexpected manifest digest")
        (staging / "cases.json").write_bytes(manifest)
        os.rename(staging, output)
    print("Three frozen originals verified; keep the directory private.")


if __name__ == "__main__":
    if len(sys.argv) != 2 or not shutil.which("curl"):
        raise SystemExit("Usage: python3 retrieve_arm_public.py NEW_PRIVATE_DIR (curl required).")
    prepare(Path(sys.argv[1]).absolute())
