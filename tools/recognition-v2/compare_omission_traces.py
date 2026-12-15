"""Compare two omission traces built from the same reviewed frozen photos."""
import argparse
import csv
import json
from pathlib import Path


def compare(before, after):
    def index(rows):
        by_key = {(r["id"], r["image"], r["code"]): r for r in rows}
        if len(by_key) != len(rows):
            raise ValueError("duplicate omission")
        return by_key
    baseline, candidate = index(before), index(after)
    if baseline.keys() != candidate.keys():
        raise ValueError("omission cases differ")
    for key, old in baseline.items():
        new = candidate[key]
        if new["expected"] != old["expected"]:
            raise ValueError("references differ")
        def active(row):
            photo_selection = row["photo_selection"]
            main = photo_selection["main"]
            fallback = int(photo_selection.get("imported_code")==row["code"])
            return fallback + sum(e["qty"] for e in row["final"]
                                  if e["photo"]==main and not e["excluded"])
        record=dict(zip(("id","image","code"),key), expected=int(old["expected"]))
        for prefix, row in (("before",old),("after",new)):
            for field in ("exact_asset","candidate_regions","best_crop_rank",
                          "top1","top3","top5","top10","color_gate","confidence_gate"):
                record[f"{prefix}_{field}"]=row[field]
            geometry = row.get("geometry", [])
            stage_gates = sorted({e["gate"] for e in geometry})
            record[f"{prefix}_geometry_gates"] = "|".join(stage_gates) if stage_gates else "no_observed_code_geometry"
            record[f"{prefix}_secondary"] = row["photo_selection"]["secondary_status"]
            record[f"{prefix}_active_qty"]=active(row)
            classified = row["exact_asset"]
            if active(row):
                diagnosis = "code_recovered" if active(row) == int(row["expected"]) else "code_found_wrong_quantity"
            elif row["color_gate"] == "rejected":
                diagnosis = "color_rejection_observed"
            elif "fit" in stage_gates and "overlap" in stage_gates and "proposal" not in stage_gates:
                diagnosis = "fit_suppressed_by_overlap_observed"
            elif classified == "verified_print_missing":
                diagnosis = "exact_print_missing_other_factors_possible"
            elif row["candidate_regions"] == 0:
                diagnosis = "no_retrieval_crop_at_reviewed_region"
            elif row["candidate_regions"] is None:
                diagnosis = "position_unconfirmed"
            elif row["best_crop_rank"] is None:
                diagnosis = "correct_code_not_seen_in_top10"
            else:
                diagnosis = "correct_code_ranked_did_not_reach_final"
            record[f"{prefix}_stage_summary"] = diagnosis
        yield record


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("before",type=Path)
    p.add_argument("after",type=Path)
    args=p.parse_args()
    rows=list(compare(json.loads(args.before.read_text()),json.loads(args.after.read_text())))
    if rows:
        import sys
        w=csv.DictWriter(sys.stdout,fieldnames=list(rows[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
