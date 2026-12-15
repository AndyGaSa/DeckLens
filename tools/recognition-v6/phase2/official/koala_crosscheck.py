"""Cross-check public printing provenance for Bandai-only EN/JP mirror rows."""
import argparse,csv,hashlib,json,re
from collections import Counter,defaultdict
from pathlib import Path
from urllib.parse import urlparse
from official_inventory import SCOPED, code
PIN='619965ec198047de519dc6eb098c7a56aed9bd58'
def jlines(p):
 return [json.loads(x) for x in p.read_text().splitlines() if x]
def run(d,out):
 m=json.loads((d/'koala-manifest.json').read_text())
 receipt={'repo':'https://github.com/hotavocado/koala-kollect-data','pin':PIN,'generated_at':m['generated_at'],'inputs':{}}
 results=[]
 for lang in ['en','jp']:
  data={}
  for k in ['printings','printing_locators','printing_products','products']:
   f=d/f'koala-{k}-{lang}.jsonl'
   p=f'data/{k}/{lang}.jsonl'
   raw=hashlib.sha256(f.read_bytes()).hexdigest(); assert raw==m['files'][p]['sha256'],p
   receipt['inputs'][p]=dict(sha256=raw, rows=m['files'][p]['rows'])
   data[k]=jlines(f);assert len(data[k])==m['files'][p]['rows']
  loc={x['printing_key']:x['image_id'] for x in data['printing_locators']}
  product={x['key']:x for x in data['products']}
  printing={x['key']:x for x in data['printings']}
  linked=defaultdict(set)
  for l in data['printing_products']:linked[l['product_key']].add(l['printing_key'])
  for op in [f'OP-{i:02}' for i in range(1,19)]:
   matches=[p for p in product.values() if p.get('code')==op]
   keys=set().union(*(linked[x['key']] for x in matches))
   refs=[printing[k] for k in keys if k in loc and SCOPED.fullmatch(code(loc[k])) and urlparse(printing[k]['image_url']).hostname in {'en.onepiece-cardgame.com','www.onepiece-cardgame.com'}]
   row={'product':op,'locale':lang,'source_url':';'.join(p['product_url'] for p in matches),
        'state':'present' if matches else 'product_not_in_pinned_snapshot',
        'observed_printings':len(refs),'observed_codes':len({code(loc[r['key']]) for r in refs}),
        'other_prefix_printings':sum(not loc[r['key']].startswith(op.replace('-','')+'-') for r in refs),
        'base_variant_claim':sum(r.get('variant')=='base' for r in refs),
        'parallel_variant_claim':sum(r.get('variant')=='parallel' for r in refs),
        'reprint_variant_claim':sum(r.get('variant')=='reprint' for r in refs),
        'explicit_manga_text':sum(bool(re.search(r'\bmanga\b|コミックパラレル',r.get('source_text') or '',re.I)) for r in refs),
        'explicit_promo_rarity':sum(r.get('rarity') in {'P','PR'} for r in refs),
        'explicit_sp_rarity':sum(r.get('rarity') in {'SP','SP CARD','SPカード'} for r in refs),
        'other_variant_label':sum(r.get('variant') not in {'base','parallel','reprint'} for r in refs)}
   results.append(row)
 out.mkdir(parents=True,exist_ok=True)
 with (out/'koala-crosscheck.csv').open('w',newline='') as f:
  w=csv.DictWriter(f,fieldnames=results[0]);w.writeheader();w.writerows(results)
 (out/'koala-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();run(a.root,a.out)
