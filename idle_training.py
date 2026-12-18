"""One bounded background job. Never self-label from scanner predictions."""

import fcntl
import hashlib
import logging
import os
import re
import shutil
import signal
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from collections import Counter
from contextlib import closing, contextmanager
from functools import lru_cache
from pathlib import Path

import europe
import quantity
from deck_rules import allowed_copies

ROOT = Path("cache")
DB = ROOT / "idle-training-v1.sqlite3"
INTERVAL = 1800
IDLE_FOR = 180
MAX_RUNTIME = 95
LIFETIME = 90 * 86400
PRIORITY_PROFILES = ("dogxwisdom", "sstorm_tcg", *[h.lower() for h in europe.PROFILES])
log = logging.getLogger(__name__)
foreground = 0.0


def note_activity():
    global foreground
    foreground = time.monotonic()


def enabled():
    return os.getenv("DECKLENS_IDLE_WORKER", "1" if os.getenv("HOST") == "0.0.0.0" else "0") == "1"


@contextmanager
def database():
    with closing(sqlite3.connect(DB, timeout=.5)) as db, db:
        db.execute("""CREATE TABLE IF NOT EXISTS queue
            (id TEXT PRIMARY KEY, url TEXT, state TEXT NOT NULL, time INTEGER NOT NULL)""")
        db.execute("""CREATE TABLE IF NOT EXISTS labels
            (id TEXT NOT NULL, author BLOB NOT NULL, photo BLOB NOT NULL,
             code TEXT NOT NULL, guessed INTEGER NOT NULL, truth INTEGER NOT NULL,
             features BLOB NOT NULL, time INTEGER NOT NULL, PRIMARY KEY (id,code))""")
        db.execute("""CREATE TABLE IF NOT EXISTS state
            (key TEXT PRIMARY KEY, val INTEGER NOT NULL)""")
        db.execute("""CREATE TABLE IF NOT EXISTS quality
            (id TEXT PRIMARY KEY, version TEXT NOT NULL, exact INTEGER NOT NULL,
             missing INTEGER NOT NULL, extra INTEGER NOT NULL, quantities INTEGER NOT NULL)""")
        yield db


def remember(db, key, value):
    db.execute("INSERT INTO state VALUES(?,?) ON CONFLICT(key) DO UPDATE SET val=excluded.val",
               (key, value))


def previous(db, key, default=0):
    row = db.execute("SELECT val FROM state WHERE key=?", (key,)).fetchone()
    return row[0] if row else default


def cases():
    if not DB.exists():
        return []
    try:
        with database() as db:
            rows = db.execute("""SELECT author,photo,code,guessed,truth,features FROM labels
                WHERE time >= ? ORDER BY time DESC,id,code LIMIT 384""",
                (time.time() - LIFETIME,)).fetchall()
        return [quantity.Case(*row) for row in rows]
    except (sqlite3.Error, OSError):
        return []


@lru_cache(maxsize=1)
def _scanner_code_version():
    digest = hashlib.sha256()
    for name in ("app.py","vision.py","crimson.py","stack_review.py","leader_review.py","fan_layout.py","instances.py","pose_net.py","pose27.npz","print_runs.py","right_stacks.py","refine.py","geometry.py","print_index.py","print_index.npz","strips.py","glare.py","repeated.py","physical_review.py","photo_fusion.py","patch_reader.py","print_anchors.py","stack_cnn.py","stack_cnn.npz","stack_consensus.py","consensus.npz","sleeve_grid.py","promo_vectors.npz","gap_review.py","tilted_rows.py","title_bands.npz","pile_reader.py","piles.npz","stack_geometry.py","physical_fronts.py","regional.py","art_match.py","kaizoku.py","printed_code.py","digital_corner.py","requirements.txt"):
        digest.update(Path(__file__).with_name(name).read_bytes())
    digest.update(os.getenv("DECKLENS_PHYSICAL_V28", "1").encode())
    digest.update(os.getenv("DECKLENS_PHYSICAL_V28_DECREASES", "0").encode())
    digest.update(os.getenv("DECKLENS_PHYSICAL_V29", "1").encode())
    digest.update(os.getenv("DECKLENS_STACK_CNN", "1").encode())
    digest.update(os.getenv("DECKLENS_PRINT_ANCHORS", "1").encode())
    digest.update(os.getenv("DECKLENS_PRINT_INDEX", "1").encode())
    digest.update(os.getenv("DECKLENS_PATCH_READER", "1").encode())
    digest.update(os.getenv("DECKLENS_PHOTO_FUSION", "1").encode())
    digest.update(os.getenv("DECKLENS_QR_RETRY", "1").encode())
    digest.update(os.getenv("DECKLENS_STACK_CONSENSUS", "1").encode())
    digest.update(os.getenv("DECKLENS_SLEEVE_GRID", "1").encode())
    digest.update(os.getenv("DECKLENS_GAP_REVIEW", "1").encode())
    digest.update(os.getenv("DECKLENS_PILE_READER", "1").encode())
    digest.update(os.getenv("DECKLENS_ART_MATCH", "1").encode())
    digest.update(os.getenv("DECKLENS_KAIZOKU", "1").encode())
    digest.update(os.getenv("DECKLENS_KAIZOKU_ENHANCE", "1").encode())
    return digest.hexdigest()


