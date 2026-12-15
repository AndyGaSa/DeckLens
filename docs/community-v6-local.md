# Community V6: real scanner in a local, opt-in sandbox

This is a **separate local ASGI application**. Normal DeckLens routes never
import it. It calls the real DeckLens upload decoder and `vision.analyze`
on the frozen local index, without starting DeckLens lifespan, learning or
analytics. It is not a production route or a candidate to enable for users.
The inherited V5 companion remains separate.

The launcher requires `DECKLENS_COMMUNITY_V6_LOCAL=1`, binds to 127.0.0.1
with forwarding headers disabled, rejects non-loopback clients and other
hosts/origins, and serves only the exact synthetic fixture previously
approved by SHA-256. It has no URLs or third-party calls in its entry points.
The test fixture is generated locally by compositing one indexed public
OP05-119 face, with no contributed photographs and no inference outputs
treated as labels. SHA-256 binds input bytes but does not prove that the
operator selected synthetic media; never pin a real photograph.

Normal `app.py` behavior is unchanged: only its bounded EXIF-aware decoder
was factored out for reuse. The local browser keeps the File for display,
receives short-lived single-use tickets bound to a pseudonymous browser key,
and can correct code and quantity and download a deck TXT without a database.
The bounds are five minutes, 256 tickets in memory, 64 rows per image, and a
800,000-byte fixture limit below multipart disk spooling. Tickets keep exact normalized region geometry, rotation,
oriented dimensions and derived hashes; they do not retain original or
rectified pixels. If and only if both consent boxes were checked, the original
fixture is re-uploaded, its bytes verified, EXIF/scan rotation reapplied, and
the contained quadrilateral rectified and metadata stripped. No photo is
written to disk by the adapter. Crops are retained only in the temporary
SQLite DB, subject to the inherited rules. Browser session owns contributions
until withdrawal; this is not a persistent account across closed sessions.

## Reproduce

From the repository root with DeckLens dependencies installed:

    DECKLENS_COMMUNITY_QA_CACHE=/path/to/frozen-cache \
      python -m unittest discover -s tests -p 'test_community_local.py'

One test uses a real Uvicorn socket and scanner, without mocking detection. It proves
wrong-host/origin rejection, wrong fixture rejection, owner-bound ticket
and reuse rejection, both code and qty changes with no DB absent consent,
separate crop consent, duplicate/support, conflict/review, zero synthetic
training rows, and withdrawal, including deletion of the donor's crop when another person
still supports the label. Run `node tests/community_local_txt.cjs` to test
the exact TXT formatter shipped in the browser.

For a manual UI session, use a disposable checkout with its `cache` linked
to the same frozen read-only index. Create the fixture with the helper:

    PYTHONPATH=tests python -c 'from pathlib import Path; from test_community_local import fixture; Path("/tmp/decklens-v6-fixture.png").write_bytes(fixture(Path("cache")))'
    DECKLENS_COMMUNITY_V6_LOCAL=1 \
    DECKLENS_COMMUNITY_FIXTURE_SHA256="$(sha256sum /tmp/decklens-v6-fixture.png | cut -d" " -f1)" \
      python community_local.py

Browse to `http://127.0.0.1:8766/`, choose the fixture and scan. Change code
and amount, leave consent off, and download the TXT. Run again to get a new
ticket for sharing. No remote browser access/tunnel is supported.
Playwright scenario: `python tests/community_local_browser.py
/tmp/decklens-v6-fixture.png --browser /path/to/chrome-headless-shell`.
Chrome for Testing 160.0.8195.19 verified scanning, changing a card and quantity,
and downloading the exact corrected TXT; the local storage directory stayed
empty with consent off. Consent-on and review are covered by separate HTTP tests.

## Review and exports

The admin review, resolve and export API require the random server Bearer
token printed only to the local console. No row or crop is shared publicly.
The auth gates separate browser ownership (correction/withdrawal) from
administrative review. The export writes QA-only accepted labels with
allow-listed evidence, no author or pixels, plus an **empty** training JSONL
and manifest: all source material here is synthetic. Review and withdrawal
invalidate QA snapshots. Preparing a future genuine training set requires
verified human review, explicit separate training authorization, approved
genuine provenance, and an exclusion gate against synthetic or predicted
labels. No training was run and no production collection was activated.
