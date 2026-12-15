import sqlite3
import tempfile
import time
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

import activity_metrics as m
import idle_training as w
from quantity import SIZE

LEAD = "OP01-001"
CARDS = {f"OP01-{i:03d}": {"kind":"Leader" if i == 1 else "Character"} for i in range(1,15)}
IDS = list(CARDS)
DECK = dict(zip(IDS, [1] + [4]*12 + [2]))
TEXT = "\n".join(f"{n}x{code}" for code,n in DECK.items())


class IdleAndActivityTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        base = Path(tmp.name)
        self.enterContext(patch.object(w, "DB", base/"training.db"))
        self.enterContext(patch.object(m, "DB", base/"usage.db"))

    def test_requires_an_explicit_full_list_not_an_unlabeled_photo(self):
        self.assertEqual(w.explicit_deck(TEXT, CARDS), DECK)
        self.assertIsNone(w.explicit_deck("Winning deck! Great run.", CARDS))
        self.assertIsNone(w.explicit_deck(TEXT + "\n1xOP01-002", CARDS))
        self.assertIsNone(w.explicit_deck(TEXT.replace("4xOP01-002", "5xOP01-002"), CARDS))

    def test_snapshot_matches_reference_and_does_not_use_guesses_as_labels(self):
        items = [{"id":code,"qty":2 if code==IDS[1] else n,"excluded":False,"matches":10,
                  "_features":(b"photo",b"face",b"context",bytes([25]*SIZE))}
                 for code,n in DECK.items()]
        items.append(dict(items[2]))  # two observed regions: don't assign combined count to either
        target = w.labels_for({"mode":"photo","items":items},DECK,CARDS)
        self.assertEqual(next(row[2:4] for row in target if row[1]==IDS[1]),(2,4))
        self.assertNotIn(IDS[2], [r[1] for r in target])
        self.assertFalse(w.labels_for({"mode":"photo","items":items[:4]},DECK,CARDS))
        self.assertFalse(w.labels_for({"mode":"digital","items":items},DECK,CARDS))
        with w.database() as db:
            w.store(db,"example","fixture",target,int(time.time()),"https://x.com/fixture/status/1234567890")
        self.assertEqual(w.summary()["verified"],1)
        self.assertEqual(w.summary()["samples"],len(target))
        self.assertEqual(len(w.cases()),len(target))

    def test_foreground_scan_blocks_background_even_when_due(self):
        with patch.object(w,"foreground",175), patch.object(w.time,"time",return_value=999999):
            self.assertFalse(w.can_start(180,0))
            self.assertFalse(w.can_start(600,999990))

    def test_no_new_history_is_inferred_and_only_retained_counts_are_returned(self):
        with patch.object(m,"day",return_value=date(2026,12,15)):
            self.assertIsNone(m.report()["started"])
            m.record("opens")
            m.record("from_x")
            m.record("attempts")
            m.record("scans",2)
            m.record("anything-off-allowlist")
            result=m.report()
            self.assertEqual(result["started"],"2026-12-15")
            self.assertEqual(len(result["days"]),14)
            self.assertEqual((result["days"][-1]["opens"],result["days"][-1]["scans"],result["days"][-1]["from_x"]),(1,2,1))
            self.assertEqual(result["days"][-1]["exports"],0)
            with sqlite3.connect(m.DB) as db:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM daily").fetchone()[0],4)

    def test_idle_job_uses_a_seed_and_validates_without_app_requests(self):
        import community
        import learning
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            label = (b"source", IDS[1], 3, 4, bytes([15]*SIZE))
            def ingest(db, now, get_catalog):
                w.store(db, "seed:test", "fixture", [label], now,
                        "https://x.com/fixture/status/1234567890")
                return True
            with (patch.object(learning,"DB",root/"community.sqlite"),
                  patch.object(w,"try_seed",side_effect=ingest),
                  patch.object(w,"discover"),
                  patch.object(community,"feed",return_value=[])):
                w.one_job()
            out = w.summary()
            self.assertTrue(out["last_run"])
            self.assertEqual(out["samples"],1)
            self.assertFalse(out["promoted"])
            self.assertIsNone(m.report()["started"])

    def test_competitive_profiles_go_first_without_dropping_other_players(self):
        self.assertEqual(w.profile_order(["foo/status/1", "DogXwisdom/status/2",
                         "sson/status/3", "sstorm_tcg/status/4", "dogxwisdom/status/5"]),
                         ["dogxwisdom", "sstorm_tcg", "foo", "sson"])

    def test_quality_distinguishes_detection_and_quantity_and_drops_stale_build(self):
        items = [{"id": IDS[0], "qty": 1, "excluded":False},
                 {"id": IDS[1], "qty": 3, "excluded":False},
                 {"id": IDS[3], "qty": 1, "excluded":False},
                 {"id": IDS[2], "qty": 4, "excluded":True}]
        truth = {IDS[0]: 1, IDS[1]: 4, IDS[2]: 4}
        self.assertEqual(w.score_scan({"items":items}, truth), (0,1,1,1))
        self.assertEqual(w.score_scan({"items":[{"id":k,"qty":n,"excluded":False} for k,n in truth.items()]}, truth), (1,0,0,0))
        with w.database() as db:
            db.execute("INSERT INTO quality VALUES(?,?,?,?,?,?)",("old","old-code",1,0,0,0))
            db.execute("INSERT INTO quality VALUES(?,?,?,?,?,?)",("new",w.scanner_version(),0,1,1,1))
            self.assertEqual(w.quality_snapshot(db),{"photos":1,"exact":0,
                "missing_codes":1,"extra_codes":1,"wrong_counts":1,"reference":"curated_development"})
