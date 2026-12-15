"""Local card retrieval. No uploads to model providers."""

import json
import os
import re
from functools import lru_cache
from pathlib import Path
from threading import Lock

import cv2 as cv
import numpy as np

from deck_rules import allowed_copies, apply_copy_limits

cv.setNumThreads(2)
from omission_trace import emit, sink

ROOT = Path("cache")
CARDS = ROOT / "cards"
LOCK = Lock()


@lru_cache
def net():
    return cv.dnn.readNet(str(ROOT / "model.onnx"))


def unit(x):
    return x / np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-6)


def features(images):
    # Use the upper two thirds, avoiding quantity shields, rules text and sleeves.
    art = [
        cv.resize(x, (160, 224), interpolation=cv.INTER_AREA)[6:156, 6:154]
        for x in images
    ]
    blobs = cv.dnn.blobFromImages(
        art, 1 / 57.5, (160, 160), (123.7, 116.3, 103.5), swapRB=True
    )
    with LOCK:
        model = net()
        model.setInput(blobs)
        # Pool manually: the exported classification head assumes 224 x 224.
        deep = model.forward("onnx_node!mobilenetv20_features_relu1_fwd").mean((2, 3))
    small = np.float32(
        [cv.resize(x, (14, 14), interpolation=cv.INTER_AREA) for x in art]
    )
    small -= small.mean((1, 2, 3), keepdims=True)
    return np.hstack((unit(deep), unit(small.reshape(len(images), -1))))


def build():
    keys = sorted(p.stem for p in CARDS.glob("*.jpg"))
    blocks = []
    for i in range(0, len(keys), 16):
        blocks.append(
            features([cv.imread(str(CARDS / f"{k}.jpg")) for k in keys[i : i + 16]])
        )
        if i % 400 == 0:
            print("Indexed", i, flush=True)
    np.savez(ROOT / "index.npz", keys=keys, vectors=np.vstack(blocks))


if __name__ == "__main__":
    build()


@lru_cache
def catalog():
    refs = json.loads((ROOT / "catalog.json").read_text())
    cards = {}
    for key in sorted(refs, key=lambda k: (not (CARDS / f"{k}.jpg").exists(), len(k))):
        c = refs[key]
        if c["id"] not in cards:
            c["name"] = re.sub(r" \((?:\d{3}|[A-Z]+\d*-\d{3})\).*", "", c["name"])
            if c["name"] == "Sakazuk":
                c["name"] = "Sakazuki"
            if key == "EB05-033":
                c["name"] = "O-Robi"
            cards[c["id"]] = {**c, "key": key}
    return cards


@lru_cache
def library():
    lib = np.load(ROOT / "index.npz")
    return lib["vectors"], lib["keys"]


def identify(images, *, diagnostics=None):
    vectors, keys = library()
    out = []
    for i in range(0, len(images), 16):
        scores = features(images[i : i + 16]) @ vectors.T / 2
        for row in scores:
            result = {}
            for j in np.argsort(-row)[:40]:
                k = str(keys[j])
                result.setdefault(k.split("_")[0], (k, round(float(row[j]), 3)))
                if len(result) == 6:
                    break
            if diagnostics is not None:
                ranked = {}
                for j in np.argsort(-row):
                    key = str(keys[j])
                    ranked.setdefault(key.split("_")[0], (key, round(float(row[j]), 3)))
                    if len(ranked) == 10:
                        break
                diagnostics.append(list(ranked.values()))
            out.append(list(result.values()))
    return out


def warp(im, q):
    matrix = cv.getPerspectiveTransform(
        np.float32(q), np.float32([[0, 0], [210, 0], [210, 294], [0, 294]])
    )
    return cv.warpPerspective(im, matrix, (210, 294))


def normal(mask):
    x, y, w, h = cv.boundingRect(mask.astype("uint8"))
    if w < 2 or h < 3:
        return np.zeros((32, 22), "f")
    return cv.resize(np.float32(mask[y : y + h, x : x + w]), (22, 32))


@lru_cache
def digits():
    from PIL import Image, ImageDraw, ImageFont

    templates = []
    for font in ["DejaVuSans", "DejaVuSans-Bold"]:
        try:
            f = ImageFont.truetype(font + ".ttf", 48)
        except OSError:
            f = ImageFont.load_default(size=48)
        for i in range(1, 5):
            im = Image.new("L", (60, 70))
            ImageDraw.Draw(im).text((4, 2), str(i), font=f, fill=255)
            templates.append((i, normal(np.array(im) > 127)))
    for i in range(1, 5):
        tile = np.zeros((54, 44), "uint8")
        cv.putText(tile, str(i), (6, 40), cv.FONT_HERSHEY_SIMPLEX, 1.25, 255, 3)
        templates.append((i, normal(tile > 0)))
    return templates


def number(g):
    mask = (g > 150).astype("uint8")
    n, labels, stats, centers = cv.connectedComponentsWithStats(mask)
    if n < 2:
        return 0
    h, w = g.shape
    j = min(range(1, n), key=lambda j: np.linalg.norm(centers[j] - [w / 2, h / 2]))
    _x, _y, a, b, area = stats[j]
    if b < 0.32 * h or b > 0.96 * h or a > 0.87 * w or area < 0.05 * h * w:
        return 0
    digit = normal(labels == j)
    err, num = min((np.mean(abs(t - digit)), i) for i, t in digits())
    return num if err < 0.34 else 0


def badge(im, q):
    matrix = cv.getPerspectiveTransform(
        np.float32(q), np.float32([[26, 25], [236, 25], [236, 319], [26, 319]])
    )
    tile = cv.warpPerspective(im, matrix, (270, 350), borderValue=(255, 255, 255))
    g = cv.cvtColor(tile, cv.COLOR_BGR2GRAY)
    red = tile[215:285, 96:166].astype("f")
    if ((red[:, :, 2] - red[:, :, 1] > 65) & (red[:, :, 1] < 80)).mean() > 0.44:
        n = number(g[226:278, 110:153])
        if n:
            return "red", n
    area = g[:61, 193:262]
    kernel = cv.getStructuringElement(cv.MORPH_ELLIPSE, (31, 31)).astype("f")
    kernel /= kernel.sum()
    score = cv.filter2D(np.float32(area < 48), -1, kernel)
    yy, xx = np.indices(score.shape)
    score -= np.hypot(xx - 32, yy - 36) * 0.006
    _, s, _, (x, y) = cv.minMaxLoc(score[15:-15, 15:-15])
    if s > 0.61:
        n = number(area[y + 2 : y + 29, x + 3 : x + 28])
        if n:
            return "black", n
    return "", 0


