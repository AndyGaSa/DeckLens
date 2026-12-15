"""Audit where remaining physical quantity errors appear, on development only."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path


HISTORICAL = "4294e7c60f7900458fa911766e137d7dc021c1499b60484d238ad7bb8604a848"


def audit(trace):
    if trace["lock"]["manifest_sha256"] != HISTORICAL:
        raise ValueError("Only the frozen historical source may enter this diagnostic")
    rows = []
    examined, missing, extras = 0, 0, 0
    by_result = Counter()
    for i, case in enumerate(trace["results"], 1):
        if case["split"] != "development" or case.get("mode") != "photo" or case["status"] != "scanned":
            continue
        examined += 1
        for line in case["per_code"]:
            observed, expected = line["detected_quantity"], line["expected_quantity"]
            if not observed:
                missing += bool(expected)
                continue
            if not expected:
                extras += 1
                continue
            if observed == expected:
                by_result["final_correct"] += 1
                continue
            stages = [(x["method"], x["quantity"]) for x in line["stage_quantities"]]
            initial = stages[0][1] if stages else None
            changed = [(stage, amount) for j, (stage, amount) in enumerate(stages)
                       if j and amount != stages[j-1][1]]
            if not stages:
                pattern = "no_diagnostic_stage"
            elif not changed:
                pattern = "already_wrong_at_first_read_unchanged"
            elif initial == expected:
                pattern = "lost_after_first_read"
            elif abs(observed-expected) < abs(initial-expected):
                pattern = "partially_recovered"
            elif abs(observed-expected) > abs(initial-expected):
                pattern = "worsened_after_initial_error"
            else:
                pattern = "changed_without_absolute_improvement"
            by_result[pattern] += 1
            rows.append(dict(case=f"case-{i:02}", code=line["expected_code"],
                             first_read=initial, final=observed, registered_expected=expected,
                             absolute_final_error=abs(observed-expected), pattern=pattern,
                             changing_stages=" | ".join(f"{n}:{q}" for n,q in changed),
                             active_regions=sum(not r.get("excluded", False) for r in line["regions"]),
                             has_dice=any(r.get("die") for r in line["regions"] if not r.get("excluded", False)),
                             # Does not claim visible quantity, overlap, reflection,
                             # or root cause from a stage timing observation.
                             annotation_status="needs_separate_visibility_review"))
    return rows, dict(scope="historical development physical only",
                      physical_decks=examined, quantity_errors=len(rows), missing_codes=missing, extra_codes=extras,
                      evidence_patterns=dict(by_result), sum_abs_quantity_error=sum(r["absolute_final_error"] for r in rows),
                      training_items_admitted=0, validation_or_blind_used=0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trace", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    raw = args.trace.read_bytes()
    rows, summary = audit(json.loads(raw))
    summary["trace_sha256"] = hashlib.sha256(raw).hexdigest()
    args.out.mkdir(exist_ok=True, parents=True)
    (args.out/"stage-audit.json").write_text(json.dumps(summary, indent=2)+"\n")
    with (args.out/"stage-audit.csv").open("w",newline="") as file:
        if rows:
            writer = csv.DictWriter(file,fieldnames=rows[0],lineterminator="\n")
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    main()
