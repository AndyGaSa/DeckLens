"""Score append-only catalog candidates on the frozen 34-case V4 trace."""
import argparse
import csv
import hashlib
import json
import platform
import statistics
from collections import Counter
from pathlib import Path


INDEX_FILES = {"catalog.json", "index.npz", "local.ivf", "points.npz"}


def compare_inputs(base, candidate, allowed_additions):
    a, b = base["lock"], candidate["lock"]
    for field in ("manifest_sha256", "images", "missing_images"):
        if a[field] != b[field]:
            raise ValueError(f"Different non-catalog input: {field}")
    old, new = a["assets"], b["assets"]
    if set(old) - set(new):
        raise ValueError("Frozen assets were removed")
    if set(new) - set(old) != set(allowed_additions):
        raise ValueError("Candidate does not contain exactly the declared additions")
    if any(old[k] != new[k] for k in old.keys() - INDEX_FILES):
        raise ValueError("Existing art, model, or resources changed")
    for lib in ("opencv", "numpy"):
        if base[lib] != candidate[lib]:
            raise ValueError(f"Different library version: {lib}")


def failure(expected, quantity):
    if expected == quantity:
        return "correct"
    if quantity == 0:
        return "missing"
    if expected == 0:
        return "extra"
    return "quantity"


def percentile(values, position):
    if not values:
        return None
    seq = sorted(values)
    i = max(0, min(len(seq) - 1, (len(seq) - 1) * position))
    lo = int(i)
    hi = min(lo + 1, len(seq) - 1)
    return seq[lo] + (i - lo) * (seq[hi] - seq[lo])


def summarize(rows, mapping, metrics):
    totals = Counter({"cases": len(rows)})
    elapsed = []
    for row in rows:
        result = mapping[row]
        totals["scanner_errors"] += result["status"] != "scanned"
        if result["status"] == "scanned":
            totals["exact"] += not result["differences"]
            elapsed.append(result["seconds"])
            for p in result["per_code"]:
                err = failure(p["expected_quantity"], p["detected_quantity"])
                if err != "correct":
                    totals[err] += 1
    return {**{k: totals[k] for k in ("cases", "scanner_errors", "exact", "missing", "extra", "quantity")},
            "median_seconds": statistics.median(elapsed) if elapsed else None,
            "p95_seconds": percentile(elapsed, .95),
            **({"max_rss_kib": metrics.get("process_peak_rss_kib")} if metrics else {})}


def compare(base, candidate, additions):
    compare_inputs(base, candidate, additions)
    a, b = ({r["id"]: r for r in run["results"]} for run in (base, candidate))
    if a.keys() != b.keys() or len(a) != 34:
        raise ValueError("The pair did not score the same 34 cases")
    matrix, diff = [], []
    groups = {"all": list(a)}
    for i, (row, old) in enumerate(a.items(), 1):
        new = b[row]
        if any(old[k] != new[k] for k in ("image", "split")):
            raise ValueError("Case membership or split changed")
        if old.get("expected") != new.get("expected"):
            raise ValueError("Case reference changed or a run failed")
        mode = old.get("mode") or "unknown"
        groups.setdefault(old["split"], []).append(row)
        groups.setdefault("mode:" + mode, []).append(row)
        case = f"case-{i:02d}"
        m = {"case": case, "split": old["split"], "baseline_mode": mode, "candidate_mode": new.get("mode")}
        for label, record in (("base", old), ("candidate", new)):
            s = summarize([row], {row: record}, {})
            m.update({f"{label}_{k}": s[k] for k in ("exact", "missing", "extra", "quantity")})
        m["mode_changed"] = old.get("mode") != new.get("mode")
        m["rotation_changed"] = old.get("rotation") != new.get("rotation")
        matrix.append(m)
        earlier, later, truth = old.get("detected", {}), new.get("detected", {}), old.get("expected", {})
        for code in sorted(earlier.keys() | later.keys()):
            p, q, e = earlier.get(code, 0), later.get(code, 0), truth.get(code, 0)
            if p == q:
                continue
            keys = sorted({r["key"] for pc in new["per_code"] if pc["detected_code"] == code
                           for r in pc["regions"] if r.get("key") and not r["excluded"]})
            diff.append({"case": case, "split": old["split"], "code": code, "expected": e,
                         "baseline": p, "candidate": q, "baseline_result": failure(e, p),
                         "candidate_result": failure(e, q), "candidate_print_keys": " ".join(keys),
                         "direction": ("corrected" if q == e else "regressed" if p == e
                                       else "closer" if abs(q-e) < abs(p-e) else "further"
                                       if abs(q-e) > abs(p-e) else "equidistant")})
    report = {"scope": "frozen historical cases only; new independent holdouts were not read",
              "platform": platform.platform(), "opencv": base["opencv"], "numpy": base["numpy"],
              "manifest_sha256": base["lock"]["manifest_sha256"],
              "assets": {role: {k: run["lock"]["assets"][k] for k in sorted(INDEX_FILES | {"model.onnx"})}
                         for role, run in (("base", base), ("candidate", candidate))},
              "additional_art": {k: candidate["lock"]["assets"][k] for k in additions},
              "added_art_count": len(additions), "frozen_flags": {},
              "exact_lost": sum(row["base_exact"] and not row["candidate_exact"] for row in matrix),
              "exact_gained": sum(not row["base_exact"] and row["candidate_exact"] for row in matrix),
              "change_types": dict(Counter(d["direction"] for d in diff)), "results": {}}
    for group, rows in groups.items():
        report["results"][group] = {label: summarize(rows, values, run["measurements"] if group == "all" else {})
                                    for label, values, run in (("baseline", a, base), ("candidate", b, candidate))}
    return report, matrix, diff


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "candidate", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--addition", action="append", required=True)
    args = parser.parse_args()
    base, candidate = [json.loads(p.read_bytes()) for p in (args.base, args.candidate)]
    report, matrix, changes = compare(base, candidate, args.addition)
    report["trace_sha256"] = {k: hashlib.sha256(p.read_bytes()).hexdigest()
                              for k, p in (("base", args.base), ("candidate", args.candidate))}
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "catalog-regression.json").write_text(json.dumps(report, indent=2) + "\n")
    for name, rows in (("catalog-regression-matrix.csv", matrix), ("catalog-regression-changes.csv", changes)):
        with (args.out / name).open("w", newline="") as f:
            if rows:
                writer = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
                writer.writeheader()
                writer.writerows(rows)


if __name__ == "__main__":
    main()
