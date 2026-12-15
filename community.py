"""Small public gallery of eligible X imports; no uploader identity or labels."""

import json
import logging
import re
import sqlite3
import time
from contextlib import closing, contextmanager
from pathlib import Path

from sources import EXAMPLES

DB = Path("cache/community-v1.sqlite3")
MAX_POSTS = 80
MAX_VISIBLE = 40
MAX_PER_DAY = 20
DAYS = 90 * 86400
log = logging.getLogger(__name__)


@contextmanager
def database():
    with closing(sqlite3.connect(DB, timeout=.5)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS posts
            (id TEXT PRIMARY KEY, created INTEGER NOT NULL, entries TEXT NOT NULL)""")
        yield db


def snapshots(result, catalog):
    """Only store safe fields from recognized, public-source deck candidates."""
    post = result["post"]
    pid, author = post["id"], post["author"]
    if not re.fullmatch(r"[0-9]{10,22}", pid) or not re.fullmatch(r"[A-Za-z0-9_]{1,15}", author):
        return []
    if post.get("protected"):
        return []
    photos = [{"file": p["file"]} for p in post["photos"]
              if re.fullmatch(rf"{pid}-[0-3]\.jpg", p["file"])]
    files = {p["file"] for p in photos}
    entries, seen_decks = [], set()
    for scan in [result, *result["alternatives"]]:
        if scan["file"] not in files or scan.get("mode") not in ("photo", "digital"):
            continue
        cards, groups = {}, []
        for c in scan["items"]:
            code, qty = c["id"], c["qty"]
            if code not in catalog or type(qty) is not int or not 1 <= qty <= 50:
                continue
            if not c["excluded"]:
                cards[code] = cards.get(code, 0) + qty
            groups.append({k: c[k] for k in ("id", "qty", "excluded", "quad", "key", "review", "die", "reason") if k in c})
        leads = [code for code in cards if catalog[code]["kind"] == "Leader"]
        main = sum(n for code, n in cards.items() if code not in leads)
        if len(leads) != 1 or cards[leads[0]] != 1 or not 35 <= main <= 55 or len(cards) < 9:
            continue
        signature = tuple(sorted(cards.items()))
        if signature in seen_decks:
            continue
        seen_decks.add(signature)
        entries.append({
            "leader": leads[0], "deck": cards, "author": author,
            "place": "Comunidad", "event": "Importación de X sin verificar",
            "file": scan["file"], "raw": True, "community": True, "items": groups,
            "post": {"id": pid, "author": author, "text": "", "date": post.get("date"), "photos": photos},
            "url": f"https://x.com/{author}/status/{pid}",
            "scan": {"rotation": scan["rotation"], "mode": scan["mode"]},
        })
    accepted = {d["file"] for d in entries}
    for d in entries:
        d["post"]["photos"] = [p for p in photos if p["file"] in accepted]
    return entries


def publish(result, catalog):
    entries = snapshots(result, catalog)
    if not entries:
        return {"status": "ineligible", "entries": []}
    pid = entries[0]["post"]["id"]
    if pid in {x.rsplit("/", 1)[1] for x in EXAMPLES}:
        return {"status": "curated", "entries": []}
    now = int(time.time())
    payload = json.dumps(entries, separators=(",", ":"), ensure_ascii=False)
    if len(payload.encode()) > 120_000:
        return {"status": "ineligible", "entries": []}
    try:
        with database() as db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("DELETE FROM posts WHERE created<=?", (now - DAYS,))
            previous = db.execute("SELECT entries FROM posts WHERE id=?", (pid,)).fetchone()
            if previous:
                return {"status": "existing", "entries": json.loads(previous[0])}
            if db.execute("SELECT COUNT(*) FROM posts WHERE created>?", (now - 86400,)).fetchone()[0] >= MAX_PER_DAY:
                return {"status": "unavailable", "entries": []}
            db.execute("INSERT INTO posts VALUES(?,?,?)", (pid, now, payload))
            db.execute("""DELETE FROM posts WHERE id IN
                (SELECT id FROM posts ORDER BY created DESC,rowid DESC LIMIT -1 OFFSET ?)""",
                (MAX_POSTS,))
        return {"status": "added", "entries": entries}
    except (sqlite3.Error, OSError):
        log.warning("Community gallery write unavailable")
        return {"status": "unavailable", "entries": []}


def feed():
    if not DB.exists():
        return []
    try:
        with database() as db:
            rows = db.execute("SELECT entries FROM posts WHERE created>? ORDER BY created DESC,rowid DESC LIMIT ?",
                              (time.time() - DAYS, MAX_VISIBLE)).fetchall()
        return [entry for row in rows for entry in json.loads(row[0])]
    except (sqlite3.Error, OSError, ValueError):
        log.warning("Community gallery unavailable")
        return []
