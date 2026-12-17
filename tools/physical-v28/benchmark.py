import argparse
import csv
import hashlib
import json
import os
import resource
import time
from collections import Counter
from pathlib import Path

import cv2 as cv
import numpy as np

import app
import physical_review
import vision


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def cases():
    physical = {
        line.split(",")[0]
        for line in Path("tools/occlusion-v25/real.csv").read_text().splitlines()
        if ",photo," in line
    }
    for name in ("development15.json", "eu25.json", "eu22.json"):
        for row in json.loads(Path(name).read_text()):
            case = row["url"].split("/")[-1]
            split = "development" if name == "development15.json" else "europe"
            if split == "development" or case in physical:
                yield case, split, row


def counts(scan):
    out = Counter()
    for row in scan["items"]:
        if not row.get("excluded"):
            out[row["id"]] += row["qty"]
    return dict(out)


def metrics(actual, expected):
    return (
        int(actual == expected),
        len(expected.keys() - actual.keys()),
        len(actual.keys() - expected.keys()),
        sum(actual[k] != expected[k] for k in actual.keys() & expected.keys()),
        sum(
            abs(actual.get(k, 0) - expected.get(k, 0))
            for k in actual.keys() | expected.keys()
        ),
    )


def predict(args):
    cv.setNumThreads(1)
    results = []
    for case, split, row in cases():
        if args.split and args.split != split:
            continue
        matches = [
            p for p in args.photos.glob(case + "-*.jpg") if digest(p) == row["sha256"]
        ]
        if len(matches) != 1:
            raise ValueError(f"Missing or ambiguous source: {case}")
        frame = cv.imread(str(matches[0]))
        if frame is None:
            raise ValueError(f"Unreadable source: {case}")
        if args.replay:
            filename, _, baseline = json.loads(
                (args.replay / (case + ".json")).read_text()
            )
            if digest(Path(filename)) != row["sha256"]:
                raise ValueError(f"Mismatched replay source: {case}")
            baseline_seconds = None
        else:
            os.environ["DECKLENS_PHYSICAL_V28"] = "0"
            start = time.perf_counter()
            baseline = app.read_print(frame, "auto")
            baseline_seconds = time.perf_counter() - start
        os.environ["DECKLENS_PHYSICAL_V28"] = "1"
        start = time.perf_counter()
        if args.full:
            candidate = app.read_print(frame, "auto")
        else:
            candidate = physical_review.apply(frame, baseline, vision.catalog())
        seconds = time.perf_counter() - start
        results.append(
            dict(
                case=case,
                split=split,
                sha256=row["sha256"],
                mode=baseline["mode"],
                before=counts(baseline),
                after=counts(candidate),
                baseline_seconds=baseline_seconds,
                candidate_seconds=round(seconds, 4),
            )
        )
        print(case, split, round(seconds, 3), flush=True)
    args.output.write_text(
        json.dumps(
            dict(
                predictions=results,
                full=args.full,
                peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            ),
            indent=2,
        )
        + "\n"
    )
    print("SHA256", digest(args.output), flush=True)


def score(args):
    predictions = json.loads(args.predictions.read_text())["predictions"]
    truth = {case: row["truth"] for case, _, row in cases()}
    with args.output.open("w") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            (
                "case",
                "split",
                "exact_before",
                "missing_before",
                "extra_before",
                "quantity_before",
                "absolute_before",
                "exact_after",
                "missing_after",
                "extra_after",
                "quantity_after",
                "absolute_after",
                "regressions",
                "seconds",
                "changes",
            )
        )
        for row in predictions:
            expected = truth[row["case"]]
            before, after = row["before"], row["after"]
            changed = sorted(
                k
                for k in before.keys() | after.keys()
                if before.get(k, 0) != after.get(k, 0)
            )
            regressions = sum(
                abs(after.get(k, 0) - expected.get(k, 0))
                > abs(before.get(k, 0) - expected.get(k, 0))
                for k in changed
            )
            changes = " ".join(
                f"{k}:{before.get(k, 0)}->{after.get(k, 0)}/{expected.get(k, 0)}"
                for k in changed
            )
            writer.writerow(
                (
                    row["case"],
                    row["split"],
                    *metrics(before, expected),
                    *metrics(after, expected),
                    regressions,
                    row["candidate_seconds"],
                    changes,
                )
            )
    print("Scored prediction SHA256", digest(args.predictions))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("predict")
    run.add_argument("--photos", type=Path, default=Path("cache/posts"))
    run.add_argument("--replay", type=Path)
    run.add_argument("--split", choices=("development", "europe"))
    run.add_argument("--full", action="store_true")
    run.add_argument("--output", type=Path, required=True)
    measure = sub.add_parser("score")
    measure.add_argument("--predictions", type=Path, required=True)
    measure.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    (predict if args.command == "predict" else score)(args)
