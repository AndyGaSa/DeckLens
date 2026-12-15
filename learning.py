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
from threading import Lock

import cv2 as cv
import numpy as np
from fastapi import HTTPException
from pydantic import BaseModel, Field

from vision import catalog

DB = Path(os.getenv("DECKLENS_LEARNING_DB", "cache/learning-v1.sqlite3"))
LIMIT = 4096
MAX_TICKETS = 4096
LIFETIME = 90 * 86400
TICKET_TTL = 1800
lock = Lock()
tickets = OrderedDict()
log = logging.getLogger(__name__)


class Correction(BaseModel):
    ticket: str = Field(pattern=r"^[a-f0-9]{32}$")
    code: str = Field(pattern=r"^[A-Z0-9]{1,8}-[0-9]{3}$")
    qty: int = Field(ge=1, le=50, strict=True)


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
        if item["excluded"] or item.get("quad") is None:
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
        item["_features"] = (source, fingerprint(art), fingerprint(crop))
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


def predict(sample, rows, owner):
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
        if target == original and qty == previous and gap <= 18 and number != qty:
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


def offer(scan, secret=None):
    """Read the latest cases even when the underlying public scan is cached."""
    samples = []
    for c in scan["items"]:
        features = c.pop("_features", None)
        if features and c.get("quad") is not None:
            samples.append((c, (*features, scan["mode"], c["id"], c["qty"])))
    if not samples:
        return scan
    try:
        by_card = defaultdict(list)
        if DB.exists():
            with database() as db:
                for code in {c["id"] for c, _ in samples}:
                    by_card[code] = db.execute(
                        """SELECT author,source,face,context,count_before,code,qty FROM samples
                    WHERE mode=? AND original=? AND created>=? ORDER BY created DESC LIMIT 256""",
                        (scan["mode"], code, time.time() - LIFETIME),
                    ).fetchall()
        owner = identity(secret)
        for c, sample in samples:
            suggestion = predict(sample, by_card[c["id"]], owner)
            if suggestion:
                c["suggestion"] = suggestion
        with lock:
            while tickets and next(iter(tickets.values()))[0] < time.monotonic():
                tickets.popitem(last=False)
            for c, sample in samples:
                token = secrets.token_hex(16)
                tickets[token] = (time.monotonic() + TICKET_TTL, sample)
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
            entry = catalog().get(fix.code)
            if (
                not entry
                or (entry["kind"] == "Leader" and fix.qty != 1)
                or (code, qty) == (fix.code, fix.qty)
                or fix.ticket in updates
            ):
                raise HTTPException(422, "Revisa los códigos y las cantidades.")
            updates[fix.ticket] = (author, *sample, fix.code, fix.qty, now)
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
                    "INSERT OR REPLACE INTO samples VALUES(?,?,?,?,?,?,?,?,?,?)",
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
        except sqlite3.Error as exc:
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
