# DeckLens

A local One Piece TCG photo-to-decklist scanner. Upload a tabletop photo or a deck-builder screenshot, or paste a public X post. Review suggested cards against the original, edit quantities and export a plain-text list with the leader first. Use the ES / EN selector to switch between Spanish (default) and English. Your choice is saved in this browser. Switching languages keeps edits and filters intact. Card codes, original posts and simulator TXT content stay unchanged.

## Frontend

With Bun 1.5.0 and Node 24, run `bun install --frozen-lockfile` and `bun run check`. This checks lint and formatting, runs UI unit tests and builds the Vite frontend. Use `bun run fmt` to format JS and CSS. Docker serves the compiled page under the same FastAPI routes. Local Python runs still serve source files. For hot reload, run `bun run dev` alongside the Python API on port 3000. See [frontend measurements](BENCHMARK.md). The recognition benchmark remains separate.

## Run locally

Use Python 3.12 on Linux, curl, Tesseract with English data and the DejaVu Sans fonts. Allow several GB of RAM and at least 2 GB of free disk space. The initial download and CPU index build can take several minutes. No GPU or paid inference key is required.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python bootstrap.py
sh run.sh
```

Open http://127.0.0.1:3000. Later starts only need the virtual environment and `sh run.sh`. To refresh card data, stop the server, run `python prepare.py`, then restart. A failed image download is skipped. Upstream artwork, coverage and print IDs may change. The local index is specific to the cache and should only be loaded from a trusted source.

A Dockerfile is also provided for a local build.

```sh
docker build -t decklens .
docker run --rm -p 127.0.0.1:3000:3000 -v decklens-data:/app/cache decklens
```

## From photo to TXT

1. **Subir imagen** accepts JPEG, PNG or WebP. Browser paste and drag-and-drop are supported. For a public X post choose **Pegar enlace de X**. The importer asks for the original resolution before smaller sizes. A multi-deck post shows a separate tab for each likely build. A link ending in /photo/2 can select the second image. The editor shows the image dimensions and warns about resolution below 1,200 px on the long edge. For a small upload it offers to try the original X post. Edits stay with each build while switching tabs.
2. Select a pin on the photo or a row in the list. Confirm a candidate or search by name or set code. Use **Añadir** for obscured cards. The close button moves a row to **Apartadas**, where it can be restored. Check prizes even if the total already says 50.
3. **Copiar** and **TXT** combine duplicate codes and put the leader first. Exports without exactly one leader and 50 main cards are named with a `-parcial` suffix. **Guardar** stores a list in the browser. Refreshing the page discards an unsaved scan.
4. **Torneos** has X examples, imported posts and a GumGum view. Example pages distinguish **Revisión manual** from **Lectura automática**. Manually entered estimates are never passed to the pixel scanner. Imported scans open in automatic mode.

## Resource limits

Run one Uvicorn worker on a small CPU server. Each process admits one active image analysis and up to two waiting for a slot. The slot is acquired before decoding pixels. When the queue is full or a wait exceeds 45 seconds the API returns HTTP 429. Multipart uploads may already have been buffered by the web framework, so also set request size and rate limits on the reverse proxy.

Repeated X imports reuse up to 64 public photo results in memory per process. The key includes the local file path, modification time and size. Replacing a file or restarting the process invalidates the corresponding entries. Uploaded images and their results are excluded from this cache. User edits and leader selection are applied to independent copies.

## Implementation

- `prepare.py` indexes public card art from OPTCG API and Bandai. It downloads the ONNX Model Zoo MobileNetV2 model with a SHA-256 check. The initial model is pretrained. There is no custom model training or paid API.
- `geometry.py` uses RootSIFT, a local FAISS inverted index and affine RANSAC to locate prints and estimate orientation. It retains distinct angles in fanned groups. A second contrast-enhanced scale can recover obscured faces.
- `vision.py` runs MobileNetV2 locally via OpenCV DNN, ranks candidates using pooled features and a spatial color descriptor, reads quantity markers and runs Tesseract on printed codes. Geometric matches drive identification. Regular grids can propose missing cells, correct a misplaced quantity badge and count repeated artwork on sheets that show one tile per copy. Low-resolution labels are retried with contrast enhancement and a tighter crop. On a dense sheet, a second search can mask known tiles to isolate weaker artwork. Each new candidate needs at least two visible copies in the original pixels.
- `strips.py` compares exposed artwork along the left or top edge when most of a card is covered. It groups aligned cost symbols in vertical stacks. A fully obscured column needs at least five aligned symbols to be considered. Ambiguous headers are checked again on a narrower strip to avoid the overlapping sleeve. A single top strip can be verified against an exposed face in another column. `glare.py` searches gaps in a row of a small tabletop photo. It subtracts local brightness to compare color patterns under glare, requires a clear lead over other cards and checks for repeated printed edges. A second pass can check the end of a row. It requires a local geometric match, compatible colors and repeated edges. These candidates are flagged for review.
- `refine.py` checks incomplete full-size tabletop scans using visible evidence from aligned edges, repeated headers, multiscale stack counts and nearby art. The first gallery visit schedules the same checks for incomplete stored scans in the background. Reload to see revised estimates. These checks never receive the manual decklist.
- Physical quantities are estimates from left-edge repetition, partial strips, vertical feature matches and a limited detector for blue or purple dice with gold tens. Extra leaders and incompatible colors can be excluded reversibly. No unseen card is added to reach 50. Rules and ban lists are not fully validated.
- `app.py` serves the UI, selects the image with the most distinct active codes and offers other photos with at least six codes separately. A single candidate deck can also use a leader from another photo. The catalog and photo scans work offline after setup. OCR without the optional system binary falls back to visual matches.
- `sources.py` reads public X posts through FxTwitter or VxTwitter and public tournament HTML from GumGum. The UI compares a list to recent decks of the same leader, showing common missing cards as optional suggestions. This is a changing sample of the metagame.
- `python sync.py` attempts to update recent decks for the ten profiles and GumGum. Use `python sync.py --profiles user1 user2` or `python sync.py --profiles --links https://x.com/user/status/1234567890123456789` for custom input. The public timeline endpoint can return HTTP 429 or no data. Direct links and uploads stay available independently. No always-on monitoring of X is enabled.

