"""Fetch selected manifest images to a new folder without touching service data."""

import argparse
import json
from pathlib import Path
import shutil
import sys
import tempfile

from bench import validate_manifest


def fetch(manifest, out, get_post, set_post_dir):
    rows = validate_manifest(json.loads(manifest.read_text()))
    out.mkdir(parents=True, exist_ok=False)
    names = {n for r in rows for n in (r["image"], r.get("leader_image")) if n}
    wanted = {}
    for row in rows:
        wanted[row["url"].split("/status/")[1].split("/")[0]] = row["url"]
    with tempfile.TemporaryDirectory(prefix="decklens-public-qa-") as directory:
        staging = Path(directory)
        set_post_dir(staging)
        for pid, url in wanted.items():
            try:
                public_files = {p["file"] for p in get_post(url)["photos"]}
            except (ValueError, OSError):
                continue
            for name in sorted(names & public_files):
                if name.startswith(pid + "-") and (staging / name).is_file():
                    shutil.copy2(staging / name, out / name)
    missing = sorted(name for name in names if not (out / name).is_file())
    return {"photos": len(names) - len(missing), "missing": missing}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    # sources has an import-time relative cache directory; import outside service cwd.
    import os
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    previous = Path.cwd()
    with tempfile.TemporaryDirectory(prefix="decklens-public-qa-import-") as directory:
        try:
            os.chdir(directory)
            import sources
        finally:
            os.chdir(previous)
    result = fetch(args.manifest, args.out, sources.post,
                   lambda path: setattr(sources, "POSTS", path))
    print(json.dumps(result, indent=2))
    return bool(result["missing"])


if __name__ == "__main__":
    sys.exit(main())
