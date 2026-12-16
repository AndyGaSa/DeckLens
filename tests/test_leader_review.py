import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np

import leader_review as leaders


class LeaderReview(unittest.TestCase):
    def setUp(self):
        self.frame = np.zeros((600, 1000, 3), np.uint8)
        self.cards = {
            "L": {"key": "L", "kind": "Leader", "color": "Red Purple"},
            "C": {"kind": "Character", "color": "Red"},
        }
        self.q = np.float32([[20, 30], [160, 30], [160, 226], [20, 226]])
        self.rows = [
            {
                "id": "C",
                "matches": 15,
                "qty": 1,
                "quad": ((self.q + [x, 0]) / [1000, 600]).tolist(),
            }
            for x in [0, 220, 440]
        ]

    def check_hits(self, hits):
        with patch.object(leaders, "locate", return_value=hits):
            leaders.recover(self.frame, self.rows, self.cards)

    def test_existing_or_ambiguous_leader(self):
        self.check_hits([(32, "L_p2", self.q), (28, "B", self.q)])
        self.assertEqual(len(self.rows), 3)
        self.rows[0]["id"] = "L"
        with patch.object(leaders, "locate", side_effect=AssertionError):
            leaders.recover(self.frame, self.rows, self.cards)

    def test_reversible_replacement(self):
        self.check_hits([(31, "L_p2", self.q)])
        self.assertTrue(self.rows[0]["excluded"])
        self.assertEqual(self.rows[-1]["id"], "L")
        self.assertTrue(self.rows[-1]["review"])

    def test_group_not_overwritten(self):
        self.rows[0]["qty"] = 2
        self.check_hits([(80, "L_p2", self.q)])
        self.assertEqual(len(self.rows), 3)

    def test_colors(self):
        self.cards["L"]["color"] = "Yellow"
        self.check_hits([(80, "L_p2", self.q)])
        self.assertEqual(len(self.rows), 3)

    def test_descriptors(self):
        with np.load(Path(leaders.__file__).with_name("leaders21.npz")) as d:
            self.assertEqual(d["desc"].shape, (len(d["keys"]), 128))
            self.assertEqual(d["pts"].shape, (len(d["keys"]), 2))
            self.assertIn("OP10-003_p2", d["keys"])
