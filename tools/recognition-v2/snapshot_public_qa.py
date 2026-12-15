"""Copy only public benchmark inputs, never a service cache wholesale."""

import argparse
import json
from pathlib import Path
import shutil

from bench import validate_manifest

REQUIRED = ("catalog.json", "model.onnx", "index.npz", "local.ivf", "points.npz")


def snapshot(source, to, manifest, photos=None):
    rows = validate_manifest(json.loads(manifest.read_text()))
    if to.exists() or source.resolve() in to.resolve().parents:
        raise ValueError("use a new snapshot folder outside the source cache")
    to.mkdir(parents=True)
    for name in REQUIRED:
        shutil.copy2(source / name, to / name)
    for directory, suffixes in (("cards", {".jpg"}), ("regional-v1", {".png",".jpg"})):
        original = source / directory
        if directory == "cards" and not original.is_dir():
            raise ValueError("source cache has no card art")
        if original.is_dir():
            (to / directory).mkdir()
            for file in sorted(original.iterdir()):
                if file.is_file() and file.suffix.lower() in suffixes:
                    shutil.copy2(file, to / directory / file.name)
    (to / "posts").mkdir()
    photos = photos or source / "posts"
    names = {n for r in rows for n in (r["image"], r.get("leader_image")) if n}
    for name in sorted(names):
        if (photos / name).is_file():
            shutil.copy2(photos / name, to / "posts" / name)
    missing = sorted(names - {p.name for p in (to / "posts").iterdir()})
    return {"photos":len(names)-len(missing),"missing":missing}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--photos", type=Path)
    args = parser.parse_args()
    print(json.dumps(snapshot(args.source,args.out,args.manifest,args.photos)))


if __name__ == "__main__":
    main()
