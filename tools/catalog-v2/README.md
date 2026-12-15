# DeckLens: controlled catalogue cross-check, offline scanner

A = the original Dot lock with 5,444 JPGs. B adds the 32 Codex-only JPGs
that match the reference SHA-256. Dot's four extra files are preserved, so B
has 5,476. C is exactly B with microprint and alternate-print recount enabled.
All three use one committed scanner revision and the same complete frozen
photo manifest, including leader fallback images. Synthetic counting is
explicitly off. Shared files with a different Codex hash are intentionally
**not** replaced; this isolates the effect of adding artwork. The geometry
IVF keeps its existing quantizer and owner IDs; original vectors and points
are unchanged. B and C can run in parallel, so wall time is not a latency
comparison. Use `--sequential` when memory is limited.

Starting with the original QA catalogue, its photo folder, the main list
manifest and its lock from the previous package:

```sh
ROOT="$PWD"
QA="$PWD/local-catalog-qa"               # untracked local folder
PY=python                                # existing DeckLens venv
# BASE, PHOTOS, MANIFEST, FROZEN and CROSS are absolute local paths.
# CROSS is a checkout/extraction of qa/catalog-crosscheck/tools/catalog-crosscheck.
# BASE is the frozen cache containing model.onnx, catalog.json, indexes, and cards/.
mkdir -p "$QA"
git worktree add --detach "$QA/engine" 7112acc
export OPENBLAS_NUM_THREADS=1 OMP_THREAD_LIMIT=1
"$PY" tools/catalog-v2/recover_art.py --delta "$CROSS/DeckLens-delta.csv" \
  --manifest "$CROSS/DeckLens-5472.json" --out "$QA/recovery"
"$PY" tools/catalog-v2/extend_index.py --source "$BASE" --dest "$QA/expanded" \
  --recovered "$QA/recovery/exact" --base-lock "$FROZEN" \
  --codex-lock "$CROSS/DeckLens-5472.json" --manifest "$MANIFEST" --photos "$PHOTOS"
"$PY" tools/recognition-v2/bench.py freeze --manifest "$MANIFEST" \
  --cache "$QA/expanded" --photos "$PHOTOS" --lock "$QA/expanded.json"
"$PY" tools/catalog-v2/evaluate.py --start-at A --repo "$QA/engine" \
  --a-cache "$BASE" --a-lock "$FROZEN" --manifest "$MANIFEST" --photos "$PHOTOS" \
  --out "$QA/runs" --trace
"$PY" tools/catalog-v2/evaluate.py --start-at B --repo "$QA/engine" \
  --a-cache "$BASE" --a-lock "$FROZEN" --b-cache "$QA/expanded" --b-lock "$QA/expanded.json" \
  --manifest "$MANIFEST" --photos "$PHOTOS" --out "$QA/runs" --trace --sequential
```

`recover_art.py` writes unverified downloads to quarantine; never copy them
into the scanner. All original files and the original lock remain read-only.
The extended cache contains symlinks to immutable baseline art; keep both
caches on this disk. To move it, copy the assets without the symlinks, then
reverify. Keep these caches, images, archives and private consent registers
outside Git. A changed image can be compared perceptually with
`tools/recognition-v2/perceptual_check.py` only if both local and Codex
bytes are verified against their recorded digests.

Muse posted the full manifest on [qa/catalog-canonical](https://github.com/AndyGaSa/DeckLens/tree/qa/catalog-canonical/tools/catalog-canonical).
Compare the canonical artifact, not just the equal count of 5,476:

```sh
python tools/catalog-v2/compare_muse.py \
  --expanded-lock tools/catalog-v2/reports/expanded-lock.json \
  --muse-manifest /private/path/catalog-oracle-full.json > /private/path/muse-canonical-full.csv
```

The comparer verifies Muse's manifest ID before comparing SHA-256 by relative
path. The compact CSV in Git records statuses; the full one includes both
hashes. Different bytes alone do not prove different artwork.