def large_badge(im, q):
    # Larger black counters anchored directly on the top-right corner.
    matrix = cv.getPerspectiveTransform(
        np.float32(q), np.float32([[-150, 40], [60, 40], [60, 334], [-150, 334]])
    )
    tile = cv.warpPerspective(im, matrix, (110, 90), borderValue=(255, 255, 255))
    g = cv.cvtColor(tile, cv.COLOR_BGR2GRAY)
    if (g[22:65, 33:76] < 55).mean() > 0.64:
        return number(g[17:69, 33:78])
    return 0


def codes(im, hits):
    """Read the printed labels under simulator tiles, also when the art is new."""
    import os
    import subprocess

    lines = []
    for _, _, q in hits:
        matrix = cv.getPerspectiveTransform(
            np.float32(q), np.float32([[0, -334], [240, -334], [240, 2], [0, 2]])
        )
        line = cv.warpPerspective(im, matrix, (240, 52), borderValue=(255, 255, 255))
        lines.append(cv.cvtColor(line, cv.COLOR_BGR2GRAY))
    out = [None] * len(hits)
    for start, end in [(0, 23), (8, 52), (0, 26), (0, 24)]:
        if end in (26, 24) and not any(
            n == 0 and not code for (n, _, _), code in zip(hits, out)
        ):
            break
        strips = []
        for line in lines:
            crop = line[start:end]
            if end == 26:
                # Re-read unresolved tiles with larger letters and binarized ink.
                crop = cv.resize(crop, (480, 52), interpolation=cv.INTER_CUBIC)
                crop = cv.threshold(crop, 160, 255, cv.THRESH_BINARY)[1]
            if end == 24:
                # A centred label on a compressed grid can touch the next
                # row's badge. Omit the edges and retain the grey antialiasing.
                crop = cv.resize(
                    crop[:, 52:-52], (272, 48), interpolation=cv.INTER_CUBIC
                )
            # Leave space for the OCR engine to split lines.
            strips.append(
                cv.copyMakeBorder(crop, 12, 12, 0, 0, cv.BORDER_CONSTANT, value=255)
            )
        sheet = np.vstack(strips)
        try:
            tsv = subprocess.check_output(
                [
                    "tesseract",
                    "stdin",
                    "stdout",
                    "--psm",
                    "6",
                    "-c",
                    "tessedit_char_whitelist=0123456789OPRBE-ST",
                    "tsv",
                ],
                input=cv.imencode(".png", sheet)[1].tobytes(),
                stderr=subprocess.DEVNULL,
                # A single OCR thread avoids competing with the OpenCV pool
                # on small CPU-only hosts.
                env={**os.environ, "OMP_THREAD_LIMIT": "1"},
                timeout=12,
            ).decode()
        except subprocess.TimeoutExpired:
            continue
        except (OSError, subprocess.SubprocessError):
            return out
        for line in tsv.splitlines()[1:]:
            cols = line.split("\t")
            if len(cols) < 12:
                continue
            val = cols[11].replace("0P", "OP").replace("O", "0").replace("0P", "OP")
            m = re.search(r"(?:OP|EB|ST|PRB)\d\d-\d{3}|P-\d{3}", val)
            if m and m[0] in catalog():
                i = int(cols[7]) // len(strips[0])
                if i < len(out):
                    out[i] = out[i] or m[0]
    return out


def repeated_tiles(im, hits, *, positions=False):
    """Count visually identical artworks on a sheet with one full tile per copy."""
    if len(hits) < 5:
        return {}
    factor = min(1.0, 1400 / max(im.shape[:2]))
    g = cv.resize(
        cv.cvtColor(im, cv.COLOR_BGR2GRAY),
        None,
        fx=factor,
        fy=factor,
        interpolation=cv.INTER_AREA,
    )
    groups = {}
    for i, (n, key, q) in sorted(enumerate(hits), key=lambda pair: -pair[1][0]):
        if not key or n < 4:
            continue
        x, y = np.int32(np.round((q[0] * 0.89 + q[2] * 0.11) * factor))
        x1, y1 = np.int32(np.round((q[0] * 0.11 + q[2] * 0.89) * factor))
        if (
            x < 0
            or y < 0
            or x1 > g.shape[1]
            or y1 > g.shape[0]
            or x1 - x < 25
            or y1 - y < 30
        ):
            continue
        tile = g[y:y1, x:x1]
        if tile.std() < 16:
            continue
        m = cv.matchTemplate(g, tile, cv.TM_CCOEFF_NORMED)
        yy, xx = np.where((m > 0.81) & (m == cv.dilate(m, np.ones((13, 13), "uint8"))))
        for a, b in zip(xx, yy):
            p = np.array([a + (x1 - x) / 2, b + (y1 - y) / 2]) / factor
            if any(
                np.linalg.norm(r - p) < (x1 - x) * 0.55 / factor
                for group in groups.values()
                for r in group
            ):
                continue
            groups.setdefault(i, []).append(p)
    if sum(len(group) > 1 for group in groups.values()) < 4:
        return {}
    if positions:
        return groups
    return {i: len(group) for i, group in groups.items()}


