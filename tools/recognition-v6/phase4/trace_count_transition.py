"""Log before/after counts in the same scan object; no labels or policy changes."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

import cv2 as cv


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def inspect(args):
    from functools import wraps
    sys.path.insert(0, str(args.repo))
    events = []
    with tempfile.TemporaryDirectory(prefix="v6-count-stage-") as directory:
        root = Path(directory)
        (root/"cache").symlink_to(args.cache)
        old = Path.cwd()
        try:
            os.chdir(root)
            import vision
            import right_stacks
            import repeated

            def tally(obj):
                items = obj.get("items", []) if isinstance(obj, dict) else obj
                return dict(Counter(amt for x in items if not x.get("excluded")
                                    and (not args.trace_code or args.trace_code == x["id"])
                                    for amt in [x["id"]]*x["qty"]))

            def hook(module, name, pos):
                fn = getattr(module, name)

                @wraps(fn)
                def logged(*a, **k):
                    before = tally(a[pos])
                    result = fn(*a, **k)
                    events.append({"stage":name,"before":before,"after":tally(a[pos])})
                    return result

                setattr(module, name, logged)

            hook(vision, "verify_horizontal_counts", 1)
            hook(right_stacks, "check_right_stacks", 1)
            hook(repeated, "recover_visible_copies", 1)
            image = cv.imread(str(args.photo))
            if image is None:
                raise ValueError("Unreadable image")
            result = vision.analyze(image)
            return {"photo_sha256":digest(args.photo), "events":events,"mode":result["mode"],
                    "result":tally(result),"trace_code":args.trace_code,
                    "flags":{k:v for k,v in os.environ.items() if k.startswith("DECKLENS_")},
                    "catalog_sha256":digest(args.cache/"catalog.json")}
        finally:
            os.chdir(old)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("repo","cache","photo","out"):
        p.add_argument("--"+n,type=lambda x:Path(x).resolve(),required=True)
    p.add_argument("--trace-code")
    o=p.parse_args()
    o.out.write_text(json.dumps(inspect(o),indent=2)+"\n")