def scanner_version():
    import regional

    digest = hashlib.sha256(_scanner_code_version().encode())
    digest.update(repr(regional.signature()).encode())
    return digest.hexdigest()[:16]


def score_scan(scan, truth):
    counts = Counter()
    for c in scan["items"]:
        if not c["excluded"]:
            counts[c["id"]] += c["qty"]
    expected, actual = set(truth), set(counts)
    missing = len(expected - actual)
    extra = len(actual - expected)
    wrong = sum(counts[code] != truth[code] for code in expected & actual)
    return int(not (missing or extra or wrong)), missing, extra, wrong


def quality_snapshot(db):
    n, exact, missing, extra, wrong = db.execute(
        """SELECT COUNT(*), SUM(exact), SUM(missing), SUM(extra), SUM(quantities)
           FROM quality WHERE version=?""", (scanner_version(),)
    ).fetchone()
    return {"photos": n, "exact": exact or 0, "missing_codes": missing or 0,
            "extra_codes": extra or 0, "wrong_counts": wrong or 0,
            "reference": "curated_development"}


def summary():
    out = {"enabled": enabled(), "verified": 0, "pending": 0, "samples": 0,
           "last_run": None, "promoted": False, "checked": 0, "source_available": None,
           "priority_profiles": list(PRIORITY_PROFILES), "quality": None}
    if not DB.exists():
        return out
    try:
        with database() as db:
            tally = dict(db.execute("SELECT state, COUNT(*) FROM queue GROUP BY state"))
            source = db.execute("SELECT val FROM state WHERE key='discovery_success'").fetchone()
            dev = dict(db.execute("SELECT state, COUNT(*) FROM queue WHERE id LIKE 'dev15:%' GROUP BY state"))
            out["awaitingReview"] = tally.get("review",0)
            out["development"] = dict(total=len(development()), verified=dev.get("verified",0),
                                      checked=dev.get("checked",0), retry=dev.get("retry",0))
            out.update(verified=tally.get("verified", 0), pending=tally.get("pending", 0),
                       checked=tally.get("checked", 0), source_available=bool(source[0]) if source else None,
                       samples=db.execute("SELECT COUNT(*) FROM labels").fetchone()[0],
                       last_run=previous(db, "last_run") or None,
                       promoted=bool(previous(db, "promoted")),
                       quality=quality_snapshot(db))
    except (sqlite3.Error, OSError):
        pass
    return out


def explicit_deck(text, catalog):
    """Only explicit one-line counts and codes, never an OCR/photo guess."""
    deck = {}
    for line in text.splitlines():
        match = re.fullmatch(r"\s*(\d{1,2})\s*[x×]\s*([A-Z0-9]{1,8}-\d{3})\s*", line, re.I)
        if not match:
            continue
        qty, code = int(match[1]), match[2].upper()
        if code in deck or code not in catalog or not 1 <= qty <= allowed_copies(code):
            return None
        deck[code] = qty
    leaders = [code for code in deck if catalog[code]["kind"] == "Leader"]
    if len(leaders) != 1 or deck[leaders[0]] != 1 or sum(deck.values()) != 51:
        return None
    return deck


