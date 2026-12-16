"""Paired end-to-end rescans. Only the V23 stage is toggled."""

import time
from collections import Counter
from unittest.mock import patch

import cv2 as cv
from scene import scene

import app


def counts(scan):
    counts = Counter()
    for r in scan["items"]:
        if not r["excluded"]:
            counts[r["id"]] += r["qty"]
    return counts


def score(got, truth):
    return sum((truth - got).values()), sum((got - truth).values()), int(got == truth)


if __name__ == "__main__":
    cv.setNumThreads(1)
    print(
        "seed,hard,missing_before,extra_before,exact_before,missing_after,extra_after,exact_after,stage_seconds"
    )
    for hard, seeds in [
        (False, [31, 57, 84, 119, 901, 902, 903]),
        (True, [1171, 1172, 1173]),
    ]:
        for seed in seeds:
            im, truth, _ = scene(seed, 65 if hard else 85, hard)
            import instances

            original = instances.recover
            timing = []

            def timed(*args):
                start = time.monotonic()
                original(*args)
                timing.append(time.monotonic() - start)

            with patch.object(instances, "recover", return_value=None):
                a = app.read_print(im, "auto")
            with patch.object(instances, "recover", timed):
                b = app.read_print(im, "auto")
            print(
                seed,
                int(hard),
                *score(counts(a), truth),
                *score(counts(b), truth),
                round(sum(timing), 3),
                sep=",",
                flush=True,
            )
