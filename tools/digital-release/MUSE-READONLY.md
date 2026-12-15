# Muse: bounded ARM64 shadow check, no deployment

**Not yet executed on Oracle.** This is permission to prepare the check, not
to modify production. Use only a local clone at the verified release SHA, a
read-only *snapshot* of the existing catalog (never a live writable volume),
an already-installed ARM64 DeckLens image with its normal Python dependencies,
and three known public development images: one gold-pill layout, one plain
or dark-circle negative, and one physical photograph. Do not fetch anything
in the checked container, use production traffic, copy secrets, pull packages,
run bootstrap/idle training, or invoke the service entrypoint.

Make a local private manifest `cases.json` with three rows, each
`{"staged":"example.jpg","image_sha256":"<sha256>","domain":"digital"}`
(use domain `photo` for the physical). Stage those files only in
`PUBLIC_QA_DIR`. The output omits originals, card IDs, labels, URLs, paths,
and per-image hashes. A run without human labels measures only behavioral
compatibility; it cannot re-establish independent accuracy.

Set absolute paths / identifiers:
- `RELEASE`: checked-out release tree, SHA verified against GitHub.
- `CACHE_RO`: read-only catalog snapshot with `catalog.json`, `index.npz`,
  `points.npz`, `local.ivf`, `model.onnx`, `cards/`, and existing optional
  regional references. Mount the snapshot, not an active service cache.
- `PUBLIC_QA_DIR`: folder with the manifest and the three approved images.
- `ARM_IMAGE`: already installed local ARM64 image ID or immutable digest.
  Do not contact a registry. Verify with `docker image inspect`.

    set -eu
    SHA=$(git -C "$RELEASE" rev-parse HEAD)
    test "$(docker image inspect --format '{{.Architecture}}' "$ARM_IMAGE")" = arm64
    for f in catalog.json index.npz points.npz local.ivf model.onnx; do
      test -s "$CACHE_RO/$f"
    done
    JOB="decklens-digital-v7-qa-$$"
    trap 'docker rm -f "$JOB" >/dev/null 2>&1 || true' EXIT INT TERM
    timeout --signal=TERM --kill-after=10s 180s docker run --rm --pull=never \
      --name "$JOB" --network none --read-only --cpus=1 --memory=3g --pids-limit=64 \
      --cap-drop=ALL --security-opt=no-new-privileges \
      --mount "type=bind,src=$RELEASE,dst=/release,readonly" \
      --mount "type=bind,src=$CACHE_RO,dst=/app/cache,readonly" \
      --mount "type=bind,src=$PUBLIC_QA_DIR,dst=/qa,readonly" \
      -w /app -e PYTHONDONTWRITEBYTECODE=1 -e OPENBLAS_NUM_THREADS=1 \
      -e OMP_THREAD_LIMIT=1 -e MKL_NUM_THREADS=1 -e PYTHONHASHSEED=0 \
      --entrypoint python "$ARM_IMAGE" -B /release/tools/digital-release/smoke.py \
      --manifest /qa/cases.json --images /qa --baseline-code "$SHA" > "$PUBLIC_QA_DIR/digital-v7-shadow.json"

The script verifies the local assets before and after the run. It calls
`vision.analyze` in off and shadow modes, insisting on identical rows after
removing the sole diagnostic field. In the returned JSON, look for ARM64,
positive gold-pill proposals only on the matching layout, zero proposals
on both negatives, and matching frozen catalogue/index digests. Report
p50/p95 and peak RSS as a tiny one-CPU smoke test, not a latency claim.
Stop and report any failure, unexpected proposal, lack of positive proposal,
timeout, RAM limit, or pressure on the host. Do not retry repeatedly or run
the full benchmark. Return only the sanitized JSON and short explanation in
Muse's QA branch.

**Reversal:** stop/delete only this disposable QA container and unset
`DECKLENS_DIGITAL_QUANTITY_V7` (or set `off`) in subsequent QA processes.
No running app, database, Docker Compose file, service config, or volume is
modified, so no production rollback/restart is needed. Never set
`candidate` on Oracle or production under this protocol.
