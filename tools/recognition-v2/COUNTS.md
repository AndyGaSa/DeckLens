# Experimental quantity benchmark: deterministic, offline, CPU-only

Purpose: compare **single localized stack** counts using the same synthetic image
and front-card coordinates. This is not the independent real-photo benchmark,
nor the accuracy of complete deck lists. Labels are rendered object counts.
There are no player names, deck truths, post URLs, accounts, or paid APIs.

## Reproduce

From a DeckLens checkout with an existing card cache:

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python tools/recognition-v2/train_counts.py \
  --repo . --catalog cache/catalog.json --cards cache/cards \
  --out cache/recognition-v2/count-model
```

This generates 16,000 training, 2,000 validation and 2,000 test examples in
memory, balanced for 1–4 copies. Use `--smoke` for 128/40/40. The report
records the Git SHA, seed, catalog and exact print manifest fingerprints,
per-split class counts, confusion matrices (last column = abstain), CPU
seconds, Linux peak RSS and disk bytes. The local card cache need not be
rebuilt. The model never stores render images or updates the catalog.
Use an unchanged/pinned card cache while measuring. Filenames are not features.

Codes and their variants stay in the same split; exact duplicate print files
listed under more than one code are also grouped. Different JPEG encodings
with different codes may still share art; scrutinize those cases in a separate
real-photo test. Layout nuisance factors include horizontal/vertical offsets,
uneven spacing, three sleeves, foil/glare, regional print variants, blur,
camera pose, JPEG, procedural playmats, neighboring other codes, dice, prizes,
and DON. Rendering is intentionally an approximation.

## What is compared

- A: the checked-out `vision.copies` geometric stack probe, with the same
  localized face as the other candidates. Full scan heuristics need the separate
  real-image benchmark.
- B: CPU multinomial classifier using low-cost grayscale/edge features.
- C: a trained 5×5 convolution with eight channels, ReLU, average
  pooling and a 4-output dense head.
- D: average of the two calibrated candidates with legacy fallback when
  confidence or agreement is insufficient. Report corrections and regressions,
  not just totals. Temperature, confidence and margin are derived from
  validation, not test.
- Confusion matrices are truth rows 1–4 and predictions 1–4 or abstention. A
  fallback score is distinct from a standalone learned predictor score.

## Export and test ONNX

Optional dependency: install the free `onnx` package in your test environment
(keep DeckLens's pinned NumPy version). It is not a production dependency:

```sh
python tools/recognition-v2/export_count_onnx.py \
  cache/recognition-v2/count-model/quantity-v2.npz \
  --out cache/recognition-v2/count-model/onnx
```

The exporter checks both graphs against NumPy inference on OpenCV DNN CPU
and reports graph sizes, parity and per-inference latency. There are no custom
operators. ARM64 compatibility is intended, not claimed as tested by an x86 run.
Production can use the NumPy inference path with its existing environment.

## Feature flag / rollback

`DECKLENS_COUNT_V2=off` is the default. For local diagnostics set
`DECKLENS_COUNT_V2=shadow` and
`DECKLENS_COUNT_V2_WEIGHTS=/absolute/path/quantity-v2.npz`:
`quantity_model_v2.suggest(image, quad_pixels, legacy_qty=..., standard_card=True)`
returns four probabilities, a quantity or abstention, and the selected legacy
quantity in shadow mode. Pass the original oriented frame or its single shared
grayscale conversion, and four corners in that oriented frame's pixel units.
Do not invoke on leaders, dice counts, exceptionally unlimited cards, low
support regions or unknown geometry without a separate validation. The model
never uses the target deck size. `fuse` is only capable of changing the selected
quantity for a separately approved artifact marked `rollout=True`; the
synthetic trainer **always** writes `rollout=False`. Unset the flag to revert
without rebuilding the catalog.
