"""Regenerate the candidate queue from public GumGum event pages. Offline by default."""

import json, re, sys
from pathlib import Path
from unicodedata import normalize

ROOT = Path(__file__).parent
# Chinoize leaderboard order. Aliases are search hints only.
PLAYERS = {
    "fabby_gg": ["fabby"],
    "LukaTCG": ["frle", "luka forjan"],
    "LuckyinUnlucky": ["svinci", "stefano vinci"],
    "opgato22": ["gato22", "juan mendez casado"],
    "gionni223": ["gionni"],
    "armangh333": ["armageddon", "nooonameee", "arman haji-ghassemi"],
    "Jpeggs_": ["jpegz", "jacopo zuccatelli"],
    "railz0": ["railz0", "hrvoje hedzet"],
    "XIXOccg": ["xixo"],
    "LuigiAmatoTCG": ["luigi amato"],
}


def fold(x):
    return normalize("NFKD", x).encode("ascii", "ignore").decode().strip().lower()


def extract(path):
    s = path.read_text().replace('\\"', '"')
    for m in re.finditer(r'\{"id":"[^"]+","set":', s):
        try:
            r = json.JSONDecoder().raw_decode(s[m.start() :])[0]
        except ValueError:
            continue
        if r.get("event_id") != path.name or not r.get("decklist"):
            continue
        if (
            not str(r.get("date")).startswith("2026-")
            or "regional" not in r["event_name"].lower()
        ):
            continue
        for handle, names in PLAYERS.items():
            if fold(r.get("author") or "") not in names:
                continue
            entries = r["decklist"].split(";")
            if not all(re.fullmatch(r"\d+x[A-Z0-9]+-\d{3}", x) for x in entries):
                continue
            truth = {
                r["leader_id"]: 1,
                **{x.split("x")[1]: int(x.split("x")[0]) for x in entries},
            }
            if len(truth) != 1 + len(entries) or sum(truth.values()) != 51:
                continue
            yield dict(
                handle=handle,
                event=r["event_name"],
                date=r["date"],
                place=r["placement"],
                leader=r["leader_name"],
                reference=f"https://gumgum.gg/one-piece/decklists/deck/west/{r['set'].lower()}/{r['id']}",
                truth=truth,
            )


if __name__ == "__main__":
    data = {r["reference"]: r for p in Path(sys.argv[1]).iterdir() for r in extract(p)}
    if not data:
        raise SystemExit("No rows found. Check the source format.")
    rows = sorted(data.values(), key=lambda r: (r["date"], r["place"], r["handle"]))
    (ROOT / "candidates.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2) + "\n"
    )
    print(len(rows), len({r["handle"] for r in rows}))
