import os
import re
import subprocess
from functools import lru_cache
from pathlib import Path
from itertools import combinations

import cv2 as cv
import numpy as np

import art_match
import missing_front as mf
import pile_reader
import stack_geometry as sg
import vision
import tilted_rows

CARD = np.float32([[0, 0], [210, 0], [210, 294], [0, 294]])
SLOT = CARD + np.float32([100, 0])


def normalized(text):
    return re.sub("[^a-z0-9]", "", text.lower())


def read_title(gray):
    enlarged = cv.resize(255 - gray, None, fx=4, fy=4, interpolation=cv.INTER_CUBIC)
    try:
        text = subprocess.check_output(
            ["tesseract", "stdin", "stdout", "--psm", "11"],
            input=cv.imencode(".png", enlarged)[1].tobytes(),
            stderr=subprocess.DEVNULL,
            timeout=2,
            env={**os.environ, "OMP_THREAD_LIMIT": "1"},
        ).decode(errors="ignore")
    except (OSError, subprocess.SubprocessError):
        return set()
    return {
        normalized(line) for line in text.splitlines() if len(normalized(line)) >= 4
    }


def row_for(code, key, qty, q, dims, reason):
    return dict(
        id=code,
        key=key,
        qty=qty,
        quad=np.round(q / dims, 5).tolist(),
        die=False,
        excluded=False,
        choices=[code],
        review=True,
        matches=0,
        reason=reason,
    )


def leader_by_name(titles, active, cards):
    eligible = [
        code
        for code, card in cards.items()
        if card["kind"] == "Leader"
        and normalized(card["name"].split(" - ")[0]) in titles
        and all(
            set(card["color"].split()).intersection(cards[r["id"]]["color"].split())
            for r in active
        )
    ]
    if len(eligible) == 1:
        return eligible[0]


@lru_cache(maxsize=1)
def title_bands():
    with np.load(
        Path(__file__).with_name("title_bands.npz"), allow_pickle=False
    ) as data:
        return {
            key: (data[key][:1920].reshape(15, 128), data[key][1920:].reshape(20, 20))
            for key in data.files
        }


def regional_match(gray, colors, cards):
    hits = set()
    for key, (title, cost) in title_bands().items():
        code = key.split("_")[0]
        if not colors.intersection(cards.get(code, {}).get("color", "").split()):
            continue
        if (
            cv.matchTemplate(gray[245:278, 32:176], title, cv.TM_CCOEFF_NORMED).max()
            > 0.65
            and cv.matchTemplate(gray[:38, 1:37], cost, cv.TM_CCOEFF_NORMED).max() > 0.8
        ):
            hits.add(code)
    if len(hits) == 1:
        return hits.pop()


def fan_peaks(tile, y, h):
    x = 196 if y == 35 else 197
    patch = tile[y : y + h, x : x + 27]
    if patch.std() < 8:
        return []
    scores = cv.matchTemplate(
        tile[y - 27 : y + h + 28, : x + 27], patch, cv.TM_CCOEFF_NORMED
    ).max(0)[::-1]
    return [
        i
        for i in range(20, 178)
        if scores[i] >= 0.50 and np.argmax(scores[i - 11 : i + 12]) == 11
    ]


def tilted_four(tile):
    upper = fan_peaks(tile, 35, 42)
    lower = fan_peaks(tile, 220, 82)
    if not (3 <= len(upper) <= 6 and 3 <= len(lower) <= 6):
        return False
    for top in combinations(upper, 3):
        for bottom in combinations(lower, 3):
            gaps = np.diff([[0, *top], [0, *bottom]], axis=1)
            shift = np.subtract(top, bottom)
            if (
                gaps.min() >= 0.55 * gaps.max()
                and np.ptp(shift) <= 12
                and max(abs(shift)) <= 32
            ):
                return True
    return False


