"""Small, opt-in case-based learner for the single-process scanner.

Only a server-issued, short-lived ticket can label an observed region.
Descriptors never travel to the browser. Results are suggestions, not edits.
"""

import hashlib
import logging
import os
import secrets
import sqlite3
import time
from collections import OrderedDict, defaultdict
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Literal
from threading import Lock

import cv2 as cv
import numpy as np
from fastapi import HTTPException
from pydantic import BaseModel, Field

from vision import catalog
import quantity
from deck_rules import allowed_copies

DB = Path(os.getenv("DECKLENS_LEARNING_DB", "cache/learning-v1.sqlite3"))
LIMIT = 4096
MAX_TICKETS = 4096
LIFETIME = 90 * 86400
TICKET_TTL = 1800
lock = Lock()
tickets = OrderedDict()
log = logging.getLogger(__name__)
model_lock = Lock()
model_cache = None


class Correction(BaseModel):
    ticket: str = Field(pattern=r"^[a-f0-9]{32}$")
    code: str = Field(pattern=r"^[A-Z0-9]{1,8}-[0-9]{3}$")
    qty: int = Field(ge=1, le=50, strict=True)
    verified: bool = False
    layout: Literal["single_group", "separate_groups"] | None = None


class Submission(BaseModel):
    corrections: list[Correction] = Field(min_length=1, max_length=64)
    consent: bool = False


def identity(secret):
    if (
        not secret
        or len(secret) != 64
        or any(c not in "0123456789abcdef" for c in secret)
    ):
        return None
    return hashlib.sha256(secret.encode()).digest()[:16]


def fingerprint(gray):
    # Binary perceptual embedding. Exclude the DC term (overall brightness).
    patch = cv.resize(gray, (32, 32), interpolation=cv.INTER_AREA)
    freq = cv.dct(np.float32(patch))[:16, :16].ravel()
    freq[0] = 0
    return np.packbits(freq > np.median(freq)).tobytes()


def distance(a, b):
    return (int.from_bytes(a, "little") ^ int.from_bytes(b, "little")).bit_count()


def describe(image, scan):
    """Call under the scan semaphore. Work in the scan's oriented frame."""
    if not scan["items"]:
        return scan
    frame = np.rot90(image, -scan["rotation"])
    h, w = frame.shape[:2]
    # Resize before rotating to avoid a second full-resolution allocation.
    scale = min(1.0, 1600 / max(h, w))
    if scale < 1:
        image = cv.resize(image, None, fx=scale, fy=scale, interpolation=cv.INTER_AREA)
    gray = cv.cvtColor(np.rot90(image, -scan["rotation"]), cv.COLOR_BGR2GRAY)
    h, w = gray.shape
    source = fingerprint(gray)
    for item in scan["items"]:
        if item["excluded"] or item.get("quad") is None or "rawQty" in item:
            continue
        q = np.float32(item["quad"]) * np.float32([w, h])
        if abs(cv.contourArea(q)) < 400:
            continue
        # Include the left/top edges of nearby sleeves or the digital badge.
        matrix = cv.getPerspectiveTransform(
            q, np.float32([[56, 54], [136, 54], [136, 166], [56, 166]])
        )
        crop = cv.warpPerspective(gray, matrix, (146, 177))
        art = crop[57:137, 60:132]
        if art.std() < 10:
            continue
        stack = None
        if (scan["mode"] == "photo" and 1 <= item["qty"] <= 4
                and not item.get("die")
                and catalog().get(item["id"], {}).get("kind") != "Leader"):
            stack = quantity.describe(gray, q)
        item["_features"] = (source, fingerprint(art), fingerprint(crop), stack)
    return scan


@contextmanager
def database():
    with closing(sqlite3.connect(DB, timeout=0.5)) as db, db:
        db.execute("PRAGMA max_page_count=2048")
        db.execute("PRAGMA secure_delete=ON")
        db.execute("""CREATE TABLE IF NOT EXISTS samples (
          author BLOB, source BLOB, face BLOB, context BLOB,
          mode TEXT, original TEXT, count_before INTEGER,
          code TEXT, qty INTEGER, created INTEGER,
          UNIQUE(author,source,face,context,mode,original,count_before))""")
        columns = {row[1] for row in db.execute("PRAGMA table_info(samples)")}
        for name, kind in (
            ("quantity_features", "BLOB"),
            ("label_kind", "TEXT NOT NULL DEFAULT 'legacy'"),
        ):
            if name in columns:
                continue
            try:
                db.execute(f"ALTER TABLE samples ADD COLUMN {name} {kind}")
            except sqlite3.OperationalError as exc:
                if "duplicate column name" not in str(exc):
                    raise
        db.execute(
            "CREATE INDEX IF NOT EXISTS by_card ON samples(mode,original,created)"
        )
        yield db


