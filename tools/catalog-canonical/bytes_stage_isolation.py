#!/usr/bin/env python3
"""Isolate which stage is architecture-sensitive: decode, resize or JPEG encode.

Run identically on x86_64 and aarch64 with the same library versions and
compare the JSON. Inputs: a directory of originals named <class>__<pid>__<src>.ext
(as produced by bytes_pipeline_experiment.py). Also tests synthetic arrays
(same bytes on every arch) through resize/encode, cv2.setUseOptimized(False)
and single-threaded execution, and Pillow resize/encode.
"""
import argparse, hashlib, io, json, platform, sys
from pathlib import Path

import numpy as np
import cv2
from PIL import Image, features as pil_features


def sha(b):
    return hashlib.sha256(b).hexdigest()


def enc_cv2(bgr, q=91):
    ok, buf = cv2.imencode(".jpg", bgr, [cv2.IMWRITE_JPEG_QUALITY, q])
    return buf.tobytes()


def enc_pil(rgb, q=91):
    buf = io.BytesIO()
    Image.fromarray(rgb).save(buf, "JPEG", quality=q)
    return buf.getvalue()


def pipeline(data, optimized=True, threads=0):
    cv2.setUseOptimized(optimized)
    if threads:
        cv2.setNumThreads(threads)
    dec = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    dec_hash = sha(dec.tobytes())
    resized = cv2.resize(dec, (210, 294), interpolation=cv2.INTER_AREA)
    out = {"decoded_original_sha": dec_hash,
           "resized_sha": sha(resized.tobytes()),
           "jpeg_sha": sha(enc_cv2(resized)), "jpeg_size": len(enc_cv2(resized))}
    cv2.setUseOptimized(True)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--originals", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    result = {"machine": platform.machine(), "platform": platform.platform(),
              "python": sys.version.split()[0], "opencv": cv2.__version__,
              "numpy": np.__version__, "pillow": Image.__version__,
              "pil_libjpeg": pil_features.version("jpg"),
              "cv2_jpeg_build": [ln.strip() for ln in cv2.getBuildInformation().splitlines()
                                 if "JPEG:" in ln or "PNG:" in ln],
              "cards": {}, "synthetic": {}}
    for path in sorted(Path(a.originals).glob("*__optcg.*")):
        pid = path.name.split("__")[1]
        data = path.read_bytes()
        entry = {"default": pipeline(data),
                 "no_optimized": pipeline(data, optimized=False),
                 "one_thread": pipeline(data, threads=1)}
        # Pillow decode + resize + encode, and Pillow encode of cv2-resized array
        pil = Image.open(io.BytesIO(data)).convert("RGB")
        entry["pil_decoded_original_sha"] = sha(np.asarray(pil)[:, :, ::-1].tobytes())
        lan = pil.resize((210, 294), Image.LANCZOS)
        entry["pil_lanczos_resized_bgr_sha"] = sha(np.asarray(lan)[:, :, ::-1].tobytes())
        buf = io.BytesIO(); lan.save(buf, "JPEG", quality=91)
        entry["pil_lanczos_jpeg_sha"] = sha(buf.getvalue())
        result["cards"][pid] = entry
    # synthetic identical inputs: encode-only and resize-only arch sensitivity
    rng = np.random.default_rng(20261215)
    synth_small = rng.integers(0, 256, (294, 210, 3), dtype=np.uint8)
    grad = np.tile(np.linspace(0, 255, 210, dtype=np.uint8), (294, 1))
    synth_smooth = np.dstack([grad, grad.T[:294, :210] if grad.T.shape[0] >= 294 else grad,
                              255 - grad]).astype(np.uint8)
    synth_big = rng.integers(0, 256, (838, 600, 3), dtype=np.uint8)
    for name, arr in (("noise_210x294", synth_small), ("smooth_210x294", synth_smooth)):
        result["synthetic"][name] = {
            "input_sha": sha(arr.tobytes()),
            "cv2_jpeg_q91_sha": sha(enc_cv2(arr)), "cv2_jpeg_q91_size": len(enc_cv2(arr)),
            "pil_jpeg_q91_sha": sha(enc_pil(arr[:, :, ::-1].copy())),
            "pil_jpeg_q91_size": len(enc_pil(arr[:, :, ::-1].copy()))}
    for optimized in (True, False):
        cv2.setUseOptimized(optimized)
        r = cv2.resize(synth_big, (210, 294), interpolation=cv2.INTER_AREA)
        result["synthetic"][f"resize_noise_600x838_opt{optimized}"] = {
            "resized_sha": sha(r.tobytes()), "jpeg_sha": sha(enc_cv2(r))}
        g = cv2.resize(cv2.cvtColor(synth_big, cv2.COLOR_BGR2GRAY), (96, 135),
                       interpolation=cv2.INTER_AREA)
        ok, buf = cv2.imencode(".png", g)
        result["synthetic"][f"resize_gray_96x135_opt{optimized}"] = {
            "resized_sha": sha(g.tobytes()), "png_sha": sha(buf.tobytes())}
    cv2.setUseOptimized(True)
    Path(a.out).write_text(json.dumps(result, indent=1))
    print(json.dumps({k: result[k] for k in result if k != "cards"}, indent=1))
    print("cards", len(result["cards"]))


if __name__ == "__main__":
    main()
