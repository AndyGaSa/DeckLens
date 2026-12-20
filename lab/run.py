"""Experiment lab runner.

Scores the scanner on the development fixtures along several axes at once
(accuracy, latency, CPU time, memory, estimated cost) and records everything
needed to reproduce the run. It never writes to tracked files.

    python lab/run.py --name baseline --hypothesis "current main"
    python lab/run.py --name try-x --variants full,1280:72 --repeats 5

Variants are "full" (original pixels) or "EDGE:QUALITY" (resize + JPEG, as in
stress.py). Results go to lab/runs/<timestamp>-<name>.json.
"""

import argparse
import hashlib
import json
import os
import platform
import shutil
import statistics
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))

import cv2 as cv  # noqa: E402
import numpy as np  # noqa: E402

from benchmark import combined, compare  # noqa: E402
from examples import examples  # noqa: E402
from sources import POSTS, post  # noqa: E402
from vision import analyze, catalog  # noqa: E402

SCHEMA = 1


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sh(*cmd):
    try:
        return subprocess.run(
            cmd, capture_output=True, text=True, timeout=20, cwd=ROOT
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def peak_rss_mb():
    try:
        import resource

        return round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1)
    except ImportError:
        pass
    try:
        import psutil

        return round(psutil.Process().memory_info().peak_wset / 2**20, 1)
    except (ImportError, AttributeError):
        return None


def gpu_info():
    smi = shutil.which("nvidia-smi")
    names = sh(smi, "--query-gpu=name", "--format=csv,noheader") if smi else ""
    try:
        cuda = cv.cuda.getCudaEnabledDeviceCount()
    except Exception:
        cuda = 0
    return {"nvidia_gpus": names.splitlines(), "opencv_cuda_devices": cuda}


def fingerprint(fixtures):
    """Everything that must match for two runs to be comparable."""
    files = {}
    for p in [
        *sorted(Path("cache").glob("*.json")),
        *sorted(Path("cache").glob("*.ivf")),
        *sorted(Path("cache").glob("*.onnx")),
        *sorted(Path("cache").glob("*.npz")),
        *sorted(ROOT.glob("*.npz")),
    ]:
        if p.parent.name == "cache" and p.name.startswith(("benchmark", "stress")):
            continue
        files[str(p.resolve().relative_to(ROOT)).replace("\\", "/")] = sha256(p)
    packages = {}
    for name in ("numpy", "opencv-python-headless", "faiss-cpu", "Pillow", "zxing-cpp"):
        try:
            from importlib.metadata import version

            packages[name] = version(name)
        except Exception:
            packages[name] = None
    tess = sh("tesseract", "--version").splitlines()
    return {
        "git": {
            "sha": sh("git", "rev-parse", "HEAD"),
            "branch": sh("git", "rev-parse", "--abbrev-ref", "HEAD"),
            "dirty": bool(sh("git", "status", "--porcelain")),
            "diff_sha256": hashlib.sha256(
                sh("git", "diff", "HEAD").encode()
            ).hexdigest(),
        },
        "data_sha256": files,
        "fixtures_sha256": fixtures,
        "env": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "machine": platform.machine(),
            "cpu_count": os.cpu_count(),
            "in_docker": Path("/.dockerenv").exists(),
            "image": os.environ.get("LAB_IMAGE"),
            "threads": {
                k: os.environ.get(k)
                for k in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "OMP_THREAD_LIMIT")
            },
            "tesseract": tess[0] if tess else None,
            "gpu": gpu_info(),
            "packages": packages,
        },
    }


def load_fixtures():
    out = []
    h = hashlib.sha256()
    for d in examples():
        data = post(d["url"])
        photos = {}
        for key in ("index", "extra"):
            i = d[key]
            if i is not None and i < len(data["photos"]):
                path = POSTS / data["photos"][i]["file"]
                photos[key] = path
                h.update(sha256(path).encode())
        h.update(json.dumps(d["deck"], sort_keys=True).encode())
        out.append((d, photos))
    return out, h.hexdigest()


def parse_variant(text):
    if text == "full":
        return None, None
    edge, quality = text.split(":")
    return int(edge), int(quality)


def degrade(image, edge, quality):
    if edge is None:
        return image
    factor = min(1.0, edge / max(image.shape[:2]))
    small = cv.resize(image, None, fx=factor, fy=factor, interpolation=cv.INTER_AREA)
    return cv.imdecode(cv.imencode(".jpg", small, [1, quality])[1], 1)


def timed_scan(photos, edge, quality, kinds):
    """Returns items plus wall and CPU seconds spent in analyze() only."""
    wall = cpu = 0.0

    def one(path):
        nonlocal wall, cpu
        image = degrade(cv.imread(str(path)), edge, quality)
        w, c = time.perf_counter(), time.process_time()
        result = analyze(image)
        wall += time.perf_counter() - w
        cpu += time.process_time() - c
        return result["items"]

    items = one(photos["index"])
    if "extra" in photos and not any(kinds[c["id"]]["kind"] == "Leader" for c in items):
        items.extend(
            c for c in one(photos["extra"]) if kinds[c["id"]]["kind"] == "Leader"
        )
    return items, wall, cpu


