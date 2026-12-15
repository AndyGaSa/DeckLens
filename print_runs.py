"""Cross-check aligned physical stacks using the repeated printed cost icon."""

import cv2 as cv
import numpy as np

from deck_rules import allowed_copies

PLANE = np.float32([[200, 32], [410, 32], [410, 326], [200, 326]])


def evidence(gray, quad):
    """Measure header similarity and independent long-edge support."""
    transform = cv.getPerspectiveTransform(quad, PLANE)
    g = cv.warpPerspective(gray, transform, (230, 360), borderMode=cv.BORDER_REPLICATE)
    curves = []
    for x, y, w, h in ((-4, 1, 25, 42), (1, 3, 18, 24), (-4, 5, 20, 255)):
        ref = g[32 + y : 32 + y + h, 200 + x : 200 + x + w]
        if ref.std() < 13:
            return None
        search = g[12 + y : 53 + y + h, 16 + x : 200 + x + w]
        curves.append(cv.matchTemplate(search, ref, cv.TM_CCOEFF_NORMED).max(0)[::-1])
    score = (curves[0] + curves[1]) / 2
    peaks = [
        i
        for i in range(18, 158)
        if score[i] > 0.64 and score[i] == score[i - 9 : i + 10].max()
    ]
    run = []
    last = 0
    for i in peaks:
        if i - last < 22:
            continue
        if i - last > 64:
            break
        if score[i] < 0.82 or min(curves[0][i], curves[1][i]) < 0.68:
            return None
        run.append(i)
        last = i
    if not 1 <= len(run) <= 3:
        return None
    steps = np.diff([0] + run)
    if max(steps) > 1.65 * min(steps):
        return None
    # Lossy photos can push another icon just below the peak threshold.
    # A weaker repeat at the next expected spacing plus a long matching edge
    # makes it unsafe to infer the end of the run.
    if len(run) < 3:
        for i in range(
            last + max(22, int(0.72 * np.median(steps))),
            min(165, last + int(1.3 * np.median(steps)) + 1),
        ):
            if (
                score[i] > 0.57
                and score[i] == score[i - 8 : i + 9].max()
                and curves[2][i - 3 : i + 4].max() > 0.45
            ):
                return None
    edge = [curves[2][i - 3 : i + 4].max() for i in run]
    return (
        len(run) + 1,
        float(min(score[run])),
        float(min(edge)),
        float(np.median(steps)),
    )


def check_print_runs(image, scan, cards):
    if scan["mode"] != "photo":
        return
    # Occlusion recovery has already located faces beneath other groups.
    # A missing cost icon there is not evidence that a copy is absent.
    if any(c.get("reason") == "Parcialmente tapada" for c in scan["items"]):
        return
    items = [
        c for c in scan["items"] if not c.get("excluded") and c.get("quad") is not None
    ]
    if not 8 <= len(items) <= 30 or any(c.get("die") for c in items):
        return
    frame = np.rot90(image, -scan["rotation"])
    h, w = frame.shape[:2]
    boxes = np.float32([c["quad"] for c in items]) * np.float32([w, h])
    widths = np.linalg.norm(boxes[:, 1] - boxes[:, 0], axis=1)
    typical = np.median(widths)
    if typical < 72 or np.median(abs(boxes[:, 1, 1] - boxes[:, 0, 1])) > 0.09 * typical:
        return
    gray = cv.cvtColor(frame, cv.COLOR_BGR2GRAY)
    runs = []
    narrow = []
    for c, q, width in zip(items, boxes, widths):
        if (
            not 0.76 * typical < width < 1.26 * typical
            or abs(q[0, 1] - q[1, 1]) > 0.11 * width
        ):
            continue
        if (
            (c.get("matches", 0) < 4 and "regionalScore" not in c)
            or allowed_copies(c["id"]) != 4
            or cards[c["id"]]["kind"] == "Leader"
        ):
            continue
        if not cv.isContourConvex(q):
            continue
        if narrow_run(gray, q):
            narrow.append(c)
        hit = evidence(gray, q)
        if hit:
            runs.append((c, *hit))
    # Require consistent spacing across multiple independent groups on this mat.
    reliable = [
        step
        for _, n, score, edge, step in runs
        if score >= 0.87 and edge > 0.45 and n >= 3
    ]
    if len(narrow) >= max(4, len(items) * 0.30) and len(narrow) > len(reliable):
        for c in narrow:
            if c["qty"] < 4:
                c.update(
                    qty=4,
                    review=True,
                    reason="Costes y bordes repetidos",
                    priorQty=c["qty"],
                )
        # Two widely separated full icons in a deck otherwise fanned tightly.
        # A third narrow exposed strip would be missed by the wide template.
        for c, n, score, edge, step in runs:
            if (
                c not in narrow
                and n == 2
                and c["qty"] > 2
                and step >= 28
                and score >= 0.93
                and edge >= 0.78
            ):
                c.update(
                    qty=2,
                    review=True,
                    reason="Costes y bordes repetidos",
                    priorQty=c["qty"],
                )
        return
    if len(reliable) < max(4, len(items) * 0.28):
        return
    spacing = np.median(reliable)
    if np.median(abs(reliable - spacing)) > 0.18 * spacing:
        return
    for c, n, score, edge, step in runs:
        if n == c["qty"] or not 0.63 * spacing <= step <= 1.47 * spacing:
            continue
        if n < c["qty"] and (score < 0.91 or edge < 0.68):
            continue
        if n > c["qty"] and (score < 0.87 or edge < 0.45):
            continue
        c.update(
            qty=n, review=True, reason="Costes y bordes repetidos", priorQty=c["qty"]
        )


def narrow_run(gray, quad):
    """Match strips slimmer than the icon. Each match needs sleeve and header support."""
    transform = cv.getPerspectiveTransform(quad, PLANE)
    g = cv.warpPerspective(gray, transform, (222, 345), borderMode=cv.BORDER_REPLICATE)
    curves = []
    for x, y, w, h in ((-5, 0, 14, 285), (-4, 1, 13, 48), (-5, 10, 14, 124)):
        ref = g[32 + y : 32 + y + h, 200 + x : 200 + x + w]
        if ref.std() < 13:
            return False
        search = g[18 + y : 47 + y + h, 100 + x : 200 + x + w]
        curves.append(cv.matchTemplate(search, ref, cv.TM_CCOEFF_NORMED).max(0)[::-1])
    score = np.mean(curves, axis=0)
    peaks = [
        i
        for i in range(14, 86)
        if score[i] > 0.60
        and score[i] == score[i - 6 : i + 7].max()
        and curves[1][i] > 0.72
    ][:3]
    if len(peaks) != 3:
        return False
    gaps = np.diff([0] + peaks)
    return bool(
        min(gaps) >= 14
        and max(gaps) <= 29
        and max(gaps) < 1.55 * min(gaps)
        and np.median(score[peaks]) > 0.79
        and np.median(curves[0][peaks]) > 0.56
    )
