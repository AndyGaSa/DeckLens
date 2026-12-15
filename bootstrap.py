"""One-time setup. Optional remote tournament sources must not block scanning."""

import os
import subprocess
import sys
from pathlib import Path

os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["OMP_THREAD_LIMIT"] = "2"

if __name__ == "__main__":
    if not all(
        Path("cache", name).exists()
        for name in (
            "local.ivf",
            "catalog.json",
            "index.npz",
            "points.npz",
            "model.onnx",
        )
    ):
        subprocess.run([sys.executable, "prepare.py"], check=True)
    from sources import meta

    try:
        meta(True)
    except (ValueError, subprocess.SubprocessError, OSError) as exc:
        print("Skipping GumGum:", exc)
    subprocess.run([sys.executable, "sources.py"], check=False)
    subprocess.run([sys.executable, "benchmark.py", "--available"], check=False)