def occupied_left(q, boxes):
    local = cv.perspectiveTransform(
        np.float32(boxes), cv.getPerspectiveTransform(q, sg.PLANE)
    )
    return any(
        b[:, 0].mean() < 170
        and 155 < b[:, 0].max() < 204
        and abs(b[:, 1].mean() - 180) < 75
        for b in local
    )


def swap_counts(image, rows, cards, boxes):
    increase = []
    decrease = []
    for row, q, p in sg.layout(image, rows, cards):
        if row.get("rawQty") or row.get("priorQty"):
            continue
        if row["qty"] == 1 and tilted_four(p[-1]) and not occupied_left(q, boxes):
            increase.append(row)
        if (
            row["qty"] == 4
            and occupied_left(q, boxes)
            and not sg.peaks(p)
            and not pile_reader.repeated_right(p[-1])
        ):
            decrease.append(row)
    if len(increase) == len(decrease) == 1:
        for row, qty in ((increase[0], 4), (decrease[0], 1)):
            row.update(
                qty=qty,
                priorQty=row["qty"],
                reason="Abanico y espacio entre cartas",
                review=True,
            )


def faces(im, boxes):
    w = np.median([np.linalg.norm(q[1] - q[0]) for q in boxes])
    h = np.median([np.linalg.norm(q[3] - q[0]) for q in boxes])
    g = cv.cvtColor(im, cv.COLOR_BGR2GRAY)
    out = []
    for v in [None, 35, 55, 80, 115, 155, 190, 220]:
        a = (
            cv.Canny(cv.GaussianBlur(g, (5, 5), 1), 25, 90)
            if v is None
            else cv.threshold(g, v, 255, cv.THRESH_BINARY)[1]
        )
        for c in cv.findContours(a, cv.RETR_LIST, cv.CHAIN_APPROX_SIMPLE)[0]:
            if cv.contourArea(c) < 0.45 * w * h:
                continue
            p = cv.approxPolyDP(c, 0.03 * cv.arcLength(c, 1), True)
            if len(p) != 4 or not cv.isContourConvex(p):
                continue
            q = mf.ordered(p)
            if (
                not 0.67 * w < np.linalg.norm(q[1] - q[0]) < 1.38 * w
                or not 0.72 * h < np.linalg.norm(q[3] - q[0]) < 1.32 * h
            ):
                continue
            if any(mf.overlap(q, b) > 0.25 for b in boxes) or any(
                np.abs(q - b).mean() < 5 for b in out
            ):
                continue
            out.append(q)
            if len(out) == 5:
                return out
    return out


def find_leader(frame, active, cards, quads):
    dims = np.float32(frame.shape[1::-1])
    for q in quads:
        tile = vision.warp(frame, q)
        best, second = vision.identify([tile])[0][:2]
        key, score = best
        code = key.split("_")[0]
        if (
            score > 0.68
            and score - second[1] > 0.10
            and cards.get(code, {}).get("kind") == "Leader"
        ):
            colors = set(cards[code]["color"].split())
            outliers = [
                r
                for r in active
                if not colors.intersection(cards[r["id"]]["color"].split())
            ]
            if len(outliers) > 0.25 * len(active) or any(
                np.mean(r["quad"], axis=0)[1] >= (q / dims)[:, 1].min()
                for r in outliers
            ):
                continue
            for r in outliers:
                r.update(excluded=True, review=True, reason="Color distinto al líder")
            return row_for(
                code, key, 1, q, dims, "Líder localizado por contorno e ilustración"
            )
        gray = cv.cvtColor(tile, cv.COLOR_BGR2GRAY)
        code = leader_by_name(read_title(gray[220:]), active, cards)
        if code and sum(r["qty"] for r in active) == 50:
            ref = cv.imread(str(vision.CARDS / (cards[code]["key"] + ".jpg")), 0)
            if (
                ref is not None
                and cv.matchTemplate(
                    gray[240:283], ref[251:274, 46:164], cv.TM_CCOEFF_NORMED
                ).max()
                > 0.72
            ):
                return row_for(
                    code,
                    cards[code]["key"],
                    1,
                    q,
                    dims,
                    "Nombre impreso del líder y colores",
                )


