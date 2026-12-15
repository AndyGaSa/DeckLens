import tempfile
import unittest
from collections import OrderedDict
from pathlib import Path
from unittest.mock import patch

import numpy as np
from fastapi import HTTPException

import learning as l

A, B = "a" * 64, "b" * 64
ONE, TWO = "OP01-001", "OP02-002"


class Learning(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(
            patch.multiple(
                l,
                DB=Path(tmp.name) / "test.db",
                tickets=OrderedDict(),
                catalog=lambda: {
                    ONE: {"kind": "Character"},
                    TWO: {"kind": "Character"},
                },
            )
        )

    def scan(self, key=None, seed=1):
        image = np.random.default_rng(seed).integers(
            0, 256, (300, 300, 3), dtype=np.uint8
        )
        image[90:210, 90:210] = np.random.default_rng(42).integers(
            0, 256, (120, 120, 3), dtype=np.uint8
        )
        scan = {
            "rotation": 0,
            "mode": "photo",
            "items": [
                {
                    "id": ONE,
                    "qty": 4,
                    "excluded": False,
                    "quad": [[0.3, 0.3], [0.7, 0.3], [0.7, 0.7], [0.3, 0.7]],
                }
            ],
        }
        return l.offer(l.describe(image, scan), key)["items"][0]

    def submit(self, c, key=A, code=TWO, consent=True):
        return l.contribute(
            l.Submission(
                consent=consent,
                corrections=[{"ticket": c["ticket"], "code": code, "qty": 3}],
            ),
            key,
        )

    def test_opt_in_and_forget(self):
        item = self.scan()
        self.assertNotIn("_features", item)
        self.assertFalse(l.DB.exists())
        for kwargs in ({"consent": False}, {"code": "OP99-999"}, {"key": None}):
            with self.assertRaises(HTTPException):
                self.submit(item, **kwargs)
        self.submit(item, code=ONE)
        with self.assertRaises(HTTPException):
            self.submit(item)
        self.assertEqual(self.scan(A)["suggestion"], {"qty": 3, "scope": "personal"})
        self.assertNotIn("suggestion", self.scan(B))
        l.forget(A)
        self.assertNotIn("suggestion", self.scan(A))

    def test_consensus(self):
        self.submit(self.scan())
        self.submit(self.scan(), B)
        self.assertNotIn("suggestion", self.scan())
        l.forget(B)
        self.submit(self.scan(seed=2))
        self.assertNotIn("suggestion", self.scan())
        self.submit(self.scan(seed=2), B)
        self.assertEqual(self.scan()["suggestion"], {"code": TWO, "scope": "community"})
        self.assertEqual(self.scan()["id"], ONE)
        self.assertIsNone(l.agree([(0, A, b"a", ONE), (0, B, b"b", TWO)], None))

    def test_expiry_and_limit(self):
        c = self.scan()
        with (
            patch.object(l.time, "monotonic", return_value=1e15),
            self.assertRaises(HTTPException),
        ):
            self.submit(c)
        with patch.object(l, "LIMIT", 1):
            self.submit(self.scan())
            self.submit(self.scan(seed=2), B)
        with l.database() as db:
            self.assertEqual(
                db.execute("SELECT COUNT(*) FROM samples").fetchone()[0], 1
            )
            db.execute("UPDATE samples SET created=0")
        self.assertNotIn("suggestion", self.scan(B))

    def test_stats(self):
        self.assertEqual(l.stats(), {"scans": 0, "corrections": 0})
        l.record_scan({"items": []})
        l.record_scan({"items": [{"excluded": True}]})
        item = self.scan()
        l.record_scan({"items": [item]})
        self.submit(item)
        self.assertEqual(l.stats(), {"scans": 1, "corrections": 1})
        l.forget(A)
        self.assertEqual(l.stats(), {"scans": 1, "corrections": 0})
