# Historical development only: physical mixed-print strips and neighboring edge ownership

No Oracle, service, holdout, external calls, image redistribution or scanner
integration. This is a fixed-region diagnostic replay, not an end-to-end
evaluation. The real frozen V8 `copies` geometry and actual catalogue print
pixels are used; quantity references enter only when scoring the returned
projection. The manifest contains the input digests, anonymous aliases, codes
and evidence, not images or third-party source URLs.

## Why the two errors differ

- **h15 ST32-002 (1 → 4):** the front is a different print from the three
  visibly exposed rears. The legacy front-template replay finds no full
  matching repeat (.46, .41 weak signals only). Warped left strips agree with
  the normal catalogue print across 7, 9 and 9 of 11 distributed bands, near
  normalized x=173, 218 and 254. Each covers most of the height. This is not
  detecting four because of the game limit; three separate marked copies are
  registered alongside the recognized front.
- **h23 OP09-060 (4 → 3):** the legacy counter treats a .610 peak 129 px left
  of the front as the third repeat, after .989 and .984 peaks. The seam
  inferred at x=161 agrees within 3–5 px at both ends with the **right side
  of the next identified card**, OP09-057. At this position the print of
  OP09-060 has no distributed-band support. Two left rears and the front
  are visible. A weak strip alone is not evidence that the extra is false:
  repeated vertical geometry from a recognized neighbor is necessary.
- **h31 OP16-119 (1 → 2):** one extra strong distributed same-code print
  strip. Other known errors in this photo were not repaired.

The increase arm is restricted to a single recognized region with a base
quantity of one, no explicit die, corroboration spanning the card height,
and disjoint positions with plausible adjacent pitch. The decrease arm
requires (i) base and replay both 4, (ii) exactly three legacy peaks with two
strong preceding ones and one weak final peak, (iii) printed-strip evidence
absent there, and (iv) the edge matches both endpoints of a different
identified face in the same row. The result is a proposal for human review,
not a new default. Exact numeric boundaries are development-tuned; nearby
controls are not independent validation.

## Result and reproduction

25 already-used historical development photos, 385 single recognized
groups examined, **3 projected code-quantity errors corrected, 0
regressions on those groups**. h15 and h23 each had only that one known
error. h31 still has other unresolved errors. No geometry, ID or leader is
changed. Two unit tests cover distributed pitches and neighbor-ownership
negative cases. [JSON summary](multiband-results-final.json) and
[JPEG stress with fixed regions](multiband-jpeg-summary.json). JPEG siblings
are perturbations, not independent samples. Abstain on ambiguous cases.

    python -m unittest -v test_multiband_replay
    python multiband_replay.py --repo /path/to/V8 --cards /path/to/frozen/cards \
      --trace /path/to/frozen-historical-trace.json \
      --images /path/to/historical-images --out /tmp/physical-replay.json

Use V8 scanner code at 08ba1a7b037f2fb4165d3a505a95e3ceb0651f70
and the existing frozen V7 historical-region receipt. Only the development
photo rows are accessed for replay. The remaining frozen independent rows
must stay closed for an eventual prospectively fixed evaluation.
