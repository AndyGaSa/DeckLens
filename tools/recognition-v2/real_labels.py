"""Validate and build a local, consent-gated quantity dataset; does not train."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re

TOKEN = re.compile(r"[A-Za-z0-9_-]{1,100}\Z")
SHA = re.compile(r"[a-f0-9]{64}\Z")
SPLITS = ("dev", "validation", "test")


def identifier(text):
    return isinstance(text, str) and TOKEN.fullmatch(text)


def build(rows, withdrawals, media, consents, seed="stacks-real-v1", frozen_holdout=None):
    seen = set()
    allowed = []
    sizes = Counter()
    groups = {}
    owners = {}

    def find(x):
        groups.setdefault(x, x)
        while groups[x] != x:
            x = groups[x]
        return x

    for r in rows:
        try:
            name, player, photo, family, consent, reviewer = (r[k] for k in (
                "id", "player_group", "photo_group", "variant_group", "consent_ref", "reviewer_group"))
            sha = r["sha256"]
            copies = r["copies"]
            x, y, w, h = r["box"]
            keys = (name, player, photo, family, consent, reviewer)
            if not all(map(identifier, keys)) or not isinstance(sha, str) or not SHA.fullmatch(sha):
                raise ValueError("invalid identifiers or digest")
            if name in seen:
                raise ValueError("duplicate annotation ID")
            seen.add(name)
            if set(keys[:5]).intersection(withdrawals) or sha in withdrawals:
                sizes["withdrawn"] += 1
                continue
            if (r.get("consent_scope") != "decklens-local-training"
                    or consents.get(consent) != {"scope": "decklens-local-training", "sha256": sha}
                    or r.get("origin") != "real" or r.get("checked_visual") is not True):
                sizes["not_eligible"] += 1
                continue
            if type(copies) is not int or copies not in (1, 2, 3, 4):
                raise ValueError("invalid visually confirmed count")
            if not (0 <= x < x+w <= 1 and 0 <= y < y+h <= 1):
                raise ValueError("invalid normalized box")
            if (r["orientation"] not in ("horizontal", "vertical", "mixed", "none")
                    or r["sleeves"] not in ("black", "white", "clear", "other", "none", "unknown")
                    or r["reflection"] not in ("none", "mild", "strong")
                    or not 0 <= r["overlap_percent"] <= 100):
                raise ValueError("invalid descriptors")
            if copies == 1 and (r["orientation"] != "none" or r["overlap_percent"] != 0):
                raise ValueError("one copy must have no overlap/direction")
            if sha not in owners:
                path = media / (sha + ".jpg")
                if path.is_symlink() or hashlib.sha256(path.read_bytes()).hexdigest() != sha:
                    raise ValueError("photo digest mismatch")
                owners[sha] = True
            groups_here = [("player", player), ("photo", photo), ("variant", family), ("bytes", sha)]
            for node in groups_here[1:]:
                a, b = find(groups_here[0]), find(node)
                groups[max(a, b)] = min(a, b)
            allowed.append((groups_here[0], r))
        except (KeyError, TypeError, ValueError, OSError) as exc:
            raise ValueError(f"Annotation {r.get('id', '?')}: {exc}") from exc

    holdout = frozen_holdout or {}
    blocked = {find((kind, value)) for kind, values in holdout.items() for value in values}
    buckets = defaultdict(lambda: defaultdict(list))
    regions = {}
    counts = Counter()
    for group, r in sorted(allowed, key=lambda a: a[1]["id"]):
        if find(group) in blocked:
            sizes["frozen_holdout"] += 1
            continue
        key = (r["sha256"], tuple(r["box"]))
        if key in regions:
            if regions[key] != r["copies"]:
                raise ValueError("contradictory visually verified labels")
            sizes["duplicate_regions"] += 1
            continue
        regions[key] = r["copies"]
        digest = hashlib.sha256(f"{seed}:{find(group)}".encode()).digest()[0]
        split = "dev" if digest < 154 else "validation" if digest < 205 else "test"
        public_fields = ("id", "sha256", "box", "copies", "orientation", "sleeves", "reflection", "overlap_percent")
        row = {k: r[k] for k in public_fields}
        row["component"] = hashlib.sha256(f"{seed}:{find(group)}".encode()).hexdigest()
        buckets[split][r["copies"]].append(row)
        counts[split, r["copies"]] += 1

    out = {}
    for split in SPLITS:
        n = min(counts[split, qty] for qty in range(1, 5))
        out[split] = [row for qty in range(1, 5) for row in
            sorted(buckets[split][qty], key=lambda row: hashlib.sha256(
                f"{seed}:{row['id']}".encode()).digest())[:n]]
    return {"schema": 1, "seed": seed, "splits": out,
            "eligible_pre_balance": {s: {n: counts[s, n] for n in range(1, 5)} for s in SPLITS},
            "exclusions": dict(sizes)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--annotations", type=Path, required=True)
    parser.add_argument("--media", type=Path, required=True)
    parser.add_argument("--withdrawals", type=Path, required=True)
    parser.add_argument("--consents", type=Path, required=True)
    parser.add_argument("--frozen-holdout", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    withdrawals = json.loads(args.withdrawals.read_text())
    if not isinstance(withdrawals, list) or not all(identifier(i) for i in withdrawals):
        parser.error("withdrawals must be a JSON list of stable identifiers")
    rows = [json.loads(line) for line in args.annotations.read_text().splitlines() if line.strip()]
    consents = json.loads(args.consents.read_text())
    if not isinstance(consents, dict):
        parser.error("consents must be an object keyed by consent reference")
    holdout = json.loads(args.frozen_holdout.read_text())
    if (not isinstance(holdout, dict) or set(holdout) != {"player", "photo", "variant", "bytes"}
            or any(not isinstance(holdout[k], list) for k in holdout)
            or any(not identifier(v) for k in ("player", "photo", "variant") for v in holdout[k])
            or any(not isinstance(v,str) or not SHA.fullmatch(v) for v in holdout["bytes"])):
        parser.error("frozen holdout must map player/photo/variant/bytes to vetted ID lists")
    output = build(rows, set(withdrawals), args.media, consents, frozen_holdout=holdout)
    with args.output.open("x", encoding="utf-8") as fp:
        json.dump(output, fp, indent=2)
    if any(not output["splits"][s] for s in SPLITS):
        parser.exit(2, "Insufficient consented coverage: at least one split has no balanced examples.\n")


if __name__ == "__main__":
    main()
