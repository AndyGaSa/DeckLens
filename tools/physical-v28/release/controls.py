import argparse
import csv
import hashlib
import json
import os
import time
from collections import Counter
from pathlib import Path

import cv2 as cv

import app
from examples import examples
import sources


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def photo(case, expected):
    paths = [p for p in sources.POSTS.glob(case + '-*.jpg') if digest(p) == expected]
    if len(paths) != 1:
        raise ValueError(f'Missing or ambiguous photo: {case}')
    return paths[0]


def scan(path, flag):
    os.environ['DECKLENS_PHYSICAL_V28'] = flag
    start = time.monotonic()
    result = app.read_print(cv.imread(str(path)), 'auto')
    counts = Counter()
    for item in result['items']:
        if not item['excluded']:
            counts[item['id']] += item['qty']
    return result['mode'], dict(counts), round(time.monotonic() - start, 3)


def cases():
    for r in examples():
        sources.post(r['url'])
        p = sources.POSTS / f"{r['id']}-{r['index']}.jpg"
        yield r['scan_key'], 'historical', p
    with Path('tools/occlusion-v25/real.csv').open() as f:
        digital = {r['post'] for r in csv.DictReader(f) if r['kind'] == 'digital'}
    for name in ('eu25.json', 'eu22.json'):
        for r in json.loads(Path(name).read_text()):
            case = r['url'].split('/')[-1]
            if case in digital:
                sources.post(r['url'])
                yield case, 'digital', photo(case, r['sha256'])


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--worker', type=int, default=0)
    parser.add_argument('--workers', type=int, default=1)
    args = parser.parse_args()
    if not 0 <= args.worker < args.workers:
        parser.error('Invalid worker index')
    cv.setNumThreads(1)
    os.environ['DECKLENS_PHYSICAL_V28_DECREASES'] = '0'
    for i, (case, group, path) in enumerate(cases()):
        if i % args.workers != args.worker:
            continue
        before_mode, before, baseline_seconds = scan(path, '0')
        after_mode, after, candidate_seconds = scan(path, '1')
        print(json.dumps(dict(
            case=case, group=group, sha256=digest(path),
            before_mode=before_mode, after_mode=after_mode, before=before, after=after,
            baseline_seconds=baseline_seconds, candidate_seconds=candidate_seconds,
        )), flush=True)


if __name__ == '__main__':
    main()
