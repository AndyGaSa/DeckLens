"""Audit metadata from frozen DeckLens & pinned Bandai-derived pack snapshots."""
import argparse,csv,hashlib,json,re
from collections import Counter,defaultdict
from pathlib import Path
import numpy as np
SCOPED=re.compile(r'^OP(?:0[1-9]|1[0-8])-\d{3}$')
CATS=('normal_key','aa_parallel_claim','manga_claim','promo_claim','sp_claim','reprint_claim','unknown')
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def load(p):return json.loads(p.read_bytes())
def code(k):return k.partition('_')[0]
def classes(key,rec,official=False):
 # Labels are not exclusive: manga or alternate can also be reprints.
 label=rec.get('name','') or ''
 rarity=rec.get('rarity','') or ''
 s=set()
 if key==code(key):s.add('normal_key')
 if re.search(r'\b(?:Parallel|Alternate Art)\b',label,re.I):s.add('aa_parallel_claim')
 if re.search(r'\bManga\b',label,re.I):s.add('manga_claim')
 if re.search(r'\bPromo(?:tional)?\b',label,re.I) or rarity.lower() in {'promo','promotion'}:s.add('promo_claim')
 if re.search(r'\bSP\b',label,re.I) or re.search(r'\bSP\b|special card',rarity,re.I):s.add('sp_claim')
 if re.search(r'\bReprint\b',label,re.I):s.add('reprint_claim')
 if not s:s.add('unknown')
 return s

def run(root,receipt,anchors,cache,out):
 out.mkdir(parents=True,exist_ok=True)
 indexed=set()
 with np.load(cache/'index.npz',allow_pickle=False) as ff:indexed=set(map(str,ff['keys']))
 cat=load(cache/'catalog.json')
 official_rows=load(receipt)
 frozen=defaultdict(list)
 for k in sorted(set(cat)|indexed):
  if SCOPED.fullmatch(code(k)): frozen[code(k)[:4]].append((k,classes(k,cat.get(k,{}))))
 receipts=[]
 compared=defaultdict(set)
 for rec in official_rows['paths']:
  if rec['status']!='retrieved':
   receipts.append(rec);continue
  p=root/(rec['repo'].split('/')[-1]+'-'+rec['lang'])/(rec['pack']+'.json')
  if sha(p)!=rec['sha256']:raise ValueError(f'Bad source fingerprint for {rec["repo"]}/{rec["lang"]}/{rec["pack"]}')
  rows=load(p)
  valid=[r for r in rows if SCOPED.fullmatch(code(r['id']))]
  keys={r['id'] for r in valid}
  cross={r['id'] for r in valid if code(r['id'])[:4]!=rec['set']}
  codes={code(k) for k in keys}
  seen=Counter(c for r in valid for c in classes(r['id'],r,True))
  indexed_codes={code(k) for source in frozen.values() for k,_ in source if k in indexed}
  compared[rec['repo'],rec['lang'],rec['set']]=keys
  receipts.append(rec|{'prefix_codes':len({c for c in codes if c[:4]==rec['set']}),
             'product_codes':len(codes),'product_print_ids':len(keys),'product_reprinted_prefix_print_ids':len(cross),
             'playable_codes_aligned':len(codes&indexed_codes),'raw_ids_aligned':len(keys&indexed),
             'missing_raw_id_count':len(keys-indexed),'missing_playable_id_count':len(codes-indexed_codes),
             'derived_registry_explicit_SP':seen['sp_claim'],'untagged_variant_records':seen['unknown']})
 matrix=[]
 for op in [f'OP{i:02}' for i in range(1,19)]:
  rr=frozen[op]; idx=[(k,aa) for k,aa in rr if k in indexed]
  r={'code_prefix':op,'local_catalog_keys':sum(k in cat for k,_ in rr),'local_indexed_keys':len(idx),
   'local_indexed_codes':len({code(k) for k,_ in idx}),'local_exact_key_gaps':sum(k in cat and k not in indexed for k,_ in rr)}
  for t in CATS:r['local_indexed_'+t]=sum(t in aa for _,aa in idx)
  for repo in ('buhbbl/punk-records','Kuroro1990/OPTCG'):
   en=compared.get((repo,'english',op)); ja=compared.get((repo,'japanese',op))
   name=repo.split('/')[-1].lower().replace('-','_')
   r[name+'_en_records']=len(en) if en else None
   r[name+'_ja_records']=len(ja) if ja else None
   r[name+'_en_ja_shared_raw_ids']=len(en&ja) if en and ja else None
  matrix.append(r)
 def csvout(name,records):
  fields=list(dict.fromkeys(k for r in records for k in r))
  with (out/name).open('w',newline='') as f:
   writer=csv.DictWriter(f,fieldnames=fields);writer.writeheader();writer.writerows(records)
 csvout('op01-op18-inventory.csv',matrix); csvout('official-derived-comparison.csv',receipts)
 direct=load(anchors)
 summary={'frozen_catalog_sha256':sha(cache/'catalog.json'),'frozen_index_sha256':sha(cache/'index.npz'),
 'source_generated_utc':official_rows['source_generated_utc'],'direct_official_anchor_confirmed':sum(r['status']=='verified_example' for r in direct),
 'direct_official_anchor_total':len(direct),'derived_pack_reads':sum(x['status']=='retrieved' for x in receipts),
 'derived_pack_expected':len(receipts),'local_totals':dict(Counter({k:sum(r[k] for r in matrix) for k in matrix[0] if k.startswith('local_')})),
 'caveats':['Code prefix is not product of reissue.','Mirrors have same vendored lineage, not independent attestations.',
 'Raw ID agreement is not image alignment nor exact art coverage.', 'Classes allow overlap; catalog metadata is not evidence that a specific print existed.',
 'normal_key describes an unsuffixed catalog key only. Initial layout versus reprint remains unverified.',
 'No corpus cases and no holdouts read.']}
 (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__)
 for name in ('root','receipt','anchors','cache','out'):p.add_argument('--'+name,type=Path,required=True)
 a=p.parse_args();run(a.root,a.receipt,a.anchors,a.cache,a.out)
