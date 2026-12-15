"""Opt-in community quantity model lifecycle; no photos, URLs, or raw labels on disk.

Only the existing explicitly verified feature rows and trusted public references
are eligible. Older ranker and scanner are unchanged until a candidate passes.
"""
from collections import Counter, defaultdict
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import tempfile
import time

import numpy as np

from quantity import Model, SIZE, near_source

SCHEMA = 1
ROOT = Path("cache/community-quantity-v2")
VERIFY_INTERVAL = 1800
MIN_TRAIN_PHOTOS = 16
MIN_EVAL_PHOTOS = 8


def enabled():
    return os.getenv("DECKLENS_COMMUNITY_V2") == "1"


@contextmanager
def locked():
    ROOT.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (ROOT / ".lock").open("a") as f:
        fcntl.flock(f, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)


def stable_key(c):
    return c.author, c.source, c.code, c.baseline, c.count, c.features


def digest_rows(rows):
    # Salted by the caller's existing pseudonymous identity hashes. Only the
    # whole-dataset digest is written; never export it or training artifacts.
    h = hashlib.sha256(f"community-v2:{SCHEMA}".encode())
    for row in sorted(set(rows), key=stable_key):
        for part in stable_key(row):
            data = part if isinstance(part, bytes) else str(part).encode()
            h.update(len(data).to_bytes(4, "big"))
            h.update(data)
    return h.hexdigest()


def assemble(rows):
    """Deduplicate near-identical full photos and quarantine disputed groups."""
    valid = [r for r in sorted(set(rows), key=stable_key)
             if len(r.features) == SIZE and any(r.features)
             and len(r.source) == 32 and r.author and r.code
             and 1 <= r.count <= 4 and 1 <= r.baseline <= 4]
    photos = sorted({r.source for r in valid})
    parents = {p: p for p in photos}

    def root(p):
        while parents[p] != p:
            parents[p] = parents[parents[p]]
            p = parents[p]
        return p

    for i, a in enumerate(photos):
        for b in photos[:i]:
            if near_source(a, b):
                parents[root(a)] = root(b)
    booked = defaultdict(list)
    for r in valid:
        booked[(root(r.source), r.code)].append(r)
    accepted, conflicts = [], 0
    for group in booked.values():
        # Different verified quantities for the same card on copies of one
        # photograph can be true separate piles or disagreement. Do not guess.
        if len({r.count for r in group}) != 1:
            conflicts += 1
            continue
        accepted.append(group[0])
    # Same image groups always share a split even if mirrored by two users.
    return accepted, {p: root(p) for p in photos}, conflicts


def partition(rows, groups):
    # Hold out the entire author and any equivalent photos. Also remove every
    # held-out card code from training, including other printings of that code.
    held = {r.author for r in rows if hashlib.sha256(b"hold-v2\0" + r.author).digest()[0] < 64}
    panel = {groups[r.source] for r in rows if r.author in held}
    validation = [r for r in rows if r.author in held or groups[r.source] in panel]
    authors = {r.author for r in validation}
    codes = {r.code for r in validation}
    training = [r for r in rows if r.author not in authors and r.code not in codes]
    return training, validation


class PrototypeModel:
    """Four small robust prototypes, aggregating across multiple contributors."""

    def __init__(self, centroids, classes):
        self.centroids = np.asarray(centroids, dtype=np.float32)
        self.classes = [int(x) for x in classes]
        if (self.centroids.shape != (len(self.classes), SIZE) or len(self.classes) < 2
            or sorted(set(self.classes)) != self.classes or not all(1 <= k <= 4 for k in self.classes)
            or not np.isfinite(self.centroids).all() or np.any(self.centroids < 0)
            or np.any(self.centroids > 1)):
            raise ValueError("Invalid prototype parameters")

    @classmethod
    def fit(cls, rows):
        classes, values = [], []
        for n in range(1, 5):
            distinct = defaultdict(list)
            for r in rows:
                if r.count == n:
                    distinct[r.author].append(list(r.features))
            if len(distinct) >= 3:
                values.append(np.median([np.median(x, axis=0) for x in distinct.values()], axis=0) / 255)
                classes.append(n)
        if len(classes) < 2:
            return None
        return cls(values, classes)

    def probabilities(self, features):
        if not features or len(features) != SIZE or not any(features):
            return None
        x = np.array(list(features), np.float32) / 255
        d = np.abs(self.centroids - x).mean(axis=1)
        if d.min() > .13:
            return None
        score = np.exp(-(d - d.min()) / .0375)
        score /= score.sum()
        probs = [0.] * 4
        for n, p in zip(self.classes, score):
            probs[n - 1] = float(p)
        return probs

    def predict(self, features):
        probs = self.probabilities(features)
        if probs is None:
            return None
        a, b = sorted(probs, reverse=True)[:2]
        return probs.index(a) + 1 if a >= .76 and a - b >= .35 else None


class WithFallback:
    def __init__(self, new, previous):
        self.new, self.previous = new, previous

    def predict(self, features):
        value = self.new.predict(features)
        return self.previous.predict(features) if value is None and self.previous else value

    def decide(self, features, baseline):
        value = self.new.predict(features)
        if value is not None and abs(value - baseline) == 1:
            return value
        return self.previous.predict(features) if self.previous else None


