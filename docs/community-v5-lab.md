# V5: community integration lab

Isolated companion to DeckLens main (743fffe). Neither the main app nor its
existing community or learning routes import this fixture. It binds only to
IPv4 loopback, refuses other Host origins, uses only a generated fixture with
one observed region, creates its database in an ephemeral directory, and
requires explicit opt-in to start. This is not a scanner integration or a
candidate to enable in production. No uploads, inference, training, photos,
external API calls, or third-party data.

    DECKLENS_COMMUNITY_LAB=1 python community_lab.py
    python -m unittest discover -s tests -p test_community_lab.py
    python -m unittest discover -s tests -p test_community_learning.py

Open the loopback address printed on startup. Change the fictitious card code
or quantity, leave both boxes unchecked, and download the deck TXT.
The export uses the same quantity/code line format as static/app.js, but does
not call the actual app formatter. Sharing metadata is a distinct action; the
crop checkbox requires the sharing checkbox too. The crop is produced by the
server from the registered fixture region, not provided by the browser.

The admin routes POST /admin/review, /admin/resolve (region, code, qty), and
/admin/export need the ephemeral Bearer token and local host. The owner
resolves conflicting labels explicitly; the filtered export manifest never
returns crop bytes. The deletion button removes support by the local token
and invalidates local export snapshots. This synthetic process is sequential;
it does not have persistent browser identity, real scanner tickets or a
production review UI. No automatic changes are applied to the scanner.

Before considering real opt-in: bind app-scanned regions and consent to
server-side tickets and existing ownership identities, validate crop source
and retention in the real image pipeline, and check retention policy against
real usage. The lab records the actual crop donor separately from label
support. Deleting the donor clears crop bytes even when another person
supports the same label. Rejecting a conflicting label also purges its crop.
This branch does not migrate real data; do not attach real data or deploy
it. Browser test was unavailable because Chromium could not start; the
round-trip tests use a real loopback HTTP server and temporary SQLite.
