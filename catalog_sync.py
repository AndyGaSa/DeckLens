"""Incremental official English card releases. Does not rebuild the frozen base."""
import hashlib
import html
import io
import json
import logging
import os
from pathlib import Path
import re
import shutil
import subprocess
import threading
import time

import cv2 as cv
import numpy as np
from PIL import Image

ROOT = Path("cache/card-updates")
SITE = "https://en.onepiece-cardgame.com"
LIST = SITE + "/cardlist/"
BASE = {"ST":37, "OP":18, "EB":5, "PRB":2}
KEY = r"((?:(?:ST|OP|EB|PRB)\d{2,3}|P)-\d{3})(?:_p\d+)?"
DAY = 86400
BATCH = 48
log = logging.getLogger(__name__)


def fetch(url):
    return subprocess.check_output(
        ["curl","-fsSL","--proto-redir","=https","--max-redirs","3","--max-time","16","--max-filesize","8000000",url],
        stderr=subprocess.DEVNULL,timeout=18)


def series(page):
    found = {}
    for value, label in re.findall(r'<option\b[^>]*value="(\d{6})"[^>]*>(.*?)</option>',page,re.S):
        tag = re.search(r'\[(ST|OP|EB|PRB)-(\d{2,3})\]',label)
        if tag and int(tag[2]) > BASE[tag[1]]:
            found[value] = tag[1]+tag[2]
        elif 'promotion card' in label.lower():
            found[value] = "P"
    if not found:
        raise ValueError("No supported series found")
    return found


def parse(page, prefix):
    records = {}
    for block in page.split('<dl class="modalCol" id="')[1:]:
        key = block.split('"',1)[0]
        match = re.fullmatch(KEY,key)
        if not match or match[1].split("-")[0] != prefix:
            continue
        block = block.partition('</dl>')[0]
        info = re.search(r'class="infoCol">(.*?)</div>',block,re.S)
        fields = re.findall(r'<span>([^<>]*)</span>',info[1]) if info else []
        name = re.search(r'class="cardName">([^<>]+)</div>',block)
        color = re.search(r'<h3>Color</h3>([A-Za-z/ ]+)</div>',block)
        cost = re.search(r'<h3>Cost</h3>(\d+)</div>',block)
        if (len(fields)<3 or fields[0]!=match[1] or fields[-1] not in
                ("LEADER","CHARACTER","STAGE","EVENT") or not name or not color
                or f'/cardlist/card/{key}.png' not in block):
            continue
        colors = color[1].replace("/"," ").split()
        if not colors or set(colors)-{"Red","Green","Blue","Purple","Yellow","Black"}:
            continue
        records[key] = dict(id=match[1],key=key,name=html.unescape(name[1]).strip(),
                            color=" ".join(colors),kind=fields[-1].title(),
                            cost=cost[1] if cost else None,
                            url=SITE+f"/images/cardlist/card/{key}.png")
    if not records:
        raise ValueError("Empty or invalid series")
    return records


def write(path, data):
    tmp = path.with_suffix(path.suffix+".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)


def read(name):
    path = ROOT/name
    if not path.exists():
        return {}
    return json.loads(path.read_text())


def revision():
    try:
        return (ROOT/"manifest.json").stat().st_mtime_ns
    except FileNotFoundError:
        return 0


def status():
    return dict(read("status.json"),revision=str(revision()),enabled=enabled())


def install(key, data):
    from geometry import extract
    if not re.fullmatch(KEY,key):
        raise ValueError("Invalid card key")
    with Image.open(io.BytesIO(data),formats=("PNG",)) as image:
        if not (320<=image.width<=1700 and .68<image.width/image.height<.75):
            raise ValueError("Invalid dimensions")
        tile = cv.resize(np.asarray(image.convert("RGB"))[:,:,::-1],(210,294),interpolation=cv.INTER_AREA)
    pts,desc = extract(cv.cvtColor(tile,cv.COLOR_BGR2GRAY),330)
    keep = (pts[:,1]<237) & ((pts[:,1]<118)|(pts[:,1]>166))
    if keep.sum()<12 or tile.std()<12:
        raise ValueError("Insufficient visual evidence")
    buf = io.BytesIO()
    np.savez(buf,pts=pts[keep][:165],desc=desc[keep][:165])
    write(ROOT/(key+".npz"),buf.getvalue())
    write(ROOT/(key+".jpg"),cv.imencode(".jpg",tile,[cv.IMWRITE_JPEG_QUALITY,94])[1].tobytes())


ERRORS = (OSError,ValueError,subprocess.SubprocessError,cv.error,Image.DecompressionBombError)


def run_once(stop):
    import vision
    ROOT.mkdir(parents=True,exist_ok=True)
    records = read("manifest.json")
    state = read("status.json")
    now = int(time.time())
    queue = read("queue.json")
    errors = 0
    known = vision.base_catalog()
    # Existing optional templates also benefit from local thumbnails and SIFT.
    for key,entry in vision.supplemental.entries().items():
        if key not in records:
            queue.setdefault(key,entry)
    if now >= state.get("nextDiscovery",0):
        try:
            try:
                listing = series(fetch(LIST).decode())
            except ERRORS:
                listing = series(fetch(LIST+"?series=569901").decode())
            for value,prefix in listing.items():
                if stop.is_set():
                    return
                try:
                    rows = parse(fetch(LIST+"?series="+value).decode(),prefix)
                    for key,row in rows.items():
                        if key in records or (prefix=="P" and row["id"] in known):
                            continue
                        queue.setdefault(key,row)
                except ERRORS:
                    errors += 1
            if not errors:
                state["lastDiscovery"] = now
        except ERRORS:
            errors += 1
        state["nextDiscovery"] = now + (3600 if errors else DAY)
    write(ROOT/"queue.json",json.dumps(queue).encode())
    changed = False
    for key in list(queue)[:BATCH]:
        if stop.is_set() or shutil.disk_usage(ROOT).free < 1_000_000_000:
            break
        entry = queue.pop(key)
        if key in records:
            continue
        if not re.fullmatch(KEY,key):
            continue
        try:
            data = fetch(SITE+f"/images/cardlist/card/{key}.png")
            install(key,data)
            records[key] = {**entry,"sha256":hashlib.sha256(data).hexdigest()}
            changed = True
        except ERRORS:
            errors += 1
            queue[key] = entry
        if stop.wait(.35):
            break
    if changed:
        write(ROOT/"manifest.json",json.dumps(records).encode())
    write(ROOT/"queue.json",json.dumps(queue).encode())
    state.update(lastRun=now,images=len(records),codes=len({r["id"] for r in records.values()}),
                 pending=len(queue),errors=errors)
    write(ROOT/"status.json",json.dumps(state).encode())


def enabled():
    return os.getenv("DECKLENS_CATALOG_SYNC","1" if os.getenv("HOST")=="0.0.0.0" else "0")=="1"


def start(stop):
    def loop():
        while not stop.wait(5):
            try:
                run_once(stop)
            except Exception:
                log.exception("Catalog update deferred")
            if stop.wait(3595):
                break
    if enabled():
        threading.Thread(target=loop,name="catalog-sync",daemon=True).start()
