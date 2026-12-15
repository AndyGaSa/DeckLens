#!/usr/bin/env python3
"""DeckLens bytes-pipeline experiment (isolated lab; never writes production).

Downloads the public originals for a deterministic stratified sample, runs a
matrix of decode/resize/encode variants for each candidate source URL, and
checks every variant's SHA256 against the known Oracle / Dot / Codex hashes.
Also records original metadata (EXIF/ICC/JPEG structure), decoded-pixel
hashes, PSNR/SSIM/MAE vs the Oracle snapshot file, regional-v1 variants and,
optionally, recognition-feature drift vs the production index vectors.

Usage (Oracle lab container, snapshot mounted read-only at /snap):
  python3 bytes_pipeline_experiment.py --manifest /snap/catalog-oracle-full.json \
    --comparison /snap/comparison-dot-codex.json --hashes92 hashes-completado.csv \
    --snapshot /snap --outdir /out --recognition
"""
import argparse, csv, hashlib, io, json, math, platform, random, struct, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import cv2
from PIL import Image, ImageOps, features as pil_features

UA = {"User-Agent": "DeckLens-bytes-pipeline-lab/1.0"}
W, H = 210, 294


def sha(b):
    return hashlib.sha256(b).hexdigest()


def fetch(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.status, dict(r.headers), r.read(18_000_001)


# ---------- JPEG structure fingerprint ----------
def jpeg_structure(data):
    if data[:2] != b"\xff\xd8":
        return None
    out = {"markers": [], "quant_sha": [], "huffman_sha": [], "sof": None,
           "restart_interval": None, "jfif": False, "exif": False,
           "icc": False, "comment": False, "adobe": False}
    i = 2
    while i + 3 < len(data):
        if data[i] != 0xFF:
            break
        marker = data[i + 1]
        if marker == 0xDA:  # SOS: scan data follows
            out["markers"].append("SOS")
            break
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            i += 2
            continue
        length = struct.unpack(">H", data[i + 2:i + 4])[0]
        seg = data[i + 4:i + 2 + length]
        name = {0xDB: "DQT", 0xC4: "DHT", 0xC0: "SOF0", 0xC1: "SOF1",
                0xC2: "SOF2", 0xDD: "DRI", 0xE0: "APP0", 0xE1: "APP1",
                0xE2: "APP2", 0xEE: "APP14", 0xFE: "COM"}.get(marker, hex(marker))
        out["markers"].append(name)
        if marker == 0xDB:
            out["quant_sha"].append(sha(seg)[:16])
        elif marker == 0xC4:
            out["huffman_sha"].append(sha(seg)[:16])
        elif marker in (0xC0, 0xC1, 0xC2):
            prec, hh, ww, ncomp = seg[0], struct.unpack(">H", seg[1:3])[0], \
                struct.unpack(">H", seg[3:5])[0], seg[5]
            comps = [(seg[6 + 3 * k], seg[7 + 3 * k] >> 4, seg[7 + 3 * k] & 15)
                     for k in range(ncomp)]
            out["sof"] = {"type": name, "precision": prec, "w": ww, "h": hh,
                          "components": comps}
        elif marker == 0xDD:
            out["restart_interval"] = struct.unpack(">H", seg[:2])[0]
        elif marker == 0xE0 and seg[:5] == b"JFIF\x00":
            out["jfif"] = True
        elif marker == 0xE1 and seg[:6] == b"Exif\x00\x00":
            out["exif"] = True
        elif marker == 0xE2 and seg[:12] == b"ICC_PROFILE\x00":
            out["icc"] = True
        elif marker == 0xEE:
            out["adobe"] = True
        elif marker == 0xFE:
            out["comment"] = True
        i += 2 + length
    return out


def original_metadata(data):
    meta = {"size": len(data), "sha256": sha(data)}
    try:
        im = Image.open(io.BytesIO(data))
        meta.update(format=im.format, mode=im.mode, width=im.width, height=im.height)
        meta["info_keys"] = sorted(str(k) for k in im.info.keys())
        exif = im.getexif()
        meta["exif_tags"] = {str(k): str(v)[:80] for k, v in exif.items()} if exif else {}
        meta["icc_len"] = len(im.info.get("icc_profile", b"") or b"")
        if im.format == "JPEG":
            from PIL.JpegImagePlugin import get_sampling
            meta["pil_sampling"] = get_sampling(im)
            meta["pil_progressive"] = bool(im.info.get("progressive"))
            meta["pil_quant_tables"] = {str(k): sha(bytes(v))[:16]
                                        for k, v in (im.quantization or {}).items()}
    except Exception as e:  # noqa: BLE001
        meta["pil_error"] = str(e)
    js = jpeg_structure(data)
    if js:
        meta["jpeg"] = js
    return meta


# ---------- metrics ----------
def ssim(a, b):
    a = a.astype(np.float64); b = b.astype(np.float64)
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    vals = []
    for ch in range(a.shape[2]):
        x, y = a[:, :, ch], b[:, :, ch]
        mx = cv2.GaussianBlur(x, (11, 11), 1.5); my = cv2.GaussianBlur(y, (11, 11), 1.5)
        sx = cv2.GaussianBlur(x * x, (11, 11), 1.5) - mx * mx
        sy = cv2.GaussianBlur(y * y, (11, 11), 1.5) - my * my
        sxy = cv2.GaussianBlur(x * y, (11, 11), 1.5) - mx * my
        vals.append((((2 * mx * my + c1) * (2 * sxy + c2)) /
                     ((mx * mx + my * my + c1) * (sx + sy + c2))).mean())
    return float(np.mean(vals))


def diff_metrics(ref_bgr, var_bgr):
    d = ref_bgr.astype(np.int16) - var_bgr.astype(np.int16)
    mse = float((d.astype(np.float64) ** 2).mean())
    return {
        "mae": float(np.abs(d).mean()),
        "max_abs": int(np.abs(d).max()),
        "pct_pixels_diff": float((np.any(d != 0, axis=2)).mean() * 100),
        "pct_channels_diff": float((d != 0).mean() * 100),
        "psnr": float(10 * math.log10(255 * 255 / mse)) if mse else 999.0,
        "ssim": ssim(ref_bgr, var_bgr),
        "mean_signed_bgr": [float(d[:, :, c].mean()) for c in range(3)],
    }


# ---------- variant pipelines: bytes -> (encoded bytes, pre-encode BGR or None) ----------
def cv2_enc(bgr, quality=91, extra=()):
    ok, buf = cv2.imencode(".jpg", bgr, [cv2.IMWRITE_JPEG_QUALITY, quality, *extra])
    return buf.tobytes() if ok else None


def pil_enc(rgb_img, quality=91, **kw):
    buf = io.BytesIO()
    rgb_img.save(buf, "JPEG", quality=quality, **kw)
    return buf.getvalue()


INTER = {"area": cv2.INTER_AREA, "linear": cv2.INTER_LINEAR, "cubic": cv2.INTER_CUBIC,
         "lanczos": cv2.INTER_LANCZOS4, "nearest": cv2.INTER_NEAREST}
PIL_RESAMPLE = {"lanczos": Image.LANCZOS, "bilinear": Image.BILINEAR,
                "bicubic": Image.BICUBIC, "box": Image.BOX,
                "hamming": Image.HAMMING, "nearest": Image.NEAREST}


def variants(data):
    """Yield (name, encoded_bytes, preencode_bgr_array_or_None)."""
    yield "original_bytes", data, None
    im_cv = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    im_pil = Image.open(io.BytesIO(data))
    if im_cv is None:
        return
    for name, inter in INTER.items():
        r = cv2.resize(im_cv, (W, H), interpolation=inter)
        yield f"cv2_{name}_q91", cv2_enc(r), r
    r_area = cv2.resize(im_cv, (W, H), interpolation=cv2.INTER_AREA)
    for q in (85, 90, 92, 95):
        yield f"cv2_area_q{q}", cv2_enc(r_area, q), r_area
    yield "cv2_area_q91_opt", cv2_enc(r_area, 91, [cv2.IMWRITE_JPEG_OPTIMIZE, 1]), r_area
    yield "cv2_area_q91_prog", cv2_enc(r_area, 91, [cv2.IMWRITE_JPEG_PROGRESSIVE, 1]), r_area
    yield "cv2_noresize_q91", cv2_enc(im_cv), im_cv
    # channel-order confusion (RGB array fed to BGR encoder and vice versa)
    yield "swap_cv2_area_q91", cv2_enc(r_area[:, :, ::-1].copy()), r_area[:, :, ::-1]
    # Pillow decode/convert/resize/encode
    rgb = im_pil.convert("RGB")
    for name, res in PIL_RESAMPLE.items():
        r = rgb.resize((W, H), res)
        yield f"pil_{name}_q91", pil_enc(r), np.asarray(r)[:, :, ::-1].copy()
    r_lan = rgb.resize((W, H), Image.LANCZOS)
    for q in (90, 92, 95):
        yield f"pil_lanczos_q{q}", pil_enc(r_lan, q), np.asarray(r_lan)[:, :, ::-1].copy()
    for sub in (0, 1, 2):
        yield f"pil_lanczos_q91_sub{sub}", pil_enc(r_lan, 91, subsampling=sub), None
    yield "pil_lanczos_q91_opt", pil_enc(r_lan, 91, optimize=True), None
    yield "swap_pil_lanczos_q91", pil_enc(Image.fromarray(
        np.asarray(r_lan)[:, :, ::-1].copy())), None
    # cross decode/resize/encode with correct colour handling
    pil_rgb_arr = np.asarray(rgb)
    cross = cv2.resize(pil_rgb_arr[:, :, ::-1].copy(), (W, H), interpolation=cv2.INTER_AREA)
    yield "pil_dec_cv2_area_q91", cv2_enc(cross), cross
    cv_rgb = Image.fromarray(im_cv[:, :, ::-1].copy())
    r = cv_rgb.resize((W, H), Image.LANCZOS)
    yield "cv2_dec_pil_lanczos_q91", pil_enc(r), np.asarray(r)[:, :, ::-1].copy()
    # EXIF transpose (no-op when no orientation tag, recorded as such)
    ex = ImageOps.exif_transpose(im_pil).convert("RGB")
    r = ex.resize((W, H), Image.LANCZOS)
    yield "exif_pil_lanczos_q91", pil_enc(r), None
    # alpha handling: composite on white / black, cv2 pipeline
    if im_pil.mode in ("RGBA", "LA", "P"):
        rgba = im_pil.convert("RGBA")
        for bg_name, bg in (("white", (255, 255, 255, 255)), ("black", (0, 0, 0, 255))):
            comp = Image.alpha_composite(Image.new("RGBA", rgba.size, bg), rgba).convert("RGB")
            arr = cv2.resize(np.asarray(comp)[:, :, ::-1].copy(), (W, H),
                             interpolation=cv2.INTER_AREA)
            yield f"alpha_{bg_name}_cv2_area_q91", cv2_enc(arr), arr
    # grayscale round-trip sanity (would be visually obvious)
    gray = cv2.cvtColor(r_area, cv2.COLOR_BGR2GRAY)
    yield "gray_cv2_area_q91", cv2_enc(cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)), None


