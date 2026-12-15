# Physical quantity experiments V4

Default is off. Set `DECKLENS_PHYSICAL_V4=shadow` to return evidence
without changing items. Set `DECKLENS_PHYSICAL_V4_SIGNALS=ABCDE` or any
subset for ablations. The signals do not have the same semantics:

- **A:** homographic rectification and validity mask, not a count vote.
- **B:** continuous parallel gradient edge bands across three independent
  parts of the card face, searched left/right/up/down.
- **C:** repeated print strips using normalized cross-correlation in at least
  two spatially separated patches.
- **D:** distinct repeated cost-symbol patch evidence (an NCC-based motif
  check; not a reading of the digit value or an independent recognition).
- **E:** overlap of existing same-code proposals, reporting separated,
  possible duplicate or ambiguous regions. One-to-one, near-identical,
  same-print, same-count pairs report a deduplicated aggregate in shadow.
  This abstains on a connected third region, conflicting counts, or weak
  geometry. It never mutates deck items or adds an unseen copy.

B, C and D report possible count, physical spacing, and uncalibrated quality,
or abstain. A fade or missing edge does not prove a smaller quantity.
Fusion requires a unique direction and agreement in count and offsets
between B and C or D. Optional `fuse` allows only a +1 correction to a strong
singleton code when A, B and E are enabled, excluding dice/limited-capped
rows and respecting per-code limits. There is no 50-card prior. Treat results
as experimental; evaluate on development and sealed holdout before any
rollout. Shadow generates only `physicalV4` (per region) and
`physicalV4Meta` (per photo), exported by the benchmark.

Offline example: `apply_physical(frame, scan, catalogue, mode="shadow",
signals="ABCDE", oriented=True)` for already oriented pixels; otherwise use
the original photo with its recorded scan quarter-turns. Use `vote(directions,
enabled)` to ablate combined per-region observations without recomputing
pixels. B/C/D results are still individually visible to score as diagnostics.

For this branch the app hooks only the shadow mode. The fuse function is an
offline experimental option, not connected to the scan result. The public
matrix uses independently measured arms, development-only selection, and
uses no held-back new photograph.