def recover_sheet(im, items):
    """Isolate the unread parts of a sheet with one tile per copy."""
    from geometry import locate

    h, w = im.shape[:2]
    active = [c for c in items if not c["excluded"]]
    leaders = [c for c in active if catalog()[c["id"]]["kind"] == "Leader"]
    if len(leaders) != 1:
        return
    colors = set(catalog()[leaders[0]["id"]]["color"].split())
    hits = [(c["matches"], c["key"], np.float32(c["quad"]) * [w, h]) for c in active]
    seen = repeated_tiles(im, hits, positions=True)
    if sum(map(len, seen.values())) < 20:
        return
    masked = im.copy()
    size = np.median([np.linalg.norm(q[0] - q[1]) for _, _, q in hits])
    for i, points in seen.items():
        q = hits[i][2]
        pad = (q[2] - q[0]) * 0.52
        for p in points:
            cv.rectangle(
                masked, np.int32(p - pad), np.int32(p + pad), (128, 128, 128), -1
            )
    # Removing known faces gives small features a chance to enter the
    # keypoint budget. A second copy in the original pixels must confirm it.
    zoom = cv.resize(masked, None, fx=2, fy=2, interpolation=cv.INTER_CUBIC)
    for n, key, q in locate(zoom, constrained=True):
        code = key.split("_")[0]
        if n < 6 or code not in catalog() or catalog()[code]["kind"] == "Leader":
            continue
        if not colors.intersection(catalog()[code]["color"].split()):
            continue
        if any(c["id"] == code for c in items):
            continue
        q = q / 2
        dx, dy = q[1] - q[0]
        if not 0.75 * size < dx < 1.4 * size or abs(dy) > 0.06 * size:
            continue
        hits.append((n, key, q))
    if len(hits) == len(active):
        return
    groups = repeated_tiles(im, hits, positions=True)
    for i in range(len(active), len(hits)):
        points = groups.get(i, [])
        if len(points) < 2 or any(
            np.linalg.norm(p - r) < 0.6 * size
            for p in points
            for group in seen.values()
            for r in group
        ):
            continue
        n, key, q = hits[i]
        code = key.split("_")[0]
        if any(c["id"] == code for c in items):
            continue
        items.append(
            {
                "id": code,
                "key": key,
                "qty": len(points),
                "die": False,
                "excluded": False,
                "review": True,
                "matches": n,
                "choices": [code],
                "quad": np.round(q / [w, h], 5).tolist(),
                "reason": "Ilustración repetida en la cuadrícula",
            }
        )


def grid(im, hits):
    """Propose missing tiles using row and column centers, never deck frequencies."""
    if len(hits) < 5:
        return hits
    width, height = np.median([q[2] - q[0] for _, _, q in hits], axis=0)
    if width <= 0 or height <= 0:
        return hits
    aligned = [
        q.mean(0)
        for _, _, q in hits
        if abs(q[0, 1] - q[1, 1]) < 0.015 * width
        and abs(q[1, 0] - q[0, 0] - width) < 0.06 * width
    ]
    if len(aligned) < 5:
        return hits

    def centers(coords):
        groups = []
        for x in sorted(coords):
            if not groups or x - groups[-1][-1] > 0.28 * width:
                groups.append([])
            groups[-1].append(x)
        return [np.median(g) for g in groups]

    xs, ys = map(centers, np.array(aligned).T)
    result = hits.copy()
    if len(xs) * len(ys) > 80:
        return hits
    for y in ys:
        for x in xs:
            near = [
                i
                for i, (_, _, r) in enumerate(hits)
                if np.linalg.norm(r.mean(0) - [x, y]) < width * 0.5
            ]
            if near:
                if len(near) > 1:
                    continue
                n, key, r = hits[near[0]]
                # Parallel prints sometimes have an inset or offset artwork.
                # Move a misplaced box only if it recovers a real counter.
                if (
                    np.linalg.norm(r.mean(0) - [x, y]) < width * 0.06
                    or large_badge(im, r)
                    or badge(im, r)[1]
                ):
                    continue
            q = np.float32([[-1, -1], [1, -1], [1, 1], [-1, 1]]) * np.float32(
                [width, height]
            ) / 2 + np.float32([x, y])
            if large_badge(im, q) or badge(im, q)[1]:
                if near:
                    result[near[0]] = (n, key, q)
                else:
                    result.append((0, "", q))
    return result


def partial_copy(tile, spacing, offset):
    """Check for a sliver of printed art behind a regular stack of sleeves.

    A neighbouring stack may cover the cost icon and most of the border.
    Compare the interior stripe against the last visible copy using bounded
    translations. Reject uniform edges that could be just the table or sleeve.
    """
    if not 25 <= spacing <= 65:
        return False
    x = 290 - offset + 14
    ref = tile[85:305, x : x + 15].astype("int16")
    if ref.mean((1, 2)).std() < 18:
        return False
    for dx in range(round(spacing * 0.7), round(spacing * 1.3)):
        for dy in range(-19, 20, 2):
            window = tile[85 + dy : 305 + dy, x - dx : x + 15 - dx]
            match = np.max(np.abs(window - ref), axis=2) < 23
            if match.mean() > 0.42 and (match.mean(1) > 0.35).mean() > 0.45:
                return True
    return False


def extension(tile, a, b):
    # Compare against a copy deeper in the stack when glare masks the face.
    gap = b - a
    if not 25 <= gap <= 75:
        return 0
    x = 290 - b
    start = max(0, x - round(gap * 1.52))
    end = x - round(gap * 0.6)
    window = tile[75:335, x : x + min(gap - 1, 31)]
    return cv.minMaxLoc(
        cv.matchTemplate(
            tile[45:365, start : end + window.shape[1]], window, cv.TM_CCOEFF_NORMED
        )
    )[1]


def covered_bottom(tile, a, b):
    """Test the name and rules stripe when a neighbouring card covers the cost."""
    if not 28 <= b - a <= 68 or a < 32:
        return False
    x = 290 - b
    search = tile[193:368, x - 54 : x + 7]
    # Both visible copies must match the same strip farther back.
    found = []
    for start in [290, 290 - a]:
        ref = tile[215:347, start + 12 : start + 28]
        if ref.std() < 20:
            return False
        _, score, _, (dx, _dy) = cv.minMaxLoc(
            cv.matchTemplate(search, ref, cv.TM_CCOEFF_NORMED)
        )
        if score < 0.69:
            return False
        found.append(dx)
    return abs(found[0] - found[1]) <= 4


