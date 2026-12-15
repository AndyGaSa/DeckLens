# Community learning V4 — audit and storage design

Status: **branch-only, not wired into production routes, no migration, no
deploy.** `community_learning.py` is a standalone (stdlib-only) storage,
review and export layer. Wiring it into `app.py` / `learning.py` is a separate
change that needs its own QA on a disposable instance.

Base audited: `main` at `743fffe` (2026-12-15).

## What already exists (audit)

| Piece | What it does well | Gap against V4 |
|---|---|---|
| `learning.py` (`learning-v1`) | Opt-in only (`consent: true` + explicit confirm dialog); server-issued 30 min tickets bind a label to an observed region; stores DCT fingerprints, not photos; pseudonymous browser hash; 90-day expiry; 100/hour/browser cap; forget endpoint; community code/qty suggestions need ≥2 browsers and visually distinct sources | No crop position (quad), confidence, signals, counter type, image type beyond `mode`, or model/catalog/scanner version on the row, so a stored correction cannot be re-verified or invalidated when the catalog/model changes. Consent is a bare boolean: no scope, version or timestamp. `INSERT OR REPLACE` silently overwrites a contradicting label from the same author/source. No contradiction queue, no export, no dedup hash. Personal suggestions and 2-browser community suggestions take effect immediately — no held-out evaluation gate for code/quantity (only the stack calibrator has one). |
| `quantity.py` | Held-out gate (split by author + card code, minimums, zero wrong adjustments, ≥3 improved photos) before offering a ±1 count | Gate is in-memory and unrecorded: no evaluation record, dataset hash or reviewer to audit later. |
| `idle_training.py` | Never self-labels from predictions: labels come from curated manual transcriptions or an explicit public 51-card text list with strong photo/list agreement; temporary downloads; bounded, low priority | Rows carry no model/catalog version either; "promoted" is a boolean with no evaluation provenance. |
| `community.py` | Public X snapshots + browser-owned manual revisions; revisions are **not** used as training labels; owner hash only | Correct as-is. Keep it that way: a public revision is a publication, not consent to train. |
| `activity_metrics.py` / stats | Aggregate daily counts, no identifiers | Correct as-is; V4 adds nothing here. |
| Frontend consent (`static/app.js`) | Per-row checkboxes, explicit "Acepto y comparto", privacy text, delete-my-contributions | Text covers fingerprints only. A crop option needs its own unchecked-by-default consent and its own sentence (below). |

Two existing behaviours to preserve in any integration: saving/exporting/
scanning never submits labels, and gallery/added/removed rows are excluded.

One existing risk to close when wiring V4: accepting a *suggestion* and then
sharing it would train the system on its own output. V4 rejects
`suggestion_accepted` / `scanner_prediction` provenance outright; the UI must
only offer sharing for rows the user edited or explicitly verified
independently of a suggestion.

## V4 storage (`community_learning.py`)

SQLite at `cache/community-learning-v4.sqlite3`
(`DECKLENS_COMMUNITY_DB` overrides), `secure_delete=ON`, 90-day expiry,
8,192-row cap, one worker assumed (same constraint as v1).

Each correction row is verifiable after the fact:

- **Label**: `original_code/qty` → `corrected_code/qty`, plus `provenance`
  (`user_correction`, `user_verified`, `curated_manual`,
  `public_explicit_text` — anything else is rejected).
- **Region**: normalised `quad` (single-card area enforced), `context`
  (`isolated|stack|grid|badge|die|occluded|digital_tile`), `image_type`
  (`photo|digital|x_photo|upload_photo|screenshot`), `counter`
  (`none|die|badge|stack_edges|header_repeat|ocr|manual`).
- **Evidence**: `confidence` (0–1, nullable — never invented), allow-listed
  `signals` (`matches`, `review`, `die`, `ocr_code_seen`, `reason_code` enum;
  no free text, filenames or identifiers), `source/face/context` hashes.
- **Versions**: `model_version`, `catalog_version`, `catalog_hash`,
  `scanner_version` are mandatory, so rows from a stale catalog/model can be
  excluded instead of silently training the next one.