def agree(neighbors, owner):
    # A browser cannot outvote others by contributing the same photo repeatedly.
    personal = [label for _, author, _, label in neighbors if author == owner]
    if personal:
        return (personal[0], "personal") if len(set(personal)) == 1 else None
    if len({n[3] for n in neighbors}) != 1:
        return None
    for _, a, src, label in neighbors:
        if any(a != b and distance(src, other) >= 16 for _, b, other, _ in neighbors):
            return label, "community"
    return None


def predict(sample, rows, owner, *, allow_count=True):
    _, face, context, _, original, qty = sample
    codes = []
    counts = []
    for author, source, art, scene, previous, target, number in rows:
        d = distance(face, art)
        if d > 34:
            continue
        if original != target and target in catalog():
            codes.append((d, author, source, target))
        # Never extrapolate a count from the card face alone.
        gap = distance(context, scene)
        if allow_count and target == original and qty == previous and gap <= 18 and number != qty:
            counts.append((gap, author, source, number))
    suggestion = {}
    for key, neighbors in (("code", codes), ("qty", counts)):
        if not neighbors:
            continue
        neighbors.sort(key=lambda t: t[0])
        decision = agree([n for n in neighbors if n[0] <= neighbors[0][0] + 10], owner)
        if decision:
            suggestion[key], suggestion["scope"] = decision
            break
    return suggestion


def invalidate_model():
    global model_cache
    with model_lock:
        model_cache = None


def stack_rows(db):
    from idle_training import cases

    rows = db.execute(
        """SELECT author,source,original,count_before,qty,quantity_features,created
           FROM samples WHERE quantity_features IS NOT NULL AND created>=?
           ORDER BY created DESC,rowid DESC LIMIT 256""",
        (time.time() - LIFETIME,),
    ).fetchall()
    return [quantity.Case(*r[:-1]) for r in rows] + cases(), rows


def stack_model(db):
    global model_cache
    import community_v2

    with model_lock:
        now = time.time()
        scope = str(DB)
        if model_cache is None or model_cache[0] != scope or now >= model_cache[1]:
            combined, rows = stack_rows(db)
            model = quantity.train(combined)
            expires = min((r[-1] + LIFETIME for r in rows), default=now + 60)
            model_cache = (scope, min(now + 60, expires), model)
        legacy = model_cache[2]
        if community_v2.enabled():
            # Never serve a saved model after an example expires or is deleted.
            combined, _ = stack_rows(db)
            candidate = community_v2.load_active(combined)
            if candidate is not None:
                return community_v2.WithFallback(candidate, legacy)
        return legacy


def offer(scan, secret=None):
    """Read the latest cases even when the underlying public scan is cached."""
    samples = []
    for c in scan["items"]:
        features = c.pop("_features", None)
        if features and c.get("quad") is not None:
            samples.append((c, (*features[:3], scan["mode"], c["id"], c["qty"]), features[3]))
    if not samples:
        return scan
    try:
        by_card = defaultdict(list)
        model = None
        if DB.exists():
            with database() as db:
                if any(stack for _, _, stack in samples):
                    model = stack_model(db)
                for code in {c["id"] for c, _, _ in samples}:
                    by_card[code] = db.execute(
                        """SELECT author,source,face,context,count_before,code,qty FROM samples
                    WHERE mode=? AND original=? AND created>=? AND label_kind != 'separate_groups'
                      ORDER BY created DESC LIMIT 256""",
                        (scan["mode"], code, time.time() - LIFETIME),
                    ).fetchall()
        owner = identity(secret)
        for c, sample, stack in samples:
            # Personal card-ID suggestions remain available, but not personal
            # tabletop quantity memory. Community quantity uses visual evidence.
            suggestion = predict(sample, by_card[c["id"]], owner,
                                 allow_count=scan["mode"] != "photo")
            if not suggestion and model and stack:
                n = model.decide(stack, c["qty"]) if hasattr(model, "decide") else model.predict(stack)
                if n is not None and n != c["qty"] and abs(n - c["qty"]) == 1:
                    suggestion = {"qty": n, "scope": "community"}
            if suggestion:
                c["suggestion"] = suggestion
            if stack:
                c["verifyQuantity"] = True
        with lock:
            while tickets and next(iter(tickets.values()))[0] < time.monotonic():
                tickets.popitem(last=False)
            for c, sample, stack in samples:
                token = secrets.token_hex(16)
                tickets[token] = (time.monotonic() + TICKET_TTL, sample, stack)
                c["ticket"] = token
            while len(tickets) > MAX_TICKETS:
                tickets.popitem(last=False)
    except sqlite3.Error:
        log.warning("Learning database unavailable. Returning the regular scan.")
    return scan


