"""Opt-in X mention worker. Run one worker on a persistent DeckLens volume."""
import hashlib
import logging
import os
import re
import sqlite3
import threading
import time
from pathlib import Path

import requests
from requests_oauthlib import OAuth1

log = logging.getLogger("uvicorn.error")
API = "https://api.x.com/2"


def public_decks(handle, pid, live):
    import app
    import sharing
    import community

    def links():
        return [(slug, entry) for index in range(4)
                if (entry := sharing.public_entry(slug := f"{pid}-{index}"))]

    cached = links()
    if cached:
        return cached
    scan = app.read(app.Link(url=f"https://x.com/{handle}/status/{pid}"))
    if scan["post"]["id"] != pid or scan["post"].get("protected"):
        return []
    if not live:
        return [(e["file"][:-4], e) for e in community.snapshots(scan, app.v.catalog())]
    shared = community.publish(scan, app.v.catalog())
    if shared["status"] == "unavailable":
        raise RuntimeError("Gallery unavailable")
    return links()


def message(origin, decks, english):
    if not decks:
        return ("No shareable deck found. Try a clear photo with the leader visible."
                if english else "No encontré un mazo publicable. Prueba con una foto clara que incluya al líder.")
    lines = ["DeckLens · View / TXT" if english else "DeckLens · Ver / TXT"]
    for slug, entry in decks:
        data = entry.get("manual") or entry
        leader = data.get("leader")
        counts = data.get("deck") or {}
        total = sum(n for code, n in counts.items() if code != leader)
        warning = total != 50 or (not entry.get("manual") and any(
            c.get("review") and not c.get("excluded") for c in entry.get("items", [])))
        label = leader if leader and re.fullmatch(r"[A-Z0-9-]{1,14}", leader) else "?"
        lines.append(f"{label} {total}/50{' *' if warning else ''} {origin}/mazo/{slug}")
    lines.append("Check scan · * needs review" if english else "Revisa el escaneo · * dudoso")
    return "\n".join(lines)


def source(tweet, includes, bot):
    users = {u["id"]: u for u in includes.get("users", []) if u.get("protected") is False}
    author = tweet["author_id"]
    mentions = tweet.get("entities", {}).get("mentions", [])
    if author == bot["id"] or author not in users or not any(
            m["username"].lower() == bot["username"].lower() for m in mentions):
        return
    refs = {r["type"]: r["id"] for r in tweet.get("referenced_tweets", [])}
    if "retweeted" in refs:
        return
    target = tweet
    if not tweet.get("attachments", {}).get("media_keys"):
        pid = refs.get("replied_to") or refs.get("quoted")
        target = next((t for t in includes.get("tweets", []) if t["id"] == pid), None)
    if not target or target.get("author_id") not in users:
        return
    if not target.get("attachments", {}).get("media_keys"):
        return
    handle = users[target["author_id"]]["username"]
    if re.fullmatch(r"[A-Za-z0-9_]{1,15}", handle) and re.fullmatch(r"[0-9]{10,22}", target["id"]):
        return handle, target["id"]


