# DeckLens · Release candidate for digital gold-pill quantities

Base: [main 743fffe](https://github.com/AndyGaSa/DeckLens/tree/743fffe45eea95a78176c25b9c96233667c23ff0).
Source: [frozen V7 88ded18](https://github.com/AndyGaSa/DeckLens/tree/88ded188108e81ce663f458c20a71d2ae34b9141).
This release ports the existing gold-pill color, templates, strict grid and
peer-anchor rules without changing their thresholds. It does not import
the alternate contrast arm, OCR/Tesseract, synthetic CNN, or circular
quantity reader. The original ambiguity veto still distinguishes a competing
dark circular overlay, without identifying or returning its number.

- Unset/unknown/`off`: original scanner output and no reader import.
- `shadow`: gold-pill evidence only, quantities and membership unchanged.
- `candidate`: local experiment only; explicit matched pill values within
  current copy limits; never modifies codes, creates regions, pads a deck
  to 50, or changes a leader. Disabled by default.
- Photos bypass the reader in every mode.

The only application change is an additive call at `vision.finish_scan`
after existing deck limits. The candidate uses the existing result schema
(`mode`, `rotation`, item `id`, `qty`, `quad`, optional
`excluded`/`die`) and catalog `kind`; no catalog/index changes, migration,
packages, processes or frontend changes. The stock Docker image already
installs DejaVu fonts as a fallback for the V7 templates. The production
asset bytes and ARM64 result have not been independently verified here.

## Verify

    python -m unittest discover -s tests

[Read-only Muse check with exact command, bounds and reversal](tools/digital-release/MUSE-READONLY.md).
Only the eventual three-case shadow run needs Oracle. No merge, service
changes or deployment have been made. The V7 blind result was across a
different scanner parent; consult [its report](https://github.com/AndyGaSa/DeckLens/blob/2222f39d3a5e0e90ae9e8c8b21906c97bd134caf/tools/recognition-v7/BLIND.md)
for independent evidence from that branch, not from this main-based port.

## Local release-port evidence

[Anonymized smoke receipt](tools/digital-release/local-smoke.json): actual
main-based `vision.analyze` on 14 known development inputs, with frozen
5,544-image local catalogue. Off and shadow matched on all 14 after
stripping diagnostics; gold-pill projections matched frozen V7 exactly on
those same regions. Local candidate: **0/12 → 11/12 digital lists exact**,
153 amount corrections and no code-deck regressions. The dark-disc capture
had zero proposals; the two photos had zero proposals and kept 1/2 exact.
No case was added to the independent test. Peak process RSS 1,604,032 KiB.
One off→shadow measured sequence per case (p50 7.64→7.37 s, p95 10.44→9.88 s);
cold starts and other host QA make those timings unsuitable for a performance
delta claim. All 71 local tests passed. ARM64 and the deployed catalog remain
unverified.
