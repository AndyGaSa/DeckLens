#!/bin/sh
# DeckLens Dot/recognition-v2 evaluation on Oracle lab. Run ON Oracle:
#   sh ~/decklens-lab/benchmarks/dot-eval/dot-eval-oracle.sh
# Optional: RUN_MAIN=1 (paired main control), PHOTOS=a.jpg,b.jpg (subset),
#           CHECK_ONLY=1 (verify production catalog hashes/guards, no scan),
#           SRC_DIR=~/decklens-lab/src/recognition-v2 EXPECTED_COMMIT=<sha>
# Guarantees: production catalog bind read-only (exact hashes checked in
# dot-benchmark.py), index never rebuilt, no ONNX Runtime install/import,
# no experimental flag passed, Docker --network none, 2 CPU / 6 GB,
# sequential, production container untouched.
set -eu
LAB=$HOME/decklens-lab
EVAL=$LAB/benchmarks/dot-eval
SRC_DIR=${SRC_DIR:-$LAB/src/recognition-v2}
EXPECTED_COMMIT=${EXPECTED_COMMIT:-1572c0712c5ab3909a0b22a035c7140e94ab6055}
PHOTOS=${PHOTOS:-}
CHECK_ONLY=${CHECK_ONLY:-0}
RUN_MAIN=${RUN_MAIN:-0}

# Resource guards (lab README): pause if load or memory is tight.
LOAD1=$(cut -d' ' -f1 /proc/loadavg)
awk "BEGIN{exit !($LOAD1 < 3.2)}" || { echo "ABORT load $LOAD1 >= 3.2"; exit 1; }
AVAIL_KB=$(awk '/MemAvailable/{print $2}' /proc/meminfo)
[ "$AVAIL_KB" -gt 4194304 ] || { echo "ABORT MemAvailable ${AVAIL_KB}kB <= 4GiB"; exit 1; }
[ "$(uname -m)" = "aarch64" ] || { echo "ABORT not ARM64: $(uname -m)"; exit 1; }

CACHE=$(docker inspect decklens --format '{{range .Mounts}}{{if eq .Destination "/app/cache"}}{{.Source}}{{end}}{{end}}')
[ -n "$CACHE" ] || { echo "ABORT production cache mount not found"; exit 1; }

run_one() {
  LABEL=$1; SRC=$2; COMMIT=$3
  OUT=$EVAL/out-$LABEL-$COMMIT
  WORK=$EVAL/work-$LABEL
  mkdir -p "$OUT" "$WORK/cache"
  # Symlinks only, into the read-only production mount. regional-v1 included
  # (lab-run.sh omitted it, which cost 3 exact decks in the repro study).
  for a in cards local.ivf catalog.json index.npz points.npz model.onnx regional-v1; do
    ln -sfn /ref/$a "$WORK/cache/$a"
  done
  echo "=== $LABEL $COMMIT load=$LOAD1 photos=${PHOTOS:-all28} $(date -Is)"
  docker run --rm --user "$(id -u):$(id -g)" --name "decklens-dot-eval-$LABEL" \
    --network none --cpus=2 --memory=6g --pids-limit=128 \
    --cap-drop=ALL --security-opt no-new-privileges \
    -e LABEL="$LABEL" -e GIT_COMMIT="$COMMIT" -e PHOTOS="$PHOTOS" \
    -e DECKLENS_IDLE_WORKER=0 -e OPENBLAS_NUM_THREADS=1 -e OMP_THREAD_LIMIT=2 \
    -e PYTHONDONTWRITEBYTECODE=1 \
    --mount type=bind,src="$SRC",dst=/code,readonly \
    --mount type=bind,src="$HOME/decklens-launch-qa-src/tools/launch-qa/run/cache/posts",dst=/photos,readonly \
    --mount type=bind,src="$HOME/decklens-launch-qa-src/tools/launch-qa/run/cache/posts",dst=/work/cache/posts,readonly \
    --mount type=bind,src="$EVAL",dst=/refs,readonly \
    --mount type=bind,src="$OUT",dst=/out \
    --mount type=bind,src="$WORK",dst=/work \
    --mount type=bind,src="$CACHE",dst=/ref,readonly \
    --mount type=bind,src="$EVAL/dot-benchmark.py",dst=/bench.py,readonly \
    --entrypoint python decklens:743fffe45eea /bench.py
  echo "=== DONE $LABEL -> $OUT/result.json"
}

if [ "$CHECK_ONLY" = "1" ]; then
  # Hash/guard check only: same read-only mount, no code checkout needed.
  docker run --rm --network none --cpus=1 --memory=1g \
    --mount type=bind,src="$CACHE",dst=/ref,readonly \
    --entrypoint sh decklens:743fffe45eea -c '
      cd /ref && sha256sum catalog.json index.npz local.ivf points.npz model.onnx regional-v1/*.png
      echo "cards_jpg=$(ls cards | wc -l) arch=$(uname -m)"'
  echo "CHECK_ONLY ok (compare hashes with dot-benchmark.py EXPECTED_SHA256)"
  exit 0
fi

# Branch checkout is a separate, explicit step (not done by this script):
#   git clone --branch feature/recognition-v2 \
#     https://github.com/AndyGaSa/DeckLens.git ~/decklens-lab/src/recognition-v2
[ -d "$SRC_DIR/.git" ] || { echo "ABORT checkout missing: $SRC_DIR (see clone step above)"; exit 1; }
COMMIT=$(git -C "$SRC_DIR" rev-parse HEAD)
[ "$COMMIT" = "$EXPECTED_COMMIT" ] || {
  echo "ABORT commit $COMMIT != expected $EXPECTED_COMMIT; set EXPECTED_COMMIT to override deliberately"; exit 1; }
[ -z "$(git -C "$SRC_DIR" status --porcelain)" ] || { echo "ABORT dirty checkout $SRC_DIR"; exit 1; }

if [ "$RUN_MAIN" = "1" ]; then
  run_one main "$LAB/src/main" "$(git -C "$LAB/src/main" rev-parse HEAD)"
fi
run_one dot "$SRC_DIR" "$COMMIT"
