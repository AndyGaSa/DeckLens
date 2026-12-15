"""DeckLens Dot/recognition-v2 evaluation runner (lab only).

Runs inside the production image on Oracle ARM64 with the exact production
catalog bind-mounted read-only at /ref. It never rebuilds the index, never
installs or imports ONNX Runtime, and refuses to run with any experimental
flag enabled. model.onnx is the production file already used by main through
OpenCV DNN (hash-checked); no shadow/quantity-v2 model is loaded.
"""
import collections, hashlib, json, os, platform, sys, time
from pathlib import Path

sys.path.insert(0, "/code")
os.chdir("/work")
os.environ["DECKLENS_IDLE_WORKER"] = "0"

EXPERIMENTAL = ["DECKLENS_MICROPRINT_REPEAT", "DECKLENS_ALT_PRINT_REPEAT",
                "DECKLENS_SEPARATE_REGIONS", "DECKLENS_COUNT_V2",
                "DECKLENS_COUNT_V2_WEIGHTS", "DECKLENS_COMMUNITY"]
for name in EXPERIMENTAL:
    val = os.environ.get(name)
    if val not in (None, "", "0", "off", "false", "False"):
        raise SystemExit(f"ABORT experimental flag enabled: {name}={val!r}")

EXPECTED_SHA256 = {
    "catalog.json": "cce7fb8e70533faafe19c42438dca81fa4851c66cc781eff8dbd9a335eb2ed21",
    "index.npz": "fd42cc88d6cab0f2bd015d907277f823e19199139e59c2cc7803ba77f34eb188",
    "local.ivf": "4bf329ddd45d143e90aa65ca07ebc4f3f68653305bfdf91a69e8f3f6ff3eb27d",
    "points.npz": "7b1b6ed698d931ca3ab3cb8aec1f090f3ee0b7538abab228e2d0160b88782078",
    "model.onnx": "c1c513582d56afceff8516c73804e484c81c6a830712ab6d682253f4a3cd042f",
    "regional-v1/EB05-028_p1.png": "8d25b40b5e4b68bc4be84b6646115476ac0ccd62e59b8923f2b39ef18896ba6f",
    "regional-v1/OP17-044_p1.png": "d3b533a481e8d7ce5b39aa2f8f9486fbea1fa6eb26a1d5483301463f3a7a9215",
    "regional-v1/OP17-054_p2.png": "69e88d544084a56aaa0286156e15563cf4d6abf85d5c4d660b90906d636712a7",
    "regional-v1/OP18-059.png": "a967ec72bd8e5db8f1a57ed129cb42cc948546c6cf541e42b65e242a03a33122",
    "regional-v1/ST32-001_p1.png": "83f91ade2105751d623b9a57cdfb35597f33bf9c0eac9907d1746e8c9e56100c",
}

def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()

# Exact production catalog, read-only. Abort on any drift; never rebuild.
actual_sha = {}
for rel, want in EXPECTED_SHA256.items():
    got = sha(Path("/ref") / rel)
    actual_sha[rel] = got
    if got != want:
        raise SystemExit(f"ABORT catalog drift {rel}: {got} != {want}")
cards = len(list(Path("/ref/cards").glob("*.jpg")))
if cards != 5476:
    raise SystemExit(f"ABORT cards count {cards} != 5476")

import cv2 as cv, numpy as np
try:
    import faiss
    FAISS = faiss.__version__
except Exception as e:  # pragma: no cover
    FAISS = f"unavailable:{e}"
import vision as v

if "onnxruntime" in sys.modules:
    raise SystemExit("ABORT onnxruntime imported")

refs = json.loads(Path("/refs/dot-references.json").read_text())
only = [s for s in os.environ.get("PHOTOS", "").split(",") if s]
if only:
    refs = {k: refs[k] for k in only}

def counts(res):
    c = collections.Counter()
    for it in res.get("items", []):
        if not it.get("excluded"):
            c[it["id"]] += it["qty"]
    return dict(sorted(c.items()))

def diff(actual, expected):
    return {k: [actual.get(k, 0), expected.get(k, 0)]
            for k in sorted(set(actual) | set(expected))
            if actual.get(k, 0) != expected.get(k, 0)}

rows = []
def record(pipeline, fname, kind, expected, res, elapsed, selected=None, error=None):
    actual = counts(res) if res else {}
    d = diff(actual, expected)
    rows.append({"pipeline": pipeline, "file": fname, "kind": kind,
                 "selected_photo": selected, "exact": (not d and error is None),
                 "actual": actual, "expected": dict(sorted(expected.items())),
                 "differences": d, "total": sum(actual.values()),
                 "mode": res.get("mode") if res else None,
                 "elapsed_s": round(elapsed, 2), "error": error})
    print(pipeline, fname, rows[-1]["exact"], rows[-1]["elapsed_s"], flush=True)

# A: vision.analyze direct (comparable to repro present A)
for fname, ref in sorted(refs.items()):
    t0 = time.monotonic()
    try:
        im = cv.imread(str(Path("/photos") / fname))
        if im is None:
            raise ValueError("imread None")
        record("A_analyze", fname, ref["kind"], ref["expected"],
               v.analyze(im, "auto"), time.monotonic() - t0, fname)
    except Exception as e:
        record("A_analyze", fname, ref["kind"], ref["expected"], None,
               time.monotonic() - t0, fname, f"{type(e).__name__}: {e}"[:300])

# B: app.read() with local post cache (leader/variant selection, cf. SStorm)
import app as appmod
for fname, ref in sorted(refs.items()):
    pid = fname.rsplit("-", 1)[0]
    author = "unknown"
    pj = Path("/photos") / f"{pid}.json"
    if pj.exists():
        author = json.loads(pj.read_text()).get("author", "unknown")
    t0 = time.monotonic()
    try:
        appmod._public_scan.cache_clear()
        res = appmod.read(appmod.Link(url=f"https://x.com/{author}/status/{pid}"))
        record("B_read", fname, ref["kind"], ref["expected"], res,
               time.monotonic() - t0, res.get("file"))
    except Exception as e:
        record("B_read", fname, ref["kind"], ref["expected"], None,
               time.monotonic() - t0, None, f"{type(e).__name__}: {e}"[:300])

if "onnxruntime" in sys.modules:
    raise SystemExit("ABORT onnxruntime imported during run")

summary = {}
for pipe in ("A_analyze", "B_read"):
    for kind in ("independent", "curated", "all"):
        sel = [r for r in rows if r["pipeline"] == pipe
               and (kind == "all" or r["kind"] == kind)]
        if sel:
            summary[f"{pipe}/{kind}"] = f"{sum(r['exact'] for r in sel)}/{len(sel)}"

manifest = {
    "label": os.environ.get("LABEL"), "git_commit": os.environ.get("GIT_COMMIT"),
    "arch": platform.machine(),
    "versions": {"opencv": cv.__version__, "numpy": np.__version__,
                 "faiss": FAISS, "python": sys.version.split()[0]},
    "catalog_sha256": actual_sha, "cards_jpg": cards,
    "experimental_flags": {n: os.environ.get(n) for n in EXPERIMENTAL},
    "onnxruntime_imported": False, "index_rebuilt": False,
    "photos": sorted(refs), "summary": summary,
}
out = Path("/out/result.json")
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps({"manifest": manifest, "rows": rows},
                          indent=1, ensure_ascii=False))
print("SUMMARY", json.dumps(summary), flush=True)