def decision(model, row):
    n = model.decide(row.features, row.baseline) if isinstance(model, WithFallback) else model.predict(row.features) if model else None
    return n if n is not None and abs(n - row.baseline) == 1 else row.baseline


def evaluate(baseline, candidate, rows):
    """An abstention uses the old system; neither same nor wrong is a win."""
    improved, regressed, before, after = set(), set(), 0, 0
    matrix = [[0] * 4 for _ in range(4)]
    for r in rows:
        a, b = decision(baseline, r), decision(candidate, r)
        before += a != r.count
        after += b != r.count
        matrix[r.count - 1][b - 1] += 1
        if a != r.count and b == r.count:
            improved.add(r.source)
        if abs(b - r.count) > abs(a - r.count):
            regressed.add(r.source)
    return {"before_errors": before, "after_errors": after, "improved_photos": len(improved),
            "regressed_photos": len(regressed), "confusion": matrix}


def report_for(rows, active=None):
    data = digest_rows(rows)
    clean, groups, conflicts = assemble(rows)
    train, trial = partition(clean, groups)
    info = {"schema": SCHEMA, "dataset": data, "accepted": len(clean),
            "conflicting_groups": conflicts, "train_photos":len({groups[r.source] for r in train}),
            "eval_photos":len({groups[r.source] for r in trial}), "promotable":False}
    model = PrototypeModel.fit(train)
    if (model is None or info["train_photos"] < MIN_TRAIN_PHOTOS or
            info["eval_photos"] < MIN_EVAL_PHOTOS or len({r.author for r in trial}) < 2
            or len({r.count for r in trial}) < 2):
        return info, None
    # Benchmark the old kNN on the identical disjoint training fold rather
    # than serving a model that has seen the validation cards/photos.
    legacy = Model(train)
    previous = WithFallback(active, legacy) if active else legacy
    info.update(evaluate(previous, WithFallback(model, legacy), trial))
    info["promotable"] = (info["before_errors"] > info["after_errors"] and
                          info["improved_photos"] >= 3 and not info["regressed_photos"])
    if not info["promotable"]:
        return info, None
    core = {"schema": SCHEMA, "dataset":data, "centroids":model.centroids.tolist(),
            "classes":model.classes}
    core["version"] = hashlib.sha256(json.dumps(core,sort_keys=True).encode()).hexdigest()[:20]
    return info, core


def read(name):
    try:
        p = ROOT / name
        if p.stat().st_size > 100_000:
            return {}
        value = json.loads(p.read_bytes())
        return value if isinstance(value, dict) else {}
    except (OSError, ValueError):
        return {}


def write(name, value):
    tmp = None
    try:
        with tempfile.NamedTemporaryFile(dir=ROOT, mode="w", delete=False) as f:
            tmp = Path(f.name)
            json.dump(value, f, sort_keys=True, allow_nan=False)
        tmp.replace(ROOT / name)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def decode(blob, digest):
    if blob.get("schema") != SCHEMA or blob.get("dataset") != digest:
        return None
    try:
        return PrototypeModel(blob["centroids"], blob["classes"])
    except (KeyError, ValueError, TypeError):
        return None


def load_active(rows):
    if not enabled() or not ROOT.exists():
        return None
    return decode(read("current.json"), digest_rows(rows))


def batch(read_rows, *, promote=None, now=None):
    """Called only by idle worker or explicit CLI, not an interactive scan."""
    now = time.time() if now is None else now
    if promote is None:
        promote = os.getenv("DECKLENS_COMMUNITY_V2_AUTO_PROMOTE") == "1"
    with locked():
        rows = list(read_rows())
        digest = digest_rows(rows)
        state = read("evaluation.json")
        current = read("current.json")
        # A model is safe only while its exact consent/retention snapshot exists.
        active = decode(current, digest)
        if current and active is None:
            for n in ("current.json","previous.json"):
                (ROOT / n).unlink(missing_ok=True)
        if state.get("dataset") == digest and state.get("auto") == bool(promote) and now - state.get("checked_at", 0) < VERIFY_INTERVAL:
            return state
        info, candidate = report_for(rows, active)
        info.update(checked_at=now, auto=bool(promote), promoted=False)
        if candidate and promote:
            if active is not None:
                write("previous.json",current)
            write("current.json",candidate)
            info.update(promoted=True,model_version=candidate["version"])
        write("evaluation.json",info)
        return info


def rollback(read_rows):
    with locked():
        prior = read("previous.json")
        if decode(prior, digest_rows(read_rows())) is None:
            (ROOT / "current.json").unlink(missing_ok=True)
            return "legacy"
        write("current.json",prior)
        (ROOT / "previous.json").unlink(missing_ok=True)
        return prior["version"]


def forget():
    """Conservative deletion: discard all derived artifacts, then retrain later."""
    if ROOT.exists():
        with locked():
            for n in ("current.json", "previous.json", "evaluation.json"):
                (ROOT / n).unlink(missing_ok=True)
