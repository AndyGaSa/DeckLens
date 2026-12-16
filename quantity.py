"""Small community calibrator for visible stacks. No photos or card art stored."""

from collections import Counter
from dataclasses import dataclass

import cv2 as cv
import numpy as np

# Three strengths, a spacing consistency measure, and a count per direction.
SIZE = 20
MIN_TRAIN = 16
MIN_HOLDOUT = 8


def describe(gray, quad):
    """Quantized matches from the printed header and sleeve edge in four directions."""
    matrix = cv.getPerspectiveTransform(
        np.float32(quad), np.float32([[56, 56], [136, 56], [136, 168], [56, 168]])
    )
    patch = cv.warpPerspective(gray, matrix, (192, 224))
    # Mask any out-of-frame sample instead of treating black padding as a sleeve.
    mask = cv.warpPerspective(np.full(gray.shape, 255, np.uint8), matrix, (192, 224))
    profiles = []
    for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
        slots = [(61, 60, 16, 15), (59, 76, 15, 47)] if dx else [
            (61, 60, 17, 15), (82, 59, 40, 14)
        ]
        curves = []
        for x, y, w, h in slots:
            ref = patch[y:y+h, x:x+w]
            if ref.std() < 12 or mask[y:y+h, x:x+w].min() < 250:
                continue
            padded = cv.copyMakeBorder(patch, 5, 5, 5, 5, cv.BORDER_CONSTANT)
            valid = cv.copyMakeBorder(mask, 5, 5, 5, 5, cv.BORDER_CONSTANT)
            x, y = x + 5, y + 5
            l, r = (x - 42, x) if dx < 0 else (x, x + 42) if dx else (x - 4, x + 4)
            t, b = (y - 42, y) if dy < 0 else (y, y + 42) if dy else (y - 4, y + 4)
            scores = cv.matchTemplate(padded[t:b+h, l:r+w], ref, cv.TM_CCOEFF_NORMED)
            available = cv.matchTemplate(
                valid[t:b+h, l:r+w], np.ones((h, w), np.uint8), cv.TM_CCORR
            )
            scores[available < 254 * w * h] = 0
            curve = scores.max(axis=0 if dx else 1)
            curves.append(curve[::-1] if dx + dy < 0 else curve)
        signal = np.mean(curves, axis=0) if curves else np.zeros(43)
        peaks = [
            i for i in range(6, 40)
            if signal[i] >= 0.53 and signal[i] == max(signal[i-3:i+4])
            and (signal[i] > signal[i-1] or signal[i] > signal[i+1])
        ]
        strengths = sorted((signal[i] for i in peaks), reverse=True)[:3]
        strengths += [0] * (3 - len(strengths))
        gaps = np.diff([0, *peaks[:3]])
        regular = float(min(gaps) / max(gaps)) if len(gaps) >= 2 else 0
        profiles.extend([*strengths, regular, min(3, len(peaks)) / 3])
    return bytes(np.clip(np.round(np.array(profiles) * 255), 0, 255).astype(np.uint8))


def near_source(a, b):
    return (int.from_bytes(a, "little") ^ int.from_bytes(b, "little")).bit_count() < 18


@dataclass(frozen=True)
class Case:
    author: bytes
    source: bytes
    code: str
    baseline: int
    count: int
    features: bytes


class Model:
    def __init__(self, cases):
        self.features = np.array([list(r.features) for r in cases], np.float32) / 255
        self.labels = np.array([r.count for r in cases])
        self.authors = [r.author for r in cases]

    def predict(self, features):
        if not features or len(features) != SIZE or not any(features):
            return None
        target = np.array(list(features), np.float32) / 255
        distances = np.mean(np.abs(self.features - target), axis=1)
        candidates, seen = [], set()
        for idx in np.argsort(distances, kind="stable"):
            if distances[idx] > .12:
                break
            if self.authors[idx] not in seen:
                candidates.append(int(self.labels[idx]))
                seen.add(self.authors[idx])
            if len(candidates) == 3:
                return candidates[0] if len(set(candidates)) == 1 else None
        return None


def train(cases, *, report=None):
    if report is None:
        report = {}
    report.update(status="sources", minAuthors=8, minTraining=MIN_TRAIN,
                  minValidation=MIN_HOLDOUT, minImprovements=3, improvements=0)
    # Keep several verified card regions from a single photo, but don't
    # treat them as independent images or let an author flood the split.
    independent, authors, panels = [], Counter(), {}
    for c in cases:
        if len(c.features) != SIZE or not 1 <= c.count <= 4 or not 1 <= c.baseline <= 4:
            continue
        panel = panels.get(c.source)
        if panel is None:
            if authors[c.author] >= 8 or any(near_source(c.source, src) for src in panels):
                continue
            panel = (c.author, set())
            panels[c.source] = panel
            authors[c.author] += 1
        owner, codes = panel
        if owner != c.author or c.code in codes or len(codes) >= 4:
            continue
        codes.add(c.code)
        independent.append(c)
    owners = sorted(authors)
    held = set(owners[::4])
    holdout = [r for r in independent if r.author in held]
    held_cards = {r.code for r in holdout}
    training = [r for r in independent if r.author not in held and r.code not in held_cards]
    report.update(authors=len(owners), photos=len(panels), regions=len(independent),
                  training=len({r.source for r in training}), validation=len({r.source for r in holdout}))
    if len(owners) < report["minAuthors"]:
        return None
    report["status"] = "split"
    if (report["training"] < MIN_TRAIN or
            report["validation"] < MIN_HOLDOUT or
            len({r.count for r in training}) < 2):
        return None
    report["status"] = "evidence"
    model = Model(training)
    improvements = set()
    for r in holdout:
        predicted = model.predict(r.features)
        if predicted is None or abs(predicted - r.baseline) != 1:
            continue
        # A proposed change must not make any held-out example worse.
        if predicted != r.count:
            report["status"] = "regression"
            return None
        improvements.add(r.source)
    report["improvements"] = len(improvements)
    if len(improvements) < report["minImprovements"]:
        return None
    report["status"] = "ready"
    return model
