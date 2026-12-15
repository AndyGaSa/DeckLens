"""Generate and fit the synthetic quantity benchmark. No live APIs are used."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import platform
import resource
import subprocess
import sys
import time

# Set NUM_THREADS before BLAS loads; preserve an explicit operator override.
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

import cv2 as cv
import numpy as np

from quantity_model_v2 import (
    FEATURE_VERSION, SIDE, cnn_logits, confidence_rule, crop_gray,
    features, linear_logits, probabilities,
)
from quantity_synth_v2 import catalog_groups, fingerprint, iter_examples, VERSION


def ce_gradient(z, y):
    p = probabilities(z)
    p[np.arange(len(y)), y] -= 1
    return p / len(y)


class Adam:
    def __init__(self, names, w):
        self.m = {k: np.zeros_like(w[k]) for k in names}
        self.v = {k: np.zeros_like(w[k]) for k in names}
        self.steps = 0

    def update(self, w, grads, rate):
        self.steps += 1
        for k, g in grads.items():
            a = self.m[k] = .9 * self.m[k] + .1 * g
            b = self.v[k] = .999 * self.v[k] + .001 * g * g
            w[k] -= rate * (a / (1 - .9 ** self.steps)) / (np.sqrt(b / (1 - .999 ** self.steps)) + 1e-8)


def fit(train, epochs, seed):
    rng = np.random.default_rng(seed)
    y = train["y"]
    x = train["x"]
    patches = train["patch"]
    channels = 8
    w = {
        "feature_mean": x.mean(0), "feature_std": np.maximum(.035, x.std(0)),
        "linear_w": np.zeros((x.shape[1], 4), np.float32), "linear_b": np.zeros(4, np.float32),
        "cnn_conv": rng.normal(0, np.sqrt(2 / 25), (25, channels)).astype(np.float32),
        "cnn_conv_b": np.zeros(channels, np.float32),
        "cnn_w": rng.normal(0, np.sqrt(2 / (25 * channels)), (25 * channels, 4)).astype(np.float32),
        "cnn_b": np.zeros(4, np.float32),
    }
    x = (x - w["feature_mean"]) / w["feature_std"]
    linear_opt = Adam(("linear_w", "linear_b"), w)
    cnn_opt = Adam(("cnn_conv", "cnn_conv_b", "cnn_w", "cnn_b"), w)
    for epoch in range(epochs):
        indices = rng.permutation(len(y))
        for ii in range(0, len(y), 96):
            loc = indices[ii:ii+96]
            xb = x[loc]
            grad = ce_gradient(xb @ w["linear_w"] + w["linear_b"], y[loc])
            linear_opt.update(w, {"linear_w": xb.T @ grad + .001 * w["linear_w"],
                                  "linear_b": grad.sum(0)}, .006)
            z, (windows, act, flat) = cnn_logits(patches[loc], w, training=True)
            grad = ce_gradient(z, y[loc])
            dp = (grad @ w["cnn_w"].T).reshape(len(loc), 5, 5, channels) / 9
            dc = dp.repeat(3, axis=1).repeat(3, axis=2)
            dc = (dc * (act > 0)).reshape(-1, channels)
            cnn_opt.update(w, {
                "cnn_w": flat.T @ grad + .0002 * w["cnn_w"], "cnn_b": grad.sum(0),
                "cnn_conv": windows.reshape(-1, 25).T @ dc + .0002 * w["cnn_conv"],
                "cnn_conv_b": dc.sum(0),
            }, .004)
        print(f"Training epoch {epoch+1}/{epochs}", file=sys.stderr, flush=True)
    return w


def build(groups, split, size, seed, legacy):
    patches = np.empty((size, SIDE, SIDE), np.uint8)
    x = np.empty((size, len(features(patches[0] * 0))), np.float32)
    y = np.empty(size, np.int32)
    baseline = np.full(size, -1, np.int32)
    layouts = np.empty(size, np.int32)
    invalid = 0
    seconds = []
    for i, example in enumerate(iter_examples(groups, split, size, seed)):
        crop = crop_gray(example.image, example.quad)
        if crop is None:
            # Generated labels remain valid even if the localization perturbation
            # invalidates a sample; fail closed rather than unbalancing classes.
            raise RuntimeError(f"Synthetic quad is invalid in {split}, row {i}")
        patches[i] = crop
        x[i] = features(crop)
        y[i] = example.count - 1
        layouts[i] = example.nuisance["layout"]
        if legacy:
            tick = time.perf_counter()
            n = legacy(example.image, example.quad, example.code)
            seconds.append(time.perf_counter() - tick)
            if isinstance(n, (int, np.integer)) and 1 <= int(n) <= 4:
                baseline[i] = n - 1
            else:
                invalid += 1
        if (i+1) % 1000 == 0:
            print(f"Render {split}: {i+1}/{size}", file=sys.stderr, flush=True)
    return {"patch": patches, "x": x, "y": y, "base": baseline, "layout": layouts,
            "legacy_inference_seconds": seconds, "legacy_out_of_range": invalid}


def models(d, w):
    l1 = linear_logits(d["x"], w)
    # Conv tensors are bounded by batch size to keep resident memory sensible.
    l2 = np.concatenate([cnn_logits(d["patch"][i:i+128], w) for i in range(0, len(l1), 128)])
    return l1, l2


def temperature(z, y):
    def nll(t):
        p = probabilities(z, t)
        return float(-np.log(np.maximum(1e-12, p[np.arange(len(y)), y])).mean())
    return float(min(np.linspace(.45, 3.2, 60), key=nll))


def calibration(prob, target, legacy, eligible, mode):
    """Validation only. No test samples or scanner guesses serve as labels."""
    best = None
    predicted = prob.argmax(1)
    for threshold in (.50, .58, .65, .70, .75, .80, .85, .90, .95, .98):
        for margin in (.10, .20, .30, .40, .50):
            accept = confidence_rule(prob, threshold, margin) & eligible
            n = int(accept.sum())
            if n < max(12, len(target) * .02):
                continue
            correct = predicted == target
            if correct[accept].mean() < .80:
                continue
            # Replacement must improve, not merely have high unconditional accuracy.
            if mode == "fusion":
                delta = int(correct[accept].sum() - (legacy[accept] == target[accept]).sum())
                if delta <= 0:
                    continue
            item = (n, threshold, margin)
            if best is None or item > best:
                best = item
    return best[1:] if best else (1.01, 1.01)


def confusion(target, predicted):
    m = np.zeros((4, 5), np.int64)  # truth 1–4, prediction 1–4 or abstention
    np.add.at(m, (target, np.where(predicted < 0, 4, predicted)), 1)
    return m.tolist()


def summary(target, predicted):
    accept = predicted >= 0
    n = len(target)
    return {"matrix_truth_rows_1_to_4_pred_columns_1_to_4_then_abstention":
            confusion(target, predicted),
            "n": n, "correct": int((target == predicted).sum()),
            "coverage": float(accept.mean()),
            "conditional_accuracy": float((predicted[accept] == target[accept]).mean()) if accept.any() else None,
            "accuracy_including_abstention": float((target == predicted).mean())}


def file_sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path.cwd())
    parser.add_argument("--catalog", type=Path, default=Path("cache/catalog.json"))
    parser.add_argument("--cards", type=Path, default=Path("cache/cards"))
    parser.add_argument("--out", type=Path, default=Path("cache/recognition-v2/count-model"))
    parser.add_argument("--train", type=int, default=16_000)
    parser.add_argument("--valid", type=int, default=2_000)
    parser.add_argument("--test", type=int, default=2_000)
    parser.add_argument("--epochs", type=int, default=10)
    parser.add_argument("--seed", type=int, default=741)
    parser.add_argument("--smoke", action="store_true", help="128/40/40 instead of the full 20,000")
    args = parser.parse_args()
    if args.smoke:
        args.train, args.valid, args.test = 128, 40, 40
        args.epochs = min(3, args.epochs)
    if any(n <= 0 or n % 4 for n in (args.train, args.valid, args.test)) or args.epochs < 1:
        parser.error("Use positive multiples of four and at least one epoch")
    repo, catalog, cards, out = map(Path.resolve, (args.repo, args.catalog, args.cards, args.out))
    if not (repo / "vision.py").is_file():
        parser.error("--repo must name a DeckLens checkout")
    cv.setNumThreads(1)
    start, cpu = time.perf_counter(), time.process_time()
    groups = catalog_groups(catalog, cards, args.seed)
    if min(map(len, groups.values())) < 2:
        parser.error("Split has fewer than two renderable prints")
    sys.path.insert(1, str(repo))
    previous = Path.cwd()
    os.chdir(repo)
    try:
        # Current implementation A is evaluated on the *same* images and quads.
        # This isolates quantity counting; it is not complete-deck accuracy.
        from vision import copies
        parts = {s: build(groups, s, n, args.seed, copies if s != "train" else None)
                 for s, n in zip(("train", "valid", "test"), (args.train, args.valid, args.test))}
    finally:
        os.chdir(previous)
    w = fit(parts["train"], args.epochs, args.seed)
    z1, z2 = models(parts["valid"], w)
    valid = parts["valid"]
    w["linear_temperature"], w["cnn_temperature"] = temperature(z1, valid["y"]), temperature(z2, valid["y"])
    a, b = probabilities(z1, w["linear_temperature"]), probabilities(z2, w["cnn_temperature"])
    fusion = (a+b)*.5
    for name,p in (("linear", a), ("cnn", b), ("fusion", fusion)):
        eligible = a.argmax(1)==b.argmax(1) if name=="fusion" else np.ones(len(a), dtype=bool)
        tau, delta = calibration(p, valid["y"], valid["base"], eligible, name)
        w[name+"_threshold"], w[name+"_margin"] = tau, delta
    test = parts["test"]
    z1, z2 = models(test, w)
    a, b = probabilities(z1, w["linear_temperature"]), probabilities(z2, w["cnn_temperature"])
    p3 = (a+b)*.5
    comparisons = {"A_legacy": summary(test["y"], test["base"])}
    for label, name, p in (("B", "linear", a), ("C", "cnn", b), ("D", "fusion", p3)):
        raw = p.argmax(1)
        accept = confidence_rule(p, w[name+"_threshold"], w[name+"_margin"])
        if name == "fusion":
            accept &= a.argmax(1) == b.argmax(1)
        pred = np.where(accept, raw, -1)
        fallback = np.where(accept, raw, test["base"])
        comparisons[label+"_"+name] = {
            "raw": summary(test["y"], raw),
            "with_abstention": summary(test["y"], pred),
            "deployed_behavior_simulation_with_legacy_fallback": summary(test["y"], fallback),
            "corrections_vs_legacy": int(((fallback == test["y"]) & (test["base"] != test["y"])).sum()),
            "regressions_vs_legacy": int(((fallback != test["y"]) & (test["base"] == test["y"])).sum()),
            "temperature": w.get(name+"_temperature"),
            "confidence_threshold": w[name+"_threshold"], "margin_threshold": w[name+"_margin"],
            "by_layout": {layout: summary(test["y"][i == test["layout"]], fallback[i == test["layout"]])
                          for i,layout in enumerate(("left", "right", "above", "below"))},
        }
    out.mkdir(parents=True, exist_ok=True)
    model = out / "quantity-v2.npz"
    np.savez_compressed(model, **w, feature_version=FEATURE_VERSION, dataset_version=VERSION,
                        domain="synthetic", rollout=False, catalog_fingerprint=fingerprint(groups))
    rev = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True)
    report = {
        "schema": 1, "domain": "synthetic catalog-art stack patches; NOT real deck accuracy",
        "feature_version": FEATURE_VERSION, "generator_version": VERSION, "rollout_ready": False,
        "reference_commit": rev.stdout.strip() or None,
        "visual_source_manifest_sha256": fingerprint(groups), "catalog_json_sha256": file_sha(catalog),
        "weights_sha256": file_sha(model), "seed": args.seed, "epochs": args.epochs,
        "splits": {s: {"images": len(d["y"]), "per_class": np.bincount(d["y"], minlength=4).tolist(),
                       "prints": len(groups[s]), "codes": len({art.code for art in groups[s]})}
                   for s,d in parts.items()},
        "comparisons": comparisons,
        "resources": {"train_and_benchmark_wall_s": time.perf_counter()-start,
                      "process_cpu_s": time.process_time()-cpu,
                      "peak_rss_linux_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      "generated_image_disk_bytes": 0, "weights_disk_bytes": model.stat().st_size,
                      "legacy_test_median_inference_ms": float(np.median(test["legacy_inference_seconds"])*1000),
                      "legacy_out_of_range_test_examples": test["legacy_out_of_range"],
                      "architecture": platform.machine(), "threads_cv": cv.getNumThreads()},
    }
    (out/"report.json").write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(out/"report.json")


if __name__ == "__main__":
    main()
