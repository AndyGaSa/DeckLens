"""Opt-in scan benchmark: real catalog artwork in synthetic layouts, never a genuine photograph."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

import cv2 as cv
import numpy as np


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', type=Path, required=True)
    parser.add_argument('--cache', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(args.repo.resolve()))
    import vision
    import geometry
    vision.ROOT = args.cache
    vision.CARDS = args.cache / 'cards'
    geometry.ROOT = args.cache
    geometry.CARDS = vision.CARDS
    import regional
    regional.ROOT = args.cache / "regional-v1"
    cv.setNumThreads(2)
    art = ['OP05-119', 'OP05-119_p1', 'OP05-119_r2', 'OP05-119_v6dabfd923']
    negative = 'OP09-119'
    hashes = {}
    renders = {}
    for key in [*art, negative]:
        jpg = vision.CARDS / (key + '.jpg')
        raw = jpg.read_bytes()
        hashes[key] = hashlib.sha256(raw).hexdigest()
        renders[key] = cv.resize(cv.imdecode(np.frombuffer(raw, np.uint8), cv.IMREAD_COLOR),
                                 (235, 329), interpolation=cv.INTER_AREA)
    assert len(set(hashes.values())) == 5
    catalog = vision.catalog()
    assert catalog['OP05-119']['name'] == catalog['OP09-119']['name']
    js = (args.repo / 'static/app.js').read_text().split('const leader =', 1)[1]
    formatter = 'const leader =' + js.split('const total =', 1)[0].split('const rows =',1)[0].split(';',1)[0] + ';\n'
    formatter += 'const rows =' + js.split('const rows =',1)[1].split('const total =',1)[0]
    formatter = 'const card = () => ({kind:"Character"});\n' + formatter
    rows = []
    layouts = [
        ('mixed-separated', art, [(40,30),(310,42),(575,33),(850,52)]),
        ('mixed-overlap-obliterated', art, [(40+i*35,30) for i in range(4)]),
        ('mixed-overlap-visible', art, [(40+i*123,30) for i in range(4)]),
        ('same-name-negative', [art[0],negative], [(40,30),(310,42)]),
        ('uniform-overlap-control', [art[0]]*4, [(40+i*35,30) for i in range(4)]),
    ]
    for name, keys, xy in layouts:
        image = np.full((410,1140,3), (49,74,57), np.uint8)
        for key,(x,y) in zip(keys,xy):
            image[y:y+329,x:x+235] = renders[key]
        for quality in (95, 55):
            encoded = cv.imencode('.jpg', image, [cv.IMWRITE_JPEG_QUALITY, quality])[1]
            t = time.perf_counter()
            scan = vision.analyze(cv.imdecode(encoded, cv.IMREAD_COLOR), 'photo')
            millis = round((time.perf_counter()-t)*1000, 1)
            actual = Counter()
            for item in scan['items']:
                if not item.get('excluded'):
                    actual[item['id']] += item['qty']
            expected = Counter(k.split('_')[0] for k in keys)
            txt = subprocess.check_output(['node','-e',formatter+'\nprocess.stdout.write(txt('+json.dumps(actual)+') + "\\n");'],text=True)
            parsed = Counter({code:int(n) for n,code in (line.split('x') for line in txt.splitlines())})
            assert parsed == actual
            rows.append(dict(layout=name, jpeg_quality=quality, expected=expected, actual=actual,
                             exact=actual == expected, items=scan['items'], txt=txt, ms=millis,
                             image_sha256=hashlib.sha256(encoded).hexdigest()))
    args.out.write_text(json.dumps(dict(asset_sha256=hashes, provenance="local official-art files in generated layouts", rows=rows), indent=2)+'\n')


if __name__ == '__main__':
    main()
