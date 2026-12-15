"""Development-only diagnostic replay. Never imported by the scanner."""
from functools import lru_cache
import argparse
import hashlib
import json
from pathlib import Path
import re
import sys

import cv2 as cv
import numpy as np


@lru_cache(maxsize=256)
def variants(cards, code):
    if not re.fullmatch(r"[A-Z0-9]{1,8}-[0-9]{3}", code):
        return ()
    out = []
    for path in sorted(cards.glob(code+"*.jpg")):
        if not re.fullmatch(re.escape(code)+r"(?:_[A-Za-z0-9]+)?", path.stem):
            continue
        ref = cv.imread(str(path), cv.IMREAD_GRAYSCALE)
        if ref is not None:
            out.append((path.stem, cv.resize(ref, (210,294))))
    return tuple(out)


def matrix(q):
    return cv.getPerspectiveTransform(np.float32(q), np.float32([[290,60],[500,60],[500,354],[290,354]]))


def strip_evidence(im, q, code, cards):
    g = cv.cvtColor(cv.warpPerspective(im,matrix(q),(500,400)), cv.COLOR_BGR2GRAY)
    rows = []
    for key, ref in variants(cards, code):
        scores = []
        for y in range(10,265,24):
            target = ref[y:y+24,6:26]
            if target.std() < 12:
                continue
            field = cv.matchTemplate(g[60+y-7:60+y+24+8,86:326], target, cv.TM_CCOEFF_NORMED)
            scores.append(np.max(field, axis=0))
        if len(scores) < 7:
            continue
        scores = np.asarray(scores)
        signal = np.quantile(scores,.47,axis=0)
        for i in range(6,len(signal)-6):
            x = 80+i
            if not (125 <= x <= 271) or signal[i] < .58 or signal[i] != max(signal[i-6:i+7]):
                continue
            support = np.flatnonzero(scores[:,i] >= .65)
            rows.append((x,round(float(signal[i]),3),key,int(len(support)),int(np.ptp(support)) if len(support) else 0))
    peaks = []
    for row in sorted(rows,key=lambda a:-a[1]):
        if all(abs(row[0]-other[0]) >= 14 for other in peaks):
            peaks.append(row)
    return sorted(peaks, reverse=True)


def print_run(peaks):
    strong = sorted(p[0] for p in peaks if p[1]>=.73 and p[3]>=6 and p[4]>=6)
    if not strong:
        return None
    gaps = np.diff(strong + [290])
    return len(strong)+1 if min(gaps)>=16 and max(gaps)<=66 else None


def neighbor_owns_edge(x, left_of_code, neighbor_groups):
    """Match both ends of a different identified face's near-facing side."""
    for ident, matches, quad in neighbor_groups:
        if ident == left_of_code or matches < 8:
            continue
        a = np.asarray(quad)[[1,2]]
        if np.max(abs(a[:,0]-x)) <= 10 and np.max(abs(a[:,1]-[60,354])) <= 24:
            return ident
    return None


def lower_if_collision(base, offsets, scores, peaks, code, neighbor_groups):
    if base != 4 or len(offsets) != 3 or min(scores[:2]) < .90 or not (.55 <= scores[2] <= .73):
        return None
    target = 290-offsets[2]
    witnesses = [p for p in peaks if abs(p[0]-target)<=11 and p[1]>=.58 and p[3]>=4 and p[4]>=6]
    if witnesses:
        return None
    return neighbor_owns_edge(target,code,neighbor_groups)


def counter_evidence(scanner, im, q, code):
    """Read the existing counter's peak decisions in this offline replay only."""
    samples = {}
    def trace(frame, event, result):
        if frame.f_code == scanner.copies.__code__:
            if event == 'return':
                offsets = frame.f_locals['peaks']
                signal = frame.f_locals['s']
                samples.update(result=result, offsets=offsets, scores=[float(signal[i]) for i in offsets])
            return trace
        return None
    previous = sys.gettrace()
    try:
        sys.settrace(trace)
        scanner.copies(im,q,code)
    finally:
        sys.settrace(previous)
    return samples


def compare(scanner, snapshot, im, groups, cards, focus=None):
    rows = []
    scale = im.shape[:2][::-1]
    recognized = [(region['id'],int(region.get('matches') or 0),np.float32(np.array(region['quad'])*scale))
                  for group in groups for region in group['regions']
                  if region.get('quad') and not region.get('excluded')]
    for group in groups:
        valid = [r for r in group['regions'] if r.get('quad') and not r.get('excluded')]
        if len(valid)!=1:
            continue
        item = valid[0]
        if item.get('die') or (focus and item['id'] not in focus):
            continue
        code, base = item['id'], item['qty']
        q = np.float32(np.array(item['quad'])*scale)
        if not cv.isContourConvex(q):
            continue
        peaks = strip_evidence(im,q,code,cards)
        qty, signal = base, 'abstain'
        estimate = print_run(peaks)
        if base == 1 and estimate and estimate <= scanner.allowed_copies(code):
            qty, signal = estimate, 'distributed_same_code_print_run'
        collision = None
        legacy = {}
        if base == 4:
            legacy = counter_evidence(scanner,im,q,code)
            if legacy.get('result') == base:
                mat = matrix(q)
                neighbors = [(other,matches,cv.perspectiveTransform(n[None],mat)[0])
                             for other,matches,n in recognized]
                collision = lower_if_collision(base,legacy['offsets'],legacy['scores'],peaks,code,neighbors)
                if collision:
                    qty, signal = 3, 'unsupported_edge_owned_by_neighbor'
        rows.append(dict(alias=snapshot,code=code,base=base,reference=int(group.get('expected_quantity') or 0),
                         projected=qty,signal=signal,prints=peaks,neighbor=collision,
                         legacy=legacy if collision else None))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--cards', type=Path, required=True)
    parser.add_argument('--trace', type=Path, required=True)
    parser.add_argument('--images', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0,str(args.repo.resolve()))
    import vision
    cv.setNumThreads(1)
    results = json.loads(args.trace.read_text())
    rows, input_hashes = [], {}
    for i,c in enumerate(results['results'],1):
        if c['split']!='development' or c['mode']!='photo':
            continue
        alias = f'h{i:02}'
        path = args.images / Path(c['image']).name
        input_hashes[alias] = hashlib.sha256(path.read_bytes()).hexdigest()
        im = cv.imread(str(path))
        im = np.ascontiguousarray(np.rot90(im, -c['rotation']))
        rows.extend(compare(vision,alias,im,c['per_code'],args.cards.resolve()))
    changes = [r for r in rows if r['base']!=r['projected']]
    args.out.write_text(json.dumps(dict(photo_sha256=input_hashes, regions=len(rows),
        changed=changes, regressions=sum(abs(r['projected']-r['reference']) >
        abs(r['base']-r['reference']) for r in changes)),indent=2)+'\n')


if __name__ == '__main__':
    main()
