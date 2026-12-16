"""Aggregate activity by UTC day. No identifiers, images, or inferred users."""

import logging
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

DB = Path("cache/activity-v1.sqlite3")
RETENTION = 90
STAGES = {"opens", "attempts", "results", "exports", "partial", "empty",
          "error_import", "error_file", "error_busy", "error_other",
          "from_x", "from_github", "from_other", "from_direct"}
EDIT_FIELDS = ("added", "removed", "raised", "lowered")
EDIT_KINDS = {f"edit_{mode}_{field}" for mode in ("digital", "photo")
              for field in (*EDIT_FIELDS, "lists")}
KINDS = EDIT_KINDS | STAGES | {"scans", "x_imports", "shared", "labels"}
log = logging.getLogger(__name__)


def day():
    return datetime.now(timezone.utc).date()


@contextmanager
def database():
    with closing(sqlite3.connect(DB, timeout=.2)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS daily
            (day TEXT NOT NULL, kind TEXT NOT NULL, count INTEGER NOT NULL,
             PRIMARY KEY (day,kind))""")
        db.execute("CREATE TABLE IF NOT EXISTS started (id INTEGER PRIMARY KEY, day TEXT NOT NULL)")
        yield db


def record(kind, count=1):
    if kind not in KINDS or type(count) is not int or count < 1:
        return
    _record_many({kind: count})


def record_edits(mode, changes):
    """Only day totals. This is noisy feedback, never a training label."""
    if mode not in ("photo", "digital") or set(changes) != set(EDIT_FIELDS):
        return
    if not all(type(v) is int and 0 <= v <= 64 for v in changes.values()):
        return
    if not any(changes.values()):
        return
    _record_many({f"edit_{mode}_{k}": v for k, v in {**changes, "lists": 1}.items() if v})


def _record_many(values):
    try:
        today = day()
        with database() as db:
            db.execute("INSERT OR IGNORE INTO started VALUES(1,?)", (today.isoformat(),))
            db.executemany("""INSERT INTO daily VALUES(?,?,?)
                ON CONFLICT(day,kind) DO UPDATE SET count=count+excluded.count""",
                [(today.isoformat(), k, v) for k, v in values.items()])
            db.execute("DELETE FROM daily WHERE day<?",
                       ((today - timedelta(days=RETENTION)).isoformat(),))
    except (sqlite3.Error, OSError):
        log.warning("Activity counter unavailable")


def report():
    today = day()
    buckets = {(today-timedelta(days=i)).isoformat(): dict.fromkeys(sorted(KINDS), 0)
               for i in reversed(range(14))}
    started = None
    if DB.exists():
        try:
            with database() as db:
                row = db.execute("SELECT day FROM started WHERE id=1").fetchone()
                started = row[0] if row else None
                for d, key, count in db.execute(
                    "SELECT day,kind,count FROM daily WHERE day BETWEEN ? AND ?",
                    (next(iter(buckets)), today.isoformat())
                ):
                    if key in KINDS:
                        buckets[d][key] = count
        except (sqlite3.Error, OSError):
            log.warning("Activity report unavailable")
    return {"started": started, "timezone": "UTC",
            "days": [dict(day=d, **counts) for d, counts in buckets.items()]}
