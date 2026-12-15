"""Geometry-controlled replay of the immutable V4 circular OCR. No network."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from time import perf_counter
import platform

import cv2 as cv
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from digital_corner_v4 import apply_corner

LOCKS = {
    "digital_corner_v4.py": "c1053c47c5e875fe743fa90cc4b65551993d8f82f7c64bede7cb9744f03b3a6f",
    "digital_multiplier_v4.py": "7218a1e685ae8a44820482a29d015f7e9e291a5cdf59f5b7be008b4b06cef308",
    "tools/recognition-v4/compare_quantities.py": "588be419dcfac070c0af7169c7de7ec8a4ebc39ad961ea5fd87c6fa473340177",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def evaluate(locked, media):
    for name, digest in LOCKS.items():
        if sha((ROOT / name).read_bytes()) != digest:
            raise ValueError(f"V4 file no longer frozen: {name}")
    seen = set()
    posts = set()
    out = []
    for case in locked:
        data = (media / (case["sha256"] + ".jpg")).read_bytes()
        digest = sha(data)
        if digest != case["sha256"] or digest in seen or case["post"] in posts:
            raise ValueError("input drift or duplicate original post/image")
        seen.add(digest); posts.add(case["post"])
        im = cv.imdecode(np.frombuffer(data, np.uint8), cv.IMREAD_COLOR)
        if im is None:
            raise ValueError("JPEG decoder failed")
        results = []
        for quality in (None, 85, 65, 45):
            variant = im
            if quality is not None:
                ok, packed = cv.imencode(".jpg", im, [cv.IMWRITE_JPEG_QUALITY, quality])
                if not ok:
                    raise ValueError("JPEG encoder failed")
                variant = cv.imdecode(packed, cv.IMREAD_COLOR)
            baselines = [c["base"] for c in case["cards"]]
            rows = [dict(id=c["code"], qty=c["base"], excluded=False, quad=c["quad"])
                    for c in case["cards"]]
            cats = {c["code"]:{"kind":"Character"} for c in case["cards"]}
            start = perf_counter()
            apply_corner(variant, {"items": rows, "mode":"digital", "rotation":0}, cats)
            latency = perf_counter()-start
            exact_base, exact_shadow, corrected, introduced, abstain, bad_reads, good_reads, wrong_target = True,True,0,0,0,0,0,0
            details = []
            for card, base, row in zip(case["cards"], baselines, rows):
                expected = card["qty"]
                evidence = row.get("digitalCornerV4")
                hypothetical = evidence["quantity"] if evidence and evidence["eligible"] else base
                exact_base &= (base == expected)
                exact_shadow &= (hypothetical == expected)
                corrected += int(base != expected == hypothetical)
                introduced += int(hypothetical != expected == base)
                abstain += int(evidence is None)
                good_reads += int(bool(evidence) and evidence["quantity"] == expected and card["circle"])
                bad_reads += int(bool(evidence) and evidence["quantity"] != expected)
                wrong_target += int(bool(evidence) and not card["circle"])
                details.append({"code": card["code"], "expected": expected, "baseline": base,
                                "shadow_projection": hypothetical, "evidence": evidence})
                assert row["qty"] == base  # frozen module must not mutate
            results.append(dict(jpeg_quality=quality, timings_ms=round(latency*1000,3),
                                exact_baseline_in_annotated_main=exact_base,
                                exact_shadow_in_annotated_main=exact_shadow, corrections=corrected,
                                regressions=introduced, abstentions=abstain,
                                true_circle_reads=good_reads, wrong_digits=bad_reads,
                                non_circle_reads=wrong_target, details=details))
        out.append(dict(post=case["post"], image_sha256=digest, source=case["source"],
                        baseline_assumption=case["baseline_assumption"], jpeg_replays=results))
    return {"scope":"known boxes; main quantities only, not the end-to-end DeckLens scanner",
            "versions":{"python":platform.python_version(),"numpy":np.__version__,"opencv":cv.__version__,
                        "arch":platform.machine()}, "frozen_files":LOCKS,"posts":out}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("manifest","media","output"):
        parser.add_argument("--"+key, type=Path, required=True)
    opt = parser.parse_args()
    result = evaluate(json.loads(opt.manifest.read_text()), opt.media)
    with opt.output.open("x") as f:
        json.dump(result,f,indent=2)


if __name__ == "__main__":
    main()
