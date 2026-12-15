#!/usr/bin/env python3
"""Read-only coverage audit of a frozen DeckLens catalogue and optional Bandai HTML.

An image key or filename is a claim of scope, not proof that two localized
images have the same artwork. No requests are made and no assets are copied.
"""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit

import numpy as np


PRINT = re.compile(r"((?:[A-Z]+\d*|P)-\d{3})(?:_([a-z0-9]+))?", re.I)


def print_id(stem):
    match = PRINT.fullmatch(stem)
    if not match:
        return None
    code, variant = match.groups()
    return code.upper() + ("_" + variant.lower() if variant else "")


def code_id(item):
    return item.split("_", 1)[0]


def official_prints(html):
    matches = re.findall(r"/images/cardlist/card/([^\s\"'<>?#/]+)\.(?:png|jpe?g|webp)", html, re.I)
    return {key for name in matches if (key := print_id(unquote(name)))}


def index_keys(path):
    if not path.is_file():
        return None
    with np.load(path, allow_pickle=False) as data:
        if "keys" not in data:
            raise ValueError(f"{path.name} has no keys array")
        return set(map(str, data["keys"]))


def locale_from_reference(key, value):
    host = urlsplit(value.get("url") or "").hostname
    if key.endswith("_jp") or host in {"www.onepiece-cardgame.com", "onepiece-cardgame.com"}:
        return "JP"
    if host == "en.onepiece-cardgame.com":
        return "EN"
    # The upstream vendor language is not asserted by the local metadata.
    return "UNKNOWN"


def official_gaps(expected, metadata, assets, ready_index, regional):
    return {
        "official_prints": len(expected),
        "official_codes": len({code_id(k) for k in expected}),
        "unmatched_same_locale_metadata": sorted(expected - metadata),
        "missing_same_locale_assets": sorted(expected - (assets | regional)),
        "missing_same_locale_recognition": sorted(expected - (ready_index | regional)),
        "codes_without_any_same_locale_recognized_print": sorted(
            {code_id(k) for k in expected} - {code_id(k) for k in ready_index | regional}
        ),
    }


def coverage(cache, manifests, *, details=False):
    refs = json.loads((cache / "catalog.json").read_text())
    assets = {p.stem for p in (cache / "cards").glob("*.jpg") if p.is_file()}
    mobile = index_keys(cache / "index.npz")
    geom = index_keys(cache / "points.npz")
    has_ivf = (cache / "local.ivf").is_file()
    ready = set(refs) & assets & (mobile or set()) & (geom or set()) if has_ivf else set()
    locales = {s: [set(), set(), set()] for s in ["EN", "JP", "UNKNOWN"]}
    for key, row in refs.items():
        local = locale_from_reference(key, row)
        name = Path(urlsplit(row.get("url") or "").path).stem
        official = print_id(unquote(name)) or print_id(key.removesuffix("_jp"))
        if official is None or code_id(official) != row.get("id"):
            continue
        locales[local][0].add(official)
        if key in assets:
            locales[local][1].add(official)
        if key in ready:
            locales[local][2].add(official)
    regional = {key for path in (cache / "regional-v1").glob("*.png")
                if path.is_file() and (key := print_id(path.stem))}
    out = {
        "catalog_prints": len(refs),
        "catalog_codes": len({row["id"] for row in refs.values()}),
        "cached_catalog_prints": len(assets & refs.keys()),
        "cached_catalog_codes": len({refs[k]["id"] for k in assets & refs.keys()}),
        "fully_indexed_catalog_prints": len(ready),
        "fully_indexed_catalog_codes": len({refs[k]["id"] for k in ready}),
        "cached_prints_by_kind": dict(Counter(refs[k].get("kind", "Unknown") for k in assets & refs.keys())),
        "status": {
            "mobilenet_index_present": mobile is not None,
            "geometry_points_present": geom is not None,
            "geometry_index_present": has_ivf,
            "regional_JP_templates": len(regional),
        },
        "local_print_counts_by_claimed_locale": {k: list(map(len, v)) for k, v in locales.items()},
        "official_reference_coverage": {},
    }
    for lang in ("EN", "JP"):
        files = manifests.get(lang, [])
        if not files:
            out["official_reference_coverage"][lang] = {"status": "no official HTML supplied; absolute coverage unknown"}
            continue
        expected = set().union(*(official_prints(f.read_text(encoding="utf-8")) for f in files))
        if not expected:
            raise ValueError(f"{lang}: supplied files contain no official card image paths")
        status = official_gaps(expected, *locales[lang], regional if lang == "JP" else set())
        if not details:
            status = {k: len(v) if isinstance(v, list) else v for k, v in status.items()}
        out["official_reference_coverage"][lang] = status
    return out


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--cache", type=Path, default=Path("cache"))
    cli.add_argument("--official-en", action="append", type=Path, default=[])
    cli.add_argument("--official-jp", action="append", type=Path, default=[])
    cli.add_argument("--details", action="store_true", help="include the missing keys, not only counts")
    args = cli.parse_args()
    print(json.dumps(coverage(args.cache, {"EN": args.official_en, "JP": args.official_jp},
                              details=args.details), indent=2, sort_keys=True))