def contribute(submission, secret):
    author = identity(secret)
    if not submission.consent or not author:
        raise HTTPException(400, "Confirma el envío desde este navegador.")
    now = int(time.time())
    updates = {}
    with lock:
        for fix in submission.corrections:
            record = tickets.get(fix.ticket)
            if not record or record[0] < time.monotonic():
                raise HTTPException(
                    409, "El escaneo ha caducado. Vuelve a analizar la imagen."
                )
            sample = record[1]
            code, qty = sample[-2:]
            stack = record[2]
            separate = fix.layout == "separate_groups"
            verified = bool(fix.verified and not separate and stack and fix.code == code and fix.qty <= 4)
            # Multiple physical groups are evidence about layout, not labels
            # for a one-region quantity model.
            kind = ("separate_groups" if separate else "code" if fix.code != code
                    else "quantity" if qty != fix.qty else "confirmation")
            entry = catalog().get(fix.code)
            if (
                not entry
                or fix.qty > allowed_copies(fix.code)
                or (entry["kind"] == "Leader" and fix.qty != 1)
                or ((code, qty) == (fix.code, fix.qty) and not verified and not separate)
                or fix.ticket in updates
            ):
                raise HTTPException(422, "Revisa los códigos y las cantidades.")
            updates[fix.ticket] = (author, *sample, fix.code, fix.qty, now, stack if verified else None, kind)
        try:
            with database() as db:
                db.execute("DELETE FROM samples WHERE created<?", (now - LIFETIME,))
                recent = db.execute(
                    "SELECT COUNT(*) FROM samples WHERE author=? AND created>?",
                    (author, now - 3600),
                ).fetchone()[0]
                if recent + len(updates) > 100:
                    raise HTTPException(
                        429, "Límite de aportaciones alcanzado. Inténtalo más tarde."
                    )
                db.executemany(
                    """INSERT OR REPLACE INTO samples
                    (author,source,face,context,mode,original,count_before,code,qty,created,quantity_features,label_kind)
                    VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",
                    updates.values(),
                )
                db.execute(
                    "DELETE FROM samples WHERE rowid IN (SELECT rowid FROM samples ORDER BY created DESC,rowid DESC LIMIT -1 OFFSET ?)",
                    (LIMIT,),
                )
        except sqlite3.Error as exc:
            raise HTTPException(
                503, "No se pudieron guardar las correcciones."
            ) from exc
        invalidate_model()
        for ticket in updates:
            tickets.pop(ticket, None)
    return {"accepted": len(updates)}


def forget(secret):
    author = identity(secret)
    if not author:
        raise HTTPException(400, "Falta la clave del navegador.")
    if DB.exists():
        try:
            with lock, database() as db:
                db.execute("DELETE FROM samples WHERE author=?", (author,))
            invalidate_model()
            import community_v2
            community_v2.forget()
        except (sqlite3.Error, OSError) as exc:
            raise HTTPException(503, "No se pudieron borrar las correcciones.") from exc
    return {"deleted": True}


def record_scan(scan):
    """Count successful interactive builds without recording their contents."""
    if not any(not c["excluded"] for c in scan["items"]):
        return
    try:
        with lock, database() as db:
            db.execute(
                "CREATE TABLE IF NOT EXISTS totals (id INTEGER PRIMARY KEY, scans INTEGER)"
            )
            db.execute(
                "INSERT INTO totals VALUES(1,1) ON CONFLICT(id) DO UPDATE SET scans=scans+1"
            )
    except sqlite3.Error:
        log.warning("Scan counter unavailable")


def stats():
    if not DB.exists():
        return {"scans": 0, "corrections": 0}
    try:
        with database() as db:
            has_totals = db.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='totals'"
            ).fetchone()
            scans = (
                db.execute("SELECT COALESCE(SUM(scans),0) FROM totals").fetchone()[0]
                if has_totals
                else 0
            )
            active = db.execute(
                "SELECT COUNT(*) FROM samples WHERE created>=?",
                (time.time() - LIFETIME,),
            ).fetchone()[0]
            return {"scans": scans, "corrections": active}
    except sqlite3.Error:
        return None
