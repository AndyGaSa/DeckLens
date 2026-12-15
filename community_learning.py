"""Community-learning V4 storage: verifiable corrections, never self-training.

This module is deliberately standalone (standard library only) and is NOT wired
into the production routes yet.  It is the storage/review/export layer that a
future endpoint can call after a server-issued ticket has bound a correction
to a region the scanner actually observed (see ``learning.py`` tickets).

Design rules, in order of importance:

1. A label is only training-eligible when a human supplied it independently:
   a correction, an explicitly verified count, a curated manual transcription
   or an explicit public deck list.  Scanner predictions and accepted
   suggestions are recorded for audit at most, never trained on.
2. No full photos.  At most a small rectified crop, only with a separate,
   explicit crop-training consent, with metadata chunks/segments stripped
   before storage and hard size/dimension caps.
3. Every correction is verifiable after the fact: original and corrected
   code/quantity, crop position (normalised quad), context, image type,
   confidence, allow-listed signals, counter type, model/catalog/scanner
   versions and a content dedup hash.
4. Contradictions are quarantined for review instead of overwriting each
   other; spam is bounded per author and per source; nothing is promoted
   without a held-out evaluation record.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import re
import sqlite3
import struct
import time
from contextlib import closing, contextmanager
from dataclasses import dataclass, field
from pathlib import Path

DB = Path(os.getenv("DECKLENS_COMMUNITY_DB", "cache/community-learning-v4.sqlite3"))
SCHEMA_VERSION = 4
CONSENT_VERSION = "2026-12-15-v4"
LIFETIME = 90 * 86400
MAX_ROWS = 8192
MAX_PER_AUTHOR_HOUR = 100
MAX_PER_SOURCE = 64          # corrections bound to one source fingerprint
MAX_CROP_BYTES = 256 * 1024
MAX_CROP_SIDE = 512          # a rectified card crop, never a full photo
MIN_CROP_SIDE = 32

CODE_RE = re.compile(r"^[A-Z0-9]{1,8}-[0-9]{3}$")
HASH_RE = re.compile(r"^[a-f0-9]{64}$")
VERSION_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+\-]{0,63}$")

IMAGE_TYPES = {"photo", "digital", "x_photo", "upload_photo", "screenshot"}
CONTEXTS = {"isolated", "stack", "grid", "badge", "die", "occluded", "digital_tile"}
COUNTERS = {"none", "die", "badge", "stack_edges", "header_repeat", "ocr", "manual"}
# Provenance that may become training data.  Everything else is audit-only.
TRAINING_PROVENANCE = {"user_correction", "user_verified", "curated_manual",
                       "public_explicit_text"}
AUDIT_ONLY_PROVENANCE = {"suggestion_accepted", "scanner_prediction"}
CONSENT_SCOPES = {"fingerprints", "fingerprints_and_crop"}
SIGNAL_KEYS = {  # allow-list: no free text, no filenames, no identifiers
    "matches": (int, 0, 10000),
    "review": (bool, None, None),
    "die": (bool, None, None),
    "ocr_code_seen": (bool, None, None),
    "reason_code": (str, None, None),
}
REASON_CODES = {"none", "overlap", "repeated_art", "glare", "low_resolution",
                "regional_print", "quantity_uncertain", "other"}


class Rejected(ValueError):
    """A submission that must not be stored (message is user-safe)."""


@dataclass(frozen=True)
class Correction:
    """One human-labelled region.  Hashes are hex SHA-256 of derived data."""

    author_hash: str            # pseudonymous browser hash, never the secret
    source_hash: str            # whole-image fingerprint hash (dedup/grouping)
    face_hash: str              # card-face fingerprint hash
    context_hash: str           # surrounding-context fingerprint hash
    original_code: str
    corrected_code: str
    original_qty: int
    corrected_qty: int
    quad: tuple                 # 4 normalised (x, y) points, oriented frame
    context: str
    image_type: str
    counter: str
    model_version: str
    catalog_version: str
    catalog_hash: str
    scanner_version: str
    provenance: str = "user_correction"
    confidence: float | None = None
    signals: dict = field(default_factory=dict)
    consent_scope: str = "fingerprints"
    consent_version: str = CONSENT_VERSION
    crop: bytes | None = None   # rectified crop only, see module docstring
    crop_consent: bool = False  # separate explicit consent for the crop


# --------------------------------------------------------------------------
# Validation helpers
# --------------------------------------------------------------------------

def _check_hash(name, value):
    if not isinstance(value, str) or not HASH_RE.match(value):
        raise Rejected(f"{name} must be a hex SHA-256 hash")
    return value


def _check_version(name, value):
    if not isinstance(value, str) or not VERSION_RE.match(value):
        raise Rejected(f"{name} is required and must be a plain version string")
    return value


def _clean_signals(signals):
    if not isinstance(signals, dict):
        raise Rejected("signals must be an object")
    unknown = set(signals) - set(SIGNAL_KEYS)
    if unknown:
        raise Rejected(f"unknown signal fields: {sorted(unknown)}")
    out = {}
    for key, value in signals.items():
        kind, lo, hi = SIGNAL_KEYS[key]
        if kind is bool:
            if type(value) is not bool:
                raise Rejected(f"signal {key} must be boolean")
        elif kind is int:
            if type(value) is not int or not lo <= value <= hi:
                raise Rejected(f"signal {key} out of range")
        elif key == "reason_code" and value not in REASON_CODES:
            raise Rejected("reason_code must be a known code, not free text")
        out[key] = value
    return out


def _clean_quad(quad):
    try:
        points = tuple((float(x), float(y)) for x, y in quad)
    except (TypeError, ValueError) as exc:
        raise Rejected("quad must be four normalised points") from exc
    if len(points) != 4 or any(not (0.0 <= v <= 1.0) for p in points for v in p):
        raise Rejected("quad must be four normalised points inside the image")
    # Shoelace area: reject degenerate / whole-image regions (not a crop).
    area = abs(sum(points[i][0] * points[(i + 1) % 4][1]
                   - points[(i + 1) % 4][0] * points[i][1]
                   for i in range(4))) / 2
    if not 0.0005 <= area <= 0.60:
        raise Rejected("quad area is not a single-card region")
    return tuple((round(x, 5), round(y, 5)) for x, y in points)


def strip_crop_metadata(data: bytes) -> tuple[bytes, str, int, int]:
    """Return (clean_bytes, format, width, height) or raise Rejected.

    PNG: keep only IHDR/PLTE/tRNS/IDAT/IEND (drops eXIf, tEXt, iTXt, ...).
    JPEG: drop every APPn segment except a bare JFIF APP0 and all COM
    segments (drops EXIF/GPS/XMP).  Dimensions are parsed from the header so
    a full photo cannot sneak in as a "crop".
    """
    if not data or len(data) > MAX_CROP_BYTES:
        raise Rejected("crop is empty or too large")
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        keep = {b"IHDR", b"PLTE", b"tRNS", b"IDAT", b"IEND"}
        out, pos, width, height = bytearray(data[:8]), 8, None, None
        while pos + 8 <= len(data):
            length = struct.unpack(">I", data[pos:pos + 4])[0]
            kind = data[pos + 4:pos + 8]
            chunk = data[pos:pos + 12 + length]
            if len(chunk) != 12 + length:
                raise Rejected("truncated PNG crop")
            if kind == b"IHDR":
                width, height = struct.unpack(">II", data[pos + 8:pos + 16])
            if kind in keep:
                out += chunk
            pos += 12 + length
            if kind == b"IEND":
                break
        if width is None:
            raise Rejected("PNG crop without IHDR")
        clean, fmt = bytes(out), "png"
    elif data[:2] == b"\xff\xd8":
        out, pos, width, height = bytearray(b"\xff\xd8"), 2, None, None
        while pos + 4 <= len(data):
            if data[pos] != 0xFF:
                raise Rejected("malformed JPEG crop")
            marker = data[pos + 1]
            if marker == 0xDA:  # SOS: entropy data to end, keep verbatim
                out += data[pos:]
                pos = len(data)
                break
            length = struct.unpack(">H", data[pos + 2:pos + 4])[0]
            segment = data[pos:pos + 2 + length]
            if len(segment) != 2 + length:
                raise Rejected("truncated JPEG crop")
            if marker in (0xC0, 0xC1, 0xC2):  # SOF: dimensions
                height, width = struct.unpack(">HH", data[pos + 5:pos + 9])
            is_app = 0xE0 <= marker <= 0xEF
            jfif = marker == 0xE0 and data[pos + 4:pos + 9] == b"JFIF\x00"
            if not is_app and marker != 0xFE or jfif:  # keep non-APP/COM + JFIF
                if marker != 0xFE:
                    out += segment
            pos += 2 + length
        if width is None:
            raise Rejected("JPEG crop without a frame header")
        clean, fmt = bytes(out), "jpeg"
    else:
        raise Rejected("crop must be a PNG or JPEG rectified region")
    if not (MIN_CROP_SIDE <= width <= MAX_CROP_SIDE
            and MIN_CROP_SIDE <= height <= MAX_CROP_SIDE):
        raise Rejected("crop dimensions are not a single-card region "
                       "(full photos are never stored)")
    return clean, fmt, width, height


def validate(c: Correction) -> dict:
    """Validate and normalise one correction into a storable record."""
    if c.provenance in AUDIT_ONLY_PROVENANCE:
        raise Rejected("scanner predictions / accepted suggestions are "
                       "never stored as training labels")
    if c.provenance not in TRAINING_PROVENANCE:
        raise Rejected("unknown label provenance")
    if c.consent_scope not in CONSENT_SCOPES or not c.consent_version:
        raise Rejected("explicit consent (scope + version) is required")
    for name in ("original_code", "corrected_code"):
        if not CODE_RE.match(getattr(c, name) or ""):
            raise Rejected(f"{name} is not a card code")
    for name in ("original_qty", "corrected_qty"):
        value = getattr(c, name)
        if type(value) is not int or not 1 <= value <= 50:
            raise Rejected(f"{name} out of range")
    if (c.original_code, c.original_qty) == (c.corrected_code, c.corrected_qty) \
            and c.provenance != "user_verified":
        raise Rejected("an unchanged prediction is not a correction; "
                       "use explicit user_verified provenance")
    if c.image_type not in IMAGE_TYPES:
        raise Rejected("unknown image_type")
    if c.context not in CONTEXTS:
        raise Rejected("unknown context")
    if c.counter not in COUNTERS:
        raise Rejected("unknown counter type")
    if c.confidence is not None and not (0.0 <= float(c.confidence) <= 1.0):
        raise Rejected("confidence must be within [0, 1]")
    record = {
        "author_hash": _check_hash("author_hash", c.author_hash),
        "source_hash": _check_hash("source_hash", c.source_hash),
        "face_hash": _check_hash("face_hash", c.face_hash),
        "context_hash": _check_hash("context_hash", c.context_hash),
        "original_code": c.original_code, "corrected_code": c.corrected_code,
        "original_qty": c.original_qty, "corrected_qty": c.corrected_qty,
        "quad": _clean_quad(c.quad), "context": c.context,
        "image_type": c.image_type, "counter": c.counter,
        "confidence": None if c.confidence is None else round(float(c.confidence), 4),
        "signals": _clean_signals(c.signals),
        "model_version": _check_version("model_version", c.model_version),
        "catalog_version": _check_version("catalog_version", c.catalog_version),
        "catalog_hash": _check_hash("catalog_hash", c.catalog_hash),
        "scanner_version": _check_version("scanner_version", c.scanner_version),
        "provenance": c.provenance,
        "consent_scope": c.consent_scope,
        "consent_version": _check_version("consent_version", c.consent_version),
        "crop": None, "crop_format": None, "crop_width": None, "crop_height": None,
    }
    if c.crop is not None:
        if not c.crop_consent or c.consent_scope != "fingerprints_and_crop":
            raise Rejected("storing a crop needs its own explicit consent")
        clean, fmt, width, height = strip_crop_metadata(c.crop)
        record.update(crop=clean, crop_format=fmt,
                      crop_width=width, crop_height=height)
    elif c.crop_consent:
        raise Rejected("crop consent given but no crop supplied")
    # Dedup identity: same region + same label + same versions.  Author is
    # deliberately excluded so independent support can be counted, and the
    # corrected label is included so contradictions stay separate rows.
    identity = {k: record[k] for k in (
        "source_hash", "face_hash", "context_hash", "original_code",
        "corrected_code", "original_qty", "corrected_qty", "quad", "context",
        "image_type", "model_version", "catalog_hash", "scanner_version")}
    record["dedup_hash"] = hashlib.sha256(json.dumps(
        identity, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    record["region_key"] = hashlib.sha256(json.dumps(
        {k: identity[k] for k in ("source_hash", "face_hash", "quad")},
        sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    record["crop_hash"] = (hashlib.sha256(record["crop"]).hexdigest()
                           if record["crop"] else None)
    return record


# --------------------------------------------------------------------------
# Storage
# --------------------------------------------------------------------------

@contextmanager
def database(path=None):
    target = Path(path) if path else DB
    if str(target) != ":memory:":
        target.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(target, timeout=0.5)) as db, db:
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA secure_delete=ON")
        db.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
        db.execute("""CREATE TABLE IF NOT EXISTS corrections (
            dedup_hash TEXT PRIMARY KEY, region_key TEXT NOT NULL,
            author_hash TEXT NOT NULL, source_hash TEXT NOT NULL,
            face_hash TEXT NOT NULL, context_hash TEXT NOT NULL,
            original_code TEXT NOT NULL, corrected_code TEXT NOT NULL,
            original_qty INTEGER NOT NULL, corrected_qty INTEGER NOT NULL,
            quad TEXT NOT NULL, context TEXT NOT NULL,
            image_type TEXT NOT NULL, counter TEXT NOT NULL,
            confidence REAL, signals TEXT NOT NULL,
            model_version TEXT NOT NULL, catalog_version TEXT NOT NULL,
            catalog_hash TEXT NOT NULL, scanner_version TEXT NOT NULL,
            provenance TEXT NOT NULL, consent_scope TEXT NOT NULL,
            consent_version TEXT NOT NULL, consented_at INTEGER NOT NULL,
            crop BLOB, crop_format TEXT, crop_width INTEGER,
            crop_height INTEGER, crop_hash TEXT,
            status TEXT NOT NULL DEFAULT 'pending',
            review_note TEXT, created INTEGER NOT NULL,
            expires INTEGER NOT NULL)""")
        db.execute("""CREATE TABLE IF NOT EXISTS support (
            dedup_hash TEXT NOT NULL, author_hash TEXT NOT NULL,
            created INTEGER NOT NULL,
            PRIMARY KEY (dedup_hash, author_hash))""")
        db.execute("""CREATE TABLE IF NOT EXISTS crop_donors (
            dedup_hash TEXT PRIMARY KEY, author_hash TEXT NOT NULL)""")
        db.execute("""CREATE TABLE IF NOT EXISTS evaluations (
            id INTEGER PRIMARY KEY, candidate TEXT NOT NULL,
            dataset_hash TEXT NOT NULL, heldout_rows INTEGER NOT NULL,
            heldout_authors INTEGER NOT NULL, heldout_sources INTEGER NOT NULL,
            baseline_errors INTEGER NOT NULL, candidate_errors INTEGER NOT NULL,
            regressions INTEGER NOT NULL, trained_on_predictions INTEGER NOT NULL,
            reviewer TEXT NOT NULL, created INTEGER NOT NULL)""")
        db.execute("CREATE INDEX IF NOT EXISTS by_region "
                   "ON corrections(region_key, status)")
        db.execute("CREATE INDEX IF NOT EXISTS by_author "
                   "ON corrections(author_hash, created)")
        yield db


def _refresh_status(db, region_key):
    """Quarantine a region whose stored labels disagree; else accept it."""
    labels = db.execute(
        "SELECT DISTINCT corrected_code, corrected_qty FROM corrections "
        "WHERE region_key=? AND status!='rejected'", (region_key,)).fetchall()
    status = "contradicted" if len(labels) > 1 else "accepted"
    db.execute("UPDATE corrections SET status=? WHERE region_key=? "
               "AND status IN ('pending','accepted','contradicted')",
               (status, region_key))
    return status


def store(correction: Correction, *, path=None, now=None) -> dict:
    """Store one validated correction.  Returns dedup/support/status info."""
    record = validate(correction)
    now = int(time.time()) if now is None else int(now)
    with database(path) as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("DELETE FROM corrections WHERE expires<?", (now,))
        db.execute("DELETE FROM support WHERE dedup_hash NOT IN "
                   "(SELECT dedup_hash FROM corrections)")
        recent = db.execute(
            "SELECT COUNT(*) FROM support WHERE author_hash=? AND created>?",
            (record["author_hash"], now - 3600)).fetchone()[0]
        if recent >= MAX_PER_AUTHOR_HOUR:
            raise Rejected("hourly contribution limit reached")
        per_source = db.execute(
            "SELECT COUNT(*) FROM corrections WHERE source_hash=?",
            (record["source_hash"],)).fetchone()[0]
        existing = db.execute("SELECT dedup_hash FROM corrections "
                              "WHERE dedup_hash=?",
                              (record["dedup_hash"],)).fetchone()
        if not existing and per_source >= MAX_PER_SOURCE:
            raise Rejected("too many corrections for one source image")
        if not existing:
            db.execute(
                """INSERT INTO corrections VALUES
                   (:dedup_hash,:region_key,:author_hash,:source_hash,
                    :face_hash,:context_hash,:original_code,:corrected_code,
                    :original_qty,:corrected_qty,:quad,:context,:image_type,
                    :counter,:confidence,:signals,:model_version,
                    :catalog_version,:catalog_hash,:scanner_version,
                    :provenance,:consent_scope,:consent_version,:now,
                    :crop,:crop_format,:crop_width,:crop_height,:crop_hash,
                    'pending',NULL,:now,:expires)""",
                {**record, "quad": json.dumps(record["quad"]),
                 "signals": json.dumps(record["signals"], sort_keys=True),
                 "now": now, "expires": now + LIFETIME})
            db.execute(
                "DELETE FROM corrections WHERE dedup_hash IN (SELECT dedup_hash "
                "FROM corrections ORDER BY created DESC,rowid DESC "
                "LIMIT -1 OFFSET ?)", (MAX_ROWS,))
        if existing and record["crop"] is not None:
            # A later, separately consented crop may enrich the same label;
            # it never replaces a crop that is already stored.
            db.execute(
                "UPDATE corrections SET crop=:crop, crop_format=:crop_format,"
                " crop_width=:crop_width, crop_height=:crop_height,"
                " crop_hash=:crop_hash, consent_scope=:consent_scope "
                "WHERE dedup_hash=:dedup_hash AND crop IS NULL AND status!='rejected'", record)
        if record["crop"] is not None:
            db.execute("INSERT OR IGNORE INTO crop_donors SELECT dedup_hash, "
                       ":author_hash FROM corrections WHERE dedup_hash=:dedup_hash "
                       "AND crop_hash=:crop_hash", record)
        db.execute("DELETE FROM crop_donors WHERE dedup_hash NOT IN "
                   "(SELECT dedup_hash FROM corrections)")
        # Same author re-submitting the same region+label adds no support:
        # one browser cannot manufacture consensus or flood the queue.
        db.execute("INSERT OR IGNORE INTO support VALUES(?,?,?)",
                   (record["dedup_hash"], record["author_hash"], now))
        _refresh_status(db, record["region_key"])
        persisted = db.execute("SELECT status, crop_hash FROM corrections WHERE dedup_hash=?",
                               (record["dedup_hash"],)).fetchone()
        support = db.execute("SELECT COUNT(*) FROM support WHERE dedup_hash=?",
                             (record["dedup_hash"],)).fetchone()[0]
    return {"dedup_hash": record["dedup_hash"], "duplicate": bool(existing),
            "independent_support": support, "status": persisted["status"],
            "crop_stored": persisted["crop_hash"] is not None,
            "crop_hash": persisted["crop_hash"]}


def review_queue(*, path=None, limit=100) -> list[dict]:
    """Contradicted regions awaiting a human decision, oldest first."""
    with database(path) as db:
        rows = db.execute(
            """SELECT region_key, original_code, original_qty,
                      corrected_code, corrected_qty, provenance,
                      model_version, catalog_version, created,
                      (SELECT COUNT(*) FROM support s
                       WHERE s.dedup_hash=c.dedup_hash) AS support
               FROM corrections c WHERE status='contradicted'
               ORDER BY created LIMIT ?""", (limit,)).fetchall()
    return [dict(row) for row in rows]


def resolve(region_key, corrected_code, corrected_qty, *, reviewer, path=None):
    """Human review: keep one label for a region, reject the rest."""
    if not reviewer or not CODE_RE.match(corrected_code or ""):
        raise Rejected("reviewer and a valid winning code are required")
    with database(path) as db:
        db.execute("BEGIN IMMEDIATE")
        won = db.execute(
            "UPDATE corrections SET status='accepted', review_note=? "
            "WHERE region_key=? AND corrected_code=? AND corrected_qty=?",
            (f"reviewed by {reviewer}", region_key,
             corrected_code, corrected_qty)).rowcount
        if not won:
            raise Rejected("no stored label matches the review decision")
        db.execute(
            "UPDATE corrections SET status='rejected', review_note=?,crop=NULL,"
            "crop_format=NULL,crop_width=NULL,crop_height=NULL,crop_hash=NULL,"
            "consent_scope='fingerprints' "
            "WHERE region_key=? AND NOT (corrected_code=? AND corrected_qty=?)",
            (f"superseded in review by {reviewer}", region_key,
             corrected_code, corrected_qty))
        db.execute("DELETE FROM crop_donors WHERE dedup_hash IN "
                   "(SELECT dedup_hash FROM corrections WHERE status='rejected')")
    return {"region_key": region_key, "accepted_rows": won}


def forget(author_hash, *, path=None) -> dict:
    """Erase everything one pseudonymous author contributed."""
    _check_hash("author_hash", author_hash)
    with database(path) as db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("DELETE FROM support WHERE author_hash=?", (author_hash,))
        # Label consensus never grants consent to retain the actual crop.
        db.execute("UPDATE corrections SET crop=NULL,crop_format=NULL,crop_width=NULL,"
                   "crop_height=NULL,crop_hash=NULL,consent_scope='fingerprints' "
                   "WHERE crop IS NOT NULL AND (dedup_hash IN "
                   "(SELECT dedup_hash FROM crop_donors WHERE author_hash=?) "
                   "OR dedup_hash NOT IN (SELECT dedup_hash FROM crop_donors))",
                   (author_hash,))
        db.execute("DELETE FROM crop_donors WHERE author_hash=?", (author_hash,))
        removed = db.execute("DELETE FROM corrections WHERE dedup_hash NOT IN "
                             "(SELECT dedup_hash FROM support)").rowcount
        # The dedup row records its first author: replace that pseudonymous
        # identifier when the donor is erased but independent support remains.
        db.execute("UPDATE corrections SET author_hash=(SELECT MIN(author_hash) "
                   "FROM support WHERE support.dedup_hash=corrections.dedup_hash) "
                   "WHERE author_hash=?", (author_hash,))
        # Regions left with a single label leave quarantine automatically.
        for row in db.execute("SELECT DISTINCT region_key FROM corrections "
                              "WHERE status='contradicted'").fetchall():
            _refresh_status(db, row[0])
    return {"deleted": removed}


# --------------------------------------------------------------------------
# Export for Dot (offline evaluation) and the promotion gate
# --------------------------------------------------------------------------

EXPORT_FIELDS = (
    "dedup_hash", "source_hash", "face_hash", "context_hash",
    "original_code", "corrected_code", "original_qty", "corrected_qty",
    "quad", "context", "image_type", "counter", "confidence", "signals",
    "model_version", "catalog_version", "catalog_hash", "scanner_version",
    "provenance", "consent_scope", "consent_version", "crop_hash",
    "crop_format", "crop_width", "crop_height", "independent_support",
)


def export_rows(*, path=None, now=None) -> list[dict]:
    """Training-eligible rows only: accepted, consented, unexpired.

    Author hashes and crop bytes never leave in the export; Dot receives the
    crop hash so a separately authorised transfer can be verified.
    """
    now = int(time.time()) if now is None else int(now)
    with database(path) as db:
        rows = db.execute(
            """SELECT c.*, (SELECT COUNT(*) FROM support s
                             WHERE s.dedup_hash=c.dedup_hash)
                            AS independent_support
               FROM corrections c
               WHERE c.status='accepted' AND c.expires>=?
               ORDER BY c.dedup_hash""", (now,)).fetchall()
    out = []
    for row in rows:
        if row["provenance"] not in TRAINING_PROVENANCE:
            continue  # belt and braces: audit-only rows can never export
        out.append({key: row[key] for key in EXPORT_FIELDS})
    return out


def export_dot(destination, *, path=None, fmt="jsonl", now=None) -> dict:
    """Write a deterministic Dot export plus a hash manifest beside it."""
    rows = export_rows(path=path, now=now)
    buffer = io.StringIO()
    if fmt == "jsonl":
        for row in rows:
            buffer.write(json.dumps(row, sort_keys=True,
                                    separators=(",", ":")) + "\n")
    elif fmt == "csv":
        writer = csv.DictWriter(buffer, fieldnames=list(EXPORT_FIELDS))
        writer.writeheader()
        writer.writerows(rows)
    else:
        raise Rejected("export format must be jsonl or csv")
    payload = buffer.getvalue().encode()
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(payload)
    manifest = {
        "schema": SCHEMA_VERSION, "format": fmt, "rows": len(rows),
        "sha256": hashlib.sha256(payload).hexdigest(),
        "fields": list(EXPORT_FIELDS),
        "excludes": ["author_hash", "crop_bytes", "full_photos", "metadata"],
        "only": "accepted + consented + human-labelled + unexpired",
    }
    destination.with_suffix(destination.suffix + ".manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n")
    return manifest


def record_evaluation(candidate, *, dataset_hash, heldout_rows,
                      heldout_authors, heldout_sources, baseline_errors,
                      candidate_errors, regressions,
                      trained_on_predictions, reviewer, path=None, now=None):
    """Record a held-out evaluation.  Recording never promotes anything."""
    _check_hash("dataset_hash", dataset_hash)
    if not candidate or not reviewer:
        raise Rejected("candidate and reviewer are required")
    with database(path) as db:
        db.execute(
            "INSERT INTO evaluations (candidate,dataset_hash,heldout_rows,"
            "heldout_authors,heldout_sources,baseline_errors,candidate_errors,"
            "regressions,trained_on_predictions,reviewer,created) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?)",
            (candidate, dataset_hash, heldout_rows, heldout_authors,
             heldout_sources, baseline_errors, candidate_errors, regressions,
             int(bool(trained_on_predictions)), reviewer,
             int(time.time()) if now is None else int(now)))
    return promotion_gate(candidate, path=path)


def promotion_gate(candidate, *, path=None,
                   min_rows=30, min_authors=8, min_sources=20) -> dict:
    """A candidate may be promoted only with a clean held-out win.

    This function only *reports* eligibility; deploying/promoting stays a
    separate, explicit human action outside this module.
    """
    with database(path) as db:
        row = db.execute(
            "SELECT * FROM evaluations WHERE candidate=? "
            "ORDER BY created DESC,id DESC LIMIT 1", (candidate,)).fetchone()
    if row is None:
        return {"candidate": candidate, "eligible": False,
                "reasons": ["no held-out evaluation recorded"]}
    reasons = []
    if row["trained_on_predictions"]:
        reasons.append("candidate was trained on scanner predictions")
    if row["heldout_rows"] < min_rows:
        reasons.append(f"held-out rows {row['heldout_rows']} < {min_rows}")
    if row["heldout_authors"] < min_authors:
        reasons.append(f"held-out authors {row['heldout_authors']} < {min_authors}")
    if row["heldout_sources"] < min_sources:
        reasons.append(f"held-out sources {row['heldout_sources']} < {min_sources}")
    if row["regressions"]:
        reasons.append(f"{row['regressions']} held-out regressions")
    if row["candidate_errors"] >= row["baseline_errors"]:
        reasons.append("no held-out improvement over the baseline")
    return {"candidate": candidate, "eligible": not reasons,
            "reasons": reasons, "dataset_hash": row["dataset_hash"],
            "reviewer": row["reviewer"]}
