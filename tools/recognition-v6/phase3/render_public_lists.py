"""Generate supplemental digital controls from independently published deck lists."""
import argparse
from collections import Counter
import hashlib
from html.parser import HTMLParser
import json
from pathlib import Path
import re

from PIL import Image, ImageDraw, ImageFont


PREFIX = re.compile(r"(?:(?:OP|EB|ST|PRB)\d{2}|P)-\d{3}")
EVENTS = (395, 415, 431, 432, 433, 434, 430)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


class Lists(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows = []
        self.current = None
        self.capture_name = False
        self.player = ""

    def handle_starttag(self, tag, attrs):
        if tag != "div":
            return
        d = dict(attrs)
        cls = d.get("class", "").split()
        if "decklist-toggle" in cls:
            self.capture_name, self.player = True, ""
        if "decklist" in cls and d.get("data-id", "").isdigit():
            label = re.sub(r"^\s*\d+(?:st|nd|rd|th)\s+", "", self.player).strip()
            self.current = (int(d["data-id"]), label, [])
            self.rows.append(self.current)
        if "decklist-card" in cls and self.current is not None:
            code, count = d.get("data-id", ""), d.get("data-count", "")
            if PREFIX.fullmatch(code) and count.isdigit() and int(count) > 0:
                self.current[2].append((code, int(count)))

    def handle_data(self, data):
        if self.capture_name:
            self.player += data

    def handle_endtag(self, tag):
        if tag == "div" and self.capture_name:
            self.capture_name = False


def normalized(pairs, catalogue):
    cards = dict(pairs)
    if len(cards) != len(pairs) or sum(cards.values()) != 51:
        return None
    if not all(c in catalogue for c in cards):
        return None
    if sum(q for c, q in cards.items() if catalogue[c]["kind"] == "Leader") != 1:
        return None
    return cards


def signature(cards):
    return hashlib.sha256(json.dumps(cards, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def image_for(path, cards, cache, index, mixed):
    width, height, margin, gap, columns = 130, 182, 38, 21, 6
    rows = (len(cards)+columns-1)//columns
    im = Image.new("RGB", (columns*width+(columns-1)*gap+margin*2,
                           rows*height+(rows-1)*gap+margin*2), (25, 30, 43))
    draw = ImageDraw.Draw(im)
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 24)
    except OSError:
        font = ImageFont.load_default(size=24)
    kind_counts = Counter()
    for i, (code, qty) in enumerate(cards.items()):
        pos = (margin+(i%columns)*(width+gap), margin+(i//columns)*(height+gap))
        key = code
        if mixed and i%3==1 and index.get(code):
            key = index[code][0]
        if key != code:
            kind_counts["alternate_tiles"] += 1
        with Image.open(cache/"cards"/(key+".jpg")) as card:
            im.paste(card.convert("RGB").resize((width,height), Image.Resampling.LANCZOS),pos)
        x, y = pos[0]+width-13, pos[1]+13
        draw.ellipse((x-17,y-17,x+17,y+17),fill=(10,10,14),outline=(245,245,245),width=2)
        draw.text((x,y),str(qty),font=font,fill="white",anchor="mm")
    im.save(path, quality=91, optimize=False)
    return dict(kind_counts)


def generate(html, cache, old, destination, maximum):
    import numpy as np
    if maximum < 1:
        raise ValueError("Positive per-event limit required")
    cat = json.loads((cache/"catalog.json").read_text())
    with np.load(cache/"index.npz",allow_pickle=False) as index:
        keys = sorted(map(str,index["keys"]))
    distinct = {}
    for key in keys:
        code = key.split("_",1)[0]
        if code != key and code in cat and (cache/"cards"/(key+".jpg")).exists():
            distinct.setdefault(code,[]).append(key)
    old_signatures = {signature(x["expected"]) for x in json.loads(old.read_text())}
    seen = set(old_signatures)
    destination.mkdir(exist_ok=False)
    images = destination/"photos"
    images.mkdir()
    rows, receipts = [], []
    for event in EVENTS:
        source = html/f"{event}.html"
        if not source.exists():
            continue
        page = Lists()
        page.feed(source.read_text())
        taken = 0
        source_url = f"https://onepiece.limitlesstcg.com/tournaments/{event}/decklists"
        for ordinal, player, pairs in page.rows:
            cards = normalized(pairs,cat)
            if not cards or any(not (cache/"cards"/(c+".jpg")).exists() for c in cards):
                continue
            digest = signature(cards)
            if digest in seen:
                continue
            seen.add(digest)
            mixed = taken%2==1
            name = f"render-limitless-{event}-{ordinal}.jpg"
            file = images/name
            obs = image_for(file,cards,cache,distinct,mixed)
            rows.append(dict(id=name[:-4], image=name, image_sha256=sha(file),
                             player=player or f"limitless-{event}-{ordinal}", player_aliases=[],
                             url=source_url, source=source_url, variant_groups=[f"limitless-event-{event}"],
                             source_kind="rendered", rendered_from_list=True, domain="digital",
                             visibility="visible", locale="en", ordinal=ordinal,
                             reference_kind="published_compiled_tournament_list",
                             tags=["local_render", "circle_layout_synthetic"] +
                                  (["mixed_reference_arts"] if obs.get("alternate_tiles") else []),
                             training_allowed=False, expected=cards))
            taken += 1
            if taken>=maximum:
                break
        receipts.append(dict(event=event, source=source_url, sha256=sha(source), parsed=len(page.rows),accepted=taken))
    (destination/"private-candidates.json").write_text(json.dumps(rows,indent=2)+"\n")
    (destination/"receipt.json").write_text(json.dumps(dict(genuine_public_originals=0,
        verified_public_lists_rendered=len(rows), source_platform="Limitless tournament decklists",
        catalog_sha256=sha(cache/"catalog.json"), old_manifest_sha256=sha(old),events=receipts),indent=2)+"\n")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for n in ("html", "cache", "old", "out"):
        parser.add_argument("--"+n,type=Path,required=True)
    parser.add_argument("--per-event",type=int,default=5)
    o=parser.parse_args()
    generate(o.html,o.cache,o.old,o.out,o.per_event)


if __name__=="__main__":
    main()
