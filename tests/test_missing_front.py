import copy
import os
import tempfile
import unittest
from collections import OrderedDict
from pathlib import Path
from unittest.mock import patch

import numpy as np
from fastapi import HTTPException

import learning
import missing_front as m
import vision


class Missing(unittest.TestCase):
    def setUp(self):
        self.image = np.random.default_rng(42).integers(
            0, 256, (294, 210, 3), dtype=np.uint8
        )
        self.scan = {
            "mode": "photo",
            "rotation": 0,
            "items": [{"id": "L", "qty": 1, "excluded": False}],
        }
        self.cards = {
            "L": {"kind": "Leader", "color": "Blue"},
            "OP09-089": {"kind": "Character", "color": "Blue"},
        }
        self.front = {
            "id": "OP09-089",
            "quad": [[0.1, 0.1], [0.9, 0.1], [0.9, 0.9], [0.1, 0.9]],
        }

    def test_flag_modes_and_fallback(self):
        for mode, expected in [("off", False), ("review", True)]:
            with (
                patch.dict(os.environ, DECKLENS_FRONT_V11=mode),
                patch.object(vision, "_scan_with_refinement", return_value=None),
                patch.object(
                    vision, "finish_scan", return_value=copy.deepcopy(self.scan)
                ),
                patch.object(vision, "catalog", return_value=self.cards),
                patch.object(m, "search", return_value=[self.front]) as run,
            ):
                result = vision.analyze(self.image)
                self.assertEqual(result["items"], self.scan["items"])
                self.assertEqual("missingFronts" in result, expected)
                self.assertEqual(run.called, expected)

    def test_no_faces(self):
        self.assertEqual(m.search(self.image, self.scan, self.cards), [])
        self.assertEqual(m.search(self.image, {"mode": "digital"}, {}), [])

    def test_identity_gates(self):
        face = m.CARD * 0.78 + [23, 32]
        with (
            patch.object(m, "seed_slots", return_value=[("test", np.float32(face))]),
            patch(
                "geometry.locate", return_value=[(9, "OP09-089_p1", np.float32(face))]
            ),
            patch.object(
                vision, "identify", return_value=[[("OP09-089", 0.85)]]
            ) as identify,
        ):
            original = copy.deepcopy(self.scan)
            result = m.search(self.image, self.scan, self.cards)
            self.assertEqual(result[0]["id"], "OP09-089")
            self.assertEqual(self.scan, original)
            self.cards["OP09-089"]["color"] = "Green"
            self.assertFalse(m.search(self.image, self.scan, self.cards))
            self.cards["OP09-089"]["color"] = "Blue"
            identify.return_value = [[("Other", 0.8)]]
            self.assertFalse(m.search(self.image, self.scan, self.cards))
            identify.return_value = [[("OP09-089", 0.85)]]
            self.scan["items"].append({"id": "OP09-089", "excluded": True})
            self.assertFalse(m.search(self.image, self.scan, self.cards))

    def test_verified_only_with_consent(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.multiple(
                learning,
                DB=Path(tmp) / "qa.db",
                tickets=OrderedDict(),
                catalog=lambda: self.cards,
            ),
            patch.object(vision, "catalog", return_value=self.cards),
            patch.object(vision, "copies", return_value=1),
        ):
            self.scan["missingFronts"] = [self.front]
            m.prepare_feedback(self.image, self.scan)
            self.assertNotIn("_features", self.front)
            self.assertTrue(self.front["verifyQuantity"])
            fix = {
                "ticket": self.front["ticket"],
                "code": self.front["id"],
                "qty": 3,
                "verified": True,
            }
            with self.assertRaises(HTTPException):
                learning.contribute(learning.Submission(corrections=[fix]), "a" * 64)
            self.assertFalse(learning.DB.exists())
            learning.contribute(
                learning.Submission(corrections=[fix], consent=True), "a" * 64
            )
            with learning.database() as db:
                self.assertEqual(
                    db.execute(
                        "SELECT count_before,qty,length(quantity_features) FROM samples"
                    ).fetchone(),
                    (1, 3, learning.quantity.SIZE),
                )
            learning.forget("a" * 64)
            with learning.database() as db:
                self.assertEqual(
                    db.execute("SELECT count(*) FROM samples").fetchone()[0], 0
                )

    def test_search_failure_keeps_baseline(self):
        with (
            patch.dict(os.environ, DECKLENS_FRONT_V11="review"),
            patch.object(vision, "_scan_with_refinement", return_value=None),
            patch.object(vision, "finish_scan", return_value=copy.deepcopy(self.scan)),
            patch.object(vision, "catalog", return_value=self.cards),
            patch.object(m, "search", side_effect=RuntimeError("test failure")),
            self.assertLogs("vision", level="WARNING"),
        ):
            self.assertEqual(vision.analyze(self.image), self.scan)

    def test_complete_deck_no_second_pass(self):
        self.scan["items"].append({"id": "OP09-089", "qty": 50, "excluded": False})
        with patch.object(m, "seed_slots") as slots:
            self.assertEqual(m.search(self.image, self.scan, self.cards), [])
            slots.assert_not_called()

    def test_scale_agreement_requires_same_print_and_pose(self):
        def accepts(key, n, offset):
            def locate(_crop, constrained):
                return [(n, key, m.CARD + offset)]
            return m.consensus(self.image,m.CARD,m.CARD,"OP01-001",4,locate,lambda *_: self.image)
        self.assertTrue(accepts("OP01-001",6,0))
        self.assertFalse(accepts("OP01-001_p1",6,0))
        self.assertFalse(accepts("OP01-001",5,0))
        self.assertFalse(accepts("OP01-001",7,65))
