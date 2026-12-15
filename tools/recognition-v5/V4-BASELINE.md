# V5 phase 1: inherited V4 Dot baseline verification

Use each setup's own baseline. This verifies the inherited Dot benchmark, not Oracle D. V4 exact code: `dbbfe49342182d30c1cd1948d01bd0189be34fa4`, experimental flags unset, local Dot expanded cache (5,476 catalog JPGs), 34 previously scored decks and 37 hash-locked files. The two additional Singapore/Alicante holdouts were excluded. Neither inherited validation nor test participates in V5 tuning. The local trace records OpenCV 4.12.0 and NumPy 2.2.6. Asset, manifest and trace hashes are in the [verification report](reports/v4-baseline-verification.json).

| Cohort | Exact | Wrong quantities | Missing codes | Extra codes |
|---|---:|---:|---:|---:|
| Dot development | 19/31 | 17 | 7 | 1 |
| Dot inherited validation | 0/1 | 5 | 0 | 0 |
| Dot inherited test | 0/2 | 4 | 5 | 1 |
| **Dot all** | **19/34** | **26** | **12** | **2** |
| Oracle D, reference only | 23/34 | 22 | 11 | 2 |

Oracle D used ARM64, different expanded 5,481-print cache and both print-repeat flags. It is not a V5 x86 comparator. The median/p95 in the verification report describe scan rows; process wall/RSS includes diagnostic overhead and is not production latency.

## Reproduce

Use the existing private frozen original Dot assets, manifest and lock, and the same dependency versions. Run bench freeze and compare locks before invoking the internal worker. I independently re-hashed all 5,486 frozen assets (including index/catalog/model) and all 37 photos, with no mismatch. Run once in a clean environment with local data only and no production services; do not substitute a rebuilt index. Then require exact parity of case output dictionaries, not only identical totals:

```sh
# V4_REPO is a clean checkout of dbbfe49; V5_REPO contains this verifier.
# The path vars below are absolute; use a writable private OUT directory.
cd "$V4_REPO"
"$PYTHON" tools/recognition-v2/bench.py freeze --cache "$CACHE" --photos "$PHOTOS" \
  --manifest "$MANIFEST" --lock "$OUT/fresh-lock.json"
"$PYTHON" -c 'import json,sys; assert json.load(open(sys.argv[1])) == json.load(open(sys.argv[2]))' \
  "$LOCK" "$OUT/fresh-lock.json"
env -i HOME="$HOME" PATH="$PATH" OPENBLAS_NUM_THREADS=1 OMP_THREAD_LIMIT=1 MKL_NUM_THREADS=1 PYTHONHASHSEED=0 \
  "$PYTHON" tools/recognition-v2/bench.py _worker "$PWD" "$CACHE" "$PHOTOS" "$MANIFEST" \
  "$LOCK" all "$OUT/fresh-trace.json" --trace
"$PYTHON" "$V5_REPO/tools/recognition-v5/verify_v4.py" \
  --archive "$ARCHIVED_TRACE" --matrix "$V4_REPO/tools/recognition-v4/reports/matrix.csv" \
  --rerun "$OUT/fresh-trace.json" > "$OUT/v4-baseline-verification.json"
```

Files containing input photo or player identifiers, full predictions, crops, or private paths remain outside Git. Only anonymized totals and hashes are published here.

I reran V4 quantity replay over its archived detector output: all 100 matrix rows matched aside from timing, and the per-code changes CSV was byte-identical.

```sh
cd "$V4_REPO"
"$PYTHON" tools/recognition-v4/compare_quantities.py --repo "$PWD" --baseline "$ARCHIVED_TRACE" \
  --cache "$CACHE" --photos "$PHOTOS" --out "$OUT/replay" --jobs 2
cmp tools/recognition-v4/reports/changes.csv "$OUT/replay/changes.csv"
```

Fresh local execution at the pinned V4 SHA compared 34 scanner outputs to the archived run: 0 changed. The new scan measured median 6.75 s, p95 14.83 s and peak RSS 2060 MiB on x86_64 / Python 3.12.16 / FAISS 1.13.2. These are isolated benchmark values, not production metrics.
