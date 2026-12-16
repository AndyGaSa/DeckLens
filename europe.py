"""Public tournament references. Unpaired lists never become training examples."""

import json
import re
from datetime import date
from functools import lru_cache
from pathlib import Path

PROFILES = (
    "fabby_gg",
    "LukaTCG",
    "LuckyinUnlucky",
    "opgato22",
    "gionni223",
    "armangh333",
    "Jpeggs_",
    "railz0",
    "XIXOccg",
    "LuigiAmatoTCG",
)


@lru_cache(maxsize=1)
def candidates():
    path = Path(__file__).parent / "tools" / "eu-v22" / "candidates.json"
    return json.loads(path.read_text())


def match(handle, day, text, rows=None):
    """Return one candidate for review. A social post is never proof on its own."""
    options = []
    for row in candidates() if rows is None else rows:
        if handle.casefold() != row["handle"].casefold():
            continue
        if not 0 <= (day - date.fromisoformat(row["date"])).days <= 5:
            continue
        city = re.sub(r"\b(?:Regional|S2|S1)\b", "", row["event"], flags=re.I).strip()
        if len(city) < 3 or not re.search(r"\b" + re.escape(city) + r"\b", text, re.I):
            continue
        if not re.search(r"\bregionals?\b", text, re.I):
            continue
        if re.search(
            r"\b(?:my friend|congrats|congratulations|tomorrow|predict|prediction)\b",
            text,
            re.I,
        ):
            continue
        place = row["place"]
        if not (
            place == 1
            and re.search(r"\b(?:champion|won|winner)\b", text, re.I)
            or re.search(rf"\b{place}(?:st|nd|rd|th)\s+place\b", text, re.I)
        ):
            continue
        options.append(row)
    return options[0] if len(options) == 1 else None
