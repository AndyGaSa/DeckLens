# DeckLens frontend benchmark

Against 1be7144. Medians from seven alternating pairs after a warmup.

| Metric | Before | Vite |
|---|---:|---:|
| First visit | 675 ms | 493 ms |
| Return visit | 177 ms | 183 ms |
| Gzip HTML, JS and CSS | 57,417 B | 44,813 B |
| JS and CSS files | 6 | 2 |

Chromium 156, 390 × 844 viewport, reduced motion, synthetic 60 ms latency, 4 Mbit/s down and 2 Mbit/s up. Each sample opens a clean browser context then navigates again with cached assets. The same local HTTP server policy and gzip level apply to both builds. External HTTPS requests are blocked. Times end when a DOM marker appears, not at full paint. Encoded sizes include cached resource sizes and exclude headers, fonts, images and APIs. They describe the initial code payload, not bytes transferred on repeat visits.

The marker is the community section after a synthetic API catalog and empty tournament feed. The benchmark checks Japanese language selection and tournament navigation. It does not measure image recognition. The small warm regression is within the observed variation.

## Reproduce

Use Python with Playwright, Chromium, Bun 1.5.0 and Node 24. From the repository root with Git history available:

```sh
bun install --frozen-lockfile
bun run check
base=$(mktemp -d)
git archive 1be7144 | tar -xf - -C "$base"
python tools/benchmark_ui.py "$base"
```

Rows give pair number (0 is warmup), variant (0 is original) and two triples of milliseconds, resource count and encoded size.

```
156.0.8078.79
0 0 [783, 6, 57417, 246, 6, 57417]
0 1 [607, 2, 44813, 199, 2, 44813]
1 1 [537, 2, 44813, 179, 2, 44813]
1 0 [667, 6, 57417, 205, 6, 57417]
2 0 [688, 6, 57417, 178, 6, 57417]
2 1 [493, 2, 44813, 173, 2, 44813]
3 1 [495, 2, 44813, 215, 2, 44813]
3 0 [672, 6, 57417, 177, 6, 57417]
4 0 [678, 6, 57417, 164, 6, 57417]
4 1 [484, 2, 44813, 203, 2, 44813]
5 1 [481, 2, 44813, 183, 2, 44813]
5 0 [675, 6, 57417, 183, 6, 57417]
6 0 [746, 6, 57417, 171, 6, 57417]
6 1 [493, 2, 44813, 167, 2, 44813]
7 1 [518, 2, 44813, 228, 2, 44813]
7 0 [627, 6, 57417, 164, 6, 57417]
median [675, 6, 57417, 177, 6, 57417]
median [493, 2, 44813, 183, 2, 44813]
```
