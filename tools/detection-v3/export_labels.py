"""Export locally verified four-corner labels as COCO polygons and YOLO OBB text."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path
import re
import shutil

ROLES = ("main", "leader", "don", "prize", "unknown")
SPLITS = ("train", "val", "test")
SHA = re.compile(r"[a-f0-9]{64}\Z")
TOKEN = re.compile(r"[a-zA-Z0-9_-]{1,100}\Z")


def quad(points):
    if (not isinstance(points, list) or len(points) != 4
            or any(not isinstance(p, list) or len(p) != 2 for p in points)
            or any(type(v) not in (int, float) or not 0 <= v <= 1 for p in points for v in p)):
        raise ValueError("expected four normalized [x,y] pairs")
    turns = []
    for a, b, c in zip(points, points[1:] + points[:1], points[2:] + points[:2]):
        turns.append((b[0]-a[0])*(c[1]-b[1]) - (b[1]-a[1])*(c[0]-b[0]))
    if any(v <= 1e-8 for v in turns):
        raise ValueError("expected strictly convex clockwise corners TL, TR, BR, BL")
    return points


def prepare(photos, consent, withdrawn, media, *, include_images=False):
    """Validate all before writes; a private consent ledger is distinct from reviewer input."""
    accepted = []
    groups = {}
    seen = set()
    for doc in photos:
        sha = doc["sha256"]
        if not isinstance(sha, str) or not SHA.fullmatch(sha):
            raise ValueError("invalid digest")
        keys = [doc[k] for k in ("player_group", "photo_group", "variant_group", "consent_ref")]
        if not all(isinstance(k, str) and TOKEN.fullmatch(k) for k in keys):
            raise ValueError("invalid group or consent ID")
        if withdrawn.intersection([sha, *keys]):
            continue
        if doc.get("origin") != "real" or consent.get(keys[-1]) != {
                "sha256": sha, "scope": "decklens-v3-local-training"}:
            continue
        if doc.get("reviewed_complete") is not True:
            continue
        if sha in seen:
            raise ValueError("duplicate photo; consolidate annotations first")
        seen.add(sha)
        split = doc["split"]
        if split not in SPLITS:
            raise ValueError("unknown split")
        for group in zip(("player", "photo", "variant"), keys[:3]):
            if groups.setdefault(group, split) != split:
                raise ValueError("cross-split group: " + group[0])
        from PIL import Image
        source = media / (sha + ".jpg")
        if source.is_symlink() or hashlib.sha256(source.read_bytes()).hexdigest() != sha:
            raise ValueError("JPEG digest mismatch")
        with Image.open(source) as im:
            if im.format != "JPEG" or im.getexif():
                raise ValueError("JPEG must be normalized without EXIF")
            width, height = im.size
        approved = []
        seen_regions = set()
        for region in doc["regions"]:
            role = region["role"]
            if role not in ROLES or region.get("layout") not in ("individual", "stack") or region.get("visibility") not in ("full","partial"):
                raise ValueError("invalid role or visibility")
            # An ambiguous card is not safe background for detector training.
            if role == "unknown" or region.get("visually_verified") is not True:
                break
            visible_quantity = region.get("visible_quantity")
            card_code = region.get("card_code")
            if visible_quantity is not None and (type(visible_quantity) is not int or visible_quantity < 1):
                raise ValueError("invalid visible quantity")
            if card_code is not None and (not isinstance(card_code, str) or not re.fullmatch(r"[A-Z0-9]+-[0-9]+", card_code)):
                raise ValueError("invalid card code")
            pts = quad(region["quad"])
            key = tuple(sorted(tuple(p) for p in pts))
            if key in seen_regions:
                raise ValueError("duplicate card polygon")
            seen_regions.add(key)
            approved.append((role, pts, region["visibility"], region["layout"], visible_quantity, card_code))
        else:
            if approved:
                accepted.append((split, sha, width, height, approved, source if include_images else None))
    return accepted


def export(accepted, output):
    output.mkdir(mode=0o700)
    by_split = defaultdict(list)
    for row in accepted:
        by_split[row[0]].append(row)
    summary = {}
    for split in SPLITS:
        labels = output / "labels" / split
        labels.mkdir(parents=True)
        coco = {"images": [], "annotations": [], "categories": [{"id": 1, "name": "card"}]}
        for _, sha, width, height, regions, source in by_split[split]:
            iid = len(coco["images"]) + 1
            name = sha + ".jpg"
            coco["images"].append(dict(id=iid, file_name=name, width=width, height=height))
            lines = []
            for role, points, visibility, layout, qty, code in regions:
                px = [(x*width,y*height) for x,y in points]
                xs, ys = zip(*px)
                area = sum(x*y2-y*x2 for ((x,y),(x2,y2)) in zip(px,px[1:]+px[:1]))/2
                coco["annotations"].append(dict(id=len(coco["annotations"])+1, image_id=iid,
                    category_id=1, segmentation=[[v for p in px for v in p]], area=area,
                    bbox=[min(xs),min(ys),max(xs)-min(xs),max(ys)-min(ys)], iscrowd=0,
                    role=role, visibility=visibility, layout=layout, visible_quantity=qty, card_code=code))
                lines.append("0 " + " ".join(f"{v:.9f}" for p in points for v in p))
            (labels / (sha + ".txt")).write_text("\n".join(lines)+"\n")
            if source:
                target = output / "images" / split
                target.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target / name)
        (output / (split+".coco.json")).write_text(json.dumps(coco, indent=2))
        summary[split] = {"photos":len(coco["images"]), "cards":len(coco["annotations"])}
    (output / "summary.json").write_text(json.dumps(summary, indent=2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("input","consents","withdrawals","media","output"):
        parser.add_argument("--"+key, type=Path, required=True)
    parser.add_argument("--copy-images", action="store_true")
    args = parser.parse_args()
    docs = [json.loads(row) for row in args.input.read_text().splitlines() if row.strip()]
    allowed = json.loads(args.consents.read_text())
    withdrawn = set(json.loads(args.withdrawals.read_text()))
    export(prepare(docs, allowed, withdrawn, args.media, include_images=args.copy_images), args.output)


if __name__ == "__main__":
    main()
