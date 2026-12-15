"""Enumerate observed card-print records; incomplete sources do not imply absence."""
import argparse,csv,hashlib,json,re
from collections import Counter,defaultdict
from pathlib import Path
from urllib.parse import urlparse
import numpy as np

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def code_in_scope(code):
    return bool(re.fullmatch(r'(?:OP(?:0[1-9]|1[0-8])|EB0[1-5]|PRB0[12]|ST(?:0[1-9]|[12][0-9]|3[0-6])|P)-\d{3}', code))

def source(url):
    u=urlparse(url or '')
    host=u.hostname or ''
    if host in {'en.onepiece-cardgame.com','www.onepiece-cardgame.com','files.bandai-tcg-plus.com','cp.onepiece-cardgame.com'}:
        return 'Bandai', {'en.onepiece-cardgame.com':'en','www.onepiece-cardgame.com':'ja'}.get(host,'ja' if '/OP-JA/' in u.path else 'unknown')
    if host=='cdn.tcg-m.com':
        return 'TCG-M mirror', 'ja' if '/onepiece_jp/' in u.path else 'en' if '/onepiece_en/' in u.path else 'unknown'
    return ('OPTCG API mirror' if host=='optcgapi.com' else 'Bountypedia mirror' if host=='img.bountypedia.com' else host or 'unknown','unknown')

def available(cat,index,folder,key):
    return (key in cat,key in index,(folder/'cards'/f'{key}.jpg').is_file())

def classify(row):
    if row['asset'] and row['indexed']:
        return 'reference_indexed'
    if row['indexed']:
        return 'indexed_missing_local_asset'
    if row['asset']:
        return 'local_asset_not_indexed'
    return 'verified_snapshot_key_gap' if row['catalogue'] else 'unmapped'

def run(before,after,plan,output):
    output.mkdir(parents=True,exist_ok=True)
    cats=[json.loads((x/'catalog.json').read_text()) for x in (before,after)]
    ik=[]
    for p in (before,after):
        with np.load(p/'index.npz',allow_pickle=False) as data:
            ik.append(set(map(str,data['keys'])))
    staged=json.loads(plan.read_text())
    ks=set(cats[0])|set(cats[1])|ik[0]|ik[1]|{x.stem for folder in (before,after) for x in (folder/'cards').glob('*.jpg')}
    audited={
      'OP11-041_v5mirror':('alternate','en','observed physical-vs-reference V5 dev; mirrored metadata'),
      'OP17-103_v5pcc':('promo_print','unknown','V5 matching PCC render; mirror, language not confirmed'),
      'OP14-037_v5bandai':('promo_print','ja','official Bandai TCG+ sample; V5 physical match'),
      'OP15-113_v5mirror':('alternate','ja','mirror; official Japanese event confirms card code, not identical content hash'),
    }
    rows=[]; by=defaultdict(list)
    for k in sorted(ks):
        c=cats[1].get(k,cats[0].get(k,{})); code=c.get('id',k.split('_',1)[0])
        if not code_in_scope(code):continue
        origin=staged['sources'].get(k,{}).get('url',c.get('url',''))
        provenance,language=source(origin)
        base_c,base_i,base_a=available(cats[0],ik[0],before,k)
        new_c,new_i,new_a=available(cats[1],ik[1],after,k)
        art,language_override,note=audited.get(k,('unknown',None,'not independently verified'))
        row=dict(code=code,print_key=k,art_class=art,language=language_override or language,
            provenance=provenance,source_url=origin,catalogue=new_c,indexed=new_i,asset=new_a,
            base_catalogue=base_c,base_indexed=base_i,base_asset=base_a,
            corrected_development_addition=k in staged['arms']['corrected'],
            asset_sha256=sha(after/'cards'/f'{k}.jpg') if new_a else '',
            classification_note=note)
        row['coverage']=classify(row); rows.append(row);by[code].append(row)
    ledger=[]
    for code,rr in sorted(by.items()):
        ledger.append(dict(code=code,print_keys=len(rr),indexed=sum(x['indexed'] for x in rr),
            unique_asset_bytes=len({x['asset_sha256'] for x in rr if x['asset_sha256']}),
            verified_snapshot_key_gaps=sum(x['coverage']=='verified_snapshot_key_gap' for x in rr),
            observed_languages=';'.join(sorted({x['language'] for x in rr if x['indexed']})),
            verified_art_classes=';'.join(sorted({x['art_class'] for x in rr if x['indexed'] and x['art_class']!='unknown'})),
            world_print_coverage='unknown'))
    compact=['code','print_key','art_class','language','provenance','coverage','base_indexed','indexed']
    for fn,data,fields in [
        ('prints.csv',rows,list(rows[0])),
        ('codes.csv',ledger,list(ledger[0])),
        ('prints-compact.csv',rows,compact),
        ('verified-local-gaps.csv',[x for x in rows if x['coverage']=='verified_snapshot_key_gap'],compact+['source_url']),
    ]:
        with (output/fn).open('w',newline='') as f:
            writer=csv.DictWriter(f,fieldnames=fields,extrasaction='ignore')
            writer.writeheader()
            writer.writerows(data)
    summary=dict(input_hashes={label:{n:sha(folder/n) for n in ('catalog.json','index.npz')}
        for label,folder in [('base',before),('corrected',after)]},plan_sha256=sha(plan),
        code_scope='OP01–18, EB01–05, ST01–36, PRB01–02, numbered promos from frozen sources',
        counts=dict(observed_codes=len(by),codes_with_index=sum(x['indexed']>0 for x in ledger),
            base_indexed_keys=sum(x['base_indexed'] for x in rows),corrected_indexed_keys=sum(x['indexed'] for x in rows),
            indexed_by_language=dict(Counter(x['language'] for x in rows if x['indexed'])),
            indexed_by_art_class=dict(Counter(x['art_class'] for x in rows if x['indexed'])),
            print_states=dict(Counter(x['coverage'] for x in rows))),
        op18=dict(observed_codes=sum(k.startswith('OP18-') for k in by),indexed_codes=sum(k.startswith('OP18-') and any(x['indexed'] for x in rr) for k,rr in by.items()),
            indexed_prints=sum(x['indexed'] and x['code'].startswith('OP18-') for x in rows)),
        exact_byte_dedup_not_art_equivalence=True, worldwide_denominator=None)
    (output/'summary.json').write_text(json.dumps(summary,indent=2,ensure_ascii=False)+'\n')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for n in ('base','corrected','plan','output'):p.add_argument('--'+n,type=Path,required=True)
    a=p.parse_args();run(a.base,a.corrected,a.plan,a.output)
