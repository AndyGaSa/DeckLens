#!/usr/bin/env python3
"""Reconstruct exact x86 (Dot/Codex) card bytes inside the Oracle ARM lab and
compare them with the Oracle snapshot: visual diff, recognition drift, SIFT.

Reconstruction: exact integer-arithmetic INTER_AREA resize (arch-independent)
of the original already downloaded in the lab, plus sparse +-1 corrections
exported from the x86 run (bytes-corrections.json), then JPEG q91 encode
(encode is arch-identical given the same pixels). The reconstructed SHA256
must equal the known Dot/Codex hash; that is asserted per card. The
uncorrected exact-resize file is also evaluated as a canonical-pipeline
candidate.
"""
import argparse, csv, hashlib, json, sys
from pathlib import Path

import numpy as np
import cv2

sys.path.insert(0, "/lab")
from bytes_pipeline_experiment import diff_metrics, features  # noqa: E402


def sha(b):
    return hashlib.sha256(b).hexdigest()


def exact_area(im, W=210, H=294):
    if im.ndim == 2:
        im = im[:, :, None]
    h, w = im.shape[:2]

    def wmat(n, m):
        out = np.zeros((m, n), dtype=np.int64)
        for i in range(m):
            a, b = i * n, (i + 1) * n
            for j in range(a // m, min(n, (b + m - 1) // m)):
                out[i, j] = max(0, min(b, (j + 1) * m) - max(a, j * m))
        return out
    wy, wx = wmat(h, H), wmat(w, W)
    tmp = np.einsum("ij,jkc->ikc", wy, im.astype(np.int64))
    B = np.einsum("ij,kjc->kic", wx, tmp)
    D = h * w
    return ((2 * B + D) // (2 * D)).astype(np.uint8)  # round half up


def sift_stats(ref_gray, var_gray):
    sift = cv2.SIFT_create(330, contrastThreshold=0.028)
    kp1, d1 = sift.detectAndCompute(ref_gray, None)
    kp2, d2 = sift.detectAndCompute(var_gray, None)
    out = {"sift_ref": len(kp1 or []), "sift_var": len(kp2 or [])}
    if d1 is not None and d2 is not None and len(d1) > 1 and len(d2) > 1:
        def norm(d):
            return np.sqrt(d / np.maximum(d.sum(1, keepdims=True), 1))
        matches = cv2.BFMatcher().knnMatch(norm(d2), norm(d1), k=2)
        good = [m for pair in matches if len(pair) == 2
                for m, n in [pair] if m.distance < 0.75 * n.distance]
        out["sift_good_matches"] = len(good)
        out["sift_mean_dist"] = float(np.mean([m.distance for m in good])) if good else None
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--corrections", required=True)
    ap.add_argument("--originals", required=True, help="lab out-full/originals")
    ap.add_argument("--snapshot", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    snap, orig = Path(a.snapshot), Path(a.originals)
    corr = json.loads(Path(a.corrections).read_text())
    lib = np.load(snap / "index.npz")
    vectors, keys = lib["vectors"], [str(k) for k in lib["keys"]]
    key_idx = {k: i for i, k in enumerate(keys)}
    rows, feats_in = [], []
    for key, e in sorted(corr.items()):
        pid, kind, cls, src = e["print_id"], e["kind"], e["class"], e["source"]
        paths = list(orig.glob(f"{cls}__{pid}__{src}.*"))
        if not paths:
            print("MISSING original", key); continue
        data = paths[0].read_bytes()
        if kind == "x86_regional_dot":
            im = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_GRAYSCALE)
            base = exact_area(im, 96, 135)[:, :, 0]
            var = base.copy().astype(np.int16)
            for idx, delta in e["corrections"]:
                var.ravel()[idx] += delta
            var = var.astype(np.uint8)
            ok, buf = cv2.imencode(".png", var)
            ref = cv2.imread(str(snap / "regional-v1" / f"{pid}.png"),
                             cv2.IMREAD_GRAYSCALE)
            row = {"print_id": pid, "class": cls, "kind": kind,
                   "sha256": sha(buf.tobytes()), "expected_sha256": e["expected_sha256"],
                   "reconstruction_ok": sha(buf.tobytes()) == e["expected_sha256"],
                   "size": len(buf), "oracle_size": (snap / "regional-v1" / f"{pid}.png").stat().st_size,
                   "decoded_pixel_sha256": sha(var.tobytes()),
                   "oracle_decoded_pixel_sha256": sha(ref.tobytes()),
                   "n_corrections": len(e["corrections"])}
            row.update(diff_metrics(cv2.cvtColor(ref, cv2.COLOR_GRAY2BGR),
                                    cv2.cvtColor(var, cv2.COLOR_GRAY2BGR)))
            row.update(sift_stats(ref, var))
            rows.append(row); feats_in.append(None)
            continue
        im = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        base = exact_area(im)
        for suffix, arr in (("", None), ("_exact_canonical", base)):
            if arr is None:
                varr = base.copy().astype(np.int16)
                for idx, delta in e["corrections"]:
                    varr.ravel()[idx] += delta
                arr = varr.astype(np.uint8)
            ok, buf = cv2.imencode(".jpg", arr, [cv2.IMWRITE_JPEG_QUALITY, 91])
            enc = buf.tobytes()
            var = cv2.imdecode(np.frombuffer(enc, np.uint8), cv2.IMREAD_COLOR)
            ref = cv2.imread(str(snap / "cards" / f"{pid}.jpg"), cv2.IMREAD_COLOR)
            row = {"print_id": pid, "class": cls, "kind": kind + suffix,
                   "sha256": sha(enc), "expected_sha256": e["expected_sha256"],
                   "reconstruction_ok": sha(enc) == e["expected_sha256"],
                   "size": len(enc), "oracle_size": (snap / "cards" / f"{pid}.jpg").stat().st_size,
                   "decoded_pixel_sha256": sha(var.tobytes()),
                   "oracle_decoded_pixel_sha256": sha(ref.tobytes()),
                   "n_corrections": len(e["corrections"])}
            row.update(diff_metrics(ref, var))
            row.update(sift_stats(cv2.cvtColor(ref, cv2.COLOR_BGR2GRAY),
                                  cv2.cvtColor(var, cv2.COLOR_BGR2GRAY)))
            rows.append(row); feats_in.append(var)
    idxs = [i for i, v in enumerate(feats_in) if v is not None]
    for s in range(0, len(idxs), 16):
        chunk = idxs[s:s + 16]
        feats = features([feats_in[i] for i in chunk], snap / "model.onnx")
        scores = feats @ vectors.T / 2
        for i, rs in zip(chunk, scores):
            pid = rows[i]["print_id"]; ti = key_idx[pid]
            order = np.argsort(-rs)
            best_other = next(j for j in order if keys[j].split("_")[0] != pid.split("_")[0])
            same_code = max(rs[j] for j in range(len(keys))
                            if keys[j].split("_")[0] == pid.split("_")[0])
            rows[i].update(score_self_print=float(rs[ti]),
                           score_best_same_code=float(same_code),
                           rank_self_print=int(np.where(order == ti)[0][0]) + 1,
                           best_other_code=keys[best_other],
                           score_best_other_code=float(rs[best_other]),
                           margin_vs_other_code=float(same_code - rs[best_other]))
    keys_out = sorted({k for r in rows for k in r})
    with open(a.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=keys_out); w.writeheader(); w.writerows(rows)
    bad = [r for r in rows if r["kind"] in ("x86_optcg_dot", "x86_en_codex", "x86_regional_dot")
           and not r["reconstruction_ok"]]
    print("rows", len(rows), "reconstruction failures", len(bad),
          [r["print_id"] for r in bad])
    print(json.dumps(rows, indent=1))


if __name__ == "__main__":
    main()