def horizontal_evidence(signal, witnesses, peaks, gray):
    """Distinguish a repeated print from a border-only peak in a fanned pile."""
    if len(peaks) == 1:
        a = peaks[0]
        if 28 <= a <= 64 and signal[a] >= .92 and witnesses[-1][a] >= .94:
            region = slice(round(1.63 * a), round(2.65 * a))
            if np.max(signal[region]) < .50 and not np.any(
                (witnesses[-1][region] > .60) & (witnesses[0][region] > .51)
            ):
                return 2
    if len(peaks) == 2:
        a, b = peaks
        spacing = b - a
        if not (27 <= a <= 59 and 24 <= spacing <= 57 and .57 <= spacing / a <= 1.48):
            return None
        if min(signal[peaks]) < .64 or min(witnesses[-1][peaks]) < .63:
            return None
        expected = b + spacing
        joins = np.minimum(witnesses[0][expected-9:expected+10], witnesses[-1][expected-9:expected+10])
        # Foil can wipe out a bright region. Check that the repeat still has
        # a physical vertical boundary close to both printed witnesses.
        if len(joins) and joins.max() >= .46:
            edges = np.abs(np.diff(gray[83:326, 290-expected-13:290-expected+14].astype(float), axis=1))
            if edges.size and np.sort(edges, axis=0)[24:-24].mean(axis=0).max() >= 16:
                return 4
    return None


def second_print_has_edge(signal, witnesses, peaks, gray):
    """Check a faint copy using both print patches and a long sleeve edge."""
    if len(peaks) != 1:
        return False
    peak = peaks[0]
    if not (23 <= peak <= 59 and .64 <= signal[peak] < .71
            and witnesses[-1][peak] >= .9 and witnesses[0][peak] >= .74):
        return False
    x = 290 - peak
    edge = np.abs(np.diff(gray[85:320, x-10:x+11].astype(float), axis=1))
    return sum(
        np.percentile(segment, 65, axis=0).max() >= 20
        for segment in np.array_split(edge, 3)
    ) >= 2


def verify_horizontal_counts(im, result, cards):
    if result["mode"] != "photo" or max(im.shape[:2]) < 1600:
        return
    all_items = [c for c in result["items"] if c.get("quad") is not None]
    if not all_items:
        # Large photos with no card geometry (e.g. a standings screenshot)
        # have no stacks to refine. Do not lose the rest of the X post.
        return
    from right_stacks import FRONT, sleeve_count

    frame = np.ascontiguousarray(np.rot90(im, -result["rotation"]))
    h, w = frame.shape[:2]
    frame_size = np.float32([w, h])
    boxes = np.float32([item["quad"] for item in all_items]) * frame_size
    flipped = None
    for item, q in zip(all_items, boxes):
        if item["excluded"] or item.get("die") or item["qty"] not in (1, 3):
            continue
        if item.get("reason") or allowed_copies(item["id"]) > 4 or cards.get(item["id"], {}).get("kind") == "Leader":
            continue
        u = q[1] - q[0]
        if abs(u[1]) > np.linalg.norm(u) * .15 or not cv.isContourConvex(q):
            continue
        if item["qty"] == 1:
            if copies(frame, q, item["id"], verify_second=True):
                item.update(qty=2, review=True, reason="Bordes de la pila revisados")
            continue
        votes = [copies(frame, q + np.float32([d, 0, 0, d])[:, None] * u,
                       item["id"], verify_horizontal=True) for d in (0, -.009, .009)]
        for expected in (2, 4):
            if votes.count(expected) >= 2:
                item.update(qty=expected, review=True, reason="Bordes de la pila revisados")
                break
        if item["qty"] != 3:
            continue
        # The detected corners can land a few pixels inside the foil
        # sleeve. Expand toward the exposed edge, and require three
        # physical borders at more than one rectification.
        repeats, confidence, _ = copies(frame, q, item["id"], right_probe=True)
        if repeats < 2 or confidence < .78:
            continue
        if flipped is None:
            flipped = cv.flip(frame, 1)
        m = q[[1, 0, 3, 2]].copy()
        m[:, 0] = w - 1 - m[:, 0]
        others = boxes.copy()
        others[:, :, 0] = w - 1 - others[:, :, 0]
        axis = m[1] - m[0]
        physical = []
        for d in (.015, .03, .045):
            candidate = m + np.float32([0, d, d, 0])[:, None] * axis
            matrix = cv.getPerspectiveTransform(candidate, FRONT)
            projected = cv.perspectiveTransform(others, matrix)
            stop = min((int(p[:, 0].min()) - 4 for p in projected
                        if p[:, 0].min() > 237 and 55 < p.mean(axis=0)[1] < 269), default=500)
            tile = cv.warpPerspective(flipped, matrix, (max(272, min(500, stop+24)), 325))
            physical.append(sleeve_count(tile, 4, stop))
        if physical.count(4) >= 2:
            item.update(qty=4, review=True, reason="Bordes de la pila revisados")


