"""Measure an append-only V6 catalogue with the identical V5.1 detector and flags."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
import csv

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "recognition-v5"))
from compare_catalog import compare


REQUIRED_MANIFEST_SHA = "4294e7c60f7900458fa911766e137d7dc021c1499b60484d238ad7bb8604a848"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("base", "candidate", "asset-receipt", "out"):
        parser.add_argument("--" + name, type=Path, required=True)
    opt = parser.parse_args()
    base, candidate, receipt = [json.loads(p.read_bytes()) for p in (opt.base, opt.candidate, opt.asset_receipt)]
    if base["lock"]["manifest_sha256"] != REQUIRED_MANIFEST_SHA:
        raise ValueError("This comparator accepts only the 34 historical cases")
    for k, wanted in receipt["assets"].items():
        if candidate["lock"]["assets"][k] != wanted:
            raise ValueError(f"{k}: differs from verified build")
    result, matrix, changes = compare(base, candidate, ["cards/" + r["key"] + ".jpg" for r in receipt["added"]])
    result["frozen_flags"] = {"DECKLENS_STABLE_SPAN_RETRY_V51": "1"}
    result["candidate_scan_code"] = "c698d666f0192ebdd1e7b3b35bcab2b2a8d77db4"
    result["trace_sha256"] = {name: hashlib.sha256(path.read_bytes()).hexdigest()
                              for name, path in (("base", opt.base), ("candidate", opt.candidate))}
    result["per_code_worse_vs_base"] = sum(x["direction"] in ("further", "regressed") for x in changes)
    result["eligible_without_code_regression"] = not result["per_code_worse_vs_base"] and not result["exact_lost"]
    result["reserved_evaluation_cases_used"] = 0
    opt.out.mkdir(exist_ok=False)
    (opt.out / "summary.json").write_text(json.dumps(result, indent=2) + "\n")
    for name, rows in (("matrix.csv", matrix), ("code-changes.csv", changes)):
        with (opt.out / name).open("w", newline="") as f:
            if rows:
                csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n").writeheader()
                csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n").writerows(rows)


if __name__ == "__main__":
    main()
