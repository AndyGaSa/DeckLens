import argparse,csv,json,hashlib,platform,statistics,time,resource
from pathlib import Path
from collections import Counter
import cv2 as cv
import numpy as np
import vision as v
from physical_count_v4 import normalize, stack_signals, vote
def H(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

ap=argparse.ArgumentParser(description='Offline QA of physical stack disagreement (development diagnostics only)')
ap.add_argument('--inputs', type=Path, required=True)
ap.add_argument('--photos', type=Path, required=True, help='Directory with original private files named <sha256>.jpg')
ap.add_argument('--original-cache', type=Path, required=True)
ap.add_argument('--expanded-cache', type=Path, required=True)
ap.add_argument('--output', type=Path, required=True)
args=ap.parse_args()
locked=json.loads(args.inputs.read_text())
indexes={'original_index':args.original_cache,'expanded_index':args.expanded_cache}
for name, directory in indexes.items():
    for file, expected in locked['indexes'][name].items():
        if H(directory/file)!=expected:
            ap.error('index/control fingerprint does not match: '+name+'/'+file)
out=[]; pics=[]; images={}
for item in locked['regions']:
    sha=item['sha256']
    if item['split']!='development_only' or item['training_eligible'] is not False:
        ap.error('only frozen non-training development fixtures are allowed')
    if sha not in images:
        p=args.photos/(sha+'.jpg')
        if H(p)!=sha:
            ap.error('photo fingerprint does not match: '+item['group'])
        images[sha]=cv.imread(str(p))
    im=images[sha]
    h,w=im.shape[:2]
    q=np.float32(item['quad'])*[w,h]
    out.append(dict(item, rows={}))
    pics.append((im,q))
timings={}
for name,jpeg in [('original',None),('jpeg80',80),('jpeg45',45)]:
 fs=[]; decoded={}; elapsed=[]
 for z,(orig,q) in enumerate(pics):
  idp=out[z]['group']
  if idp not in decoded:
   if jpeg is None: decoded[idp]=orig
   else:
    ok,buf=cv.imencode('.jpg',orig,[cv.IMWRITE_JPEG_QUALITY,jpeg]); assert ok
    decoded[idp]=cv.imdecode(buf,cv.IMREAD_COLOR)
  im=decoded[idp]
  t=time.perf_counter()
  norm=normalize(cv.cvtColor(im,cv.COLOR_BGR2GRAY),np.float32(q))
  ds=stack_signals(*norm[:2],set('BCD')) if norm else {}
  chosen=vote(ds); values=sorted({x['quantity'] for direction in ds.values() for x in direction.values() if x})
  elapsed.append((time.perf_counter()-t)*1000)
  rr=out[z]['rows'].setdefault(name,{})
  rr.update(quantity=(chosen[1] if chosen else None), measured_values=values, disagreement=len(values)>1, within_direction_disagreement=any(len({e['quantity'] for e in methods.values() if e})>1 for methods in ds.values()), directions={d:{m:[e['quantity'],e['offsets']] for m,e in vals.items() if e} for d,vals in ds.items()}, adequate_geom=norm is not None)
  fs.append(v.warp(im,q))
 for label,idx in indexes.items():
  v.ROOT=idx; v.CARDS=idx/'cards'; v.net.cache_clear();v.library.cache_clear()
  d=v.identify(fs)
  for z,arr in enumerate(d):out[z]['rows'][name][label]=[k.split('_')[0] for k,_ in arr[:5]]
 timings[name]={'median':round(statistics.median(elapsed),2),'p95':round(float(np.quantile(elapsed,.95)),2)}

args.output.mkdir(parents=True,exist_ok=True)
fields=['group','region','setting','visible_quantity','occlusion','reflection','ambiguity','quantity_proposal','votes_conflict','within_direction_conflict','direction_votes','original_top1','expanded_top1']
with (args.output/'physical-regions.csv').open('w',newline='') as f:
    writer=csv.DictWriter(f,fieldnames=fields)
    writer.writeheader()
    for x in out:
        for name,a in x['rows'].items():
            writer.writerow({**{k:x[k] for k in fields[:2]+fields[3:7]},
                'setting':name,'quantity_proposal':a['quantity'],'votes_conflict':a['disagreement'],
                'within_direction_conflict':a['within_direction_disagreement'],
                'direction_votes':json.dumps(a['directions'],separators=(',',':')),
                'original_top1':a['original_index'][0],'expanded_top1':a['expanded_index'][0]})
summary={'environment':{'platform':platform.platform(),'python':platform.python_version(),
    'opencv':cv.__version__,'numpy':np.__version__,'peak_rss_kib':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss},
    'inputs_sha256':H(args.inputs),'indexes':locked['indexes'],'conditions':{}}
for name, timing in timings.items():
    pairs=[(x,x['rows'][name]) for x in out if x['visible_quantity'] is not None]
    summary['conditions'][name]={
        'stack_diagnostic_ms':timing,
        'n':len(pairs), 'abstained':sum(a['quantity'] is None for x,a in pairs),
        'correct':sum(a['quantity']==x['visible_quantity'] for x,a in pairs),
        'wrong':sum(a['quantity'] is not None and a['quantity']!=x['visible_quantity'] for x,a in pairs),
        'flags':sum(a['disagreement'] for x,a in pairs),
        'direction_flags':sum(a['within_direction_disagreement'] for x,a in pairs),
        'quantity_changed':sum(a['quantity']!=x['rows']['original']['quantity'] for x,a in pairs),
        'top1_changed_by_index':sum(a['original_index'][0]!=a['expanded_index'][0] for x,a in pairs),
        'top1_changed_by_jpeg_original':sum(a['original_index'][0]!=x['rows']['original']['original_index'][0] for x,a in pairs),
        'top1_changed_by_jpeg_expanded':sum(a['expanded_index'][0]!=x['rows']['original']['expanded_index'][0] for x,a in pairs)}
(args.output/'physical-summary.json').write_text(json.dumps(summary,indent=2)+'\n')
