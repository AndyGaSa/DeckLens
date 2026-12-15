# Four illustrations, same playable code (synthetic placement)

This is a deterministic stress check, not a held-out real photo. It composites
two compressions of five synthetic layouts from cached artwork, never copies
or redistributes the artwork in this report. Cases at JPEG 95/55 are paired,
not ten independent source images. A genuine development example is documented separately below.

Four catalog keys share OP05-119: OP05-119 (base), OP05-119_p1 (parallel),
OP05-119_r2 (catalog-labeled Manga reprint), OP05-119_v6dabfd923
(catalog-labeled English 2nd Anniversary print, special/promo-style).
OP09-119 is the different playable code with the same Monkey.D.Luffy name.
The exact bytes are hashed in the JSON trace. Printing labels reflect the
frozen catalog, not a completeness or official-promo classification claim.

| Placement | JPEG 95 | JPEG 55 |
|---|---|---|
| Four mixed prints, separated | 4 OP05-119; exact | 4 OP05-119; exact |
| Four prints, 35 px advance on 235 px card | 1 OP05-119 | 1 OP05-119 |
| Four prints, 123 px advance | 4 OP05-119, plus 4 false OP11-080 | same |
| Two codes, same character | 1 of each; exact | 1 of each; exact |
| Four copies of one print, 35 px advance | 4 OP05-119; exact | same |

The actual DeckLens JavaScript TXT functions (`rows` and `txt` from
`static/app.js`) were invoked with the scanned code totals and the fixture's
known Character kinds. All outputs round-tripped identically to scanner
totals; they do not fix recognition false positives or missing copies. This
tests the formatter, not clicking the browser download button. The tightly
occluded regions may provide too little identifiable evidence; their ground
truth is known only because the compositor drew them. No quantity was forced.

Run `python tools/recognition-v5-1/mixed_prints.py --repo . --cache
<same-expanded-5476-cache> --out "$OUT/mixed-print-results.json"` with installed
DeckLens dependencies and Node. Only hashes, codes and regions are written,
never composite photos. Executed locally on x86 with OpenBLAS/OMP one thread.
The JSON wall times include concurrent QA on the same host and are not an
isolated performance benchmark. This is diagnostic only and warrants no
promotion. In particular visible overlap both recovers four real regions
and admits a spurious code; the same-code aggregation must not conceal it.

## Genuine public development photo: independent of the compositor

[Official event photo](https://x.com/ONEPIECE_tcg/status/2129518712386715685),
photo 0, development only. In the OP14-118 pile the front illustration is
visually different from two exposed foil/alternate print strips behind it.
Three physical sleeves/cost icons are visible; the decklist reference also
says three. The two rear labels are partly occluded, so their exact printing
keys are not claimed. No genuine four-art stack was verified.

The frozen V4 trace reports OP14-118_p1 quantity 3 plus OP14-118 quantity 1.
The second quad contains the first and runs below the normalized image
(y=1.11664): it is not a fourth visible region. This is a genuine duplicate
risk, not evidence that the underlying card is absent or that four is
correct. V4 actual TXT-format total is 4xOP14-118 vs expected 3xOP14-118.
No crops are published, and this one anecdote is not independent validation.

[CSV por escenario y compresión](reports/mixed-print-summary.csv) · [trazas](reports/mixed-print-final.json).
