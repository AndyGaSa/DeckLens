# DeckLens · Release candidate recognition V9

Branch based directly on [main 743fffe](https://github.com/AndyGaSa/DeckLens/tree/743fffe45eea95a78176c25b9c96233667c23ff0).
Production code subset ported from the [frozen V9 candidate](https://github.com/AndyGaSa/DeckLens/tree/7c676e29f3d49ea73bca4f44ca871232c9a9ba78).
Nothing activated, merged or deployed. No frontend, background task, database migration,
catalogue/index rebuild, model, or dependency change. No raw photos, external data, or
training files in the release branch. The purely experimental OCR/CNN and poster paths
are not ported. All controls are absent/off by default.

| Environment variable | Development candidate | Shadow | Scope |
|---|---|---|---|
| `DECKLENS_DIGITAL_QUANTITY_V7` | `candidate` | `shadow` | Gold pill. Existing digital quantities only. |
| `DECKLENS_DIGITAL_QUANTITY_V8` | `candidate` | `shadow` | Other supported repeated digital badge layouts, using explicit glyphs. Existing digital quantities only. |
| `DECKLENS_PHYSICAL_V9` | `candidate` | `shadow` | Existing physical counts with local strip evidence. |
| `DECKLENS_ROLE_V9` | `candidate` | `shadow` | Re-evaluate the role only of an existing physically anchored match. No addition of unseen leaders. |
| `DECKLENS_LOCAL_OMISSION_V9` | `candidate` | `shadow` | Supplements eligible physical regions; never re-adds exclusions or overrides color. |
| `DECKLENS_STABLE_SPAN_RETRY_V51` | `1` | None | Separate generic geometry guard: retry a span-bound fit, without replacing successful fits. |

For the first five flags, unset, `off`, or any other value means the original path.
Shadow adds evidence only and does not change item membership or quantity. The stable-span
guard can change card localization; **leave it unset in the shadow-only check**.
Neither physical nor digital candidate fills a 50-card total or raises a card above its limit.

## Local verification and rollback

1. Use a disposable x86 checkout, private known-development manifest, and the same frozen
   catalogue. Leave every variable unset for the control. Do not mount production writes
   or start background jobs. Run `python -m unittest discover -s tests`.
2. Run `tools/recognition-v9-release/http_smoke.py` against the known-53 manifest with
   explicit development aliases. It sends a multipart request to the actual FastAPI
   `POST /api/scan` route, isolates writes, validates image digests, and checks malformed uploads.
   Use `--help` for the repo/cache/manifest/image paths. The outputs are private;
   publish only anonymized aggregate receipts.
3. For an isolated comparison select all five `shadow` flags with the span guard unset.
   Only to reproduce the combined challenger, select all five `candidate` flags and
   the separate span guard. Never set these in production without approval.
4. To roll back a mechanism, remove its variable (or set `off`); to return to the
   original recognition path remove **all six**. Restart **only the isolated instance**
   so it picks up the environment. If an opt-in comparison stored public import views
   in that isolated instance, discard its disposable cache or clear those derived views
   through the normal owner-approved process; flags do not rewrite previously cached
   import responses. For full rollback restore the prior image/commit with its existing
   index volume; there is no schema change and no rebuild to reverse.

The feature-branch 45/53 was measured on the known 53, not the 44 sealed reserve.
It is not a measurement of this main-based port or the production/ARM64 service.

### Release-port smoke, x86 only

[Aggregate receipt](tools/recognition-v9-release/smoke.json). All 25 valid upload
requests returned HTTP 200; two malformed inputs returned HTTP 422. For all five
known development files, unset, unrecognized values, and shadow matched main's
normalized response exactly (only fresh learning tickets and added diagnostic
fields excluded). Shadow produced evidence in all five. With the combined candidate,
**0/5 → 3/5 exact**, five outputs changed and no deck had a per-code regression against
the known registration. The port still misses one physical copy in h04; the digital
leader outside the viewport is still not guessed. **Do not treat this port as
benchmark-equivalent to the V9 feature implementation.** No whole-53 rerun was performed
on this port. Neither the live deployment/ARM64 catalogue/startup behavior nor public
X ingestion was tested. All 90 unit tests pass; no reserve was opened in the release work.
