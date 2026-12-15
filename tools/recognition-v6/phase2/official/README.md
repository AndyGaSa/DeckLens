# V6 Phase 2 · EN/JA official and derived registry audit

This report is metadata only. It does not expose photos, artwork bytes, decks, candidate labels, or holdouts. It did not alter the frozen benchmark, application, or production.

- `direct-anchors.json`: official EN/JA card-list URL and checked code for every OP01–18 release. Bandai search snapshots returned the anchor on 35/36 pages; the EN OP17 page was unavailable, not missing the card. A direct image endpoint 503/403 is no proof that an image/print does not exist.
- `mirror-receipt.json`: pack JSON retrieval attempts, exact immutable Git revisions, source-generation dates and file hashes. The Punk Records 11 December snapshots supplied all 18×2 EN/JA products; Kuroro (8 March) supplied 14 EN/15 JA and does not attest later products. Both use vegapull and are replications of Bandai data, not truly independent proof. Public card JSON is not redistributed.
- `op01-op18-inventory.csv`: frozen DeckLens counts by original **code prefix**, with local name metadata claims for AA/parallel, manga, promo, SP and reprint. The normal key is unsuffixed, not independent photographic proof of base print. Categories can overlap. An unknown category is not an absent print. Compare with product scope in the next report.
- `official-derived-comparison.csv`: counts by published booster **product** and language; older-code cards in a pack are explicitly separated as a cross-prefix product count, not automatically assigned reprint artwork. IDs compared as exact raw keys (parser identity, not same image or artwork); identical cross-locale raw keys can have different art, text and borders. Exact-key misses are candidates, not branded gaps without visual corroboration.
- `promo-evidence.json`: P-114 is recoverable as a verified official JA sample with newly named key; it does not prove equivalence to the missing frozen key. P-080/P-138/P-142 are attested as JA promo identifiers in the pinned mirror with Bandai-origin image URLs, not yet asset-byte verified. P-700 lacks evidence here; standard legality unknown.
- `summary.json` contains frozen hashes. In OP01–18 code prefixes, 3,862 indexed references for 2,152 codes; 37 exact local catalog keys have no indexed reference. Source metadata labels 140 AA/parallel, 35 manga, 3 promo, 84 SP, 188 reprint; 1,265 keys unknown category. OP18 current mirror product has 157 in-scope raw print IDs per locale and 154 shared raw IDs. No exhaustive denominator for global artwork or prints. More products/starter/reissues and languages are outside this booster comparison.

## Reproduce

Retrieve only the pinned public pack files listed as retrieved in the receipt. Place them as `<root>/<repo-basename>-<lang>/<pack>.json` and preserve byte identity. Use the same frozen corrected cache as the receipt. Then run:

```sh
python official_inventory.py --root <mirror-json-root> --receipt mirror-receipt.json \
  --anchors direct-anchors.json --cache <frozen-corrected-cache> --out <output>
python -m unittest -v test_official_inventory.py
```

## Supplemental per-printing provenance (Koala mirror)

The pinned [Koala mirror](https://github.com/hotavocado/koala-kollect-data/tree/619965ec198047de519dc6eb098c7a56aed9bd58) predates the December snapshot (22 October 2026). It links locale, printing, exact image locator and Bandai product; this cross-check admits only EN/JP records pointing to Bandai card images and excludes the mirror's TCGCSV/CN additions. Variant labels come from the mirror; manga only when explicitly tagged in its provenance text, not from suffix or artwork guesses. OP18 is absent from the pinned October metadata, not necessarily absent from Bandai. See `koala-receipt.json` for hashes. To rerun, save the pinned repo's `manifest.json` as `koala-manifest.json` and each path `data/<stem>/<locale>.jsonl` as `koala-<stem>-<locale>.jsonl` under the same local input directory, then run `python koala_crosscheck.py --root <input-dir> --out <output>`.
