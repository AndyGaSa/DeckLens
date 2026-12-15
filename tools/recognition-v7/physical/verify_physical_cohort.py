"""Verify local photo locks and emit anonymized development-only count evidence."""
import argparse, csv, hashlib, json
from collections import Counter
from pathlib import Path

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()

def validate(rows, photos, veto):
    found=set()
    event_groups=set()
    source_groups=set()
    regions=[]
    flags=Counter()
    for r in rows:
        digest=r['image_sha256']
        groups=set(r['variant_groups'])
        if digest in (found|veto) or groups & veto:
            raise ValueError('duplicate or protected local photo group')
        if r['domain']!='photo' or r['source_tier']!='editorial_linked_source':
            raise ValueError('cohort requires physical photos with exact editorial source pairs')
        if Path(r['image']).name!=r['image'] or sha(photos/r['image'])!=digest:
            raise ValueError('photo fingerprint mismatch or nonlocal basename')
        if sum(r['expected'].values())!=51:
            raise ValueError('reference does not contain 51 cards')
        local=r['annotations']
        cards=Counter()
        for a in local:
            key=a['reference_code']; n=a['reference_qty']; v=a['visible_qty']
            if min(n,v)<1:
                raise ValueError('invalid quantity')
            cards[key]+=n
            regions.append(dict(case=r['id'],row=a['visual_row'],column=a['visual_column'],
               visible_qty=v,external_qty=n,agrees=v==n,overlap=v>1,standalone=v==1,
               glare_at_photo=('glare' in r['flags']),mixed_print_at_photo=('mixed_print' in r['flags'])))
        diff=Counter(r['expected']); diff.subtract(cards)
        if sum(cards.values())!=50 or sorted(v for v in diff.values() if v)!=[1]:
            raise ValueError('reference and region labels disagree')
        found.add(digest); flags.update(r['flags'])
        event_groups.update(g for g in groups if g.startswith('event:'))
        source_groups.update(g for g in groups if g.startswith('xpost:'))
    return regions, dict(photos=len(found),event_groups=len(event_groups),source_groups=len(source_groups),
       main_deck_regions=len(regions),visible_qty_agrees=sum(r['agrees'] for r in regions),
       overlapping_regions=sum(r['overlap'] for r in regions),standalone_regions=sum(r['standalone'] for r in regions),
       visible_quantities_gt_four=sum(r['visible_qty']>4 for r in regions),flags_by_photo=dict(flags),
       registered_lists=0,protection_list_supplied=bool(veto),method='development only; no scanner, no held-out outcomes')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest',type=Path,required=True)
    p.add_argument('--photos',type=Path,required=True)
    p.add_argument('--veto-fingerprints',type=Path,help='Optional newline-separated SHA256 or source/event group tokens; use protected fingerprints, never protected labels.')
    p.add_argument('--out',type=Path,required=True)
    p.add_argument('--registration-receipt',type=Path,action='append',default=[],
                   help='Sanitized receipt from check_registration.py (repeat if needed).')
    a=p.parse_args()
    veto={ln.strip() for ln in a.veto_fingerprints.read_text().splitlines() if ln.strip()} if a.veto_fingerprints else set()
    rows,summary=validate(json.loads(a.manifest.read_text()),a.photos,veto)
    cases={row['case'] for row in rows}
    official={r['alias'] for item in a.registration_receipt
              for r in json.loads(item.read_text())['cases']
              if r['verified_official_reference']}
    if official-cases:
        raise ValueError('Receipt does not match this cohort')
    summary['registered_lists']=len(official)
    a.out.mkdir(exist_ok=True,parents=True)
    with (a.out/'physical-annotations.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0],lineterminator='\n');w.writeheader();w.writerows(rows)
    (a.out/'physical-summary.json').write_text(json.dumps(summary,indent=2)+'\n')
