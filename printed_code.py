"""Read small card IDs on high-resolution fronts, with two bounded OCR passes."""
import os
import re
import subprocess

import cv2 as cv
import numpy as np


def constrained_code(text, candidates):
    if re.fullmatch(r"(?:(?:OP|EB|ST|PRB)\d{2}|P)-\d{3}", text):
        return text
    if candidates and len(text) >= 5:
        matches = [code for code in candidates if len(code) == len(text)
                   and sum(x != y for x, y in zip(code, text)) == 1]
        if len(matches) == 1:
            return matches[0]


def read_rows(lines, candidates=None):
    if not lines:
        return []
    sheet = np.vstack(lines)
    result = [None] * len(lines)
    try:
        raw = subprocess.check_output(
            ["tesseract", "stdin", "stdout", "--psm", "6", "-c",
             "tessedit_char_whitelist=0123456789OPRBE-ST", "tsv"],
            input=cv.imencode(".png", sheet)[1].tobytes(),
            env={**os.environ, "OMP_THREAD_LIMIT": "1"}, timeout=2,
            stderr=subprocess.DEVNULL,
        ).decode()
    except (OSError, subprocess.SubprocessError):
        return result
    for line in raw.splitlines()[1:]:
        cols = line.split("\t")
        if len(cols) != 12 or cols[0] != "5":
            continue
        pos = (int(cols[7]) + int(cols[9]) // 2) // lines[0].shape[0]
        if pos >= len(lines):
            continue
        code = cols[11].replace("O","0").replace("0P","OP")
        code = constrained_code(code, candidates)
        if code:
            result[pos] = code if result[pos] is None else ""
    return result


def corner_lines(frame, q):
    # Project only the code band, without the adjacent rarity and block icon.
    target = np.float32([[0,0],[600,0],[600,838],[0,838]]) - [458,789]
    transform = cv.getPerspectiveTransform(np.float32(q),np.float32(target))
    crop = cv.warpPerspective(frame,transform,(66,19),flags=cv.INTER_CUBIC)
    gray = cv.cvtColor(crop,cv.COLOR_BGR2GRAY)
    if np.ptp(gray)<55:
        return None
    gray = cv.resize(gray,(264,76),interpolation=cv.INTER_CUBIC)
    if np.median(gray[:10]) < np.mean(gray):
        gray = 255-gray
    gray = cv.normalize(gray,None,0,255,cv.NORM_MINMAX)
    binary = cv.threshold(gray,0,255,cv.THRESH_BINARY+cv.THRESH_OTSU)[1]
    return [cv.copyMakeBorder(g,12,12,20,20,cv.BORDER_CONSTANT,value=255)
            for g in (gray,binary)]


def replace_weak(row, code, cards, items):
    """Only override a weak identification with a unique, legal printed ID."""
    card = cards.get(code)
    if (not card or row["id"] == code or row.get("matches",0) >= 7
            or row.get("excluded") or row.get("rawQty") or row.get("die")
            or cards.get(row["id"],{}).get("kind") == "Leader"
            or card.get("kind") not in {"Character","Stage","Event"}
            or any(r["id"] == code for r in items)):
        return False
    from deck_rules import allowed_copies
    if row["qty"] > allowed_copies(code):
        return False
    colors = [set(cards[i["id"]]["color"].split()) for i in items
              if not i["excluded"] and cards.get(i["id"],{}).get("kind") == "Leader"]
    if colors and not colors[0].intersection(card["color"].split()):
        return False
    old = row["id"]
    row.update(id=code,key=card["key"],previousId=old,review=True,
               choices=list(dict.fromkeys([code,old,*row.get("choices",[])])),
               reason="Código impreso")
    return True


def verify(image, scan, cards):
    frame = np.ascontiguousarray(np.rot90(image,-scan.get("rotation",0)))
    dims = np.float32(frame.shape[1::-1])
    rows, lines = [], []
    for row in scan["items"]:
        if (row["excluded"] or row.get("matches",0)>=7 or not row.get("quad")
                or row.get("die") or row.get("cornerEvidence")):
            continue
        q = np.float32(row["quad"])*dims
        if np.linalg.norm(q[2]-q[3]) < 400:
            continue
        crops = corner_lines(frame,q)
        if crops:
            rows.append(row)
            lines.extend(crops)
        if len(rows) == 10:
            break
    readings = read_rows(lines)
    for row,a,b in zip(rows,readings[::2],readings[1::2]):
        if a and a == b and a in cards:
            if a == row["id"] or replace_weak(row,a,cards,scan["items"]):
                row["printedCode"] = a
    return scan