## Evaluation

```sh
python -m unittest discover tests -v
python benchmark.py --all-photos
python stress.py
python stress.py --edge 1024 --quality 65 --output stress-1024.json
# Optional UI regression test with Chromium installed and a running server
python -m pip install playwright
python tests/browser.py
python tests/language.py
```

The ten public development posts have 26 images and 11 decklists. SStorm shared two different Franky lists in a single post. The 177 expected codes count each code once per deck, including its leader. The reference lists in `examples.py` are human transcriptions, including inferred hidden copies. They can contain mistakes. The separate Buggy photo is represented by the tentative `Buggy-manual.txt` only and is excluded from the measurements.

`baseline.json` records the first pass on four new deck photos with the earlier scanner, before adjusting for those formats. It found 56 of 63 expected codes and no exact lists. The new fixtures cover overlapping Jinbe cards, two Franky builds with different stack orientations and a Japanese Luffy grid. This pass used the relevant image for each list.

The evaluation compares every code and count, with differences recorded as [detected, expected]. The all-photos run uses the post importer on cached media. The compression tests preselect the relevant photos before resizing and encoding them to JPEG. The heuristics were adjusted using these development examples, including both compression settings. Run the benchmarks sequentially to avoid OCR timeouts on small CPUs. These results do not estimate accuracy on unseen decks. Changes to reference art or JPEG encoding can affect repeatability.

### Measured on 15 December 2026

The local index contains 5,472 images. Each count error is one correctly identified code with an incorrect number of copies. A wrong code can produce both a missing and an extra code.

| Input | Exact lists | Expected codes found | Missing | Extra | Count errors | Report |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| Full size, all photos | 11/11 | 177/177 | 0 | 0 | 0 | `benchmark.json` |
| 1,280 px, JPEG 72 | 11/11 | 177/177 | 0 | 0 | 0 | `stress.json` |
| 1,024 px, JPEG 65 | 8/11 | 175/177 | 2 | 0 | 7 | `stress-1024.json` |

The 1,024 px run matched Montreal, Jinbe, both Franky builds and the Japanese Luffy sheet. Three lists still needed corrections.

| Post | Errors at 1,024 px |
| --- | --- |
| speedroop99 | Missed OP18-088 and counted four OP05-119 instead of one. |
| giorgioking98 | Missed OP18-047 and counted four OP17-050 instead of three. |
| davidmelee98 | Found every code but misread five quantities on the photo with dice. |

