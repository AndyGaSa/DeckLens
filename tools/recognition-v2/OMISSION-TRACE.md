# Frozen omission trace

Run from the instrumented checkout using the frozen local artifacts. The
runner verifies the full asset/image lock and scans only manifest rows
represented in the omission CSV. It never gives omitted codes to the scanner.
Its output contains original public post/image keys and should be reviewed
before redistribution.

```sh
DECKLENS_MICROPRINT_REPEAT=1 DECKLENS_ALT_PRINT_REPEAT=1 OPENBLAS_NUM_THREADS=1 \
  python tools/recognition-v2/trace_omissions.py \
    --manifest /frozen/manifest-final.json --lock /frozen/frozen-local.json \
    --cache /frozen/cache --photos /frozen/cache/posts \
    --omissions /frozen/omissions.csv \
    --annotations tools/recognition-v2/reports/omission-review.json \
    --out /tmp/omission-trace/details.json
```

The counter's shadow mode is unnecessary here: it annotates quantities without
changing identities or counts. Ranking is diagnostic (up to 10 distinct
codes for the same existing rectified crop); it is not the geometry search or
an expanded production shortlist. A null top-k means no observation, not a
miss. Review rectangles are visual hypotheses; a matching numerical overlap
is not print identity. Geometry events with no quad are image-wide
correspondences, not verified evidence at the annotated location. The crop
classifier applies no confidence threshold to these rankings; regional and
other refinements can have independent thresholds and are not inferred from
crop ranks. Final color rejections are asserted only from the actual scanner
reason. The original annotation's `cause` is carried through as a historical
hypothesis, not a verdict.

Only use `verified_exact_key` and `verification_evidence` in the review
annotation when the physical printing has been independently verified.
Same-code files, similar art guesses and English/Japanese metadata alone
do not qualify. `unknown_print` is distinct from verified print missing.

Photo scope is the main image and any leader-only fallback explicitly frozen
in that row. The runner does not look up other images, use an unseen image to
prove a missed leader, or conflate internal scanner resampling with selection
of a different photo.
