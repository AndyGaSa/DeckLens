"""Experimental, geometry-aligned 1–4 stack counter. Disabled unless opted in."""
from functools import lru_cache
import os
from pathlib import Path
from threading import RLock
from zipfile import BadZipFile

import cv2 as cv
import numpy as np


SIDE = 34  # floor((34-5)/2)+1 = 15 pixels before 3×3 pooling
FEATURE_VERSION = "quantity-v2.1"
MODELS = ("linear", "cnn", "fusion")


def crop_gray(image, quad):
    """Fixed margin around a front face. Quad is 4×2 in unrotated input pixels."""
    q = np.asarray(quad, np.float32)
    if q.shape != (4, 2) or not np.isfinite(q).all() or not cv.isContourConvex(q):
        return None
    if abs(cv.contourArea(q)) < 100:
        return None
    # In the destination plane, the central face occupies [~40%, ~85%] and
    # includes room for overlapping copies in both directions.
    dst = np.float32([[11, 10], [26, 10], [26, 28], [11, 28]])
    h = cv.getPerspectiveTransform(q, dst)
    if not np.isfinite(h).all():
        return None
    gray = cv.cvtColor(image, cv.COLOR_BGR2GRAY) if image.ndim == 3 else image
    return cv.warpPerspective(gray, h, (SIDE, SIDE), flags=cv.INTER_LINEAR)


def features(patch):
    """Low-cost gradients and spatial summaries; no code or print metadata."""
    x = patch.astype(np.float32) / 255.0
    gx = np.abs(cv.Sobel(x, cv.CV_32F, 1, 0, ksize=3, scale=.25))
    gy = np.abs(cv.Sobel(x, cv.CV_32F, 0, 1, ksize=3, scale=.25))
    vec = []
    for z in (x, gx, gy):
        vec.extend(cv.resize(z, (5, 5), interpolation=cv.INTER_AREA).ravel())
        vec.extend(cv.resize(z.mean(axis=0)[None, :], (17, 1), interpolation=cv.INTER_AREA).ravel())
        vec.extend(cv.resize(z.mean(axis=1)[:, None], (1, 17), interpolation=cv.INTER_AREA).ravel())
    return np.asarray(vec, np.float32)


def probabilities(logits, temperature=1.):
    if not np.isfinite(temperature) or temperature <= 0:
        raise ValueError("Invalid calibration temperature")
    z = np.asarray(logits, dtype=np.float32) / temperature
    if not np.isfinite(z).all():
        raise ValueError("Invalid model logits")
    ex = np.exp(z - z.max(axis=-1, keepdims=True))
    return ex / ex.sum(axis=-1, keepdims=True)


def linear_logits(x, weights):
    return ((x - weights["feature_mean"]) / weights["feature_std"]) @ weights["linear_w"] + weights["linear_b"]


def _patch_window(patches):
    a = patches.astype(np.float32) / 255. - .5
    return np.ascontiguousarray(
        np.lib.stride_tricks.sliding_window_view(a, (5, 5), axis=(1, 2))[:, ::2, ::2])


def cnn_logits(patches, weights, *, training=False):
    """A real trained convolution plus average pooling and dense classifier."""
    windows = _patch_window(patches)
    n = len(windows)
    a = windows.reshape(-1, 25) @ weights["cnn_conv"] + weights["cnn_conv_b"]
    a = a.reshape(n, 15, 15, -1)
    activated = np.maximum(0, a)
    pooled = activated.reshape(n, 5, 3, 5, 3, -1).mean(axis=(2, 4))
    flat = pooled.reshape(n, -1)
    logits = flat @ weights["cnn_w"] + weights["cnn_b"]
    return (logits, (windows, a, flat)) if training else logits


def confidence_rule(prob, threshold, margin):
    ranked = np.sort(prob, axis=-1)
    return (ranked[..., -1] >= threshold) & (ranked[..., -1]-ranked[..., -2] >= margin)


def _pub_values(a):
    return [float(v) for v in a]


def predict_patch(patch, weights, mode="fusion"):
    """Return portable probabilities and a calibrated accept/abstain result."""
    if mode not in MODELS:
        raise ValueError(f"Unknown counting mode {mode!r}")
    v = features(patch)[None]
    p1 = probabilities(linear_logits(v, weights)[0], float(weights["linear_temperature"]))
    p2 = probabilities(cnn_logits(patch[None], weights)[0], float(weights["cnn_temperature"]))
    p = p1 if mode == "linear" else p2 if mode == "cnn" else (p1+p2)*.5
    threshold = float(weights[mode+"_threshold"])
    margin = float(weights[mode+"_margin"])
    okay = bool(confidence_rule(p, threshold, margin))
    if mode == "fusion":
        okay &= int(p1.argmax()) == int(p2.argmax())
    return {"quantity": int(p.argmax()) + 1 if okay else None,
            "probabilities": _pub_values(p), "abstained": not okay,
            "algorithm_probabilities": {"linear": _pub_values(p1), "cnn": _pub_values(p2)},
            "reason": "calibrated acceptance" if okay else "confidence or model agreement insufficient"}


_lock = RLock()


@lru_cache(maxsize=4)
def _load(path, mtime):
    del mtime
    with np.load(path, allow_pickle=False) as reader:
        weights = dict(reader.items())
    if str(weights.get("feature_version")) != FEATURE_VERSION:
        raise ValueError("Incompatible quantity feature version")
    return weights


def suggest(image, quad_pixels, *, legacy_qty, standard_card=True):
    """Optional integration with a legacy caller. Off by default; no catalog reload.

    'shadow' reports diagnostics only. 'fuse' can select the predicted quantity
    only for model files explicitly marked for rollout after real-image QA.
    Trainer outputs always mark rollout=False (synthetic artifacts).
    """
    mode = os.getenv("DECKLENS_COUNT_V2", "off")
    if mode not in {"shadow", "fuse"} or not standard_card or legacy_qty not in (1, 2, 3, 4):
        return None
    path = os.getenv("DECKLENS_COUNT_V2_WEIGHTS")
    if not path:
        return None
    try:
        path = Path(path)
        # A failed/missing experiment never interrupts real scans.
        with _lock:
            w = _load(str(path), path.stat().st_mtime_ns)
        patch = crop_gray(image, quad_pixels)
        if patch is None:
            return None
        result = predict_patch(patch, w)
        result["legacy"] = int(legacy_qty)
        result["selected"] = (result["quantity"] if not result["abstained"]
                              and mode == "fuse" and bool(w["rollout"])
                              else int(legacy_qty))
        return result
    except (OSError, EOFError, BadZipFile, ValueError, IndexError, KeyError, TypeError, cv.error):
        return None