def aligned_title(frame, gray, q, colors, cards):
    matrix = cv.getPerspectiveTransform(q, SLOT)
    tile = cv.warpPerspective(gray, matrix, (410, 350))
    titles = read_title(tile[236:293])
    allowed = {
        code
        for code, card in cards.items()
        if card["kind"] != "Leader"
        and colors.intersection(card["color"].split())
        and normalized(card["name"].split(" (")[0]) in titles
    }
    visual = not allowed
    if visual:
        probes = [
            vision.warp(frame, q + dx * (q[1] - q[0]) + dy * (q[3] - q[0]))
            for dx in (-0.2, -0.1, 0, 0.1, 0.2)
            for dy in (-0.05, 0.05)
        ]
        for choices in vision.identify(probes):
            for key, score in choices:
                code = key.split("_")[0]
                if (
                    score >= 0.48
                    and code in cards
                    and cards[code]["kind"] != "Leader"
                    and colors.intersection(cards[code]["color"].split())
                ):
                    allowed.add(code)
    matches = {}
    for code in sorted(allowed):
        for file in sorted(vision.CARDS.glob(code + "*.jpg")):
            ref = cv.imread(str(file), 0)
            if ref is None:
                continue
            score = cv.matchTemplate(
                tile[232:310], ref[252:273, 42:168], cv.TM_CCOEFF_NORMED
            )
            _, value, _, (x, y) = cv.minMaxLoc(score)
            if value < 0.52 and (len(allowed) != 1 or value < 0.34):
                continue
            local = CARD + np.float32([x - 42, y - 20])
            feat = art_match.features(tile, local, ref)
            quality = float(feat.mean())
            if quality > matches.get(code, (0,))[0]:
                matches[code] = (quality, file.stem, local)
    ranked = sorted(matches.values(), key=lambda m: -m[0])
    if not ranked:
        return
    quality, key, local = ranked[0]
    if visual and quality < 0.59:
        return
    if quality < (0.35 if len(allowed) == 1 else 0.46) or (
        len(ranked) > 1 and quality - ranked[1][0] < 0.04
    ):
        return
    code = key.split("_")[0]
    qty = vision.copies(cv.cvtColor(tile, cv.COLOR_GRAY2BGR), local, code)
    if len(allowed) == 1 and quality < 0.45:
        shifted = [local + np.float32([dx, 0]) for dx in (-14, -10, -6, 0, 6, 10, 14)]
        votes = [
            vision.copies(
                frame,
                cv.perspectiveTransform(np.float32([probe]), np.linalg.inv(matrix))[0],
                code,
            )
            for probe in shifted
        ]
        if votes.count(4) < 3:
            return
        qty = 4
    target = cv.perspectiveTransform(np.float32([local]), np.linalg.inv(matrix))[0]
    return key, target, qty


