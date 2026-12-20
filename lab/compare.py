"""Compare two lab runs and issue a verdict.

    python lab/compare.py lab/baselines/main.json lab/runs/<candidate>.json

Exit codes: 0 improved or neutral, 1 regressed or trade-off (needs a human
decision), 2 the runs are not comparable.

Gates: accuracy may not get worse on any axis; wall time (p50), CPU time and
peak memory may not grow by more than the tolerance. Changes smaller than the
tolerance count as noise.
"""

import argparse
import json
import sys
from pathlib import Path

# Lower is better for every axis except these.
HIGHER_IS_BETTER = {"exact_lists", "codes_found"}
ACCURACY_AXES = [
    "exact_lists",
    "codes_found",
    "wrong_codes",
    "missing_codes",
    "count_errors",
    "nondeterministic_fixtures",
]
PERF_AXES = ["wall_p50_s", "wall_p95_s", "cpu_mean_s"]


def load(path):
    return json.loads(Path(path).read_text())


def comparable(a, b, force):
    problems, warnings = [], []
    fa, fb = a["fingerprint"], b["fingerprint"]
    if fa["fixtures_sha256"] != fb["fixtures_sha256"]:
        problems.append("fixtures differ (photos or ground truth changed)")
    if fa["data_sha256"] != fb["data_sha256"]:
        diff = sorted(
            k
            for k in fa["data_sha256"].keys() | fb["data_sha256"].keys()
            if fa["data_sha256"].get(k) != fb["data_sha256"].get(k)
        )
        problems.append("catalog/model data differ: " + ", ".join(diff[:6]))
    if a["config"]["variants"] != b["config"]["variants"]:
        problems.append("variants differ")
    ea, eb = fa["env"], fb["env"]
    for key in ("cpu_count", "machine", "python", "tesseract", "threads", "packages"):
        if ea.get(key) != eb.get(key):
            warnings.append(f"environment differs: {key} (timings may not compare)")
    if ea["platform"] != eb["platform"]:
        warnings.append("platform differs; timings are not comparable")
    if fb["git"]["dirty"]:
        warnings.append("candidate was run on a dirty tree; record the diff hash")
    return (problems if not force else []), warnings


def status(base, cand, higher_better, tol=0.0):
    if base == cand:
        return "same"
    if base in (None, 0) and tol:
        rel = float("inf") if cand else 0.0
    elif tol:
        rel = (cand - base) / abs(base)
    else:
        rel = cand - base
    if tol and abs(rel) <= tol:
        return "same"
    better = rel > 0 if higher_better else rel < 0
    return "better" if better else "worse"


def compare_variant(name, a, b, time_tol):
    rows, worse, better = [], [], []
    for axis in ACCURACY_AXES:
        x, y = a["accuracy"][axis], b["accuracy"][axis]
        s = status(x, y, axis in HIGHER_IS_BETTER)
        rows.append((name, axis, x, y, s))
        (worse if s == "worse" else better if s == "better" else []).append(axis)
    for axis in PERF_AXES:
        x, y = a["perf"][axis], b["perf"][axis]
        s = status(x, y, False, time_tol)
        rows.append((name, axis, x, y, s))
        (worse if s == "worse" else better if s == "better" else []).append(axis)
    regressed_fixtures = []
    for fa, fb in zip(a["fixtures"], b["fixtures"]):
        if len(fb["differences"]) > len(fa["differences"]):
            regressed_fixtures.append(
                f"{fa['author']}#{fa['photo']}: "
                f"{len(fa['differences'])} -> {len(fb['differences'])} diffs"
            )
    return rows, worse, better, regressed_fixtures


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("baseline")
    ap.add_argument("candidate")
    ap.add_argument("--time-tol", type=float, default=0.10)
    ap.add_argument("--mem-tol", type=float, default=0.20)
    ap.add_argument("--force", action="store_true", help="Ignore comparability errors")
    args = ap.parse_args()

    a, b = load(args.baseline), load(args.candidate)
    problems, warnings = comparable(a, b, args.force)
    print(f"baseline : {a['name']} @ {a['fingerprint']['git']['sha'][:8]}")
    print(f"candidate: {b['name']} @ {b['fingerprint']['git']['sha'][:8]}")
    if b.get("hypothesis"):
        print(f"hypothesis: {b['hypothesis']}")
    for w in warnings:
        print(f"WARNING: {w}")
    if problems:
        for p in problems:
            print(f"NOT COMPARABLE: {p}")
        return 2

    all_worse, all_better, fixtures_worse = [], [], []
    for variant in a["variants"]:
        rows, worse, better, regressed = compare_variant(
            variant, a["variants"][variant], b["variants"][variant], args.time_tol
        )
        print(f"\n[{variant}]")
        for _, axis, x, y, s in rows:
            mark = {"better": "+", "worse": "-", "same": " "}[s]
            print(f"  {mark} {axis:<27} {x!s:>9} -> {y!s:<9}")
        all_worse += [f"{variant}:{w}" for w in worse]
        all_better += [f"{variant}:{w}" for w in better]
        fixtures_worse += [f"{variant} {r}" for r in regressed]

    mem_a, mem_b = a.get("peak_rss_mb"), b.get("peak_rss_mb")
    if mem_a and mem_b:
        s = status(mem_a, mem_b, False, args.mem_tol)
        print(f"\n  peak RSS MB {mem_a} -> {mem_b} ({s})")
        if s == "worse":
            all_worse.append("peak_rss_mb")
        elif s == "better":
            all_better.append("peak_rss_mb")

    accuracy_worse = [w for w in all_worse if w.split(":")[-1] in ACCURACY_AXES]
    accuracy_better = [w for w in all_better if w.split(":")[-1] in ACCURACY_AXES]
    cost_worse = [w for w in all_worse if w not in accuracy_worse]

    print()
    if fixtures_worse:
        print("Per-fixture regressions (even if totals improved):")
        for r in fixtures_worse:
            print("  -", r)
    if accuracy_worse or fixtures_worse:
        verdict, code = "REGRESSED (accuracy)", 1
    elif cost_worse and accuracy_better:
        verdict, code = "TRADE-OFF (more accurate, costs more): human decision", 1
    elif cost_worse:
        verdict, code = "REGRESSED (time/memory)", 1
    elif all_better:
        verdict, code = "IMPROVED", 0
    else:
        verdict, code = "NEUTRAL (within noise)", 0
    print("VERDICT:", verdict)
    return code


if __name__ == "__main__":
    sys.exit(main())
