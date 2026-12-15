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
            leader=CODE.search(d["thumbnailUrl"].split("/")[-1].upper())
            if not leader or sum(t.values())!=50 or leader[0] in t:
                raise ValueError("Invalid official registered deck")
            t[leader[0]]=1
            if key in found and found[key]!=t:
                raise ValueError("Ambiguous official player and rank")
            found[key]=t
    if not found:
        raise ValueError("Official structured lists not found")
    return found
