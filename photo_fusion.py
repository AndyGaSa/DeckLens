from collections import Counter
import cv2 as cv
import numpy as np

from deck_rules import allowed_copies


def inventory(scan):
    counts = Counter()
    for row in scan["items"]:
        if not row.get("excluded"):
            counts[row["id"]] += row["qty"]
    return counts


def leaders(counts, cards):
    return {code for code in counts if cards.get(code, {}).get("kind") == "Leader"}


def retry_kind(image, scan, cards):
    if scan.get("mode") != "photo":
        return
    counts = inventory(scan)
    if not 9 <= len(counts) <= 26 or not 16 <= sum(counts.values()) <= 56:
        return
    if any(r.get("die") for r in scan["items"]):
        return
    lead = leaders(counts, cards)
    if len(lead) > 1 or (lead and sum(counts.values()) == 51):
        return
    low, high = np.percentile(image[::3, ::3].reshape(-1, 3), [0.2, 99.95], axis=0)
    if sum(counts.values()) < 34:
        strong = sum(
            not r.get("excluded") and r.get("matches", 0) >= 12 for r in scan["items"]
        )
        if (
            len(lead) == 1
            and strong >= 10
            and sum(n > 1 for n in counts.values()) >= 2
            and 75 < np.mean(high - low) < 205
            and 640 <= max(image.shape[:2]) <= 1800
        ):
            return "restore"
        return
    if 75 < np.mean(high - low) < 205 and max(image.shape[:2]) <= 4100:
        return "balance"
    if 640 <= max(image.shape[:2]) <= 1350:
        return "detail"


def enhance(image, kind):
    if kind == "restore":
        image = enhance(image, "balance")
        scale = min(2.4, 2220 / max(image.shape[:2]))
        big = cv.resize(
            image, None, fx=scale, fy=scale, interpolation=cv.INTER_LANCZOS4
        )
        return cv.addWeighted(big, 1.9, cv.GaussianBlur(big, (0, 0), 1.45), -0.9, 0)
    if kind == "balance":
        lo, hi = np.percentile(image[::3, ::3].reshape(-1, 3), [0.2, 99.95], axis=0)
        lut = np.uint8(
            np.clip(
                np.round((np.arange(256)[:, None] - lo) * 255 / np.maximum(hi - lo, 1)),
                0,
                255,
            )
        )
        return cv.LUT(image, lut[:, None, :])
    scale = min(1.75, 1950 / max(image.shape[:2]))
    big = cv.resize(image, None, fx=scale, fy=scale, interpolation=cv.INTER_CUBIC)
    gray = cv.cvtColor(big, cv.COLOR_BGR2GRAY)
    enhanced = cv.createCLAHE(clipLimit=1.8, tileGridSize=(16, 16)).apply(gray)
    detail = cv.addWeighted(gray, 1.55, cv.GaussianBlur(gray, (0, 0), 1.25), -0.55, 0)
    lift = cv.addWeighted(enhanced, 0.4, detail, 0.6, 0).astype("int16") - gray
    return np.uint8(np.clip(big + lift[:, :, None], 0, 255))


def choose(original, second, cards):
    if second.get("mode") != "photo" or original["rotation"] != second["rotation"]:
        return original
    a, b = inventory(original), inventory(second)
    old, new = leaders(a, cards), leaders(b, cards)
    if len(new) != 1 or old and old != new or sum(b.values()) != 51:
        return original
    if b[next(iter(new))] != 1 or any(
        not 1 <= qty <= allowed_copies(code) for code, qty in b.items()
    ):
        return original
    if len(a.keys() & b.keys()) < 0.7 * max(len(a), len(b)):
        return original
    if any(r.get("die") for r in second["items"]):
        return original
    colors = set(cards[next(iter(new))]["color"].split())
    if any(not colors.intersection(cards[c]["color"].split()) for c in b):
        return original
    if any(
        not r.get("excluded")
        and r["id"] not in b
        and r.get("matches", 0) >= 12
        and colors.intersection(cards[r["id"]]["color"].split())
        for r in original["items"]
    ):
        return original
    for row in second["items"]:
        if a[row["id"]] != b[row["id"]]:
            row["review"] = True
    return second
