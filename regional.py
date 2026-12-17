"""Optional regional print templates, independent of the existing English index."""

import hashlib
import logging
import os
import subprocess
from functools import lru_cache
from pathlib import Path
from threading import Thread

import cv2 as cv
import numpy as np

# Japanese variants and localized event lettering from Bandai's public catalog.
PRINTS = ("OP17-044_p1", "OP17-054_p2", "EB05-028_p1", "ST32-001_p1", "OP18-059")
EXTRA = ("OP14-037_p1", "OP15-113_p2")
PRINTS += EXTRA
ROOT = Path("cache/regional-v1")
MIRROR = Path("cache/regional-v29")
log = logging.getLogger(__name__)


def v29_enabled():
    return os.getenv("DECKLENS_PHYSICAL_V29", "1") == "1"


def path_for(key):
    primary = ROOT / f"{key}.png"
    if primary.exists() or not v29_enabled():
        return primary
    return MIRROR / f"{key}.png"


@lru_cache(maxsize=32)
def file_digest(path, mtime, size):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def signature():
    result = []
    for key in PRINTS:
        path = path_for(key)
        try:
            stat = path.stat()
            digest = file_digest(path, stat.st_mtime_ns, stat.st_size)
        except OSError:
            digest = ""
        result.append((key, digest))
    return tuple(result)


def fetch_reference(url, path):
    data = subprocess.check_output(
        ["curl", "-fs", "--max-time", "8", "--max-filesize", "2500000", url],
        timeout=10,
    )
    im = cv.imdecode(np.frombuffer(data, np.uint8), cv.IMREAD_GRAYSCALE)
    if im is None or not 320 <= im.shape[1] <= 1700 or not 0.68 < im.shape[1] / im.shape[0] < 0.75:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp.png")
    if not cv.imwrite(str(tmp), cv.resize(im, (96, 135), interpolation=cv.INTER_AREA)):
        return False
    tmp.replace(path)
    return True


def populate():
    for key in PRINTS:
        if path_for(key).exists():
            continue
        options = [(f"https://www.onepiece-cardgame.com/images/cardlist/card/{key}.png", ROOT / f"{key}.png")]
        if v29_enabled():
            options.append((f"https://one-piece.cards/img/{key}", MIRROR / f"{key}.png"))
        for url, path in options:
            try:
                if fetch_reference(url, path):
                    break
            except (OSError, subprocess.SubprocessError, cv.error):
                pass
        else:
            log.warning("Regional reference unavailable: %s", key)


def start():
    Thread(target=populate, daemon=True, name="regional-prints").start()


def verified_count(gray, quad, qty):
    if qty < 3 or not v29_enabled():
        return qty
    from print_runs import evidence

    width = np.linalg.norm(quad[1] - quad[0])
    reads = [evidence(gray, quad + np.float32([0, offset * width])) for offset in (-0.02, 0, 0.02)]
    if all(r and r[0] == qty - 1 and r[1] >= 0.95 and r[2] >= 0.85 for r in reads):
        return qty - 1
    return qty


def recover(frame, items, cards, counter):
    """Match unoccupied positions in rows with a consistent scale and orientation."""
    active = [c for c in items if not c.get("excluded") and c.get("quad") is not None]
    if not 8 <= len(active) <= 28 or any(c.get("die") for c in active):
        return
    leaders = [c for c in active if cards[c["id"]]["kind"] == "Leader"]
    if len(leaders) != 1:
        return
    colors = set(cards[leaders[0]["id"]]["color"].split())
    size = np.float32(frame.shape[:2][::-1])
    boxes = np.float32([c["quad"] for c in active]) * size
    widths = np.linalg.norm(boxes[:, 0] - boxes[:, 1], axis=1)
    width = np.median(widths)
    if (
        width < 72
        or np.median(abs(widths - width)) > 0.13 * width
        or np.median(abs(boxes[:, 0, 1] - boxes[:, 1, 1])) > 0.09 * width
    ):
        return
    scales = []
    present = {c["id"] for c in items}
    for key in PRINTS:
        code = key.split("_")[0]
        if code in present or not colors.intersection(
            cards.get(code, {}).get("color", "").split()
        ):
            continue
        path = path_for(key)
        if not path.exists():
            continue
        ref = cv.imread(str(path), 0)
        if ref is None:
            continue
        if not scales:
            gray = cv.cvtColor(frame, cv.COLOR_BGR2GRAY)
            for ratio in (0.92, 0.96, 1, 1.04, 1.08):
                scale = 32 / (width * ratio)
                g = cv.resize(
                    gray, None, fx=scale, fy=scale, interpolation=cv.INTER_AREA
                )
                if g.shape[0] >= 45 and g.shape[1] >= 32:
                    scales.append((scale, g))
        template = cv.resize(ref, (32, 45), interpolation=cv.INTER_AREA)[2:28, 2:30]
        best = 0.65
        candidate = None
        for scale, g in scales:
            _, score, _, (x, y) = cv.minMaxLoc(
                cv.matchTemplate(g, template, cv.TM_CCOEFF_NORMED)
            )
            if score > best:
                best = score
                candidate = (
                    np.float32([[0, 0], [32, 0], [32, 45], [0, 45]])
                    + np.float32([x - 2, y - 2])
                ) / scale
        if candidate is None or np.any(candidate < 0) or np.any(candidate > size):
            continue
        delta = np.abs(boxes.mean(axis=1) - candidate.mean(axis=0)) / width
        if (
            np.any((delta[:, 0] < 0.85) & (delta[:, 1] < 1.06))
            or (delta[:, 1] < 0.28).sum() < 2
        ):
            continue
        if key in EXTRA:
            from art_match import accepts

            if os.getenv("DECKLENS_ART_MATCH", "1") != "1" or not accepts(gray, candidate, ref):
                continue
        elif best < 0.74:
            from print_runs import evidence

            support = evidence(gray, candidate)
            if not support or support[0] != 4 or support[1] < 0.90 or support[2] < 0.55:
                continue
        qty = verified_count(gray, candidate, counter(frame, candidate, code))
        if key in EXTRA and sum(r["qty"] for r in items if not r.get("excluded") and r not in leaders) + qty > 50:
            continue
        items.append(
            {
                "id": code,
                "key": cards[code]["key"],
                "qty": qty,
                "review": True,
                "die": False,
                "matches": 0,
                "choices": [code],
                "quad": np.round(candidate / size, 5).tolist(),
                "excluded": False,
                "reason": "Ilustración japonesa",
                "regionalScore": round(best, 3),
            }
        )
        present.add(code)
        boxes = np.concatenate([boxes, candidate[None]])
