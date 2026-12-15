"""Refresh the local tournament feed from public, best-effort sources."""

import argparse
import json
import re
import subprocess
from pathlib import Path

from fastapi import HTTPException

import sources
from app import Link, read
from benchmark import combined
from vision import catalog


def placement(text):
    if re.search(
        r"\b(?:won|winner|champion|1st|ganador|victoria|win report)\b",
        text,
        re.IGNORECASE,
    ):
        return "Ganador"
    match = re.search(r"\btop\s*(\d{1,3})\b", text, re.IGNORECASE)
    return "Top " + match[1] if match else "Importado"


def refresh(profiles, urls):
    path = Path("cache/recent.json")
    recent = json.loads(path.read_text()) if path.exists() else []
    known = {d["url"].lower() for d in recent} | {
        "https://x.com/" + s for s in sources.EXAMPLES
    }
    try:
        print("GumGum", len(sources.meta(True)))
    except (OSError, ValueError, subprocess.SubprocessError) as e:
        print("GumGum unavailable", e)
    for handle in profiles:
        try:
            urls.extend(sources.timeline(handle.lstrip("@")))
        except (KeyError, ValueError, TypeError, subprocess.SubprocessError):
            print("Timeline unavailable", handle)
    for url in dict.fromkeys(urls):
        if url.lower().split("?")[0] in known:
            continue
        try:
            scan = read(Link(url=url))
        except (HTTPException, ValueError) as e:
            print("Post unavailable", url, e)
            continue
        p = scan.pop("post")
        builds = [scan, *scan.pop("alternatives")]
        entries = []
        for i, scan in enumerate(builds):
            deck = combined(scan["items"])
            if len(deck) < 5:
                continue
            leader = next((k for k in deck if catalog()[k]["kind"] == "Leader"), None)
            entry = {
                "url": "https://x.com/" + p["author"] + "/status/" + p["id"],
                "file": scan["file"],
                "leader": leader,
                "post": p,
                "author": p["author"],
                "scan": scan,
                "deck": deck,
                "items": scan["items"],
                "raw": True,
                "place": placement(p["text"]),
                "event": p["text"].split("\n")[0][:75],
            }
            if len(builds) > 1:
                entry["variant"] = chr(65 + i)
                entry["event"] += " · " + entry["variant"]
            entries.append(entry)
        if not entries:
            continue
        recent = entries + [d for d in recent if d["post"]["id"] != p["id"]]
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(recent[:40]))
        temp.replace(path)
        print(p["id"], len(entries), "deck(s)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--profiles", nargs="*", default=[s.split("/")[0] for s in sources.EXAMPLES]
    )
    parser.add_argument("--links", nargs="*", default=[])
    args = parser.parse_args()
    refresh(args.profiles, args.links)
