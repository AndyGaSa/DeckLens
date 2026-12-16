import unittest
from dataclasses import replace
from hashlib import sha256

import cv2 as cv
import numpy as np

from quantity import Case, SIZE, describe, train


class QuantityCalibration(unittest.TestCase):
    def cases(self):
        return [
            Case(bytes([n]), sha256(bytes([n, i])).digest(),
                 f"hold-{i}" if n % 4 == 0 else f"train-{i}", 3 if i % 2 else 1,
                 4 if i % 2 else 2, bytes([195 if i % 2 else 42] * SIZE))
            for n in range(12) for i in range(4)
        ]

    def test_can_help_an_unseen_browser_and_card(self):
        model = train(self.cases())
        self.assertIsNotNone(model)
        self.assertEqual(model.predict(bytes([42] * SIZE)), 2)
        self.assertEqual(model.predict(bytes([195] * SIZE)), 4)
        self.assertIsNone(model.predict(bytes([120] * SIZE)))

    def test_no_promotion_on_regression_or_duplicates_or_leakage(self):
        cases = self.cases()
        broken = [replace(c, baseline=1, count=1) if c.author == b"\0" else c for c in cases]
        self.assertIsNone(train(broken))
        self.assertIsNone(train(cases[:8]))
        self.assertIsNone(train([replace(c, source=cases[0].source) for c in cases]))
        self.assertIsNone(train([replace(c, code="same card") for c in cases]))

    def test_additional_groups_in_one_photo_do_not_inflate_photo_requirements(self):
        original = self.cases()
        extra = [replace(c, code=c.code+"-other") for c in original]
        model = train(original + extra)
        self.assertIsNotNone(model)
        base = train(original)
        self.assertIsNotNone(base)
        self.assertGreater(len(model.labels), len(base.labels))
        few_photos = original[:16]
        self.assertIsNone(train(few_photos + [replace(c,code=c.code+"-other") for c in few_photos]))

    def test_rectified_repeat_changes_measurements(self):
        rng = np.random.default_rng(42)
        single = np.full((300, 360), 20, np.uint8)
        front = rng.integers(30, 250, size=(140, 100), dtype=np.uint8)
        quad = np.float32([[150, 100], [250, 100], [250, 240], [150, 240]])
        single[100:240, 150:250] = front
        stacked = single.copy()
        stacked[100:240, 116:150] = front[:, :34]
        features = describe(stacked, quad)
        self.assertEqual(len(features), SIZE)
        self.assertNotEqual(features, describe(single, quad))
        self.assertGreater(features[0], 150)
        flipped = cv.flip(stacked, -1)
        self.assertEqual(len(describe(flipped, 359 - quad)), SIZE)

    def test_validation_report(self):
        for cases, status in [
            ([], "sources"),
            ([replace(c, code="same") for c in self.cases()], "split"),
            ([replace(c, baseline=c.count) for c in self.cases()], "evidence"),
            ([replace(c, count=1) if c.author==b"\0" else c for c in self.cases()], "regression"),
            (self.cases(), "ready"),
        ]:
            report = {}
            model = train(cases, report=report)
            self.assertEqual(report["status"], status)
            self.assertEqual(model is not None, status == "ready")
            self.assertTrue(all(isinstance(v,int) or k=="status" for k,v in report.items()))