def recover(frame, rows, cards):
    active = [r for r in rows if not r.get("excluded")]
    if (
        len(rows) > 50
        or not 10 <= len(active) <= 28
        or any(r.get("die") or r.get("quad") is None for r in active)
    ):
        return
    dims = np.float32(frame.shape[1::-1])
    boxes = mf.layout(active, frame.shape)
    if len(boxes) != len(active):
        return
    leaders = [r for r in active if cards[r["id"]]["kind"] == "Leader"]
    total = sum(r["qty"] for r in active) - len(leaders)
    seeds = boxes
    if len(leaders) == 1 and total in (50, 51):
        colors = set(cards[leaders[0]["id"]]["color"].split())
        if total == 51:
            prize_group(frame, rows, cards, boxes, colors)
            return
        replacements = displaced_cards(frame, active, cards, boxes, colors)
        if replacements:
            rows.extend(replacements)
            return
        swap_counts(frame, rows, cards, boxes)
        return
    if not leaders:
        leader = find_leader(frame, active, cards, faces(frame, boxes))
        if not leader:
            return
        rows.append(leader)
        leaders = [leader]
        boxes = mf.layout(rows, frame.shape)
        total = sum(r["qty"] for r in active if not r["excluded"])
    if len(leaders) != 1 or not 38 <= total < 50:
        return
    colors = set(cards[leaders[0]["id"]]["color"].split())
    for key, qty, q, matches in tilted_rows.recover(
        frame, rows, cards, boxes, colors, total
    ):
        item = row_for(
            key.split("_")[0], key, qty, q, dims, "Extremo de fila en perspectiva"
        )
        item["matches"] = matches
        rows.append(item)
        boxes.append(q)
    total = sum(r["qty"] for r in rows if not r.get("excluded")) - 1
    if total == 50:
        return
    seen = {r["id"] for r in rows}
    gray = cv.cvtColor(frame, cv.COLOR_BGR2GRAY)
    for q in faces(frame, boxes):
        code = regional_match(vision.warp(gray, q), colors, cards)
        if not code or code in seen:
            continue
        profile = sg.profiles(gray, q)
        if profile is None:
            continue
        step = sg.spacing_for(sg.layout(frame, rows, cards))
        if step is None:
            continue
        data = pile_reader.features(profile[-1], step)
        if data is None:
            continue
        qty, confidence = pile_reader.predict(data)
        if (
            qty != 4
            or confidence < 0.90
            or total + qty > 50
            or vision.copies(frame, q, code) != qty
        ):
            continue
        rows.append(
            row_for(code, cards[code]["key"], qty, q, dims, "Nombre japonés y coste")
        )
        boxes.append(q)
        seen.add(code)
        total += qty
    if total == 50:
        return
    for _, q in mf.seed_slots(frame, seeds, 3):
        if any(mf.overlap(q, b) > 0.5 for b in boxes):
            continue
        hit = aligned_title(frame, gray, q, colors, cards)
        if not hit:
            continue
        key, target, qty = hit
        code = key.split("_")[0]
        if (
            code in seen
            or not 1 <= qty <= 4
            or total + qty > 50
            or np.min(target / dims) < -0.03
            or np.max(target / dims) > 1.03
            or any(mf.overlap(target, b) > 0.25 for b in boxes)
        ):
            continue
        rows.append(
            row_for(code, key, qty, target, dims, "Nombre e ilustración en hueco")
        )
        boxes.append(target)
        seen.add(code)
        total += qty
        if total == 50:
            return


def displaced_cards(frame, active, cards, boxes, colors):
    edges = np.float32([q[1] - q[0] for q in boxes])
    angles = np.arctan2(edges[:, 1], edges[:, 0])
    offset = abs(angles - np.median(angles))
    if np.median(offset) > 0.05:
        return False
    tilted = [
        r
        for r, a in zip(active, offset)
        if a > 0.15 and r["qty"] == 1 and cards[r["id"]]["kind"] != "Leader"
    ]
    collisions = [
        r
        for r, q in zip(active, boxes)
        if cards[r["id"]]["kind"] != "Leader"
        and r.get("matches", 0) <= 5
        and any(
            mf.overlap(q, other) > 0.3 and better.get("matches", 0) >= 12
            for better, other in zip(active, boxes)
        )
    ]
    if len(tilted) != 1 or len(collisions) != 1 or tilted[0] is collisions[0]:
        return False
    dims = np.float32(frame.shape[1::-1])
    gray = cv.cvtColor(frame, cv.COLOR_BGR2GRAY)
    proposals = []
    keep = [q for r, q in zip(active, boxes) if r not in collisions]
    for _, q in mf.seed_slots(frame, boxes, 3):
        hit = aligned_title(frame, gray, q, colors, cards)
        if not hit:
            continue
        key, target, qty = hit
        code = key.split("_")[0]
        if (
            code in {r["id"] for r in active + proposals}
            or not 1 <= qty <= 4
            or any(mf.overlap(target, old) > 0.25 for old in keep)
        ):
            continue
        proposals.append(
            row_for(code, key, qty, target, dims, "Nombre e ilustración en hueco")
        )
        keep.append(target)
    if len(proposals) < 2 or sum(r["qty"] for r in proposals) != sum(
        r["qty"] for r in tilted + collisions
    ):
        return False
    for r in tilted + collisions:
        r.update(excluded=True, review=True, reason="Fuera de la alineación o solapada")
    return proposals


