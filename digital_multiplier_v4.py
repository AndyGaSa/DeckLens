"""Conservative, local shadow OCR for quantity badges on upright digital grids."""
import os
from functools import lru_cache

import cv2
import numpy as np


def mode():
    value = os.getenv("DECKLENS_DIGITAL_MULTIPLIER_V4", "off").lower()
    return value if value in ("shadow", "on") else "off"


def is_grid(boxes):
    """Boxes are absolute xywh; require repeated row and column pitch."""
    b = np.asarray(boxes, dtype=float)
    if b.ndim != 2 or b.shape[1] != 4 or len(b) < 6 or not np.isfinite(b).all():
        return False
    w, h = np.median(b[:, 2:], axis=0)
    if min(w, h) <= 0 or not .55 <= w/h <= .83:
        return False
    if np.max(np.abs(b[:, 2:] / [w, h] - 1)) > .10:
        return False
    def axis(p, size):
        centers = []
        for v in sorted(p):
            if not centers or abs(v - centers[-1]) > size * .14:
                centers.append(v)
        gaps = np.diff(centers) / size
        return len(centers), bool(len(gaps) and min(gaps) >= .9 and max(gaps) <= 1.7
                                 and np.ptp(gaps) <= .22)
    cols, cx = axis(b[:, 0], w)
    rows, cy = axis(b[:, 1], h)
    return cx and cy and rows >= 2 and cols >= 3 and len(b) >= .65 * rows * cols


def _normalize(mask):
    pts = cv2.findNonZero(mask.astype(np.uint8))
    if pts is None:
        return None
    x, y, w, h = cv2.boundingRect(pts)
    if min(w, h) < 2:
        return None
    return cv2.resize(mask[y:y+h, x:x+w].astype(np.uint8), (20, 18),
                      interpolation=cv2.INTER_NEAREST) > 0, w/h


@lru_cache(maxsize=1)
def _templates():
    out = {}
    for value in (2, 3, 4):
        for prefix in ("x", "X", ""):
            label = prefix + str(value)
            out[label] = []
            for font in (cv2.FONT_HERSHEY_SIMPLEX, cv2.FONT_HERSHEY_DUPLEX,
                         cv2.FONT_HERSHEY_COMPLEX_SMALL):
                for weight in (1, 2):
                    m = np.zeros((64, 96), np.uint8)
                    cv2.putText(m, label, (4, 45), font, 1.35, 255, weight, cv2.LINE_8)
                    out[label].append(_normalize(m))
    return out


def _read_badge(gray):
    # Only a self-contained high contrast label on a substantially flat background.
    if min(gray.shape) < 10:
        return None
    edge = np.concatenate((gray[0], gray[-1], gray[:, 0], gray[:, -1])).astype(float)
    bg = float(np.median(edge))
    if np.quantile(np.abs(edge-bg), .9) > 28:
        return None
    m = np.abs(gray.astype(float) - bg) >= 92
    if not .015 <= m.mean() <= .42 or m[0].any() or m[-1].any() or m[:,0].any() or m[:,-1].any():
        return None
    glyph = _normalize(m)
    if glyph is None:
        return None
    norm, ratio = glyph
    if not .35 <= ratio <= 2.8:
        return None
    scores = []
    for label, templates in _templates().items():
        best = min(float(np.mean(norm != a)) + .15 * abs(np.log(ratio/r)) for a,r in templates)
        scores.append((best,label))
    scores.sort()
    loss, label = scores[0]
    rival = next(cost for cost, other in scores if other[-1] != label[-1] or bool(other[:-1]) != bool(label[:-1]))
    if loss > .16 or rival-loss < .035:
        return None
    return int(label[-1]), bool(label[:-1]), round(1-loss, 3)


def scan_badges(gray, boxes):
    """Returns {index: evidence}; no top-left printed costs or unframed glyphs."""
    if gray.ndim != 2 or not is_grid(boxes):
        return {}
    candidates = {}
    for i, (x, y, w, h) in enumerate(boxes):
        votes = []
        for slot, (l,t,r,b) in enumerate(((.57,.79,.99,.99),(.57,.74,.99,.93),(.58,.81,.99,1.),
                  (.64,0,.99,.20),(.58,0,.99,.26),(.63,.02,.99,.22))):
            a,c = max(0,round(x+l*w)), max(0,round(y+t*h))
            d,e = min(gray.shape[1],round(x+r*w)), min(gray.shape[0],round(y+b*h))
            if a >= d or c >= e:
                continue
            result = _read_badge(gray[c:e,a:d])
            if result:
                votes.append((slot,result))
        if votes and len({p[1][0] for p in votes}) == 1:
            slot, picked = max(votes, key=lambda a: (a[1][1],a[1][2]))
            quantity, prefixed, score = picked
            candidates[i] = dict(quantity=quantity,prefixed=prefixed,score=score,slot=slot)
    # Bare digits require repeated multiplier UI (at least two corroborating xN
    # glyphs, or >=3 strong standalone badges with differing quantities at same slot).
    output = {}
    for i, evidence in candidates.items():
        peers = [p for j,p in candidates.items() if j != i and (p["slot"]<3)==(evidence["slot"]<3)]
        if evidence["prefixed"] or sum(p["prefixed"] for p in peers) >= 2 or (
                evidence["score"] >= .89 and len([p for p in peers if p["score"] >= .89]) >= 2
                and any(p["quantity"] != evidence["quantity"] for p in peers)):
            output[i] = {**evidence, "reason":"bounded_digital_grid_ocr"}
    return output



def apply(image, scan, get_catalog):
    setting = mode()
    if setting == "off" or scan.get("mode") != "digital":
        return scan
    from collections import Counter
    from deck_rules import allowed_copies

    frame = np.ascontiguousarray(np.rot90(image, -scan["rotation"]))
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY) if frame.ndim == 3 else frame
    scale = np.float32(gray.shape[:2][::-1])
    cards = get_catalog()
    rows = [r for r in scan["items"] if not r.get("excluded")]
    counts = Counter(r["id"] for r in rows)
    candidates, boxes = [], []
    for r in rows:
        if cards.get(r["id"],{}).get("kind") not in {"Character","Event","Stage"}:
            continue
        q = np.asarray(r.get("quad"), dtype=np.float32)
        if q.shape != (4,2) or not np.isfinite(q).all():
            continue
        q = q * scale
        upper = q[1]-q[0]
        if upper[0] <= 0 or abs(upper[1]) > .055*upper[0]:
            continue
        lo, hi = q.min(axis=0), q.max(axis=0)
        boxes.append([*lo, *(hi-lo)])
        candidates.append(r)
    for i, decision in scan_badges(gray, boxes).items():
        r = candidates[i]
        eligible = (r.get("qty") == 1 and counts[r["id"]] == 1 and not r.get("die")
                    and r.get("rawQty") is None and allowed_copies(r["id"]) == 4)
        r["digitalMultiplierV4"] = dict(decision, eligible=eligible)
        if setting == "on" and eligible:
            r.update(priorQty=r["qty"], qty=decision["quantity"], review=True,
                     reason="Multiplicador digital experimental")
    return scan
