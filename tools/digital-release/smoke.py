"""Read-only local verification. No service, HTTP, updater, or raw output."""
import argparse
from collections import Counter
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import platform
import resource
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import cv2 as cv
import numpy as np
import digital_quantity_v7 as reader
import vision as scanner

ASSETS = ('catalog.json', 'index.npz', 'points.npz', 'local.ivf', 'model.onnx')


def sha(path):
    with path.open('rb') as data:
        return hashlib.file_digest(data, 'sha256').hexdigest()


def counts(scan):
    result = Counter()
    for row in scan['items']:
        if not row.get('excluded'):
            result[row['id']] += row['qty']
    return result


def percentile(values, percentile):
    return round(float(np.percentile(values, percentile)), 3)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--images', type=Path, required=True)
    parser.add_argument('--baseline-code', required=True)
    parser.add_argument('--development-candidate', action='store_true',
                        help='Local release port verification only. Not for Muse.')
    parser.add_argument('--frozen-v7-reader', type=Path)
    args = parser.parse_args()
    cases = json.loads(args.manifest.read_text())
    if not 1 <= len(cases) <= 16:
        parser.error('Use 1–16 distinct, already-public cases.')
    if len({case['image_sha256'] for case in cases}) != len(cases):
        parser.error('Inputs must be byte-distinct.')
    asset_hashes = {name: sha(Path('cache') / name) for name in ASSETS}
    parity_reader = None
    if args.frozen_v7_reader:
        spec = importlib.util.spec_from_file_location('reference_v7', args.frozen_v7_reader)
        parity_reader = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(parity_reader)
    runs = []
    for case in cases:
        path = args.images / Path(case['staged']).name
        if path.stat().st_size > 12_000_000 or sha(path) != case['image_sha256']:
            raise SystemExit('Input limit or SHA mismatch.')
        im = cv.imread(str(path))
        if im is None or im.shape[0] * im.shape[1] > 4_000_000:
            raise SystemExit('Image unavailable or oversized.')
        # Real vision.analyze baseline and release hook each run once.
        os.environ['DECKLENS_DIGITAL_QUANTITY_V7'] = 'off'
        t = time.perf_counter()
        base = scanner.analyze(im)
        base_time = (time.perf_counter()-t)*1000
        os.environ['DECKLENS_DIGITAL_QUANTITY_V7'] = 'shadow'
        t = time.perf_counter()
        shadow = scanner.analyze(im)
        shadow_time = (time.perf_counter()-t)*1000
        proposals = {}
        for i, row in enumerate(shadow['items']):
            evidence = row.pop('digitalQuantityV7', None)
            if evidence:
                proposals[i] = evidence
        if shadow != base:
            raise SystemExit('Shadow output changed beyond permitted diagnostics.')
        if any(e['layout'] != 'pill' for e in proposals.values()):
            raise SystemExit('Non-pill projection found.')
        if parity_reader:
            family, expected_proposals = parity_reader.project(im, base, scanner.catalog())
            if proposals != (expected_proposals if family == 'pill' else {}):
                raise SystemExit('Changed frozen V7 pill projection.')
        expected = case.get('expected')
        row = dict(domain=case['domain'], detected_mode=base['mode'], base_ms=round(base_time, 3),
                   shadow_ms=round(shadow_time, 3), reader_proposals=len(proposals),
                   base_exact=None if expected is None else counts(base)==expected)
        if args.development_candidate:
            os.environ['DECKLENS_DIGITAL_QUANTITY_V7'] = 'candidate'
            adjusted = reader.apply(im, copy.deepcopy(base), scanner.catalog())
            delta = [i for i,(before,after) in enumerate(zip(base['items'], adjusted['items']))
                     if before['qty'] != after['qty']]
            assert set(delta) <= set(proposals)
            for before, after in zip(base['items'], adjusted['items']):
                for key in ('id', 'quad', 'excluded'):
                    assert before.get(key) == after.get(key)
            row['candidate_changes'] = len(delta)
            candidate = counts(adjusted)
            row['candidate_exact'] = None if expected is None else candidate == expected
            if expected is not None:
                row['codes_improved'] = sum(abs(candidate.get(k, 0)-expected.get(k, 0)) <
                    abs(counts(base).get(k, 0)-expected.get(k, 0)) for k in set(candidate)|set(expected))
                row['codes_regressed'] = sum(abs(candidate.get(k, 0)-expected.get(k, 0)) >
                    abs(counts(base).get(k, 0)-expected.get(k, 0)) for k in set(candidate)|set(expected))
        runs.append(row)
    if {name: sha(Path('cache') / name) for name in ASSETS} != asset_hashes:
        raise SystemExit('Frozen cache changed during QA.')
    print(json.dumps(dict(code=args.baseline_code, assets=asset_hashes,
          manifest_sha256=sha(args.manifest), arch=platform.machine(),
          python=platform.python_version(), opencv=cv.__version__, numpy=np.__version__,
          rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
          validated_projection_parity=parity_reader is not None,
          base_p50_ms=percentile([r['base_ms'] for r in runs],50),
          base_p95_ms=percentile([r['base_ms'] for r in runs],95),
          shadow_p50_ms=percentile([r['shadow_ms'] for r in runs],50),
          shadow_p95_ms=percentile([r['shadow_ms'] for r in runs],95),
          cases=runs), indent=2))


if __name__ == '__main__':
    main()
