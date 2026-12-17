import unittest
from unittest.mock import patch

import cv2 as cv
import numpy as np

import instances as v


class Instances(unittest.TestCase):
    def test_multiple_rotations_and_outliers(self):
        rng = np.random.default_rng(7)
        pts = rng.uniform([0, 0], [210, 294], (24, 2)).astype("f")
        src = np.vstack([pts] * 4)
        targets = []
        for i, angle in enumerate([20, 96, -120]):
            matrix = cv.getRotationMatrix2D((105, 147), angle, 1)
            matrix[:, 2] += [i * 230, 0]
            targets.append(cv.transform(pts[None], matrix)[0])
        targets.append(rng.uniform(0, 600, pts.shape).astype("f"))
        found = list(v.poses(src, np.vstack(targets), 210))
        self.assertEqual(len(found), 3)
        self.assertEqual(
            sorted(round(q[:, 0].mean()) for n, q in found), [105, 335, 565]
        )

    def test_one_corner_is_not_a_card(self):
        p = np.float32([[i, i * 2] for i in range(40)])
        self.assertFalse(list(v.poses(p, p + 120, 210)))

    def test_regular_tables_and_dice_bypass_pass(self):
        rows = [dict(id="A", quad=(v.PLANE / 1200).tolist(), qty=1) for i in range(12)]
        with patch.object(v, "candidates", side_effect=AssertionError):
            for die in [False, True]:
                rows[0]["die"] = die
                v.recover(
                    np.zeros((1200, 1200, 3), np.uint8),
                    rows,
                    {"A": {"kind": "Character"}},
                )

    def test_reprints_vote_once_and_keep_limits(self):
        rows = [dict(id=k, qty=1, matches=14) for k in ["A", "B"]]
        boxes = np.float32([v.PLANE, v.PLANE + [250, 0]])
        hits = [(25, "A_p1", v.PLANE), (24, "B", boxes[1])]
        for j in range(1, 6):
            hits.extend(
                [
                    (20, "A", v.PLANE + [0, j * 200]),
                    (18, "A_p2", v.PLANE + [3, j * 200]),
                ]
            )
        v.merge(rows, rows[:], boxes, np.float32([1400, 1400]), 210, hits, {})
        self.assertEqual(sum(r["qty"] for r in rows if r["id"] == "A"), 4)

    def test_partial_scene_is_not_padded(self):
        rows = [dict(id="A", qty=1, matches=18), dict(id="B", qty=1, matches=20)]
        boxes = np.float32([v.PLANE, v.PLANE + [250, 0]])
        hits = [
            (30, "A", boxes[0]),
            (28, "B", boxes[1]),
            (18, "A", boxes[0] + [0, 240]),
            (15, "B", boxes[1] + [0, 240]),
        ]
        v.merge(rows, rows[:], boxes, np.float32([900, 900]), 210, hits, {})
        self.assertEqual(len(rows), 4)
        self.assertTrue(all(r["qty"] == 1 for r in rows))

    def test_no_fill_for_absent_illustrations(self):
        rows = [dict(id="A", qty=1, matches=18)]
        boxes = np.float32([v.PLANE])
        hits = [
            (20, "A", v.PLANE),
            (18, "A", v.PLANE + [240, 0]),
            (24, "B", v.PLANE + [0, 230]),
        ]
        v.merge(rows, rows[:], boxes, np.float32([900, 900]), 210, hits, {})
        self.assertEqual(len(rows), 1)


class DensePoses(unittest.TestCase):
    def test_overlap_is_not_just_distance(self):
        q = v.PLANE
        self.assertFalse(v.distinct_pose(q, q + [4, 3], 210))
        self.assertFalse(v.distinct_pose(q, q + [0, 60], 210))
        self.assertFalse(v.distinct_pose(q, np.roll(q, 2, axis=0), 210))
        self.assertTrue(v.distinct_pose(q, q + [78, 0], 210))

    def reconstruct(self, extra, size=20, groups=10):
        hits = [
            (55, str(i % groups), v.PLANE + [i % 5 * 340, i // 5 * 340])
            for i in range(size)
        ]
        rows = [dict(id=k, qty=1, matches=n) for n, k, q in hits[:groups]]
        boxes = np.float32([q for n, k, q in hits[:groups]])
        v.merge(rows, rows[:], boxes, np.float32([2200, 4200]), 210, hits + extra, {})
        return rows

    def test_deferred_reprints_merge_once(self):
        q = v.PLANE + [78, 0]
        rows = self.reconstruct(
            [(25, "0", q), (21, "0_p1", q + [1, 1]), (9, "1", v.PLANE + [420, 0])]
        )
        self.assertEqual(len(rows), 21)
        self.assertEqual(rows[-1]["id"], "0")
        self.assertTrue(rows[-1]["review"])

    def test_ambiguous_overflow_keeps_original(self):
        hits = [(20, str(i), v.PLANE + [340 * i + 85, 0]) for i in (0, 1)]
        self.assertEqual(len(self.reconstruct(hits, 49, 17)), 49)
