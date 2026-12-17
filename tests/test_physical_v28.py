import unittest
from unittest.mock import patch

import cv2 as cv
import numpy as np

import idle_training
import leader_review
import physical_review
import stack_geometry


class PhysicalReview(unittest.TestCase):
    def setUp(self):
        self.frame = np.zeros((600, 1000, 3), np.uint8)
        self.cards = {
            "L": {"key": "L", "kind": "Leader", "color": "Red"},
            "C": {"key": "C", "kind": "Character", "color": "Red"},
        }
        self.q = np.float32([[20, 30], [160, 30], [160, 226], [20, 226]])

    def test_flag_and_digital_isolation(self):
        for flag, mode in (("0", "photo"), ("1", "digital")):
            scan = dict(mode=mode, rotation=0, items=[])
            with patch.dict("os.environ", {"DECKLENS_PHYSICAL_V28": flag}):
                self.assertIs(physical_review.apply(self.frame, scan, self.cards), scan)

    def test_copy_before_modification(self):
        scan = dict(mode="photo", rotation=0, items=[])
        with (
            patch.dict("os.environ", {"DECKLENS_PHYSICAL_V28": "1"}),
            patch.object(
                stack_geometry,
                "review",
                side_effect=lambda f, r, c, **kwargs: r.append({"id": "C"}),
            ),
            patch("physical_fronts.recover"),
        ):
            revised = physical_review.apply(self.frame, scan, self.cards)
        self.assertEqual(scan["items"], [])
        self.assertEqual(revised["items"], [{"id": "C"}])

    def test_decreases_are_separately_gated(self):
        scan = dict(mode="photo", rotation=0, items=[])
        for value in ("0", "1"):
            with (
                patch.dict("os.environ", {"DECKLENS_PHYSICAL_V28": "1", "DECKLENS_PHYSICAL_V28_DECREASES": value}),
                patch.object(stack_geometry, "review") as review,
                patch("physical_fronts.recover"),
            ):
                physical_review.apply(self.frame, scan, self.cards)
                self.assertEqual(review.call_args.kwargs["allow_decreases"], value == "1")

    def test_weak_stack_end_does_not_reduce_by_default(self):
        for allow in (False, True):
            row = dict(id="C", qty=3, quad=(self.q / [1000, 600]).tolist())
            with (
                patch("vision.library", return_value=(None, [])),
                patch.object(stack_geometry, "layout", return_value=[(row, self.q, [None])]),
                patch.object(stack_geometry, "spacing_for", return_value=30),
                patch.object(stack_geometry, "reference_profiles", return_value=[]),
                patch.object(stack_geometry, "shifted_runs", return_value=[]),
                patch.object(stack_geometry, "sequence", return_value=[(30, 0.95, 0.9, 0)]),
                patch.object(stack_geometry, "neighbor_boundary", return_value=True),
            ):
                stack_geometry.review(self.frame, [row], self.cards, allow_decreases=allow)
                self.assertEqual(row["qty"], 2 if allow else 3)

    def test_idle_uses_served_reader(self):
        scan = dict(mode="photo", rotation=0, items=[])
        with (
            patch("cv2.imread", return_value=self.frame),
            patch("app.read_print", return_value=scan) as read,
            patch("learning.describe", return_value=scan) as describe,
        ):
            self.assertIs(idle_training.analyze_photo("unused.jpg"), scan)
            self.assertIs(read.call_args.args[0], self.frame)
            self.assertEqual(read.call_args.args[1], "auto")
            self.assertIs(describe.call_args.args[1], scan)

    def test_oversized_leader_needs_geometric_support(self):
        for votes, allowed in ((25, True), (61, False), (61, True)):
            old = np.float32([[-28, 30], [170, 30], [170, 307], [-28, 307]])
            rows = [dict(id="C", qty=4, matches=15, quad=(old / [1000, 600]).tolist())]
            rows.extend(
                dict(
                    id="C",
                    qty=1,
                    matches=20,
                    quad=((self.q + [x, 0]) / [1000, 600]).tolist(),
                )
                for x in (220, 440)
            )
            with patch.object(
                leader_review, "locate", return_value=[(votes, "L", self.q)]
            ):
                leader_review.recover(self.frame, rows, self.cards, oversized=allowed)
            self.assertEqual(bool(rows[0].get("excluded")), votes == 61 and allowed)

    def test_suppression_requires_same_code_and_out_of_bounds(self):
        for code, left, expected in (
            ("C", -30, True),
            ("L", -30, False),
            ("C", 0, False),
        ):
            old = np.float32([[left, 20], [205, 20], [205, 340], [left, 340]])
            rows = [
                dict(id="C", qty=3, matches=12, quad=(self.q / [1000, 600]).tolist())
            ]
            rows.extend(
                dict(
                    id="C",
                    qty=1,
                    matches=12,
                    quad=((self.q + [x, 250]) / [1000, 600]).tolist(),
                )
                for x in (0, 140, 280, 420, 560, 700)
            )
            rows.append(
                dict(id=code, qty=1, matches=20, quad=(old / [1000, 600]).tolist())
            )
            stack_geometry.suppress_oversized(self.frame, rows, self.cards)
            self.assertEqual(bool(rows[-1].get("excluded")), expected)

    def test_shifted_runs_needs_repeated_texture(self):
        rng = np.random.default_rng(42)
        stripe = rng.integers(0, 256, (294, 36), dtype=np.uint8)
        tile = np.zeros((355, 420), np.uint8)
        self.assertEqual(stack_geometry.shifted_runs(tile, 30), [])
        for dx in (0, 30, 60, 90):
            tile[30:324, 196 - dx : 220 - dx] = stripe[:, :24]
        self.assertEqual(len(stack_geometry.shifted_runs(tile, 30)), 3)