def labels_for(scan, truth, catalog, *, seed=False):
    if scan["mode"] != "photo":
        return []
    leader = next((code for code in truth if catalog.get(code, {}).get("kind") == "Leader"), None)
    rows = [c for c in scan["items"] if not c["excluded"]]
    leaders = {c["id"] for c in rows if catalog.get(c["id"], {}).get("kind") == "Leader"}
    if not leader or (leaders != {leader} and (not seed or leaders)):
        return []
    extras = Counter(c["id"] for c in rows)
    # A full text list and photo from the same post can still represent
    # different variants. Require strong agreement on distinct card IDs.
    overlap = set(extras) & set(truth)
    if len(overlap - {leader}) < 7 or len(overlap) / max(len(extras), len(truth)) < (.57 if seed else .78):
        return []
    samples = []
    for c in rows:
        code = c["id"]
        qty = truth.get(code, 0)
        features = c.get("_features")
        if (code != leader and extras[code] == 1 and c.get("matches", 0) >= 6
                and 1 <= qty <= 4 and 1 <= c["qty"] <= 4 and features and features[3]):
            samples.append((features[0], code, c["qty"], qty, features[3]))
    return samples


def enqueue(db, urls, now):
    from sources import parse_url
    for url in urls:
        try:
            handle, pid = parse_url(url)
        except (ValueError, TypeError):
            continue
        db.execute("INSERT OR IGNORE INTO queue VALUES(?,?,?,?)",
                   (pid, f"https://x.com/{handle}/status/{pid}", "pending", now))


def profile_order(examples):
    handles = {url.split("/", 1)[0].lower() for url in examples}
    return [h for h in PRIORITY_PROFILES if h in handles] + sorted(handles - set(PRIORITY_PROFILES))


def discover(db, now):
    from sources import EXAMPLES, timeline
    if now - previous(db, "last_discovery") < 6*3600:
        return False
    handles = profile_order([*EXAMPLES, *europe.PROFILES])
    i = previous(db, "competitive_profile") % len(handles)
    remember(db, "competitive_profile", i+1)
    remember(db, "last_discovery", now)
    db.commit()  # a timeout or interrupted job does not retry the same profile repeatedly
    try:
        enqueue(db, timeline(handles[i]), now)
        remember(db, "discovery_success", 1)
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
        remember(db, "discovery_success", 0)
        log.info("Configured public X profile is unavailable; no retry this cycle")
    return True


def analyze_photo(path):
    import cv2 as cv
    import learning
    from app import read_print
    cv.setNumThreads(1)
    im = cv.imread(str(path))
    if im is None or im.shape[0] * im.shape[1] > 26000000:
        return None
    return learning.describe(im, read_print(im, "auto"))


def try_seed(db, now, get_catalog):
    from examples import examples
    priority = {handle: index for index, handle in enumerate(PRIORITY_PROFILES)}
    ordered = sorted(examples(), key=lambda e: priority.get(e["author"].lower(), len(priority)))
    for example in ordered:
        pid = example["id"]
        key = "seed:" + example["scan_key"]
        processed = db.execute("SELECT 1 FROM queue WHERE id=?", (key,)).fetchone()
        evaluate = example["extra"] is None and not db.execute(
            "SELECT 1 FROM quality WHERE id=? AND version=?", (key, scanner_version())
        ).fetchone()
        if processed and not evaluate:
            continue
        photo = ROOT / "posts" / f"{pid}-{example['index']}.jpg"
        if not photo.is_file():
            continue
        scan = analyze_photo(photo)
        if not processed:
            out = labels_for(scan, example["deck"], get_catalog(), seed=True) if scan else []
            store(db, key, example["author"], out, now, url=example["url"])
        if evaluate:
            result = scan or {"items": []}
            db.execute("INSERT OR REPLACE INTO quality VALUES(?,?,?,?,?,?)",
                       (key, scanner_version(), *score_scan(result, example["deck"])))
        return True
    return False


@lru_cache(maxsize=1)
def development():
    import json
    return [row for name in ("development15.json", "eu22.json", "eu25.json")
            for row in json.loads(Path(__file__).with_name(name).read_text())]


