# Muse: exact public development inputs for the bounded ARM64 shadow check

This handoff prepares **three known development cases**, not a new held-out
test. No ARM64 scan, Oracle connection, deployment or data transfer has been
performed by Dot.

- [Codex staging helper source](https://github.com/AndyGaSa/DeckLens/blob/0aab07d27fdabaa55cb2e3e0914e48203bf7474f/tools/digital-release/prepare_arm.py)
  at immutable SHA `0aab07d27fdabaa55cb2e3e0914e48203bf7474f`; blob
  `798134f7a5e18f6fefbfc19a6ad3f821e8bc27d5`. It only reads local files,
  verifies the frozen manifest and the three image digests, and writes a new
  private directory. Dot ran that exact helper with umask 077 against frozen
  V6 final-genuine development manifest
  `ea340bed7ec23e0770c4b9d9e08c6ca7732f2743e4e31d76128251b90b66ac08`.
- [Release and read-only procedure](https://github.com/AndyGaSa/DeckLens/blob/ca267a55be8e93aa1cd03b6cd3f4629b10cc31bb/tools/digital-release/MUSE-READONLY.md)
  at release `ca267a55be8e93aa1cd03b6cd3f4629b10cc31bb`.
  Do not mount the downloader or the staging helper in Oracle.

## Prepare privately outside the checked ARM64 process

Use the supplied `retrieve_arm_public.py` from a disposable preparation
directory with network access, curl and an existing DeckLens Python/Pillow
environment; tested against Pillow 13.0.0 and libjpeg-turbo 3.2.0. No new
dependencies or packages are needed in the Oracle image.

    umask 077
    python3 retrieve_arm_public.py /absolute/path/to/NEW_PRIVATE_DIR

The script requests only the three pinned originals over HTTPS. One public
Bluesky blob normally redirects to its content store. The circle capture is
normalized exactly like frozen DeckLens `sources.photo`: EXIF orientation,
RGB and JPEG quality 96. This is **not** a substitute photo. The script pins
its RAW public-origin hash first, and its final JPEG hash separately. It
creates the bundle atomically only if all three bytes and the manifest agree.
If the original changes, font/codec environment is different, an input is
not available, or any verification fails, stop; don't resize or replace it.

| File | Role | Frozen SHA-256 |
| --- | --- | --- |
| new-001.jpg | Gold pill positive | 3223b6e68274edf79331e7ad81d08a7b529e743c948fbd306632dd1662b31d78 |
| new-017.jpg | Dark circle negative | 14b9850223d520c2c7cedef95bda0ee397b05e4cb9afdc1b67f6858a350f341f |
| new-019.jpg | Physical negative | 304ff477f98c0b1f7dd1f756bf2e7930ac363d8932f2557226b1930a84bfa9d7 |
| cases.json | Sole manifest | 9c2b028c56944ef2a6394cc340fe4da89513d23f83d798c5d2c382a895b937ee |

Only the resulting private directory is `PUBLIC_QA_DIR`; keep the images
and manifest out of GitHub. Do not copy stage outputs to production
or use the checked process to make network requests. Continue with the
pinned read-only procedure: disposable container, no network, one CPU,
three cases, 180-second ceiling, production untouched. Gold alone should
produce proposals, circle and photo zero; shadow must not alter results.
Return only the sanitized smoke JSON and note any limit/stop condition.