def copies(im, q, code, concealed=None, *, recheck=None, verify_horizontal=False, right_probe=False, verify_second=False, evidence_sink=None):
    # Compare three strips around the leading edge and the cost icon in
    # the physical plane of the front card. Allow vertical misalignment.
    matrix = cv.getPerspectiveTransform(
        np.float32(q), np.float32([[290, 60], [500, 60], [500, 354], [290, 354]])
    )
    tile = cv.warpPerspective(im, matrix, (500, 400))
    g = cv.cvtColor(tile, cv.COLOR_BGR2GRAY)
    scores = []
    for x, y, w, h in [(-6, 0, 29, 60), (-12, 10, 35, 110), (3, 3, 23, 33)]:
        ref = g[60 + y : 60 + y + h, 290 + x : 290 + x + w]
        crop = g[18 + y : 103 + y + h, 90 + x : 290 + x + w]
        scores.append(cv.matchTemplate(crop, ref, cv.TM_CCOEFF_NORMED).max(0)[::-1])
    s = np.mean(scores, axis=0)
    # A perfect inner print match can have a very different background
    # immediately outside the left sleeve.
    if ref.std() > 16:
        s = np.where(scores[-1] > 0.95, np.maximum(s, scores[-1]), s)
    peaks = [
        i for i in range(19, 195) if s[i] > 0.57 and s[i] == max(s[i - 9 : i + 10])
    ]
    if evidence_sink is not None:
        evidence_sink.update(offsets=peaks[:],scores=[float(s[i]) for i in peaks])
    if (
        concealed is not None
        and len(peaks) >= 2
        and peaks[0] > 86
        and min(s[peaks[:2]]) > 0.80
    ):
        # The cost symbol repeats but there is too much space for a regular stack.
        concealed.append((tile, matrix, code))
    prev = 0
    count = 1
    for i in peaks:
        if i - prev > 86:
            break
        if s[i] < 0.71 and count == 1 and len(peaks) == 1:
            break
        count += 1
        prev = i
        if count >= allowed_copies(code):
            break
    if (
        count == 3
        and len(peaks) == 2
        and min(s[peaks]) > 0.8
        and partial_copy(tile, peaks[1] - peaks[0], peaks[1])
    ):
        count += 1
    # Weak sleeve reflections can obscure a cost symbol. Look for an
    # uninterrupted, evenly spaced sequence of weaker peaks, too.
    weak = [
        i for i in range(25, 160) if s[i] > 0.375 and s[i] == max(s[i - 9 : i + 10])
    ]
    for k in (3, 2):
        if count > k or len(weak) < k:
            continue
        steps = np.diff([0] + weak[:k])
        if np.mean(s[weak[:2]]) > 0.88:
            continue
        if max(steps) / min(steps) > 1.65 and not (
            k == 3
            and min(steps) >= 24
            and max(steps) < 57
            and min(s[weak[::2][:2]]) > 0.7
        ):
            continue
        if k == 2 and max(s[weak[:k]]) < 0.7:
            continue
        if k == 3 and max(s[weak[:k]]) < 0.46:
            continue
        count = k + 1
        break
    if len(peaks) >= 2 and peaks[1] - peaks[0] <= 86 and peaks[0] < 86:
        if count == 3 and (
            extension(tile, *peaks[:2]) > 0.71
            or (len(peaks) == 2 and len(weak) > 2 and covered_bottom(tile, *peaks))
        ):
            count = 4
        elif (
            count == 4
            and len(peaks) >= 3
            and min(s[peaks[:2]]) > 0.9
            and s[peaks[2]] < 0.7
            and peaks[2] - peaks[1] > 1.24 * (peaks[1] - peaks[0])
            and extension(tile, *peaks[:2]) < 0.54
        ):
            count = 3
    if verify_second:
        if second_print_has_edge(s, scores, peaks, g):
            return True
        if os.getenv("DECKLENS_MICROPRINT_REPEAT") == "1":
            from microprint_repeat import weak_second_copy

            return weak_second_copy(s, scores, peaks, g)
        return False
    if right_probe:
        # Count only a run of strong printed matches. Geometry can then
        # independently restore edges where the adjacent artwork differs.
        right = [i for i in peaks if max(s[i], scores[-1][i]) >= .72]
        run = []
        last = 0
        for i in right:
            if not 21 <= i - last <= 77:
                break
            run.append(i)
            last = i
        return (len(run) + 1,
                min((max(s[i], scores[-1][i]) for i in run), default=0),
                last)
    if verify_horizontal:
        value = horizontal_evidence(s, scores, peaks, g)
        if value is None and os.getenv("DECKLENS_ALT_PRINT_REPEAT") == "1":
            from alternate_repeat import fourth_copy

            if fourth_copy(g, s, peaks, CARDS, code):
                return 4
        return value
    if recheck is not None:
        # Only overturn a quantity on the original pixels when a second
        # strip confirms it. A weak, irregular peak may just be a sleeve.
        if (
            count == recheck == 3
            and len(peaks) == 2
            and min(s[peaks]) > 0.8
            and all(
                partial_copy(tile, peaks[1] - peaks[0], peaks[1] + offset)
                for offset in (4, 8)
            )
        ):
            return 4
        if count == recheck == 4:
            if (
                len(peaks) >= 3
                and min(s[peaks[:2]]) > 0.90
                and s[peaks[2]] < 0.70
                and peaks[2] - peaks[1] < 0.75 * (peaks[1] - peaks[0])
                and extension(tile, *peaks[:2]) < 0.60
            ):
                return 3
            if (
                len(peaks) < 2
                and len(weak) >= 3
                and max(s[weak[:3]]) < 0.71
                and weak[2] - weak[1] > 1.4 * weak[1] / 2
                and extension(tile, *weak[:2]) < 0.60
            ):
                return 3
        return recheck
    return count


