"""Cross-check a saved official public result against a private photo manifest.

Map the aliases only after checking event, participant, rank and photo post
against the organizer. Never publish the mapping, full lists, or source HTML.
"""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re


CODE=re.compile(r"(?<![A-Z0-9])(?:OP|ST|EB|PRB|P)\d*-\d{3}(?!\d)")
BLOCK=re.compile(r"<script>self\.__next_f\.push\((.*?)\)</script>",re.S)


def official_rows(html):
    found={}
    for m in BLOCK.finditer(html):
        try:
            block=json.loads(m[1])[1]
        except (ValueError,TypeError,IndexError):
            continue
        if not isinstance(block,str):
            continue
        for match in re.finditer(r'\{"deckId":"[^"]+","author":"[^"]+","rank":\d+,',block):
            d=json.JSONDecoder().raw_decode(block[match.start():])[0]
            key=(d["author"],d["rank"])
            t=Counter()
            for item in d["deckCards"]:
                k=item["cardNumber"]; n=int(item["cardCount"])
                if not CODE.fullmatch(k) or n<1:
                    raise ValueError("Invalid registered card")
                t[k]+=n
            leader=CODE.search(d["thumbnailUrl"].split("/")[-1])
            if not leader or sum(t.values())!=50 or leader[0] in t:
                raise ValueError("Invalid official registered deck")
            t[leader[0]]=1
            if key in found and found[key]!=t:
                raise ValueError("Ambiguous official player and rank")
            found[key]=t
    if not found:
        raise ValueError("Official structured lists not found")
    return found


def verify(entries,aliases,official):
    by_id={r["id"]:r["expected"] for r in entries}
    seen=set()
    out=[]
    for row in aliases:
        loc=(row["author"],row["rank"])
        if loc in seen or not re.fullmatch(r"[a-z0-9-]+",row["alias"]):
            raise ValueError("Invalid or repeated verified mapping")
        seen.add(loc)
        official_deck=official[loc]
        wanted=by_id[row["alias"]]
        diff=sum(official_deck.get(k,0)!=wanted.get(k,0) for k in official_deck.keys()|wanted.keys())
        out.append(dict(alias=row["alias"],official_count=sum(official_deck.values()),editorial_count=sum(wanted.values()),
                        different_codes=diff,verified_official_reference=diff==0))
    return out


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for n in ("official-html","private-manifest","private-aliases","out"):
        p.add_argument("--"+n,type=Path,required=True)
    a=p.parse_args()
    raw=a.official_html.read_bytes()
    checks=verify(json.loads(a.private_manifest.read_text()),json.loads(a.private_aliases.read_text()),
                  official_rows(raw.decode()))
    result=dict(scope="Matching author, rank, event and organizer photo was checked privately. "
                 "Independent registration establishes reference, not visibility of each printed code or training consent.",
                official_html_sha256=hashlib.sha256(raw).hexdigest(),
                verified=sum(r["verified_official_reference"] for r in checks),cases=checks)
    with a.out.open("x") as f:
        json.dump(result,f,indent=2);f.write("\n")
