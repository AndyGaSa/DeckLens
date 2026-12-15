# Historical Japan physical benchmark intake

Scope: publicly shared organizers’ photos paired to the matching registered Bandai TCG+ result. Public QA only. No raw photos, player names, posts, copied deck lists, or consent inference in this publication. Receipt hashes establish exact input bytes but do not grant rights.

Inspect all thumbnails for physical cards and correct media index. Review tournament season, venue, rank, author and source link before manually joining. The verifier checks the organizer, caption venue, rank and normalized printed name, then parses the complete registry (one leader, 50 main). Lowercase historical leader filenames are normalized only when extracting a valid code. Photos are exact-deduped against supplied post/fingerprint deny-lists, including previously used cases, without accessing any reserved labels. Inputs are explicitly not fit for model training absent a separate approval. An approved match does not assert every individual card is visible or that the scanner got it right. Compare perceptual near-duplicates and repeated participant/deck families before assigning splits. Historical seasonal cohorts are intentionally skewed toward organizer playmats and should supplement rather than replace recent inputs.

Run with Python 3.10+ and explicit paths:
```sh
python verify_official_joins.py --private PRIVATE_STAGE --sha-denylist FINGERPRINT_VETO_JSON --receipt japan-official-joins.json
```
`PRIVATE_STAGE` has the manually reviewed `map.tsv` (arena, event ID, venue token, post ID, rank, printed player name, registered player name), `registry/<arena>.html`, `posts/<post>.json` and `photos/<post>-0.jpg`. The output manifest remains in the private stage.
