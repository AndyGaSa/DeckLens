import unittest
from unittest.mock import patch

import numpy as np

import instances
import neural_piles


class SecondScale(unittest.TestCase):
    def setUp(self):
        self.frame = np.zeros((2400, 2400, 3), np.uint8)
        self.cards = {
            "L": dict(kind="Leader", color="Yellow"),
            "new": dict(kind="Character", color="Yellow"),
            "foreign": dict(kind="Character", color="Red"),
        }
        self.rows = [dict(id="L", qty=1, quad=(instances.PLANE / 2400).tolist())]
        for i in range(25):
            k = str(i // 3)
            self.cards[k] = dict(kind="Character", color="Yellow")
            q = instances.PLANE + [300 * (1 + i % 5), 360 * (i // 5)]
            self.rows.append(
                dict(
                    id=k,
                    key=k,
                    qty=1,
                    reason="Copia localizada por ilustración",
                    quad=(q / 2400).tolist(),
                )
            )
        self.a = (instances.PLANE + [300, 1800]) * 2 / 3
        self.b = (instances.PLANE + [600, 1800]) * 2 / 3

    def run_pass(self, global_hits, local_hits):
        with (
            patch("geometry.locate", return_value=global_hits),
            patch.object(instances, "candidates", return_value=local_hits),
        ):
            instances.rescue(self.frame, self.rows, self.cards)

    def test_two_indices_and_shared_artwork(self):
        self.run_pass(
            [(9, "new", self.a)],
            [(23, "new", self.b), (19, "new", self.a), (16, "new_p1", self.a)],
        )
        self.assertEqual(len(self.rows), 28)
        self.assertTrue(all(r["review"] for r in self.rows[-2:]))

    def test_disagreeing_positions_and_duplicate_anchor(self):
        self.run_pass(
            [(10, "new", self.a)],
            [(30, "new", self.b), (18, "0", instances.PLANE * 2 / 3)],
        )
        self.assertEqual(len(self.rows), 26)

    def test_wrong_color(self):
        self.run_pass([(20, "foreign", self.a)], [(22, "foreign", self.a)])
        self.assertEqual(len(self.rows), 26)

    def test_normal_piles_skip(self):
        self.rows[1]["qty"] = 2
        with patch("geometry.locate", side_effect=AssertionError):
            instances.rescue(self.frame, self.rows, self.cards)

    def test_neural_weights_and_blank(self):
        x = neural_piles.features(np.zeros((355, 235), np.uint8))
        label, score = neural_piles.predict(x)
        self.assertIn(label, range(1, 5))
        self.assertTrue(0 <= score <= 1)

    def test_partial_votes_need_visual_confirmation(self):
        def partial(*args, hypotheses, **kwargs):
            hypotheses.append((3, "0", self.a))
            return []

        with (
            patch("geometry.locate", return_value=[]),
            patch.object(instances, "candidates", side_effect=partial),
            patch("pose_net.evidence", return_value=np.ones(12)),
            patch("pose_net.score", side_effect=[0.20, 0.95, 0.95]),
        ):
            instances.rescue(self.frame, self.rows, self.cards)
            self.assertEqual(len(self.rows), 26)
            instances.rescue(self.frame, self.rows, self.cards)
            self.assertTrue(self.rows[-1]["poseVerified"])
            instances.rescue(self.frame, self.rows, self.cards)
            self.assertEqual(len(self.rows), 27)
