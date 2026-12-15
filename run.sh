#!/bin/sh
set -eu
cd "$(dirname "$0")"
export OPENBLAS_NUM_THREADS=1 OMP_THREAD_LIMIT=2 PYTHONPATH="$PWD/.deps:$PWD"
exec python -m uvicorn app:app --host "${HOST:-127.0.0.1}" --port "${PORT:-3000}"
