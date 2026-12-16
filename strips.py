"""Match exposed strips of cards that have no visible face."""

from functools import lru_cache
from itertools import pairwise

import cv2 as cv
import numpy as np

from vision import CARDS, catalog, library, unit


@lru_cache(maxsize=3)
def stripes(colors, direction="left"):
    keys = [
        str(k)
        for k in library()[1]
        if set(catalog()[k.split("_")[0]]["color"].split()) & set(colors)
        and catalog()[k.split("_")[0]]["kind"] != "Leader"
    ]
    opts = (cv.imread(str(CARDS / f"{k}.jpg")) for k in keys)
    if direction == "top":
        return keys, describe(np.float32([top(r) for r in opts]))
    strips = np.float32(
        [cv.resize(im[:270, :47], (8, 45), interpolation=cv.INTER_AREA) for im in opts]
    )
    return keys, describe(strips)


def describe(strips):
    # Local spatial colours under differences in lighting and white balance.
    v = strips.astype("f")
    v -= v.mean((1, 2), keepdims=True)
    return unit(v.reshape(len(v), -1))


def recover_left(tile, matrix, colors, width, height):
    keys, v = stripes(colors)
    # score the first 47 px.
    coords = []
    patches = []
    for h in [257, 270, 283]:
        for y in range(40, 81, 5):
            for x in range(4, 232, 3):
                patches.append(
                    cv.resize(
                        tile[y : y + h, x : x + 47],
                        (8, 45),
                        interpolation=cv.INTER_AREA,
                    )
                )
                coords.append((x, y, h))
    matches = describe(np.float32(patches)) @ v.T
    results = []
    annotations = []
    for i in np.argsort(-matches.max(1)):
        x, y, h = coords[i]
        if any(abs(x - a) < 31 for a, b in results):
            continue
        row = matches[i]
        j = np.argmax(row)
        if row[j] < 0.67:
            break
        results.append((x, y))
        annotations.append((keys[j], row[j], x, y))
    for k in dict.fromkeys(t[0] for t in annotations):
        group = [t for t in annotations if t[0] == k]
        if len(group) < 2 or max(t[1] for t in group) < 0.74:
            continue
        xs = sorted(t[2] for t in group)
        if xs[-1] < 163 or min(np.diff(xs)) < 38 or max(np.diff(xs)) > 90:
            continue
        _, _, x, y = max(group, key=lambda t: t[2])
        corners = np.float32([[[x, y], [x + 210, y], [x + 210, y + 294], [x, y + 294]]])
        quad = cv.perspectiveTransform(corners, np.linalg.inv(matrix))[0]
        code = k.split("_")[0]
        yield {
            "id": code,
            "key": k,
            "qty": len(group),
            "review": True,
            "die": False,
            "choices": [code],
            "matches": 0,
            "reason": "Parcialmente tapada",
            "quad": np.round(quad / [width, height], 5).tolist(),
            "excluded": False,
        }


@lru_cache(maxsize=3)
def icons(colors):
    """Median cost icon by number. Only its position is used."""
    from collections import defaultdict

    samples = defaultdict(list)
    for c in catalog().values():
        if c["kind"] == "Leader" or c["color"] not in colors or not c["cost"]:
            continue
        k = int(c["cost"])
        if len(samples[k]) >= 50:
            continue
        path = CARDS / (c["key"] + ".jpg")
        if not path.exists():
            continue
        art = cv.imread(str(path), 0)
        if art is not None:
            samples[k].append(art[4:30, 4:30])
    return [
        cv.resize(
            np.median(v, 0).astype("uint8"), (16, 16), interpolation=cv.INTER_AREA
        )
        for v in samples.values()
    ]