def die(im, q, extent=0.33, contrast=40, close=False, relaxed=False):
    x, y = np.int32(q.mean(0))
    radius = round(np.ptp(q[:, 0]) * extent)
    crop = im[max(0, y - radius) : y + radius, max(0, x - radius) : x + radius]
    if not crop.size:
        return 0
    p = cv.resize(crop, (160, 160), interpolation=cv.INTER_AREA)
    b, g, r = cv.split(p.astype("f"))
    ink = (
        np.uint8(
            (r > 139)
            & (g > 75)
            & (r - b > contrast)
            & (r - g > (-5 if relaxed else 10))
            & (g > b - (42 if relaxed else 14))
            & (r - g < 130)
        )
        * 255
    )
    if close:
        ink = cv.morphologyEx(ink, cv.MORPH_CLOSE, np.ones((2, 2), "uint8"))
    # find a zero with an internal hole, and the digit before it
    shapes, tree = cv.findContours(ink, cv.RETR_CCOMP, cv.CHAIN_APPROX_SIMPLE)
    if tree is None:
        return 0
    found = []
    for j, s in enumerate(shapes):
        x, y, w, h = cv.boundingRect(s)
        if (
            tree[0, j, 2] < 0
            or not (8 if relaxed else 11) <= h <= 38
            or not 0.42 < w / h < 1.6
            or x < w
        ):
            continue
        if cv.contourArea(s) < 0.5 * w * h:
            continue
        base = p[
            max(0, y - h // 2) : y + h + h // 2, max(x - w * 2, 0) : x + w * 2
        ].astype("f")
        if (
            (base[:, :, 0] - base[:, :, 1] > 28) | (base[:, :, 0] - base[:, :, 2] > 32)
        ).mean() < (0.23 if relaxed else 0.33):
            continue
        candidates = []
        for shape in shapes:
            a, b1, c, d = cv.boundingRect(shape)
            if (
                abs(b1 + d / 2 - y - h / 2) < h * 0.42
                and 0.65 < d / h < 1.45
                and 0.23 < c / w < 1.55
                and -0.3 < (x - a - c) / w < 0.8
            ):
                crop = ink[b1 : b1 + d, a : a + c]
                digit = normal(crop > 0)
                err, num = min((np.mean(abs(t - digit)), i) for i, t in digits())
                if c / w <= 0.65:
                    num = 1
                candidates.append((float(err), num))
        if candidates:
            err, num = min(candidates)
            if err < 0.36 or num == 1:
                found.append((y, num))
    return min(found)[1] if found else 0


def recover_die(im, q):
    """Recover small, tinted numbers only after several clear dice are present."""
    from collections import Counter

    results = Counter()
    for size, contrast, close in [
        (0.34, 50, False),
        (0.42, 50, False),
        (0.51, 40, False),
        (0.51, 40, True),
        (0.33, 5, True),
        (0.42, 5, True),
    ]:
        n = die(im, q, size, contrast, close, True)
        if n:
            results[n] += 1
    if not results:
        return 0
    n, votes = results.most_common(1)[0]
    return n if votes >= 2 and votes > sum(results.values()) - votes else 0


def vertical_stack(im, q, edge=1800):
    # Repeated keypoints down a column reveal copies even if just the name
    # or the upper edge is visible. Require several independent witnesses.
    scale = min(1.0, edge / max(im.shape[:2]))
    cx, cy = q.mean(0)
    width = np.linalg.norm(q[0] - q[1])
    y0 = max(0, round(cy - width * 1.35))
    area = im[
        y0 : round(cy + width * 1.35),
        max(0, round(cx - width * 0.48)) : round(cx + width * 0.48),
    ]
    if not area.size:
        return 1
    gray = cv.cvtColor(cv.resize(area, None, fx=scale, fy=scale), cv.COLOR_BGR2GRAY)
    pts, d = cv.SIFT_create(1500, contrastThreshold=0.04).detectAndCompute(gray, None)
    if len(pts) < 8:
        return 1
    xy = np.array([p.pt for p in pts])
    w = width * scale
    support = [set() for _ in range(5)]
    for matches in cv.BFMatcher().knnMatch(d, d, k=8):
        i = matches[0].queryIdx
        x, y = xy[i]
        levels = [y]
        for m in matches[1:]:
            a, b = xy[m.trainIdx]
            if m.distance > 240 or abs(a - x) > 0.44 * w:
                continue
            if min(abs(b - u) for u in levels) < w * 0.1:
                continue
            levels.append(b)
        for k in range(min(len(levels), 4), 1, -1):
            gaps = np.diff(sorted(levels[:k]))
            if max(gaps) < 0.7 * w and max(gaps) < min(gaps) * 1.75:
                support[k].add((int(x // 5), int(y // 5)))
    if len(support[4]) >= 4 and len(support[3]) >= 10:
        return 4
    if len(support[3]) >= 10:
        return 3
    return 1


def _analyze(im, mode="auto"):
    from geometry import locate

    hits = locate(im)
    if not hits and 0.64 < im.shape[1] / im.shape[0] < 0.8:
        h, w = im.shape[:2]
        q = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
        if identify([im])[0][0][1] > 0.62:
            hits = [(0, "", q)]
    if not hits:
        return {"mode": "photo", "items": [], "rotation": 0}
    angles = np.array([np.arctan2(*(q[1] - q[0])[::-1]) for _, _, q in hits])
    rotation = (
        int(
            -round(np.arctan2(np.sin(angles).sum(), np.cos(angles).sum()) / (np.pi / 2))
        )
        % 4
    )
    if rotation:
        h, w = im.shape[:2]
        for _ in range(rotation):
            hits = [(n, k, np.column_stack([h - q[:, 1], q[:, 0]])) for n, k, q in hits]
            w, h = h, w
        im = np.ascontiguousarray(np.rot90(im, -rotation))
    h, w = im.shape[:2]
    uniform = [
        abs(q[0, 1] - q[1, 1]) < 0.009 * abs(q[1, 0] - q[0, 0]) for _, _, q in hits
    ]
    digital = mode == "digital" or (
        mode == "auto" and np.mean(uniform) > 0.68 and len(hits) >= 3
    )
    if digital:
        hits = grid(
            im,
            [
                (n, k, q)
                for n, k, q in hits
                if n >= 7
                or abs(q[0, 1] - q[1, 1]) < 0.045 * np.linalg.norm(q[0] - q[1])
            ],
        )
    # Recover heavily obscured artwork on a second scale if many copies
    # are still missing. A proposed hit must not duplicate another face.
    if not digital and len(hits) >= 6:
        estimates = [copies(im, q, k.split("_")[0]) for _, k, q in hits]
        if sum(estimates) < 50:
            for n, k, q in locate(im, 1700 if sum(estimates) < 30 else 2750):
                width = np.linalg.norm(q[0] - q[1])
                if any(
                    np.linalg.norm(r.mean(0) - q.mean(0)) < width * 0.55
                    for _, _, r in hits
                ):
                    continue
                if width < 0.65 * np.median(
                    [np.linalg.norm(r[0] - r[1]) for _, _, r in hits]
                ):
                    continue
                hits.append((n, k, q))
    if not hits:
        return {"mode": mode, "items": [], "rotation": rotation}
    size = np.median([np.linalg.norm(q[0] - q[1]) for _, _, q in hits])
    hits.sort(
        key=lambda hit: round(hit[2].mean(0)[1] / (size * 0.83)) * w + hit[2].mean(0)[0]
    )
    labels = [None] * len(hits)
    duplicates = repeated_tiles(im, hits) if digital else {}
    badges = [badge(im, q) for _, _, q in hits] if digital else []
    if (
        digital
        and not duplicates
        and sum(b[0] == "red" for b in badges) < len(hits) / 2
    ):
        labels = codes(im, hits)
    ranks = [] if sink.get() is not None else None
    tiles = [warp(im, q) for _, _, q in hits]
    matches = identify(tiles) if ranks is None else identify(tiles, diagnostics=ranks)
    result = []
    dice = [die(im, q) for _, _, q in hits] if not digital else []
    use_dice = sum(bool(x) for x in dice) >= 3
    if use_dice:
        dice = [qty or recover_die(im, q) for qty, (_, _, q) in zip(dice, hits)]
    cards = catalog()
    concealed = []
    for i, ((n, k, q), opts, label) in enumerate(zip(hits, matches, labels)):
        key = k or opts[0][0]
        code = key.split("_")[0]
        if label and n < 7:
            code = label
        if ranks is not None:
            emit("candidate_region", key=key, code=code, ranked=ranks[i],
                 quad=(q/[w,h]).tolist(), inliers=n, rotation=rotation,
                 gate="classified" if code in cards else "catalog_rejected",
                 confidence_gate="not_applied", shape=[h,w])
        if code not in cards:
            continue
        leader = cards[code]["kind"] == "Leader"
        if duplicates and i not in duplicates and not leader:
            continue
        if leader:
            count = 1
        elif duplicates:
            count = duplicates[i]
        elif digital:
            count = large_badge(im, q) or badges[i][1]
        elif use_dice and dice[i]:
            count = dice[i]
        else:
            count = copies(im, q, code, concealed)
            if use_dice and count == 1:
                count = vertical_stack(im, q)
                if count == 3 and max(im.shape[:2]) > 1750:
                    # Quantization can lose a repeated keypoint on narrow slivers.
                    count = max(count, vertical_stack(im, q, 1750))
        choices = list(
            dict.fromkeys(
                [code, key.split("_")[0]] + [s.split("_")[0] for s, _ in opts]
            )
        )
        review = (
            not digital
            or not count
            or (n < 6 and not label)
            or (label and label != code)
        )
        result.append(
            {
                "id": code,
                "key": key if key.split("_")[0] == code else cards[code]["key"],
                "qty": int(count or 1),
                "die": bool(use_dice and dice[i]),
                "review": bool(review),
                "matches": n,
                "choices": choices,
                "quad": np.round(q / [w, h], 5).tolist(),
                "excluded": False,
            }
        )
    if use_dice:
        # A stack may be located twice when the top and bottom have
        # different printings. Keep both boxes for reversible review.
        for a in result:
            if a["qty"] <= 1 or a["excluded"]:
                continue
            for b in result:
                if a is b or b["id"] != a["id"] or b["qty"] > a["qty"]:
                    continue
                center = np.mean(a["quad"], 0) * [w, h]
                other = np.mean(b["quad"], 0) * [w, h]
                width = np.linalg.norm((np.array(a["quad"][0]) - a["quad"][1]) * [w, h])
                if np.linalg.norm(center - other) < width * 1.6:
                    b.update(excluded=True, review=True, reason="Posible solapamiento")
    leaders = [c for c in result if cards[c["id"]]["kind"] == "Leader"]
    if len(leaders) > 1:

        def fit(leader):
            colors = set(cards[leader["id"]]["color"].split())
            return sum(
                bool(colors.intersection(cards[c["id"]]["color"].split()))
                for c in result
            )

        leaders.sort(key=fit, reverse=True)
        if fit(leaders[0]) > fit(leaders[1]) + 3:
            for c in leaders[1:]:
                c.update(excluded=True, review=True, reason="Líder adicional")
            leaders = leaders[:1]
    if len(leaders) == 1:
        colors = set(cards[leaders[0]["id"]]["color"].split())
        compatible = sum(
            bool(colors.intersection((cards[c["id"]]["color"] or "").split()))
            for c in result
        )
        if len(result) >= 5 and compatible < 0.55 * len(result):
            # A DON!! or a prize can depict an unrelated leader. Do not
            # discard the majority of the deck based on this single hit.
            leaders[0].update(
                excluded=True, review=True, reason="Líder incompatible con el mazo"
            )
            return {
                "mode": "digital" if digital else "photo",
                "rotation": rotation,
                "items": result,
            }
        if concealed and len(result) >= 6 and not use_dice:
            from strips import recover_left

            for tile, matrix, code in concealed:
                for c in recover_left(tile, matrix, tuple(sorted(colors)), w, h):
                    if not any(item["id"] == c["id"] for item in result):
                        result.append(c)
        for item in result:
            # Keep possible prizes visible and reversible; never fill to 50.
            color = cards[item["id"]]["color"] or ""
            if color and not colors.intersection(color.split()):
                item.update(
                    excluded=True, review=True, reason="Color distinto al líder"
                )
        if not digital and not use_dice:
            from strips import recover_columns

            result = recover_columns(im, result, tuple(sorted(colors)))
    return {
        "mode": "digital" if digital else "photo",
        "rotation": rotation,
        "items": result,
    }


def recover_repeated_stack(previous, current):
    # One view can lose the front card entirely. Require a second physical
    # detection of this same stack and the same print at the same location.
    if not all(sum(c["die"] for c in r["items"]) >= 3 for r in (previous, current)):
        return
    if previous["rotation"] != current["rotation"]:
        return
    for item in current["items"]:
        if item["excluded"] or item["qty"] != 1 or item["die"]:
            continue
        seen = [c for c in previous["items"] if c["id"] == item["id"]]
        counted = [
            c for c in seen if not c["excluded"] and c["qty"] >= 3 and c["matches"] >= 6
        ]
        if len(counted) != 1:
            continue
        if any(
            c.get("reason") == "Posible solapamiento"
            and np.linalg.norm(np.mean(c["quad"], 0) - np.mean(item["quad"], 0)) < 0.025
            for c in seen
        ):
            item.update(
                qty=counted[0]["qty"], review=True, reason="Pila en la imagen original"
            )


def _scan_with_refinement(im, mode="auto"):
    result = _analyze(im, mode)
    if max(im.shape[:2]) > 1350:
        from refine import refine

        refine(im, result)
        if result["mode"] == "photo":
            from repeated import recover_visible_copies

            frame = np.ascontiguousarray(np.rot90(im, -result["rotation"]))
            existing = result["items"]
            if len(existing) >= 8:
                recover_visible_copies(frame, existing, catalog())
            verify_horizontal_counts(im, result, catalog())
            from right_stacks import check_right_stacks

            if len(existing) >= 6:
                check_right_stacks(im, result, catalog())
        return result
    if len(result["items"]) < 5:
        return result
    if result["mode"] == "photo" and max(im.shape[:2]) >= 1150:
        from right_stacks import check_right_stacks

        check_right_stacks(im, result, catalog())

    def support(r):
        active = [c for c in r["items"] if not c["excluded"]]
        ids = {c["id"] for c in active}
        nleaders = sum(catalog()[code]["kind"] == "Leader" for code in ids)
        return len(ids), nleaders == 1

    active = [c for c in result["items"] if not c["excluded"]]
    # Crossed cards can look like several copies despite a plausible total.
    h, w = np.rot90(im, -result["rotation"]).shape[:2]
    fanned = result["mode"] == "photo" and any(
        c["qty"] > 1
        and abs(c["quad"][1][1] - c["quad"][0][1])
        > 0.42 * w / h * abs(c["quad"][1][0] - c["quad"][0][0])
        for c in active
    )
    if not fanned and sum(c["qty"] for c in active) == 51 and support(result)[1]:
        return result
    factor = 1.25 if fanned else 1.6
    bigger = cv.resize(im, None, fx=factor, fy=factor, interpolation=cv.INTER_CUBIC)
    alternate = _analyze(bigger, mode)
    # A strong isolated leader can disappear when resampling. Transfer
    # its coordinates only when both readings have the same orientation.
    if (
        fanned
        and result["rotation"] == alternate["rotation"]
        and support(result)[1]
        and not support(alternate)[1]
    ):
        lead = next(c for c in active if catalog()[c["id"]]["kind"] == "Leader")
        if lead["matches"] >= 8 and not any(
            not c["excluded"] and catalog()[c["id"]]["kind"] == "Leader"
            for c in alternate["items"]
        ):
            alternate["items"].append(
                dict(lead, review=True, reason="Líder a escala original")
            )

    def stronger_evidence(a, b):
        # With heavy compression the same faces can be recovered with
        # far more geometric inliers after interpolation. Prefer that
        # reading only on a substantial gain, never by closeness to 50.
        def inliers(r):
            return sum(c["matches"] for c in r["items"] if not c["excluded"])

        return (
            max(im.shape[:2]) < 1200
            and a["mode"] == b["mode"]
            and a["rotation"] == b["rotation"]
            and inliers(a) > 1.45 * inliers(b)
        )

    a, b = support(alternate), support(result)
    if a[1] >= b[1] and (
        a[0] > b[0] or (a[0] == b[0] and stronger_evidence(alternate, result))
    ):
        recover_repeated_stack(result, alternate)
        result = alternate
        if result["mode"] == "photo" and max(im.shape[:2]) >= 1150:
            from right_stacks import check_right_stacks

            check_right_stacks(im, result, catalog())
    if sum(c["qty"] for c in result["items"] if not c["excluded"]) < 50:
        frame = np.ascontiguousarray(np.rot90(im, -result["rotation"]))
        if result["mode"] == "photo":
            from glare import recover_ends, recover_gaps

            recover_gaps(frame, result["items"])
            if max(im.shape[:2]) < 1200 and not fanned:
                recover_ends(frame, result["items"])
        elif max(im.shape[:2]) < 1200:
            recover_sheet(frame, result["items"])
    return result



def analyze(im, mode="auto"):
    result = finish_scan(im, _scan_with_refinement(im, mode))
    if sink.get() is not None:
        for item in result["items"]:
            emit("final", **{k: item.get(k) for k in
                             ("id","qty","quad","excluded","matches","reason","regionalScore")})
    return result


def finish_scan(im, result):
    """Run the same final checks for the scanner and paired offline evaluation."""
    if result["mode"] == "photo" and len(result["items"]) >= 8:
        from print_runs import check_print_runs
        from regional import recover

        frame = np.rot90(im, -result["rotation"])
        recover(frame, result["items"], catalog(), copies)
        check_print_runs(im, result, catalog())
    from quantity_integration_v2 import apply

    result = apply_copy_limits(apply(im, result, catalog))
    if os.getenv("DECKLENS_DIGITAL_QUANTITY_V7") in {"shadow", "candidate"}:
        from digital_quantity_v7 import apply as apply_digital_quantity_v7

        result = apply_digital_quantity_v7(im, result, catalog())
    if os.getenv("DECKLENS_DIGITAL_QUANTITY_V8") in {"shadow","candidate"}:
        from digital_quantity_v8 import apply as apply_digital_quantity_v8

        result = apply_digital_quantity_v8(im, result, catalog())
    if os.getenv("DECKLENS_DIGITAL_PROMO_V8") == "shadow":
        from digital_promo_v8 import infer as infer_digital_promo
        from digital_quantity_v8 import inspect as inspect_digital_quantity

        try:
            result["digitalPromoV8"] = infer_digital_promo(
                im, result, catalog(), _analyze, inspect_digital_quantity
            )
        except (ValueError, TypeError, cv.error) as error:
            result["digitalPromoV8"] = {
                "state": "invalid_input", "error": type(error).__name__, "proposed_counts": {}
            }
    if os.getenv("DECKLENS_PHYSICAL_V4") == "shadow":
        from physical_count_v4 import apply_physical

        result = apply_physical(im, result, catalog(), mode="shadow")
    if os.getenv("DECKLENS_DIGITAL_MULTIPLIER_V4") == "shadow":
        from digital_multiplier_v4 import apply as apply_digital_multiplier

        result = apply_digital_multiplier(im, result, catalog)
    if os.getenv("DECKLENS_DIGITAL_GRID_V6") == "shadow":
        from digital_grid_v6 import apply_shadow

        result = apply_shadow(im, result, catalog)
    if os.getenv("DECKLENS_QUAD_V3") == "shadow" and result["mode"] == "photo":
        from quad_verify import verify
        from time import perf_counter

        started = perf_counter()
        frame = np.ascontiguousarray(np.rot90(im, -result["rotation"]))
        try:
            result["quadV3"] = verify(frame, result["items"], catalog(), identify, warp,
                                      ocr=os.getenv("DECKLENS_QUAD_V3_OCR") == "1")
        except (ValueError, ArithmeticError, cv.error) as error:
            result["quadV3"] = {"diagnostic_error":type(error).__name__}
        result["quadV3Meta"] = {"duration_seconds":perf_counter()-started,
                                "coordinate_system":"normalized_rotated",
                                "source_size":[im.shape[1],im.shape[0]],
                                "frame_size":[frame.shape[1],frame.shape[0]],
                                "clockwise_quarter_turns":int(result["rotation"])}
    if result["mode"] == "photo" and (
        os.getenv("DECKLENS_PHYSICAL_V9") in {"shadow","candidate"}
        or os.getenv("DECKLENS_ROLE_V9") in {"shadow","candidate"}
        or os.getenv("DECKLENS_LOCAL_OMISSION_V9") in {"shadow","candidate"}
    ):
        from geometry import library, extract
        from physical_candidate_v9 import run as physical_candidate_v9

        result = physical_candidate_v9(im, result, catalog(), CARDS, copies, library, extract)
    return result