class Worker:
    def __init__(self, db, client, origin, live):
        self.db, self.client, self.origin, self.live = db, client, origin, live
        self.bot = None
        with db:
            db.execute("CREATE TABLE IF NOT EXISTS cursor(id TEXT PRIMARY KEY, since_id TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS jobs(id TEXT PRIMARY KEY, actor TEXT, stamp REAL, state TEXT)")

    def get(self, path, **params):
        response = self.client.get(API + path, params=params, timeout=20)
        response.raise_for_status()
        return response.json()

    def process(self, tweet, includes):
        target = source(tweet, includes, self.bot)
        if not target:
            return
        mid = tweet["id"]
        actor = hashlib.sha256(tweet["author_id"].encode()).hexdigest()
        with self.db:
            self.db.execute("DELETE FROM jobs WHERE stamp < ?", (time.time()-86400,))
            if self.db.execute("SELECT 1 FROM jobs WHERE id=?", (mid,)).fetchone():
                return
            if self.db.execute("SELECT 1 FROM jobs WHERE actor=? AND stamp>?",
                               (actor, time.time()-300)).fetchone():
                return
            if self.db.execute("SELECT COUNT(*) FROM jobs").fetchone()[0] >= 100:
                return
        english = tweet.get("lang") == "en" or bool(re.search(r"\ben\b", tweet.get("text", ""), re.I))
        body = message(self.origin, public_decks(*target, self.live), english)
        if not self.live:
            log.info("X preview: %s", body)
            return
        # Commit before sending. A timeout may mean X already accepted the reply.
        with self.db:
            if not self.db.execute("INSERT OR IGNORE INTO jobs VALUES(?,?,?,?)",
                                   (mid, actor, time.time(), "sending")).rowcount:
                return
        response = self.client.post(API + "/tweets", timeout=20,
                                    json={"text": body, "reply": {"in_reply_to_tweet_id": mid}})
        if response.status_code == 429:
            with self.db:
                self.db.execute("DELETE FROM jobs WHERE id=?", (mid,))
        response.raise_for_status()
        with self.db:
            self.db.execute("UPDATE jobs SET state='sent' WHERE id=?", (mid,))

    def poll(self):
        if not self.bot:
            self.bot = self.get("/users/me")["data"]
        uid = self.bot["id"]
        key = uid + ("-live" if self.live else "-preview")
        row = self.db.execute("SELECT since_id FROM cursor WHERE id=?", (key,)).fetchone()
        path = f"/users/{uid}/mentions"
        if not row:
            # Never answer historical mentions when enabling a new account.
            first = self.get(path, max_results=5)
            latest = first.get("meta", {}).get("newest_id")
            if not latest and first.get("meta", {}).get("result_count") != 0:
                raise ValueError("Missing timeline metadata")
            with self.db:
                self.db.execute("INSERT INTO cursor VALUES(?,?)", (key, latest))
            return
        params = {"max_results": 100, "tweet.fields": "author_id,entities,referenced_tweets,attachments,lang",
                  "expansions": "author_id,referenced_tweets.id,referenced_tweets.id.author_id",
                  "user.fields": "protected,username"}
        if row[0]:
            params["since_id"] = row[0]
        pages = []
        while True:
            page = self.get(path, **params)
            pages.append(page)
            token = page.get("meta", {}).get("next_token")
            if not token:
                break
            params["pagination_token"] = token
        for page in reversed(pages):
            for tweet in reversed(page.get("data", [])):
                try:
                    self.process(tweet, page.get("includes", {}))
                except requests.HTTPError as error:
                    if error.response.status_code == 429:
                        raise
                    log.warning("X reply failed: HTTP %s", error.response.status_code)
                except Exception as error:
                    log.warning("X mention failed: %s", type(error).__name__)
                with self.db:
                    self.db.execute("UPDATE cursor SET since_id=? WHERE id=?", (tweet["id"], key))


def start(stop):
    mode = os.getenv("DECKLENS_X_MODE", "off")
    if mode not in ("live", "preview"):
        return
    origin = os.getenv("DECKLENS_PUBLIC_ORIGIN", "").rstrip("/")
    keys = [os.getenv("DECKLENS_X_" + name) for name in
            ("API_KEY", "API_SECRET", "ACCESS_TOKEN", "ACCESS_SECRET")]
    if not all(keys) or not re.fullmatch(r"https://[a-zA-Z0-9.-]+", origin):
        log.error("X worker disabled: missing OAuth credentials or invalid public origin")
        return

    def run():
        with requests.Session() as client:
            client.auth = OAuth1(*keys)
            db = sqlite3.connect(Path("cache/x-mentions.sqlite3"))
            try:
                worker = Worker(db, client, origin, mode == "live")
                while not stop.is_set():
                    delay = 120
                    try:
                        worker.poll()
                    except requests.HTTPError as error:
                        delay = 900
                        log.warning("X polling failed: HTTP %s", error.response.status_code)
                    except Exception as error:
                        log.warning("X polling failed: %s", type(error).__name__)
                    stop.wait(delay)
            finally:
                db.close()

    threading.Thread(target=run, daemon=True, name="x-mentions").start()