def columns(im, anchors, colors):
    g = cv.cvtColor(im, cv.COLOR_BGR2GRAY)
    best = None
    for template in icons(colors):
        m = cv.matchTemplate(g, template, cv.TM_CCOEFF_NORMED)
        best = m if best is None else np.maximum(best, m)
    if best is None:
        return []
    # An icon on a neighbouring illustration can beat a partially visible
    # cost by a few pixels. Keep the strongest response across the column.
    peak = cv.dilate(best, np.ones((25, 63), "uint8"))
    ys, xs = np.where((best == peak) & (best > 0.53))
    if len(xs) > 1200:
        return []
    # Assign corners to the nearest visible card at the same slant.
    groups = []
    for a in sorted(anchors, key=lambda a: a[0]):
        if not groups or a[0] - groups[-1][-1][0] > 58:
            groups.append([])
        groups[-1].append(a)
    # Fully covered columns sometimes have no SIFT anchor. Search halfway
    # between parallel neighbours only for a single missing column. As for
    # real anchors, at least five aligned cost icons must be visible.
    if len(groups) >= 3:
        mid = g.shape[0] / 3
        axes = [
            np.median(
                [(u + slope * (mid - v), slope) for u, v, slope, _ in col], axis=0
            )
            for col in groups
        ]
        for (a, sa), (b, sb) in pairwise(axes):
            if 290 < b - a < 425 and abs(sa - sb) < 0.35:
                groups.append([((a + b) / 2, mid, (sa + sb) / 2, None)])
    out = [[] for _ in groups]
    for x, y in zip(xs - 2, ys - 2):
        if x < 12 or y < 6 or x + 145 >= g.shape[1] or y + 32 >= g.shape[0]:
            continue
        d, i = min(
            (abs(x - u - (y - v) * slope) + abs(y - v) * 0.05, i)
            for i, col in enumerate(groups)
            for u, v, slope, _ in col
        )
        if d < 47:
            out[i].append((int(x), int(y)))
    columns = []
    for points, col in zip(out, groups):
        segment = []
        for i, (x, y) in enumerate(points):
            if segment and i + 1 < len(points):
                # Discard isolated off-axis peaks flanked by aligned corners.
                u, v = segment[-1]
                a, b = points[i + 1]
                if b - v < 74 and abs(a - u) < 14 and min(abs(u - x), abs(a - x)) > 20:
                    continue
            if segment and y - segment[-1][1] < 13:
                continue
            if segment and (y - segment[-1][1] > 73 or abs(x - segment[-1][0]) > 27):
                if len(segment) >= 5:
                    columns.append((segment, col))
                segment = []
            segment.append((x, y))
        if len(segment) >= 5:
            columns.append((segment, col))
    return columns


def edge_groups(im, points):
    """Group consecutive repeating headers. Check glare-obscured symbols by art."""
    groups = []
    for x, y in points:
        if not groups:
            groups.append([(x, y)])
            continue
        u, v = groups[-1][-1]
        prev = im[v : v + 17, u : u + 119]
        if y - v >= 40 and len(groups[-1]) >= 2:
            search = im[v + 14 : y + 5, u - 12 : u + 132]
            _, score, _, (a, b) = cv.minMaxLoc(
                cv.matchTemplate(search, prev, cv.TM_CCOEFF_NORMED)
            )
            # Require visible pixels at the candidate, including the case
            # where the cost is obscured by a bright specular highlight.
            extra = search[b : b + 17, a : a + 119]
            glare = (extra.min(axis=2) > 225).mean()
            if score > 0.58 or (score > 0.40 and glare > 0.14):
                groups[-1].append((u - 12 + a, v + 14 + b))
        search = im[y - 5 : y + 22, x - 5 : x + 124]
        score = cv.minMaxLoc(cv.matchTemplate(search, prev, cv.TM_CCOEFF_NORMED))[1]
        if score < 0.54 or len(groups[-1]) >= 4 or y - v > 62:
            groups.append([])
        groups[-1].append((x, y))
    return groups


def short_header(im, group, keys, rank):
    # In a tight fan, neighbouring sleeves can occupy the bottom third
    # of the strip. Recompare only the visible band of close candidates.
    sample = [cv.imread(str(CARDS / f"{keys[i]}.jpg")) for i in rank]

    def band(a):
        return cv.resize(a[:24], (36, 6), interpolation=cv.INTER_AREA)

    vec = describe(np.float32([band(r) for r in sample]))
    x, y = group[0]
    u, v = group[-1]
    skew = np.clip((u - x) / max(1, v - y), -0.25, 0.25)
    votes = []
    for x, y in group:
        probes = []
        for width in range(108, 139, 4):
            k = width / 210
            for slope in (-0.03, 0, 0.03, 0.06, 0.09):
                for dy in range(-4, 5, 2):
                    for dx in range(-4, 5, 2):
                        m = np.float32([[k, skew * k, x + dx], [slope * k, k, y + dy]])
                        crop = cv.warpAffine(
                            im,
                            m,
                            (210, 24),
                            flags=cv.INTER_LINEAR + cv.WARP_INVERSE_MAP,
                        )
                        probes.append(band(crop))
        votes.append((describe(np.float32(probes)) @ vec.T).max(0))
    scores = np.median(votes, axis=0)
    best = np.argmax(scores)
    if scores[best] > 0.68 and scores[best] - scores[0] > 0.035:
        return rank[best]
    return rank[0]


