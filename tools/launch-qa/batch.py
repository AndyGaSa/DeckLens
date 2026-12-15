"""Isolated QA: import through DeckLens, without publishing or analytics."""
import argparse, collections, hashlib, json, os, re, signal, statistics, sys, time
from pathlib import Path

HOME = Path(os.environ.get("DECKLENS_QA_HOME", Path(__file__).resolve().parent)).resolve()
REPO = Path(os.environ.get("DECKLENS_CODE", HOME.parents[1])).resolve()
WORK = Path(os.environ.get("DECKLENS_RUN", REPO)).resolve()
sys.path.insert(0, str(REPO))
os.chdir(WORK)
FINAL = 100

def read_lines(path):
    if path.exists():
        for line in path.read_text().splitlines():
            if line.strip():
                yield json.loads(line)

def emit(path, row):
    with path.open("a") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")

def atomic(path, value):
    tmp=path.with_suffix(".tmp")
    tmp.write_text(json.dumps(value,ensure_ascii=False,indent=2))
    tmp.replace(path)

def pid_for(url):
    m=re.fullmatch(r"https?://(?:www\.)?(?:x|twitter)\.com/[A-Za-z0-9_]{1,15}/status/(\d{10,22})/?(?:[?#].*)?",url)
    return m[1] if m else None

def queue():
    out={}
    for line in (HOME/"links.txt").read_text().splitlines():
        url=line.strip()
        pid=pid_for(url)
        if pid:
            out.setdefault(pid,url.split("?")[0])
    return out

def summary():
    rows=list(read_lines(HOME/"results.jsonl"))
    duration=[r["elapsed"] for r in rows if r["status"]=="scanned"]
    scored=[q for r in rows if r['status']=='scanned' for q in r['builds'] if 'differences' in q]
    independent=[q for q in scored if q.get("reference") in ("independent", "explicit_post")]
    curated=[q for q in scored if q.get("reference")=="curated"]
    summary={
        'at': int(time.time()), 'discovered':len(queue()), 'processed':len(rows),
        'status':dict(collections.Counter(r['status'] for r in rows)),
        'distinct_scanned_photos':len({h for r in rows if r['status']=='scanned' for h in r.get('hashes',[])}),
        'independent_reference_photos':len(independent),
        'independent_exact_photos':sum(not q['differences'] for q in independent),
        'curated_reference_photos':len(curated),
        'curated_exact_photos':sum(not q['differences'] for q in curated),
        'error_reasons':dict(collections.Counter(r.get('error','') for r in rows if r['status']=='error')),
        'complete_predictions_not_truth':sum(q['main']==50 and q['leaders']==1 for r in rows if r['status']=='scanned' for q in r['builds']),
        'median_scan_seconds':round(statistics.median(duration),1) if duration else None,
        'last': [{k:r[k] for k in ('url','status','elapsed')} for r in rows[-3:]],
    }
    atomic(HOME/"progress.json",summary)
    return summary

def timeout(*_):
    raise TimeoutError("Scan exceeded 180s")

def compare(actual, expected):
    return {k:[actual.get(k,0),expected.get(k,0)] for k in sorted(actual.keys()|expected.keys()) if actual.get(k,0)!=expected.get(k,0)}

def score_one(url, refs, independent, known_hashes):
    import app, sources, vision
    from idle_training import explicit_deck
    pid=pid_for(url)
    p=sources.post(url)
    hashes={q['file']:hashlib.sha256((sources.POSTS/q['file']).read_bytes()).hexdigest() for q in p['photos']}
    if all(h in known_hashes for h in hashes.values()):
        return dict(status='duplicate_image',hashes=list(hashes.values()))
    s=app.read(app.Link(url=url))
    cat=vision.catalog()
    explicit=explicit_deck(p["text"],cat) if len(p["photos"])==1 else None
    builds=[]
    for b in [s,*s["alternatives"]]:
        actual=collections.Counter()
        for c in b['items']:
            if not c['excluded']:
                actual[c['id']]+=c['qty']
        leader=sum(v for k,v in actual.items() if cat.get(k,{}).get('kind')=='Leader')
        row=dict(file=b["file"],leaders=leader,main=sum(actual.values())-leader,card_counts=dict(actual),mode=b["mode"],warning=b.get('warning'),boxes=len(b["items"]))
        expected=refs.get(b["file"]) or explicit
        if expected and sum(expected.values())==51 and sum(v for k,v in expected.items() if cat.get(k,{}).get('kind')=='Leader')==1 and all(k in cat for k in expected):
            row['differences']=compare(actual,expected)
            row['reference']=("independent" if b["file"] in independent else "curated") if b["file"] in refs else "explicit_post"
        builds.append(row)
    retained={q['file'] for q in builds}
    for ref,expected in refs.items():
        if ref in hashes and ref not in retained and sum(expected.values())==51 and sum(v for k,v in expected.items() if cat.get(k,{}).get('kind')=='Leader')==1 and all(k in cat for k in expected):
            builds.append(dict(file=ref,leaders=0,main=0,card_counts={},mode='selection_missed',differences=compare({},expected),reference='independent' if ref in independent else 'curated'))
    return dict(status='scanned',builds=builds,hashes=list(hashes.values()))

def run(seconds):
    from examples import examples
    refs={f"{x['id']}-{x['index']}.jpg":x['deck'] for x in examples()}
    if seconds < 1:
        raise ValueError("Duration must be positive")
    until=time.monotonic()+seconds
    last_tick=-float("inf")
    signal.signal(signal.SIGALRM,timeout)
    version = hashlib.sha256(b''.join((REPO/f).read_bytes() for f in ('sources.py','app.py','vision.py','quantity.py','right_stacks.py','refine.py','geometry.py'))).hexdigest()[:12]
    while time.monotonic() < until:
        if time.monotonic()-last_tick>=600:
            print(json.dumps(summary()),flush=True)
            last_tick=time.monotonic()
        existing=list(read_lines(HOME/'results.jsonl'))
        done={x['id'] for x in existing}
        if sum(x['status']=='scanned' for x in existing)>=FINAL:
            break
        todo=next(((pid,url) for pid,url in queue().items() if pid not in done),None)
        if not todo:
            time.sleep(20)
            continue
        if not all(Path('cache',name).exists() for name in ('local.ivf','catalog.json','index.npz','points.npz','model.onnx')):
            time.sleep(10)
            continue
        pid,url=todo
        hashes={h for r in existing for h in r.get('hashes',[])}
        begin=time.monotonic()
        signal.alarm(180)
        try:
            independent = HOME/"references.json"
            extra = json.loads(independent.read_text()) if independent.exists() else {}
            row=score_one(url,{**refs, **extra},extra,hashes)
        except Exception as e:
            row=dict(status='error',error=f'{type(e).__name__}: {e}'[:300])
        finally:
            signal.alarm(0)
        row.update(id=pid,url=url,elapsed=round(time.monotonic()-begin,1),version=version)
        emit(HOME/'results.jsonl',row)
        summary()
        time.sleep(3)
    print(json.dumps(summary()),flush=True)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--seconds',type=int,default=20000)
    parser.add_argument('--summary',action='store_true')
    a=parser.parse_args()
    if a.summary:
        print(json.dumps(summary()))
    else:
        run(a.seconds)
