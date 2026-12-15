# Physical stacks: development-only diagnostic

This diagnostic reads only three hash-locked development photos. No images, crop pixels, usernames, source URLs, or external data requests are part of the deliverable. The two measured groups contain 28 manually reviewed visible fronts; a reflective, partially covered front in the third photo has no trustworthy visible count and is excluded from accuracy. The reference measures visible copy headers and does not infer a concealed copy or use the registered list. Unknown reflection was recorded as unknown. None of the input is cleared for training. The split and original photo groups are fixed before JPEG encodes. Neither held-out nor inherited test data was opened.

## Run

From a V4 detector checkout with OpenCV and NumPy installed, put local copies of the three exact original files in an offline input directory, named by their SHA-256 digest and a `.jpg` extension. Supply the original and expanded cache directories, containing their frozen `index.npz`, `catalog.json` and `model.onnx`. The lock verifies each input and cache file. Set `PYTHONPATH` to the V4 detector checkout so the same frozen `vision.py` and `physical_count_v4.py` are used. No production config is needed.

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
PYTHONPATH=<v4_checkout> python physical_audit.py \
  --inputs inputs-lock.json --photos <offline_input_dir> \
  --original-cache <original_cache> --expanded-cache <expanded_cache> \
  --output reports
```

The script calls only the off-path stack signal functions and exact retrieval on manual quads. It neither changes inference nor activates fusion; it does not use a 50-card target. The CSV records isolated per-direction votes (each quantity and its offsets) and the original/expanded top retrieval code. Top-1 comparison measures stability between two frozen indexes, not identity accuracy. The hash receipt below identifies the tested modules; the remote V4 commit has the same tree. Timing measures the isolated stack stage including gray conversion, not the end-to-end scanner; RSS reflects the full offline process.

## Result

Original / JPEG80 / JPEG45: 3 / 4 / 3 correct accepted proposals, zero wrong accepted proposals, and 25 / 24 / 25 abstentions out of 28. JPEG80 changed one accept/abstain outcome and JPEG45 changed four. Top identity did not change across JPEG settings or between these two indexes on these fixed ideal fronts. No generalization claim.

A flag means that two measured quantities disagree; it is not a correction. Considering any direction flags 26–27/28, and restricting to conflicting signals in the same direction still flags 17–19/28. The unscored reflective case stayed in disagreement (3 vs 2) and abstained at all three JPEG settings. This supports retaining diagnostics, not automatically applying counts or showing every flag to users. No data-derived thresholds or production changes.

## Evaluated implementation fingerprints

V4 remote: `dbbfe49342182d30c1cd1948d01bd0189be34fa4` (same tree as the measured checkout).

- 85a3b0e16352a2ca8d06b0c569e113e8b5100895b44a1fc5ce982943f21032f6  vision.py
- 09fbcc316cc642dc840f48b4d3aec204171d1f241e5bda3b0e643e7923dd9e8e  physical_count_v4.py
