"""Generate private manifest and an anonymized intake receipt from manual source joins.

Requires the V7 check_registration module and V8 private staging. Maps only public
QA evidence; never infer any right to reuse material for model training.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import unicodedata
from check_registration_v8 import official_rows

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def norm(text):
    return ''.join(chr(ord(c)-96) if 'ァ' <= c <= 'ヶ' else c
                   for c in unicodedata.normalize('NFKC', text).casefold())

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--private', required=True, type=Path)
    parser.add_argument('--receipt', required=True, type=Path)
    parser.add_argument('--sha-denylist', action='append', default=[], type=Path)
    args = parser.parse_args()
    base=args.private
    denied=set()
    post_denied=set()
    for path in args.sha_denylist:
        denied.update(re.findall('[0-9a-f]{64}',path.read_text()))
        post_denied.update(re.findall(r'(?<![0-9])[12][0-9]{18}(?![0-9])',path.read_text()))
    rejects=Counter()
    out=[]
    seen_posts=set()
    for line in (base/'map.tsv').read_text().splitlines():
        arena, event, caption_arena, post, rank, printed_author, official_author=line.split()
        printed_author=printed_author.replace('_', ' ')
        if post in seen_posts:
            raise ValueError('Repeated post')
        seen_posts.add(post)
        if post in post_denied:
            rejects['denied_incumbent_or_holdout_post']+=1
            continue
        rank=int(rank)
        raw=base/'registry'/f'{arena}.html'
        post_file=base/'posts'/f'{post}.json'
        row=json.loads(post_file.read_text())['tweet']
        text=row['text']
        place={1:'優勝',2:'準優勝'}[rank]
        if caption_arena not in text or not re.search(fr'(^|\n)\s*{place}[：:]\s*{re.escape(printed_author)}選手',text):
            raise ValueError(f'Caption context mismatch: {arena}')
        if ''.join(norm(printed_author).split())!=''.join(norm(official_author).split()):
            raise ValueError(f'Author mismatch: {arena}')
        data=official_rows(raw.read_text())[(official_author,rank)]
        if sum(data.values())!=51:
            raise ValueError('Wrong registered size')
        name=f'{post}-0.jpg'
        assert len(row['media']['photos'])==1 and row['author']['screen_name'].casefold()=='onepiece_tcg'
        digest=sha(base/'photos'/name)
        if digest in denied:
            rejects['denied_incumbent_or_holdout_image']+=1
            continue
        if digest in {r['image_sha256'] for r in out}:
            rejects['same_image']+=1
            continue
        out.append(dict(id=f'v8-jp:{post}/0',image=name,image_sha256=digest,player=norm(official_author),
                        url=f'https://x.com/ONEPIECE_tcg/status/{post}',source=f'https://d.bandai-tcg-plus.com/opja/tournament/single/{event}',
                        source_sha256=sha(raw),post_receipt_sha256=sha(post_file),variant_groups=[f'event:jp-v8-{event}',f'xpost:{post}'],
                        expected=dict(sorted(data.items())),domain='photo',visibility='registered_only',source_tier='official_registration',
                        training_authorized=False,qa_only=True,
                        provenance='Organizer caption rank/event/participant join to complete Bandai TCG+ registered entry; genuine deck photo visually reviewed; not per-card visual identity evidence.'))
    (base/'official-photo-manifest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
    receipt=dict(candidate_joins=len(seen_posts),registry_photo_joins=len(out),event_groups=len({r['variant_groups'][0] for r in out}),
                 eligibility='Public QA only; no training or redistribution authorization',rejections=dict(rejects),
                 denylist_files=len(args.sha_denylist),image_sha256=[r['image_sha256'] for r in out],
                 registry_sha256=sorted({r['source_sha256'] for r in out}),not_measured=['recognition accuracy','individual front identity','perceptual deduplication'])
    args.receipt.write_text(json.dumps(receipt,indent=2)+'\n')

if __name__=='__main__':
    main()
