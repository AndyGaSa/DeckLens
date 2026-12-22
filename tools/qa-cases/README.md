# Reported physical-photo regression cases

These are development/regression cases, not a held-out accuracy estimate. No
photographs or training data are committed. The source is public; no consent
for training has been established. The labels are manually transcribed from the
visible card faces and stacks; the registered list was not independently
verified. Do not treat scanner outputs as labels or hard-code the source ID.

## Par2Singular ST37 — 20 December 2026

The original 1290 × 968 photo shows 50 cards + one ST37-001 leader, 15 main
card groups with visible copies, two Ms. Wednesday WINNER prizes (lying across
the central piles) and a separate DON!! card. The fabric background, reflection,
overlap and partially covered groups make this a particularly useful hard case.
Production reproduced the user's report: 16/50, no leader, 12 omitted codes
(including the leader), one quantity error (red Eyelashes OP18-015: 4 rather
than 2), and no extra codes. See the manifest for the exact reference and
observed map. This is not a passing accuracy assertion; retain this failing
case and measure improvements against the fixed reference.

### Reproduce

From the repository root with its Python dependencies and catalog installed:

```sh
mkdir -p cache/qa
curl --fail --location 'https://pbs.twimg.com/media/HZ_ANhcW8AEWLv7.jpg?name=orig' \
  -o cache/qa/par2singular-st37-original.jpg
python - <<'PY'
import hashlib, json
from pathlib import Path
from PIL import Image, ImageOps

record = json.loads(Path("tools/qa-cases/par2singular-st37.json").read_text())[0]
raw = Path("cache/qa/par2singular-st37-original.jpg")
assert hashlib.sha256(raw.read_bytes()).hexdigest() == record["source"]["original_sha256"]
output = Path("cache/qa/par2singular-st37.jpg")
with Image.open(raw) as image:
    ImageOps.exif_transpose(image).convert("RGB").save(output, quality=96)
assert hashlib.sha256(output.read_bytes()).hexdigest() == record["sha256"]
PY
PYTHONPATH=. python tools/photo_stress.py tools/qa-cases/par2singular-st37.json \
  cache/qa/par2singular-st37-results.jsonl --extended
```

The manifest uses the normalized cached image hash reproduced from the actual
production photo endpoint. The strict hash guard prevents comparing against
changed input bytes. A different Pillow/JPEG build may produce different bytes;
obtain the matching original cached photo rather than silently accepting a new
hash.

## Hanpen Cup #17 — Japan, 20 December 2026

One organizer post provides **three** deck photos: the red/blue Luffy winner,
red/purple Sugar and black Elbaf Luffy (both top four). All are retained as
development regression inputs in `hanpen17-partial.json`. The app selected
the Sugar picture as primary despite the caption identifying Luffy as the
winner. The production replay returned 15+leader for red/blue Luffy, 37 with
no leader for Sugar, and 28+leader for Elbaf Luffy.

The first photo has four face-down cards; the other two have extensive
overlap and reflections. No independently corroborated complete list was
located. The manifest contains **visible lower bounds** for manually
identified groups, keeping all auto predictions in a separate field. Do not
score exact-deck success, extras, hidden counts or per-code overcounts from
partial labels. In particular, never infer what the four face-down cards are
from the 50-card rule.

Run a local replay with the same frozen catalog and recognition flags:

```sh
PYTHONPATH=. python tools/qa-cases/partial_replay.py \
  tools/qa-cases/hanpen17-partial.json cache/qa/hanpen17-results.jsonl
```

The runner fetches missing original bytes, verifies both SHA-256 hashes and
compares only visible known copies. Use `--prepare-only` to materialize the
three images without scanning. The stored SHA-256 values were checked against
the public production cache. No photos are committed or used for training.