Prefer an original image or public post link when a screenshot obscures cards. Always check the list against the image before importing it. A plausible total alone cannot detect a wrong code or two count errors that cancel out.

For contributions, use a new public post or a photo you can share, verify the exact codes with the player when possible, and evaluate it before adjusting thresholds. Keep a separate holdout set. Run `python package.py` from the project directory to generate source and TXT archives in ../shared.

## Privacy and licensing

The app is intended for a trusted single user. It has no accounts, authentication or public rate limiting. Keep the port private. The server processes uploads without adding them to the collection. Public post IDs are sent to the public import providers. Public post media and metadata stay in cache/posts and can be removed locally. Saved lists use localStorage. Never commit the cache.

Code is MIT licensed. Third-party images, post text, models, data and fonts remain under their respective terms. No tournament photos, card images, model weights or FAISS indexes are included in the source archive. The decorative ship is an original AI-generated illustration. Inter and Space Grotesk have licenses under static/. Review redistribution and provider terms before public deployment. This is an independent fan project.

[OPTCG API](https://optcgapi.com/) · [Bandai](https://en.onepiece-cardgame.com/) · [GumGum](https://gumgum.gg/) · [ONNX Model Zoo](https://github.com/onnx/models) · [FxTwitter](https://github.com/FixTweet/FxTwitter) · [VxTwitter](https://github.com/dylanpdx/BetterTwitFix)

### Learning from corrections

After a fresh upload or X import, edit a detected card code or quantity. Choose **Share corrections**, review the selected rows, then explicitly confirm. Saving, exporting and scanning alone never submit labels. Gallery examples, added cards and removed rows are excluded. Re-scan if a ticket expires (30 minutes, up to 4,096 pending regions per process, lost on restart).

The server rectifies the detected region and extracts 256-bit DCT fingerprints of the art, surrounding context and source. This is incremental nearest-neighbor learning alongside the existing scanner. MobileNet weights stay fixed. For the same mode and predicted code, it checks up to 256 recent cases. A close personal match can suggest a card ID or a digital quantity on the next scan. Tabletop quantities use the separate community calibrator below. A community suggestion needs agreement among close matches from at least two browser IDs and visually distinct sources. Browser IDs are not verified people. Counts require the same original count, unchanged code and similar surroundings. When both fields change, only the code is suggested. All suggestions require confirmation. Coverage and accuracy on unseen decks remain unmeasured.

Keep cache/learning-v1.sqlite3 on the persistent Docker volume. Use one worker. Override DECKLENS_LEARNING_DB for isolated tests. The main database holds at most 4,096 cases with a 2,048-page limit (8 MiB with default pages), plus temporary journal space. Cases older than 90 days are ignored and pruned on the next submission. The store contains pseudonymous browser hashes, fingerprints, mode, original and edited codes and counts, and timestamps. Treat fingerprints as potentially linkable. Learning stores no image files. Public X caching is separate.

Use **Data and privacy** to erase contributions before clearing browser storage. The random key in localStorage is needed for deletion. Serve over HTTPS and keep X-DeckLens-Key out of logs. Limit requests at the reverse proxy. The 100 contributions per browser per hour check can be bypassed by resetting browser storage.

Run tests/learning_browser.py only against a disposable localhost instance on port 3027 with BASE_URL=http://127.0.0.1:3027/ and a separate temporary database configured on the server. It submits a synthetic edit and tests removal.

### Demo, card reader and community stats

**Try an example** opens a cached automatic reading from the seeded examples. It does not submit a new scan. Select a thumbnail for the English base print or a photo marker for a side-by-side comparison with the detected region. Tap the card to zoom and scroll to read effects. Select the name to edit. The original crop may show alternate artwork. Bandai and OPTCG API receive the requested card code from the server on cache misses. The server caches at most 24 full-size images in memory and keeps the local thumbnail available offline.

The home page fetches aggregate counts from /api/stats. Each interactive upload or X build with at least one included detection increments the scan counter from deployment onward, including repeated scans. Gallery views and CLI benchmarks are excluded. Active corrections are unexpired stored cases, which can decrease after deletion or expiration. Neither counter measures accuracy or unique players. Set BASE_URL to your running seeded instance to run python tests/reader.py.

### Community quantity calibration for tabletop photos

On a photo marker or the count in the list, open **Correct quantity**. The
dialog distinguishes this group from the total for this card, so two separate
groups stay separate. Confirm the visible quantity even when the scanner was
right, then opt in through **Share corrections**. Applying or exporting a
count does not share it. This path collects only quantized measurements of
header/edge repetitions, the verified label, and the existing pseudonymous
contribution data. No additional image is retained. Ordinary OCR/dice and
card-ID paths are unchanged; cards the scanner failed to locate still need to
be added manually.

The tabletop calibrator does not read the card code as a model feature. It
keeps one sample per near-identical whole photo, caps contributions per
browser, and holds out entire browsers and their card codes. It only offers
a one-copy adjustment if the held-out results improved with no wrong
adjustments; otherwise the base scanner remains in use. Suggestions do not
alter the export without confirmation. Deleting contributions invalidates
the in-memory calibrator. Synthetic tests verify this gate, not accuracy on
new real-world decks.

### Public X contributions to Tournaments

**Scan and share** is the default when pasting a public X/Twitter link; clear
the checkbox for **Scan only**. Local uploads never enter the public gallery.
Imports are listed only if the scan has a plausible leader and enough cards
to represent a deck. These are labeled as unverified, not official results.
The app deduplicates by public post ID. It stores a link and automatic deck
snapshot on the cache volume, not the submitter's identity, full post text,
corrections, or training features. The snapshot references eligible images
from the existing public X cache. It does not train on unverified counts.
The gallery shows at most 40 recent posts; storage caps at 80 and entries
expire after 90 days. Operators can remove any entry by deleting its ID
from the posts table in cache/community-v1.sqlite3. Public-media caching
for a scan is separate and also applies to the scan-only choice.

### Shared manual revisions

With **Scan and share**, the publishing browser's eligible corrections are
saved automatically once the list has one leader and 50 cards. It stores only
review groups and counts for that public post and image; the original automatic
reading stays available. A partial edit does not replace the last valid
public revision. Others see the revision by default from Tournaments or when
pasting the same link. **Scan only** never publishes edits.
Copy limits are applied by card code across alternate prints. Deck-construction exceptions confirmed by card text include Pacifista (OP01-075), Biscuit Warrior (OP08-072), Prisoner of Impel Down (OP16-042) and Sleeptids (OP18-093);
it is not a full deck legality check.

Only the browser that shared a community post can save its public review.
A separate random browser key grants that permission; only its hash is
stored on the server. Keep `X-DeckLens-Publisher` out of logs. Old unclaimed
entries get an owner on their first explicit re-share. Clearing browser
data loses editing permission. There is one public revision per build,
with version checks so an old tab cannot overwrite a newer revision.

### Minimal analytics and idle training

Open `/#estadisticas` for the anonymous 7-day funnel and 14-day breakdown:
openings → scan started → result → TXT copied/downloaded. Each outcome is
counted at most once per loaded page, not once per person. Only a coarse
referrer category is collected. The unlisted dashboard shows only aggregate
counts and is not an access-controlled admin page. The analytics tables store daily counts,
not identifiers, full referrers, photos, or event history. Retention for
daily counts is 90 days. Errors and incomplete scans are signals, not
mutually exclusive funnel steps. Older aggregate counters are separate.
Background scans do not count as user activity.

In Docker the idle worker is on unless `DECKLENS_IDLE_WORKER=0`. It waits
for three minutes without scan activity, then can take one low-priority
job every 30 minutes. Foreground scans interrupt it, and jobs have a 95
second cutoff and a free disk/memory guard. The worker checks one public X
profile at most every six hours and does not retry around provider limits.
The round-robin starts with DogXwisdom and SStorm, followed by the other
reference players, to preserve diversity. Previously curated photos for
those two are also prioritized without requiring a profile request.
It uses only manual curated references or an explicit public list of one
leader and 50 cards from the same post, with strong evidence that the photo
matches the list. Other links may be checked but never become labels. Raw
discovered photos are temporary and no worker entry is published to
Tournaments. No credentials, uploads, private revisions or browser keys
are used. Existing MobileNet weights are not retrained. The verified
count samples participate in the same held-out gate as community
contributions; the base scanner remains if no candidate passes.

`cache/idle-training-v1.sqlite3` holds bounded queue state and derived
numeric labels. Check worker status through `GET /api/activity`.

The worker alternates cached, manually transcribed reference photos with
new public candidates. It reports exact lists, missing/extra card codes,
and count errors for known single-photo references, separately from
validation on held-out photos. The displayed reference checks are
versioned with the scanner; a code change does not inherit old accuracy
numbers. No synthetic scans are added to the usage funnel. The quantity
model can use up to four regions per photo, while evaluation splits by
author and keeps minimums and improvement requirements on distinct
photos. A partial region match is not evidence that the full deck was read.

### Physical stacks and regional artwork

On aligned tabletop photos, DeckLens checks for repeated cost icons and long sleeve edges. It uses a narrower strip when multiple stacks have very little exposed artwork. Dice, partially covered groups found by occlusion recovery and digital lists bypass this recount. Changes are flagged for review. The detector never uses a target deck size to select the count.

At startup a background thread fetches five optional Japanese print references from Bandai into cache/regional-v1. Existing installations do not need to rebuild the English index. Matching looks for an unoccupied position at the scale of adjacent cards and checks leader colors. Preload the references for offline QA with `python -c 'import regional; regional.populate()'`. If unavailable, the detector skips those references.

For a separate copy that was missed elsewhere in the image, select the separate-copy checkbox in the group editor. A shared correction then stays out of the verified stack training data. For an actual stack, confirm its count and choose **Share corrections** to contribute. Normal editing alone does not submit training labels.

Run `python audit_counts.py references.json photos > /tmp/paired.jsonl` on a local cache. The input maps image filenames to reference counts by code including the leader. Each pair uses one identical initial scan. Copy limits apply to both sides. The audit includes normalized quadrilaterals, changed quantities and match evidence. Keep these records private when using private photos.

In a local paired replay against c90e04f of the 17 labeled launch images from the qa/launch-barcelona branch, exact lists rose from 2 to 11. Eight development photos went from 0 to 6 exact. The nine remaining photos went from 2 to 5. Previous errors on this collection were already known. On three additional Nami references (Sofia, Mexico and São Paulo) both versions recovered the two digital lists and missed the tabletop list. These small sets do not establish accuracy on new uploads.

## CI/CD

GitHub Actions (.github/workflows/ci-cd.yml) runs the unit tests and validates the Bicep on every PR and push to main. Pushes to main then deploy infra/main.bicep (Container Registry, a Container Apps environment and a Container App with a managed identity that can pull from the registry), build the Docker image with `az acr build`, and roll the Container App to that image tag. Staging scales to zero when idle; production keeps one replica warm.

Setup: create a resource group and an Entra app registration with a federated credential for the repo's `production` environment, with Contributor and User Access Administrator (or Owner) on that resource group. Add repository secrets AZURE_CLIENT_ID, AZURE_TENANT_ID, AZURE_SUBSCRIPTION_ID and the variable AZURE_RESOURCE_GROUP.

Environments: a push to `main` deploys to `production`. A manual run (workflow_dispatch) from any other branch deploys to `staging`. Each environment defines its own `AZURE_RESOURCE_GROUP` variable (production: `decklens-rg`, staging: `decklens-test-rg`) and needs its own resource group, role assignments and federated credential (`environment:production` / `environment:staging`). Pull requests only run tests and the Bicep build. `.github/CODEOWNERS` requires owner review for workflow and infra changes.

The cache volume is not yet on Azure Files, so cached data is lost when the container is replaced.


### Share public deck links

For an already published X deck, **Share deck** opens the phone's share menu (or copies the link on browsers without native sharing). The link `/mazo/<post-id>-<photo-index>` has a server-rendered Open Graph preview with the original caption, leader and deck photo; the recipient opens the existing deck with TXT copy/download without rescanning. Additional cached photos, including matchups, open separately. Preview appearance depends on the messaging app. The link refers to the current **public** version, not local or pending edits. Scan-only uploads and unpublished drafts are not published by this feature. Links follow the existing public gallery's retention and capacity limits; expired or removed entries return 404. No additional photos, credentials or user identifiers are stored.

**Reverse proxies:** preserve the externally visible Host and HTTPS scheme in forwarded requests, or explicitly set `DECKLENS_PUBLIC_ORIGIN=https://your-public-host.example` in the container environment. This setting produces absolute Open Graph image and page URLs even when the reverse proxy rewrites Host to an internal container name. Set it separately per environment; never copy the production origin into staging. Restart the app after changing its environment. Verify `og:image` and `og:url` through the public host before sharing.