def prize_group(frame, rows, cards, boxes, colors):
    dims = np.float32(frame.shape[1::-1])
    incompatible = [
        np.float32(r["quad"]) * dims
        for r in rows
        if r.get("excluded")
        and r.get("quad") is not None
        and not colors.intersection(cards[r["id"]]["color"].split())
    ]
    for a, b in combinations(incompatible, 2):
        width = np.linalg.norm(a[1] - a[0])
        if (
            abs(a.mean(0)[1] - b.mean(0)[1]) > 0.18 * width
            or not 2.7 * width < abs(a.mean(0)[0] - b.mean(0)[0]) < 3.6 * width
        ):
            continue
        inner = [
            r
            for r in rows
            if not r.get("excluded")
            and r["qty"] == 1
            and any(
                np.linalg.norm(
                    np.mean(r["quad"], 0) * dims - ((1 - f) * a + f * b).mean(0)
                )
                < 0.2 * width
                for f in (1 / 3, 2 / 3)
            )
        ]
        if len(inner) != 2 or any(cards[r["id"]]["kind"] == "Leader" for r in inner):
            continue
        duplicates = [
            r
            for r in rows
            if not r.get("excluded")
            and r.get("rawQty") == 4
            and r["qty"] == 3
            and r["id"] in {i["id"] for i in inner}
        ]
        if len(duplicates) != 1:
            continue
        triples = []
        for r, q, p in sg.layout(frame, rows, cards):
            if r["qty"] != 4 or r.get("rawQty"):
                continue
            top = fan_peaks(p[-1], 35, 42)
            bottom = fan_peaks(p[-1], 220, 82)
            if (
                len(top) >= 2
                and len(bottom) == 2
                and all(abs(x - y) < 0.22 * y for x, y in zip(top, bottom))
                and all(abs(v[1] - 2 * v[0]) < 8 for v in [top, bottom])
                and not any(i > bottom[1] * 1.3 and s > 0.7 for i, s, *_ in sg.peaks(p))
            ):
                triples.append(r)
        if len(triples) != 1:
            continue
        for q in faces(frame, boxes):
            tile = vision.warp(frame, q)
            key, score = vision.identify([tile])[0][0]
            code = key.split("_")[0]
            if (
                score < 0.68
                or code in {r["id"] for r in rows}
                or code not in cards
                or cards[code]["kind"] == "Leader"
                or not colors.intersection(cards[code]["color"].split())
            ):
                continue
            if normalized(cards[code]["name"]) not in read_title(
                cv.cvtColor(tile, cv.COLOR_BGR2GRAY)[220:]
            ):
                continue
            if vision.copies(frame, q, code) != 1:
                continue
            for r in inner:
                r.update(excluded=True, review=True, reason="Grupo de premios separado")
            duplicates[0].update(qty=4, review=True, reason="Pila separada de premios")
            duplicates[0].pop("rawQty")
            triples[0].update(
                priorQty=4,
                qty=3,
                review=True,
                reason="Tres esquinas y franjas coincidentes",
            )
            rows.append(
                row_for(code, key, 1, q, dims, "Nombre y contorno coincidentes")
            )
            return
