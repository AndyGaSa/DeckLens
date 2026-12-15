#!/bin/sh
# Usage: sh run-docker.sh <existing-decklens-container> [seconds]
set -eu
prod="${1:?Indica el contenedor existente de DeckLens}"
duration="${2:-14400}"
case "$duration" in ''|*[!0-9]*) echo "Duración inválida" >&2; exit 2 ;; esac
dir="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)"
image="$(docker inspect --type container --format '{{.Image}}' "$prod")"
cache="$(docker inspect --type container --format '{{range .Mounts}}{{if eq .Destination "/app/cache"}}{{.Source}}{{end}}{{end}}' "$prod")"
if [ -z "$cache" ]; then
  echo "El contenedor no tiene un volumen /app/cache. No se pudo reutilizar el índice sin tocar producción." >&2
  exit 2
fi
case "$cache$dir" in *,*) echo "Las rutas no pueden contener comas" >&2; exit 2 ;; esac
code=/app
work=/qa/run
home=/qa
name=decklens-launch-qa
if [ "${DECKLENS_QA_RETEST:-0}" = 1 ]; then
  code=/candidate
  work=/qa/retest/run
  home=/qa/retest
  name=decklens-launch-retest
  mkdir -p "$dir/retest"
  cp "$dir/retest-links.txt" "$dir/retest/links.txt"
  cp "$dir/references.json" "$dir/retest/references.json"
fi
set -- \
  --mount "type=bind,src=$dir,dst=/qa" \
  --user "$(id -u):$(id -g)" \
  --cap-drop=ALL --security-opt no-new-privileges \
  --cpus=1.5 --memory=3g --pids-limit=96 \
  -e "DECKLENS_CODE=$code" -e "DECKLENS_RUN=$work" -e "DECKLENS_QA_HOME=$home" \
  -e OPENBLAS_NUM_THREADS=1 -e OMP_THREAD_LIMIT=2 -e PYTHONDONTWRITEBYTECODE=1
for asset in cards local.ivf catalog.json index.npz points.npz model.onnx; do
  set -- "$@" --mount "type=bind,src=$cache/$asset,dst=/ref/$asset,readonly"
done
if [ "$code" = /candidate ]; then
  root="$(CDPATH= cd -- "$dir/../.." && pwd -P)"
  set -- "$@" --mount "type=bind,src=$root,dst=/candidate,readonly"
fi
exec docker run -d --name "$name" --entrypoint /bin/sh "$@" "$image" -c '
  set -eu
  mkdir -p "$DECKLENS_RUN/cache"
  ln -sfn "$DECKLENS_CODE/static" "$DECKLENS_RUN/static"
  for asset in cards local.ivf catalog.json index.npz points.npz model.onnx; do
    test -r "/ref/$asset"
    ln -sfn "/ref/$asset" "$DECKLENS_RUN/cache/$asset"
  done
  exec nice -n 10 python -u /qa/batch.py --seconds "$1"
' qa "$duration"
