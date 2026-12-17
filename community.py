"""Public X imports and their explicitly shared, browser-owned revisions."""

import hashlib
import hmac
import json
import logging
import re
import sqlite3
import time
from contextlib import closing, contextmanager
from pathlib import Path

from fastapi import HTTPException
from pydantic import BaseModel, Field

from deck_rules import allowed_copies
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
            (id TEXT PRIMARY KEY, created INTEGER NOT NULL, entries TEXT NOT NULL, owner BLOB)""")
        if not any(row[1] == "owner" for row in db.execute("PRAGMA table_info(posts)")):
            try:
                db.execute("ALTER TABLE posts ADD COLUMN owner BLOB")
            except sqlite3.OperationalError as e:
                if "duplicate column name" not in str(e):
                    raise
        yield db


def snapshots(result, catalog, *, drafts=False):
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
        if scan.get("kaizoku") and any(not c["excluded"] and c["id"] not in catalog for c in scan["items"]):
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
        if not 35 <= main <= 55 or len(cards) < 9:
            continue
        if not (drafts and not leads) and (len(leads)!=1 or cards[leads[0]]!=1):
            continue
        if any(qty > allowed_copies(code) for code, qty in cards.items()):
            continue
        signature = tuple(sorted(cards.items()))
        if signature in seen_decks:
            continue
        seen_decks.add(signature)
        entries.append({
            "leader": leads[0] if leads else None, "deck": cards, "author": author,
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


def publisher(secret):
    if not secret or not re.fullmatch(r"[a-f0-9]{64}", secret):
        return None
    return hashlib.sha256(secret.encode()).digest()


def same_owner(first, second):
    return bool(first and second and hmac.compare_digest(first, second))


def visible(entries, owner=False):
    return [e for e in entries if owner or e.get("leader") or e.get("manual")]


def lookup(pid, secret=None):
    if not DB.exists():
        return None
    try:
        with database() as db:
            row = db.execute("SELECT entries,owner FROM posts WHERE id=? AND created>?",
                             (pid, time.time() - DAYS)).fetchone()
        if row:
            own = same_owner(row[1], publisher(secret))
            entries = visible(json.loads(row[0]), own)
            if entries:
                return {"status":"existing","entries":entries,"canReview":own}
    except (sqlite3.Error, OSError, ValueError):
        log.warning("Community revision lookup unavailable")
    return None


class ReviewedGroup(BaseModel):
    code: str = Field(pattern=r"^[A-Z0-9]{1,8}-[0-9]{3}$")
    qty: int = Field(ge=1, le=50, strict=True)
    index: int | None = Field(default=None, ge=0, le=160, strict=True)


class Review(BaseModel):
    post_id: str = Field(pattern=r"^[0-9]{10,22}$")
    file: str = Field(pattern=r"^[0-9]{10,22}-[0-3]\.jpg$")
    version: int = Field(ge=0, le=10000, strict=True)
    groups: list[ReviewedGroup] = Field(min_length=1, max_length=51)


def save_review(body, secret, catalog):
    owner = publisher(secret)
    if not owner or not DB.exists():
        raise HTTPException(403, "Abre el enlace desde el navegador que lo compartió.")
    try:
        with database() as db:
            db.execute("BEGIN IMMEDIATE")
            row = db.execute("SELECT entries,owner FROM posts WHERE id=? AND created>?",
                             (body.post_id, time.time() - DAYS)).fetchone()
            if not row or not same_owner(row[1], owner):
                raise HTTPException(403, "Abre el enlace desde el navegador que lo compartió.")
            entries = json.loads(row[0])
            entry = next((e for e in entries if e["file"] == body.file), None)
            if entry is None:
                raise HTTPException(404, "El mazo ya no está en Torneos.")
            if entry.get("manual", {}).get("version", 0) != body.version:
                raise HTTPException(409, "La revisión cambió. Vuelve a abrir el mazo.")
            counts, seen = {}, set()
            for group in body.groups:
                if group.code not in catalog or (group.index is not None and
                        (group.index >= len(entry["items"]) or group.index in seen)):
                    raise HTTPException(422, "Revisa las cartas antes de publicar.")
                if group.index is not None:
                    seen.add(group.index)
                counts[group.code] = counts.get(group.code, 0) + group.qty
            leaders = [code for code in counts if catalog[code]["kind"] == "Leader"]
            if (len(leaders) != 1 or counts[leaders[0]] != 1 or sum(counts.values()) != 51
                    or any(qty > allowed_copies(code) for code, qty in counts.items())):
                raise HTTPException(422, "La revisión pública necesita un líder y 50 cartas con cantidades válidas.")
            if not entry["leader"]:
                entry["leader"] = leaders[0]
            entry["manual"] = {"groups": [g.model_dump() for g in body.groups],
                               "deck": counts, "leader": leaders[0], "version": body.version + 1}
            updated = json.dumps(entries, separators=(",", ":"), ensure_ascii=False)
            db.execute("UPDATE posts SET entries=? WHERE id=?", (updated, body.post_id))
        return {"entries": entries, "canReview": True}
    except (sqlite3.Error, OSError, ValueError) as e:
        raise HTTPException(503, "No se pudo guardar la revisión pública.") from e


def publish(result, catalog, secret=None):
    entries = snapshots(result, catalog, drafts=bool(publisher(secret)))
    pid = result["post"]["id"]
    if not entries:
        return lookup(pid, secret) or {"status": "ineligible", "entries": []}
    owner = publisher(secret)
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
            previous = db.execute("SELECT entries,owner FROM posts WHERE id=?", (pid,)).fetchone()
            if previous:
                existing_owner = previous[1]
                if existing_owner is None and owner:
                    db.execute("UPDATE posts SET owner=? WHERE id=? AND owner IS NULL", (owner, pid))
                    existing_owner = owner
                own = same_owner(existing_owner, owner)
                prior = visible(json.loads(previous[0]), own)
                return {"status": "existing" if prior else "ineligible", "entries":prior,"canReview":own}
            if db.execute("SELECT COUNT(*) FROM posts WHERE created>?", (now - 86400,)).fetchone()[0] >= MAX_PER_DAY:
                return {"status": "unavailable", "entries": []}
            db.execute("INSERT INTO posts (id,created,entries,owner) VALUES(?,?,?,?)", (pid, now, payload, owner))
            db.execute("""DELETE FROM posts WHERE id IN
                (SELECT id FROM posts ORDER BY created DESC,rowid DESC LIMIT -1 OFFSET ?)""",
                (MAX_POSTS,))
        return {"status": "added" if visible(entries) else "draft", "entries": entries, "canReview": owner is not None}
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
        return [entry for row in rows for entry in visible(json.loads(row[0]))]
    except (sqlite3.Error, OSError, ValueError):
        log.warning("Community gallery unavailable")
        return []
