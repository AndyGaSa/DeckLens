# Physical stacks and alternate print recognition

The detector searches a separate index of 50 verified prints for 46 card IDs. It reuses the first SIFT pass and the existing FAISS partition without rebuilding the persistent catalog. A match needs at least eight geometrically consistent points and a matching pattern of light and dark areas outside the sample watermark. A stronger competing match must also pass stricter visual and geometry checks. A poorly centered box can move when the same card has much stronger evidence at a different location. Crossed cards can keep separate boxes.

The pack contains compressed descriptors and grayscale signatures. It requires no network access for recognition. Existing local thumbnails take priority. For a registered missing thumbnail the browser can request the public print from its listed CDN. Scan images are never sent to these hosts.

## Local checks

| Test | Before this index | With this index |
| --- | ---: | ---: |
| Clean reference sheets | 18/50 | 50/50 |
| Rotated reference sheets with JPEG and dimmer contrast | 18/50 | 50/50 |
| Seven additional physical originals | 5/7 | 6/7 |
| Same seven photos including all six transformations | 28/49 | 30/49 |
| Digital controls with a verified deck list | 3/4 | 4/4 |

The first two rows test retrieval at the expected positions using the source illustrations. They do not measure performance on independent deck photographs. A separate set of 100 other catalog illustrations, including 50 promotional prints, produced no additional detections. The six other digital controls retained their previous counts but lack independent references. The alternate prints restored three copies of Sanji in one physical deck and four copies of Otama in a digital list. A second physical deck recovered Sugar but still had one missing ID and one extra ID for an absolute count error of three.

Across the 49 additional physical inputs the sum of absolute quantity differences fell from 141 to 117, counting missing and extra cards. Five Kaizoku checks passed, including a crop, a masked QR code and two JPEG resizes.

The broader regression screen used 39 distinct physical originals with six transformations each plus ten digital captures. It checked the new first-pass votes on all 283 inputs. We reran the full reader for all 16 inputs with qualifying votes and 14 controls, including every digital capture, the Enel photo and the seven additional physical originals. The other results reuse the prior local scans. The full reader can retry with enhanced pixels, so this screen has narrower coverage than rerunning every stage of every scan. The production catalog updates independently and can already contain some prints.

Before adding this index, printed anchors and the neural stack counter together raised exact lists on four transformations of the main 32 photos from 93/128 to 102/128. Absolute count error fell from 137 to 105. The 32 originals stayed at 31 exact. The remaining photo does not show the expected leader. Two additional transformations of these same photos went from 41/64 to 44/64. Some main photos were used for development and training. These numbers measure regressions on known images and should not be extrapolated to unseen decks.

## Reproduction

Use the repository dependencies and an initialized local catalog. Place each reference in a local directory with the exact key from `tools/print_sources.json` as its filename, without an extension. Each entry contains the public source URL and SHA-256. The builder rejects changed inputs. For deck tests use a private JSON array of records with `path`, `sha256` and `truth`, a mapping of card ID to expected quantity. Each input must have a unique digest. Choose a new output file for every run.

```sh
export PYTHONPATH=.
python tools/build_print_index.py cache/prints --output cache/rebuilt.npz
python tools/check_print_index.py cache/prints
DECKLENS_PRINT_INDEX=0 python tools/photo_stress.py cache/manifest.json cache/before.jsonl --extended
DECKLENS_PRINT_INDEX=1 python tools/photo_stress.py cache/manifest.json cache/after.jsonl --extended
python -m pytest -q tests
```

The check uses the installed pack. The extended deck test adds warm lighting with a slight rotation and messaging-app compression to the five standard inputs. Compare exact ID and quantity maps. An equal total alone is insufficient.

Set `DECKLENS_PRINT_INDEX=0` and restart to disable alternate print retrieval. The earlier features can be disabled independently with `DECKLENS_PRINT_ANCHORS=0` and `DECKLENS_STACK_CNN=0`. These settings participate in the local training cache fingerprint.