- **Consent**: `consent_scope` (`fingerprints` or `fingerprints_and_crop`),
  `consent_version`, `consented_at`. A crop additionally requires
  `crop_consent=True`; fingerprints-only consent can never store a crop.
- **Dedup**: `dedup_hash` = SHA-256 over region + label + versions (author
  excluded). Re-submitting the same label adds no support from the same
  author; `independent_support` counts distinct authors. `region_key`
  groups labels for the same region so contradictions can be detected.

### Crops: metadata stripped, never full photos

At most one rectified crop per label, ≤512×512 px and ≤256 KiB, PNG or JPEG.
Before storage, PNG ancillary chunks (eXIf, tEXt, iTXt, …) and JPEG APPn/COM
segments (EXIF/GPS/XMP, comments) are stripped; dimensions are parsed from
the header so a full photo cannot be passed off as a crop. The stored bytes
are hashed (`crop_hash`). No filename, EXIF, GPS, IP, user-agent or free text
is accepted anywhere in the record.

Suggested UI copy for the separate crop consent (unchecked by default):

> ☐ También comparto el recorte de esta carta (sin metadatos, nunca la foto
> completa) para entrenar y evaluar el reconocimiento. Puedo borrarlo en
> Datos y privacidad.

### Contradictions, spam, review

- Same region, different label → both rows become `contradicted`, are
  excluded from export/training, and appear in `review_queue()`. A human
  `resolve()` keeps one label and marks the rest `rejected` (kept for audit
  until expiry, never exported). Nothing is overwritten.
- Spam bounds: 100 contributions/hour/author, 64 corrections per source
  image, global row cap with oldest-first eviction, duplicate submissions
  add no support. Browser IDs are still not verified people — a reverse-proxy
  rate limit remains necessary, as v1 already notes.
- `forget(author_hash)` erases that author's support and any rows no other
  author supports, and re-evaluates quarantined regions.

### Export for Dot

`export_dot(path, fmt="jsonl"|"csv")` writes a deterministic export of
**accepted + consented + human-labelled + unexpired** rows only, plus a
`.manifest.json` with row count, SHA-256, field list and exclusions.
Author hashes and crop bytes never leave in the export; `crop_hash` lets a
separately authorised crop transfer be verified byte-for-byte. Contradicted,
rejected, expired and audit-only rows are excluded by construction.

### Promotion gate — never promote without evaluation

`record_evaluation()` stores a held-out evaluation (dataset hash, held-out
rows/authors/sources, baseline vs candidate errors, regressions,
trained-on-predictions flag, reviewer). `promotion_gate()` only *reports*
eligibility: ≥30 held-out rows, ≥8 authors, ≥20 sources, zero regressions,
strict improvement, and never trained on scanner predictions. Promoting or
deploying remains a separate explicit human action; this module cannot do it.

## Integration checklist (future change, not this branch)

1. Extend `learning.describe()` to attach quad/confidence/signals/counter/
   versions to the ticket payload; keep descriptors server-side.
2. New endpoint (or v4 flag on `/api/learning`) that maps a ticket +
   user edit to `community_learning.store()`; reject suggestion-accepted rows.
3. Frontend: separate unchecked crop consent + copy above; per-row review
   stays. Update privacy text and README in the same change.
4. Decide the fate of v1 rows: they lack versions/position, so do **not**
   backfill them into V4 as if verifiable — let them expire (90 days) or
   import them explicitly marked unverifiable and export-excluded.
5. QA on a disposable instance with a temporary DB (like
   `tests/learning_browser.py`): consent paths, contradiction flow, forget,
   export, and mobile/desktop screenshots before any production deploy.
6. Only then consider replacing the immediate kNN suggestion path with
   gate-checked candidates; until an evaluation exists, suggestions stay
   labelled as community/personal hints requiring confirmation.

## Tests

`tests/test_community_learning.py` (stdlib `unittest`, no scanner imports):
verifiable record + dedup support, prediction-provenance rejection, consent
and crop rules, PNG/JPEG metadata stripping, full-photo rejection,
contradiction quarantine + review, spam bounds + signal allow-list, Dot
export manifest, promotion gate, forget.