@contextmanager
def temporary_posts():
    # The worker is an isolated subprocess. Restore paths even on failed fetches.
    import sources
    with tempfile.TemporaryDirectory(prefix="idle-x-", dir=ROOT) as folder:
        old = sources.POSTS
        try:
            sources.POSTS = Path(folder)
            yield sources.POSTS
        finally:
            sources.POSTS = old


def match_reference(folder, post, row):
    from sources import parse_url
    owner, pid = parse_url(row["url"])
    if (post.get("protected") or post.get("id") != pid
            or str(post.get("author")).lower() != owner.lower()):
        return None
    index = row.get("index", 0)
    if type(index) is not int or not 0 <= index <= 3:
        return None
    filename = f"{pid}-{index}.jpg"
    if not any(p["file"] == filename for p in post["photos"]):
        return None
    path = folder / filename
    return path if hashlib.sha256(path.read_bytes()).hexdigest() == row["sha256"] else None


def try_development(db, now, get_catalog):
    """One frozen development reference per idle job, independent of profile discovery."""
    import sources
    for row in development():
        url = row["url"]
        owner, pid = sources.parse_url(url)
        # Digital layouts are offline evaluation only, never physical pile labels.
        if row.get("kind") == "digital":
            continue
        key = "dev15:"+pid
        if row.get("index"):
            key += f"-{row['index']}"
        status = db.execute("SELECT state,time FROM queue WHERE id=?", (key,)).fetchone()
        if status and (status[0] != "retry" or now-status[1] < 86400):
            continue
        # Reserve before network access. A killed job cannot monopolize the queue.
        db.execute("INSERT OR REPLACE INTO queue VALUES(?,?,?,?)", (key,url,"retry",now))
        db.commit()
        try:
            with temporary_posts() as folder:
                path = match_reference(folder, sources.post(url), row)
                if not path:
                    remember(db, "dev15_mismatch", previous(db,"dev15_mismatch")+1)
                    return True
                catalog = get_catalog()
                truth = explicit_deck("\n".join(f"{n}x{code}" for code,n in row["truth"].items()), catalog)
                if not truth:
                    return True
                scan = analyze_photo(path)
                if not scan:
                    return True
                samples = labels_for(scan, truth, catalog)
                store(db, key, owner, samples, now, url)
                db.execute("INSERT OR REPLACE INTO quality VALUES(?,?,?,?,?,?)",
                           (key, scanner_version(), *score_scan(scan,truth)))
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
            log.info("Development photo unavailable, retry after 24 hours")
        return True
    return False


def try_public(db, now, get_catalog):
    from sources import parse_url
    import sources
    entry = db.execute("SELECT id,url FROM queue WHERE state='pending' ORDER BY time,id LIMIT 1").fetchone()
    if not entry:
        return False
    pid, url = entry
    parse_url(url)
    owner = None
    samples = []
    # Public discovery never adds a gallery post or leaves downloaded images
    # in the production upload cache. Only revocable derived labels remain.
    with temporary_posts():
        try:
            p = sources.post(url)
            owner = p["author"]
            catalog = get_catalog()
            deck = explicit_deck(p["text"], catalog)
            if not deck and not p.get("protected") and owner.lower() in PRIORITY_PROFILES:
                from datetime import datetime, timezone
                day = datetime.fromtimestamp(((int(pid) >> 22) + 1288834974657)/1000,timezone.utc).date()
                if europe.match(owner, day, p["text"]):
                    # Only queue the public URL. Verify its image and list separately.
                    db.execute("UPDATE queue SET state='review',time=? WHERE id=?", (now,pid))
                    return True
            if deck and not p.get("protected"):
                candidates = []
                for photo in p["photos"][:2]:
                    if not re.fullmatch(rf"{pid}-[0-3]\.jpg", photo["file"]):
                        continue
                    scan = analyze_photo(sources.POSTS / photo["file"])
                    result = labels_for(scan, deck, catalog) if scan else []
                    if result:
                        candidates.append(result)
                if len(candidates) == 1:
                    samples = candidates[0]
        except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError):
            log.info("Public example unavailable")
    store(db, pid, owner or "unknown", samples, now, url=url)
    return True


