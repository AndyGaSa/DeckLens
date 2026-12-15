# V5.1 · Card-print inventory through OP18

Observed catalog and index inventory, not a census of worldwide printings or an accuracy result. This audited the paired V4 frozen expanded cache and V5 corrected cache; see `reports/summary.json` for hashes. Inputs are catalog, image-directory metadata/hash, and exact-index key arrays. No deck photos, card images, holdouts, live scans, paid services, or Oracle were used.

```sh
python inventory.py --base <v4-expanded-cache> --corrected <v5-corrected-cache> \
  --plan <checkout>/tools/recognition-v5/reports/art-catalog-plan.json --output <output-dir>
python -m unittest -v test_inventory.py
```

- [`reports/prints/`](reports/prints/): compact CSVs split into ordered parts; one **local reference key**, not one certified distinct artwork. The filename suffix is not treated as metadata for art, language or rarity. Unknown is explicit. Hundreds of reprints may share art.
- `codes.csv`: coverage and exact distinct file bytes by playable ID. Different bytes do not prove different art; identical art may differ across retouches or languages.
- `verified-local-gaps.csv`: catalog key exists but exact index key and local image do not. This says nothing about whether that artwork is represented by another key. Mirror claims alone are not verified real-world printing gaps.
- The generator's full `prints.csv` includes local byte hashes plus public origin URLs and is not required in Git; publish the compact report and regenerate the larger ledger locally.
- Reports do not infer availability of French or Japanese printings from absence in the local catalog. Bandai's [EN card list](https://en.onepiece-cardgame.com/cardlist/?series=569118) and [JA card list](https://www.onepiece-cardgame.com/cardlist/?series=550118) are primary lookups; the EN HTML fetch returned 503 from the offline runtime and the search snapshot does not constitute a complete release list. [Bandai's July event source](https://www.onepiece-cardgame.com/events/season1-area-flagship.html) confirms OP15-113 as a Japanese event item, not that the mirror file has identical bytes. OP14-037 has a direct official sample source. The V5 development QA evaluated the corrected four references using its frozen art plan; mirror provenance remains mirror provenance.
- Variant synthesis and same-character negative controls are a different experiment; this inventory does not imply they ran.

Scope includes the OP01–OP18 code prefixes and the supporting EB01–05, ST01–36, PRB01–02 and numbered promo records already known to the frozen sources. It does not claim that all external OP18-era products, earlier-code reprints or localized promos have been enumerated.

[Comprobación de los cinco códigos sin referencia local](PROMO-RECHECK.md): se recuperó y verificó P-114 en Bandai, sin añadirlo al índice congelado.
