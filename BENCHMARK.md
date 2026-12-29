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

## Public catalog caching after Vite

An 11-pair repeat of the original empty-catalog test measured 468 ms before Vite and 460 ms with Vite on a busier host. The direction of the 6 ms difference above did not reproduce. Do not compare absolute timings across machines or runs.

A separate test compared the Vite build at e3fb8aa with the new preload and catalog cache. Seven pairs, the same Chromium setup, and 3,000 synthetic cards. The server fixture uses a stable version for the catalog. Only the matching version is cacheable. The feed is requested on every visit. The benchmark models cache reuse, not Azure latency or recognition speed.

| Median | Vite | Vite + catalog cache |
|---|---:|---:|
| First visit | 2,168 ms | 1,702 ms |
| Return visit | 889 ms | 521 ms |
| Catalog requests across the two visits | 2 | 1 |

To reproduce, build e3fb8aa in a separate checkout and pass its dist directory to the updated script after building this branch.

```sh
CATALOG_SIZE=3000 SAMPLES=7 python tools/benchmark_ui.py /path/to/previous/dist
```

The last value counts actual catalog requests across both navigations. Timings vary with CPU load. Page code sizes exclude the catalog and feed.

```
156.0.8078.79
0 0 [2227, 2, 44813, 703, 2, 44813, 2]
0 1 [1750, 2, 44890, 799, 2, 44890, 1]
1 1 [2244, 2, 44890, 1030, 2, 44890, 1]
1 0 [2168, 2, 44813, 889, 2, 44813, 2]
2 0 [1705, 2, 44813, 684, 2, 44813, 2]
2 1 [1795, 2, 44890, 1107, 2, 44890, 1]
3 1 [1702, 2, 44890, 521, 2, 44890, 1]
3 0 [2522, 2, 44813, 1070, 2, 44813, 2]
4 0 [3207, 2, 44813, 1037, 2, 44813, 2]
4 1 [1322, 2, 44890, 609, 2, 44890, 1]
5 1 [1897, 2, 44890, 455, 2, 44890, 1]
5 0 [1747, 2, 44813, 766, 2, 44813, 2]
6 0 [2784, 2, 44813, 1139, 2, 44813, 2]
6 1 [1407, 2, 44890, 413, 2, 44890, 1]
7 1 [1163, 2, 44890, 495, 2, 44890, 1]
7 0 [2105, 2, 44813, 559, 2, 44813, 2]
median [2168, 2, 44813, 889, 2, 44813, 2]
median [1702, 2, 44890, 521, 2, 44890, 1]
```