def percentile(values, q):
    values = sorted(values)
    return values[min(len(values) - 1, int(round(q * (len(values) - 1))))]


def run_variant(fixtures, variant, repeats, cpu_rate):
    edge, quality = parse_variant(variant)
    kinds = catalog()
    rows, walls, cpus = [], [], []
    for d, photos in fixtures:
        signatures, w_s, c_s = [], [], []
        for _ in range(repeats):
            items, wall, cpu = timed_scan(photos, edge, quality, kinds)
            signatures.append(sorted(combined(items).items()))
            w_s.append(wall)
            c_s.append(cpu)
        actual = combined(items)
        diff = compare(actual, d["deck"])
        rows.append(
            {
                "author": d["author"],
                "photo": d["index"],
                "identified": len(actual.keys() & d["deck"].keys()),
                "expected": len(d["deck"]),
                "wrong_codes": len(actual.keys() - d["deck"].keys()),
                "missing_codes": len(d["deck"].keys() - actual.keys()),
                "wrong_counts": sum(a > 0 and b > 0 for a, b in diff.values()),
                "exact": not diff,
                "deterministic": all(s == signatures[0] for s in signatures),
                "wall_s": w_s,
                "cpu_s": c_s,
                "differences": diff,
            }
        )
        walls.extend(w_s)
        cpus.extend(c_s)
        print(
            f"  {variant:>10} {d['author']:<18} found {rows[-1]['identified']}/"
            f"{rows[-1]['expected']} diffs {len(diff)} "
            f"median {statistics.median(w_s):.2f}s",
            flush=True,
        )
    cpu_per_scan = statistics.mean(cpus)
    return {
        "accuracy": {
            "fixtures": len(rows),
            "exact_lists": sum(r["exact"] for r in rows),
            "codes_found": sum(r["identified"] for r in rows),
            "codes_expected": sum(r["expected"] for r in rows),
            "wrong_codes": sum(r["wrong_codes"] for r in rows),
            "missing_codes": sum(r["missing_codes"] for r in rows),
            "count_errors": sum(r["wrong_counts"] for r in rows),
            "nondeterministic_fixtures": sum(not r["deterministic"] for r in rows),
        },
        "perf": {
            "wall_p50_s": round(statistics.median(walls), 4),
            "wall_p95_s": round(percentile(walls, 0.95), 4),
            "cpu_mean_s": round(cpu_per_scan, 4),
            "est_cost_usd_per_1000_scans": (
                round(cpu_per_scan * 1000 / 3600 * cpu_rate, 5) if cpu_rate else None
            ),
        },
        "fixtures": rows,
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--name", required=True)
    ap.add_argument("--hypothesis", default="")
    ap.add_argument("--variants", default="full,1280:72,1024:65")
    ap.add_argument("--repeats", type=int, default=3)
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument(
        "--cpu-usd-per-hour",
        type=float,
        default=None,
        help="Price of one busy CPU core; enables cost estimates.",
    )
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    cv.setRNGSeed(args.seed)
    np.random.seed(args.seed)
    fixtures, fixtures_hash = load_fixtures()
    started = time.perf_counter()
    catalog()
    analyze(cv.imread(str(next(iter(fixtures[0][1].values())))))
    warmup = time.perf_counter() - started

    result = {
        "schema": SCHEMA,
        "name": args.name,
        "hypothesis": args.hypothesis,
        "created": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "config": {
            "variants": args.variants.split(","),
            "repeats": args.repeats,
            "seed": args.seed,
            "cpu_usd_per_hour": args.cpu_usd_per_hour,
        },
        "fingerprint": fingerprint(fixtures_hash),
        "cold_start_s": round(warmup, 3),
        "variants": {},
    }
    for variant in result["config"]["variants"]:
        result["variants"][variant] = run_variant(
            fixtures, variant, args.repeats, args.cpu_usd_per_hour
        )
    result["peak_rss_mb"] = peak_rss_mb()
    result["total_runtime_s"] = round(time.perf_counter() - started, 1)

    out = Path(args.out) if args.out else None
    if out is None:
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        out = ROOT / "lab" / "runs" / f"{stamp}-{args.name}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=2))
    print(f"\nWrote {out}")
    for name, v in result["variants"].items():
        a, p = v["accuracy"], v["perf"]
        print(
            f"{name:>10}: exact {a['exact_lists']}/{a['fixtures']}, "
            f"codes {a['codes_found']}/{a['codes_expected']}, "
            f"wrong {a['wrong_codes']}, missing {a['missing_codes']}, "
            f"counts {a['count_errors']}, p50 {p['wall_p50_s']}s, "
            f"cpu {p['cpu_mean_s']}s"
        )
    print(f"peak RSS {result['peak_rss_mb']} MB, cold start {result['cold_start_s']}s")


if __name__ == "__main__":
    main()