def same_face(im, point, anchors, candidates):
    """Verify an uncertain lone header against visible faces in other columns."""
    x, y = point
    if y + 95 > len(im):
        return None
    art = im[y + 4 : y + 95, x + 9 : x + 117]
    for u, v, _, other in anchors:
        u, v = round(u), round(v)
        if abs(x - u) < 90 or other["key"] not in candidates or min(u, v) < 10:
            continue
        roi = im[v - 10 : v + 122, u - 9 : u + 150]
        if roi.shape[:2] != (132, 159):
            continue
        for width in (103, 108, 113):
            probe = cv.resize(art, (width, round(len(art) * width / 108)))
            score = cv.minMaxLoc(cv.matchTemplate(roi, probe, cv.TM_CCOEFF_NORMED))[1]
            if score > 0.48:
                return dict(other, matches=0)
    return None


def from_header(im, group, colors, anchors):
    keys, vec = stripes(colors, "top")
    votes = []
    for x, y in group:
        probes = []
        for width in [117, 121, 125, 129, 133, 137]:
            for slope in [-0.03, 0, 0.03, 0.06]:
                for dy in [-3, -1, 1, 3]:
                    for dx in [-3, -1, 1, 3]:
                        # Inverse mapping in a small range around the cost corner.
                        m = np.float32(
                            [
                                [width / 210, 0, x + dx],
                                [slope * width / 210, width / 210, y + dy],
                            ]
                        )
                        crop = cv.warpAffine(
                            im,
                            m,
                            (210, 34),
                            flags=cv.INTER_LINEAR + cv.WARP_INVERSE_MAP,
                        )
                        probes.append(top(crop))
        votes.append((describe(np.float32(probes)) @ vec.T).max(0))
    votes = np.array(votes)
    scores = np.median(votes, axis=0) + 0.10 * np.mean(
        votes >= votes.max(1, keepdims=True) - 0.015, axis=0
    )
    rank = np.argsort(-scores)
    if len(group) == 1 and scores[rank[0]] < 0.78:
        return same_face(
            im, group[0], anchors, {keys[i] for i in rank[:12] if scores[i] > 0.55}
        )
    if scores[rank[0]] < 0.57:
        return None
    if (
        len(group) >= 3
        and scores[rank[0]] - scores[rank[1]] < 0.035
        and scores[rank[0]] < 0.75
    ):
        best = short_header(im, group, keys, rank[:12])
        rank = np.r_[best, rank[rank != best]]
    key = keys[rank[0]]
    choices = list(dict.fromkeys(keys[j].split("_")[0] for j in rank[:12]))[:6]
    return {
        "id": choices[0],
        "choices": choices,
        "key": key,
        "matches": 0,
        "die": False,
        "excluded": False,
    }


def top(im):
    return cv.resize(im[:34, :], (36, 6), interpolation=cv.INTER_AREA)


def recover_columns(im, result, colors):
    active = [
        c
        for c in result
        if not c["excluded"] and catalog()[c["id"]]["kind"] != "Leader"
    ]
    if len(active) < 6 or sum(c["qty"] for c in active) > len(active) * 1.7:
        return result
    width = np.median([c["quad"][1][0] - c["quad"][0][0] for c in active])
    if not 0.05 < width < 0.25:
        return result
    w = round(130 / width / 20) * 20
    h = round(w * len(im) / im.shape[1])
    if h > 2700 or h < 200:
        return result
    anchors = []
    for c in active:
        q = np.array(c["quad"]) * [w, h]
        side = q[3] - q[0]
        if abs(q[0, 1] - q[1, 1]) < 12 and side[1] > 99:
            anchors.append((*q[0], float(side[0] / side[1]), c))
    if len(anchors) < 6:
        return result
    tile = cv.resize(im, (w, h), interpolation=cv.INTER_AREA)
    lines = columns(tile, anchors, colors)
    if len(lines) < 3 or sum(len(a) for a, b in lines) < 22:
        return result
    recovered = []
    matched = set()
    for points, col in lines:
        for group in edge_groups(tile, points):
            known = [
                c
                for u, v, _, c in col
                if c is not None and min(np.hypot(u - x, v - y) for x, y in group) < 11
            ]
            if known:
                entry = known[0].copy()
                matched.update(id(c) for c in known if c["id"] == entry["id"])
            else:
                entry = from_header(tile, group, colors, anchors)
                if entry is None:
                    continue
            x, y = group[-1]
            q = np.float32([[x, y], [x + 130, y], [x + 130, y + 182], [x, y + 182]])
            entry.update(
                qty=len(group),
                review=True,
                quad=np.round(q / [w, h], 5).tolist(),
                reason="Pila vertical",
            )
            recovered.append(entry)
    if len(matched) < len(active) * 0.65:
        return result
    return [c for c in result if id(c) not in matched] + recovered
