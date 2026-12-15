"""Optional regional print templates, independent of the existing English index."""

import logging
import subprocess
from pathlib import Path
from threading import Thread

import cv2 as cv
import numpy as np

# Japanese variants and localized event lettering from Bandai's public catalog.
PRINTS = ("OP17-044_p1", "OP17-054_p2", "EB05-028_p1", "ST32-001_p1", "OP18-059")
ROOT = Path("cache/regional-v1")
log = logging.getLogger(__name__)


def populate():
    """Fetch once in the background. Never block a request or rebuild the index."""
    for key in PRINTS:
        path = ROOT / f"{key}.png"
        if path.exists():
            continue
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            data = subprocess.check_output(
                [
                    "curl",
                    "-fs",
                    "--max-time",
                    "8",
                    "--max-filesize",
                    "2500000",
                    f"https://www.onepiece-cardgame.com/images/cardlist/card/{key}.png",
                ],
                timeout=10,
            )
            im = cv.imdecode(np.frombuffer(data, np.uint8), cv.IMREAD_GRAYSCALE)
            if im is None or not 0.68 < im.shape[1] / im.shape[0] < 0.75:
                continue
            tmp = path.with_suffix(".tmp.png")
            if cv.imwrite(
                str(tmp), cv.resize(im, (96, 135), interpolation=cv.INTER_AREA)
            ):
                tmp.replace(path)
        except (OSError, subprocess.SubprocessError, cv.error):
            log.warning("Regional reference unavailable: %s", key)


def start():
    Thread(target=populate, daemon=True, name="regional-prints").start()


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
        path = ROOT / f"{key}.png"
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
        if best < 0.74:
            from print_runs import evidence

            support = evidence(gray, candidate)
            if not support or support[0] != 4 or support[1] < 0.90 or support[2] < 0.55:
                continue
        qty = counter(frame, candidate, code)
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
