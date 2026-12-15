"""A standings or trophy image must not abort a multi-photo import."""

import unittest
from unittest.mock import patch

import numpy as np

import vision


class LargeEmptyTests(unittest.TestCase):
    def test_large_photo_without_geometry_is_not_an_internal_error(self):
        image = np.zeros((1600, 800, 3), dtype=np.uint8)
        for items in ([], [{"id": "test", "quad": None, "excluded": True}]):
            with (
                self.subTest(items=items),
                patch.object(vision, "_analyze", return_value={
                    "mode": "photo", "rotation": 0, "items": items
                }),
                patch.object(vision, "catalog", return_value={}),
            ):
                self.assertEqual(vision.analyze(image)["items"], items)