def regional_variants(data):
    im_cv = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_GRAYSCALE)
    im_pil = Image.open(io.BytesIO(data))
    for name, inter in INTER.items():
        r = cv2.resize(im_cv, (96, 135), interpolation=inter)
        ok, buf = cv2.imencode(".png", r)
        yield f"cv2_gray_{name}_png", buf.tobytes(), r
    for name, res in PIL_RESAMPLE.items():
        r = im_pil.convert("L").resize((96, 135), res)
        buf = io.BytesIO(); r.save(buf, "PNG")
        yield f"pil_gray_{name}_png", buf.getvalue(), np.asarray(r)
    # colour decode then gray conversion both ways
    color = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
    g = cv2.cvtColor(color, cv2.COLOR_BGR2GRAY)
    r = cv2.resize(g, (96, 135), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".png", r)
    yield "cv2_color2gray_area_png", buf.tobytes(), r


# ---------- recognition drift ----------
def features(images, model_path):
    art = [cv2.resize(x, (160, 224), interpolation=cv2.INTER_AREA)[6:156, 6:154]
           for x in images]
    blobs = cv2.dnn.blobFromImages(art, 1 / 57.5, (160, 160),
                                   (123.7, 116.3, 103.5), swapRB=True)
    net = cv2.dnn.readNet(str(model_path))
    net.setInput(blobs)
    deep = net.forward("onnx_node!mobilenetv20_features_relu1_fwd").mean((2, 3))
    small = np.float32([cv2.resize(x, (14, 14), interpolation=cv2.INTER_AREA) for x in art])
    small -= small.mean((1, 2, 3), keepdims=True)

    def unit(x):
        return x / np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-6)
    return np.hstack((unit(deep), unit(small.reshape(len(images), -1))))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--manifest", required=True)
    ap.add_argument("--comparison", required=True)
    ap.add_argument("--hashes92", default=None)
    ap.add_argument("--snapshot", default=None, help="Oracle snapshot root (read-only)")
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--seed", type=int, default=20261215)
    ap.add_argument("--n-diff", type=int, default=36)
    ap.add_argument("--n-same", type=int, default=18)
    ap.add_argument("--n-92", type=int, default=12)
    ap.add_argument("--recognition", action="store_true")
    a = ap.parse_args()
    out = Path(a.outdir); (out / "originals").mkdir(parents=True, exist_ok=True)
    manifest = json.loads(Path(a.manifest).read_text())
    comp = json.loads(Path(a.comparison).read_text())
    cards = {c["print_id"]: c for c in manifest["cards"]}
    dot_hash = {}
    for row in comp["different_sha256"]:
        dot_hash[row["file"][6:-4]] = row["dot"]
    for f in comp["same_sha256_files"]:
        dot_hash[f[6:-4]] = cards[f[6:-4]]["sha256"]
    codex_hash = {}
    hashes92_ids = []
    if a.hashes92 and Path(a.hashes92).exists():
        for row in csv.DictReader(open(a.hashes92)):
            pid = row["archivo"].split("/")[-1].rsplit(".", 1)[0]
            codex_hash[pid] = row["Codex_5472"]
            if row["archivo"].startswith("cards/"):
                dot_hash.setdefault(pid, row["Dot_5444"])
                hashes92_ids.append(pid)
    if not hashes92_ids and "hashes92_codex_dot_differ" in comp:
        hashes92_ids = [f[6:-4] for f in comp["hashes92_codex_dot_differ"]["files"]]
    oracle_eq_dot_92 = [pid for pid in hashes92_ids
                        if cards[pid]["sha256"] == dot_hash.get(pid)]
    triple_92 = [pid for pid in hashes92_ids if pid not in oracle_eq_dot_92]
    rng = random.Random(a.seed)

    def pick(ids, n, force=()):
        ids = sorted(set(ids))
        chosen = [x for x in force if x in ids]
        rest = [x for x in ids if x not in chosen]
        rng.shuffle(rest)
        return chosen + rest[:max(0, n - len(chosen))]

    diff_ids = [r["file"][6:-4] for r in comp["different_sha256"]
                if r["file"][6:-4] not in hashes92_ids]
    same_ids = [f[6:-4] for f in comp["same_sha256_files"]]
    only_oracle = [r["print_id"] for r in comp["only_oracle"]]
    sample = ([(pid, "diff_main") for pid in pick(diff_ids, a.n_diff, ["EB01-001", "OP01-001"])] +
              [(pid, "same_all") for pid in pick(same_ids, a.n_same, ["EB05-003"])] +
              [(pid, "hashes92_triple") for pid in pick(triple_92, a.n_92, ["P-001", "EB02-041_pr2"])] +
              [(pid, "hashes92_oracle_eq_dot") for pid in sorted(oracle_eq_dot_92)] +
              [(pid, "only_oracle") for pid in pick(only_oracle, 4,
                                                   ["EB05-034_p1", "OP13-043_p1_jp"])])
    print(f"sample cards={len(sample)}", flush=True)

    # downloads: both candidate sources per card
    jobs = []
    for pid, cls in sample:
        for idx, url in enumerate(cards[pid]["urls_to_try"]):
            src = "optcg" if "optcgapi" in url else ("jp_png" if "www.onepiece" in url else "en_png")
            jobs.append((pid, cls, src, url))
    for reg in manifest["regional_v1"]:
        jobs.append((reg["print_id"], "regional", "jp_png", reg["urls_to_try"][0]))

    def dl(job):
        pid, cls, src, url = job
        ext = ".png" if url.endswith(".png") else ".jpg"
        path = out / "originals" / f"{cls}__{pid}__{src}{ext}"
        if path.exists() and path.stat().st_size:
            data = path.read_bytes(); status = "cached"; headers = {}
        else:
            try:
                status, headers, data = fetch(url)
                path.write_bytes(data)
            except Exception as e:  # noqa: BLE001
                return {**dict(zip(("print_id", "class", "source", "url"), job)),
                        "error": str(e)}
        meta = original_metadata(data)
        return {"print_id": pid, "class": cls, "source": src, "url": url,
                "http_status": status,
                "content_type": headers.get("Content-Type"),
                "last_modified": headers.get("Last-Modified"),
                "etag": headers.get("ETag"), "file": str(path), **meta}

    with ThreadPoolExecutor(4) as pool:
        originals = list(pool.map(dl, jobs))
    (out / "originals.json").write_text(json.dumps(originals, indent=1, ensure_ascii=False))
    print("originals:", len(originals), "errors:",
          sum(1 for o in originals if "error" in o), flush=True)

    snap = Path(a.snapshot) if a.snapshot else None
    variant_rows, recog_inputs = [], {}
    for pid, cls in sample:
        oracle_sha, dot_sha, codex_sha = (cards[pid]["sha256"], dot_hash.get(pid),
                                          codex_hash.get(pid))
        ref_bgr = None
        if snap and (snap / cards[pid]["file"]).exists():
            ref_bgr = cv2.imread(str(snap / cards[pid]["file"]), cv2.IMREAD_COLOR)
        for o in [x for x in originals if x["print_id"] == pid and x["class"] == cls
                  and "error" not in x]:
            data = Path(o["file"]).read_bytes()
            for vname, enc, pre in variants(data):
                if enc is None:
                    continue
                dec = cv2.imdecode(np.frombuffer(enc, np.uint8), cv2.IMREAD_COLOR)
                row = {"print_id": pid, "class": cls, "source": o["source"],
                       "variant": vname, "sha256": sha(enc), "size": len(enc),
                       "match_oracle": sha(enc) == oracle_sha,
                       "match_dot": sha(enc) == dot_sha,
                       "match_codex": sha(enc) == codex_sha if codex_sha else "",
                       "decoded_pixel_sha256": sha(dec.tobytes()) if dec is not None else "",
                       "preencode_pixel_sha256": sha(pre.tobytes()) if pre is not None else ""}
                if ref_bgr is not None and dec is not None and dec.shape == ref_bgr.shape:
                    row.update(diff_metrics(ref_bgr, dec))
                variant_rows.append(row)
                if vname in ("cv2_area_q91", "pil_lanczos_q91", "cv2_linear_q91",
                             "swap_cv2_area_q91") and dec is not None:
                    recog_inputs[(pid, o["source"], vname)] = dec
        print(pid, cls, flush=True)

    # regional
    reg_rows = []
    reg_by_id = {r["print_id"]: r for r in manifest["regional_v1"]}
    for o in [x for x in originals if x["class"] == "regional" and "error" not in x]:
        pid = o["print_id"]; data = Path(o["file"]).read_bytes()
        ref = None
        if snap and (snap / reg_by_id[pid]["file"]).exists():
            ref = cv2.imread(str(snap / reg_by_id[pid]["file"]), cv2.IMREAD_GRAYSCALE)
        for vname, enc, pre in regional_variants(data):
            dec = cv2.imdecode(np.frombuffer(enc, np.uint8), cv2.IMREAD_GRAYSCALE)
            row = {"print_id": pid, "source": o["source"], "variant": vname,
                   "sha256": sha(enc), "size": len(enc),
                   "match_oracle": sha(enc) == reg_by_id[pid]["sha256"],
                   "match_dot": sha(enc) == comp["regional_v1"][reg_by_id[pid]["file"]]["dot"],
                   "decoded_pixel_sha256": sha(dec.tobytes())}
            if ref is not None:
                row.update(diff_metrics(cv2.cvtColor(ref, cv2.COLOR_GRAY2BGR),
                                        cv2.cvtColor(dec, cv2.COLOR_GRAY2BGR)))
            reg_rows.append(row)

    def write_csv(path, rows):
        keys = sorted({k for r in rows for k in r})
        with open(path, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=keys); w.writeheader(); w.writerows(rows)
    write_csv(out / "variants.csv", variant_rows)
    write_csv(out / "regional-variants.csv", reg_rows)
    with open(out / "sample.csv", "w", newline="") as f:
        w = csv.writer(f); w.writerow(["print_id", "class", "oracle_sha256", "dot_sha256", "codex_sha256"])
        for pid, cls in sample:
            w.writerow([pid, cls, cards[pid]["sha256"], dot_hash.get(pid, ""), codex_hash.get(pid, "")])

    # summary of matches by class/source/variant
    summary = {}
    for r in variant_rows:
        k = (r["class"], r["source"], r["variant"])
        s = summary.setdefault(k, {"n": 0, "oracle": 0, "dot": 0, "codex": 0})
        s["n"] += 1; s["oracle"] += bool(r["match_oracle"]); s["dot"] += bool(r["match_dot"])
        s["codex"] += r["match_codex"] is True
    summary = {"/".join(k): v for k, v in sorted(summary.items()) if v["oracle"] or v["dot"] or v["codex"]}
    build_info = [ln.strip() for ln in cv2.getBuildInformation().splitlines()
                  if any(t in ln for t in ("JPEG", "PNG", "CPU", "OpenCV:", "Parallel"))]
    versions = {"platform": platform.platform(), "machine": platform.machine(),
                "python": sys.version, "opencv": cv2.__version__, "numpy": np.__version__,
                "pillow": Image.__version__,
                "pil_libjpeg": pil_features.version("jpg"),
                "pil_libjpeg_turbo": pil_features.check("libjpeg_turbo"),
                "cv2_build": build_info}
    (out / "summary.json").write_text(json.dumps(
        {"versions": versions, "matches": summary,
         "regional_matches": [r for r in reg_rows if r["match_oracle"] or r["match_dot"]]},
        indent=1, ensure_ascii=False))
    print(json.dumps({"versions": versions, "matches": summary}, indent=1))

    if a.recognition and snap:
        lib = np.load(snap / "index.npz")
        vectors, keys = lib["vectors"], [str(k) for k in lib["keys"]]
        key_idx = {k: i for i, k in enumerate(keys)}
        rows = []
        items = sorted(recog_inputs.items())
        for i in range(0, len(items), 16):
            chunk = items[i:i + 16]
            feats = features([v for _, v in chunk], snap / "model.onnx")
            scores = feats @ vectors.T / 2
            for (pid, src, vname), row_scores in zip([k for k, _ in chunk], scores):
                ti = key_idx[pid]
                order = np.argsort(-row_scores)
                rank = int(np.where(order == ti)[0][0]) + 1
                best_other = next(j for j in order if keys[j].split("_")[0] != pid.split("_")[0])
                same_code_best = max(row_scores[j] for j in range(len(keys))
                                     if keys[j].split("_")[0] == pid.split("_")[0])
                rows.append({"print_id": pid, "source": src, "variant": vname,
                             "score_self_print": float(row_scores[ti]),
                             "score_best_same_code": float(same_code_best),
                             "rank_self_print": rank,
                             "best_other_code": keys[best_other],
                             "score_best_other_code": float(row_scores[best_other]),
                             "margin_vs_other_code": float(same_code_best - row_scores[best_other])})
        # oracle-file self baseline
        base = []
        pids = [pid for pid, _ in sample]
        for i in range(0, len(pids), 16):
            chunk = pids[i:i + 16]
            imgs = [cv2.imread(str(snap / cards[p]["file"])) for p in chunk]
            feats = features(imgs, snap / "model.onnx")
            scores = feats @ vectors.T / 2
            for pid, rs in zip(chunk, scores):
                ti = key_idx[pid]
                order = np.argsort(-rs)
                best_other = next(j for j in order if keys[j].split("_")[0] != pid.split("_")[0])
                base.append({"print_id": pid, "source": "oracle_snapshot",
                             "variant": "oracle_file", "score_self_print": float(rs[ti]),
                             "score_best_same_code": float(max(
                                 rs[j] for j in range(len(keys))
                                 if keys[j].split("_")[0] == pid.split("_")[0])),
                             "rank_self_print": int(np.where(order == ti)[0][0]) + 1,
                             "best_other_code": keys[best_other],
                             "score_best_other_code": float(rs[best_other]),
                             "margin_vs_other_code": float(max(
                                 rs[j] for j in range(len(keys))
                                 if keys[j].split("_")[0] == pid.split("_")[0]) - rs[best_other])})
        write_csv(out / "recognition.csv", base + rows)
        print("recognition rows", len(base) + len(rows))
    print("DONE", out)


if __name__ == "__main__":
    main()