def store(db, key, handle, samples, now, url):
    owner = hashlib.sha256(("public-deck:" + handle.lower()).encode()).digest()[:16]
    db.executemany("INSERT OR REPLACE INTO labels VALUES(?,?,?,?,?,?,?,?)",
                   [(key, owner, *row, now) for row in samples])
    db.execute("INSERT OR REPLACE INTO queue VALUES(?,?,?,?)",
               (key, url, "verified" if samples else "checked", now))
    db.execute("""DELETE FROM labels WHERE rowid IN
        (SELECT rowid FROM labels ORDER BY time DESC,rowid DESC LIMIT -1 OFFSET 384)""")
    db.execute("""DELETE FROM queue WHERE rowid IN
        (SELECT rowid FROM queue ORDER BY time DESC,rowid DESC LIMIT -1 OFFSET 192)""")


def one_job():
    from vision import catalog
    now = int(time.time())
    with database() as db:
        remember(db, "last_run", now)
        db.execute("DELETE FROM labels WHERE time<?", (now - LIFETIME,))
        db.execute("DELETE FROM queue WHERE time<?", (now - LIFETIME,))
        db.commit()
        from community import feed
        # Public links people already chose to share may be checked, but
        # their private data and any community edits are not used as labels.
        enqueue(db, (d.get("url") for d in feed() if d.get("community")), now)
        discover(db, now)
        cycle = previous(db, "sample_order")
        remember(db, "sample_order", cycle + 1)
        db.commit()
        if cycle % 3 == 0:
            try_seed(db, now, catalog) or try_development(db, now, catalog) or try_public(db, now, catalog)
        elif cycle % 3 == 1:
            try_development(db, now, catalog) or try_public(db, now, catalog) or try_seed(db, now, catalog)
        else:
            try_public(db, now, catalog) or try_seed(db, now, catalog) or try_development(db, now, catalog)
    # This makes the validation run in the background too, not just on a
    # later user request. The scanner uses the same held-out model gate.
    import learning
    with learning.database() as db:
        promoted = learning.stack_model(db) is not None
    with database() as db:
        remember(db, "promoted", int(promoted))


def stop_process(proc):
    try:
        os.killpg(proc.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        proc.wait(timeout=2)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.wait(timeout=2)


def can_start(now, last_run):
    if now - foreground < IDLE_FOR or time.time() - last_run < INTERVAL:
        return False
    if shutil.disk_usage(ROOT).free < 1_000_000_000:
        return False
    if os.getloadavg()[0] >= max(1.0, (os.cpu_count() or 2) * .5):
        return False
    try:
        used = int(Path("/sys/fs/cgroup/memory.current").read_text())
        limit = int(Path("/sys/fs/cgroup/memory.max").read_text())
        if used > limit * .6:
            return False
    except (ValueError, OSError):
        pass
    return True


def run(stop):
    if stop.wait(25):
        return
    while not stop.is_set():
        try:
            with open(ROOT / ".idle-training.lock", "a") as lease:
                try:
                    fcntl.flock(lease, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    if stop.wait(30):
                        return
                    continue
                info = summary()
                if can_start(time.monotonic(), info["last_run"] or 0):
                    env = dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1", OMP_THREAD_LIMIT="1")
                    # Recover temporary downloads left by an interrupted prior run.
                    for folder in ROOT.glob("idle-x-*"):
                        if folder.is_dir() and not folder.is_symlink():
                            shutil.rmtree(folder, ignore_errors=True)
                    with subprocess.Popen([sys.executable, "-m", "idle_training", "--one"],
                                          env=env, start_new_session=True) as proc:
                        deadline = time.monotonic() + MAX_RUNTIME
                        while proc.poll() is None:
                            if stop.wait(.7) or time.monotonic() - foreground < IDLE_FOR or time.monotonic() >= deadline:
                                stop_process(proc)
                                break
                    for folder in ROOT.glob("idle-x-*"):
                        if folder.is_dir() and not folder.is_symlink():
                            shutil.rmtree(folder, ignore_errors=True)
        except (sqlite3.Error, OSError, subprocess.SubprocessError):
            log.warning("Background learning postponed")
        if stop.wait(30):
            return


def start():
    stop = threading.Event()
    runner = threading.Thread(target=run, args=(stop,), name="decklens-idle-learning", daemon=True)
    if enabled():
        runner.start()
    return stop, runner


if __name__ == "__main__" and sys.argv[1:] == ["--one"]:
    os.nice(12)
    one_job()
