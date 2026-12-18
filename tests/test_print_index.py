import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import faiss
import numpy as np
from fastapi import HTTPException

import app
import geometry
import idle_training
import print_index
from tools.build_print_index import load_image


class PrintIndexTests(unittest.TestCase):
    def setUp(self):
        self.quad = np.float32([[0, 0], [210, 0], [210, 294], [0, 294]])

    def test_index_tracks_sources_without_mutating_the_base(self):
        quantizer = faiss.IndexFlatL2(128)
        quantizer.add(np.zeros((1, 128), np.float32))
        base = faiss.IndexIVFFlat(quantizer, 128, 1)
        data, index, references = print_index.load(base)
        self.assertEqual(base.ntotal, 0)
        self.assertEqual(index.ntotal, len(data["points"]))
        self.assertEqual(index.ntotal, len(data["owners"]))
        self.assertEqual(set(references), set(print_index.sources()))
        self.assertEqual(len(references), len(data["keys"]))
        self.assertTrue((np.bincount(data["owners"], minlength=len(references)) >= 8).all())
        self.assertTrue(all(tile.shape == (16, 24) for tile in references.values()))
        self.assertTrue(all(url.startswith("https://") for url in print_index.sources().values()))

    def test_rejects_tampered_build_inputs(self):
        with TemporaryDirectory() as directory:
            path = Path(directory) / "print"
            path.write_bytes(b"unexpected content")
            with self.assertRaisesRegex(ValueError, "digest"):
                load_image(path, "0" * 64)

    def test_similarity_requires_art_and_is_stable_under_dim_light(self):
        image = np.random.default_rng(42).integers(0, 190, (294, 210, 3), dtype=np.uint8)
        ref = print_index.signature(image)
        dim = print_index.signature(np.uint8(image * 0.65 + 14))
        self.assertGreater(print_index.similarity(ref, dim), 0.95)
        self.assertLess(print_index.similarity(ref, 255 - ref), 0)
        self.assertEqual(print_index.similarity(ref, np.zeros_like(ref)), 0)
        image[112:168] = 255
        np.testing.assert_array_equal(print_index.signature(image), ref)

    def test_both_evidence_types_are_required(self):
        self.assertFalse(print_index.accepts(7, 1))
        self.assertFalse(print_index.accepts(80, 0.1))
        self.assertFalse(print_index.accepts(9, 0.33))
        self.assertTrue(print_index.accepts(9, 0.8))
        self.assertTrue(print_index.accepts(20, 0.35))

    def test_collision_needs_independent_evidence_and_cannot_duplicate(self):
        hits = [(10, "OP01-001", self.quad)]
        conflict = print_index.conflicts
        self.assertTrue(conflict(hits, 50, "OP01-001_pr2", self.quad, 0.99))
        self.assertTrue(conflict(hits, 13, "OP01-002", self.quad, 0.99))
        self.assertTrue(conflict(hits, 20, "OP01-002", self.quad, 0.4))
        self.assertFalse(conflict(hits, 20, "OP01-002", self.quad, 0.9))
        self.assertFalse(conflict(hits, 9, "OP01-002", np.roll(self.quad, 1, axis=0), 0.6))
        self.assertFalse(conflict(hits, 9, "OP01-001", self.quad + 200, 0.6))

    def test_only_a_strong_reprint_can_recenter_a_displaced_box(self):
        hits = [(8, "OP01-002", self.quad + 40)]
        self.assertTrue(print_index.conflicts(hits, 12, "OP01-002_pr3", self.quad, 0.95))
        self.assertTrue(print_index.conflicts(hits, 18, "OP01-002_pr3", self.quad, 0.55))
        self.assertFalse(print_index.conflicts(hits, 18, "OP01-002_pr3", self.quad, 0.95))

    def test_a_weaker_reprint_cannot_veto_a_correction_to_the_winning_match(self):
        hits = [(7, "OP01-002", self.quad), (10, "OP01-001", self.quad)]
        self.assertFalse(print_index.conflicts(hits, 24, "OP01-002_pr3", self.quad, 0.9))
        self.assertTrue(print_index.conflicts(hits, 24, "OP01-001_pr3", self.quad, 0.9))

    def test_retries_and_disabled_or_missing_pack_preserve_originals(self):
        hits = [(20, "OP01-001", self.quad)]
        frame = np.zeros((320, 220, 3), np.uint8)
        with (
            patch.object(geometry, "library", return_value=(None, None)),
            patch.object(geometry, "additions", return_value=None),
            patch.object(geometry, "extract", return_value=(self.quad, None)),
            patch.object(geometry, "_vote", return_value=(hits, None)),
            patch.object(print_index, "recover", side_effect=OSError) as recover
        ):
            with patch.dict(os.environ, DECKLENS_PRINT_INDEX="0"):
                self.assertEqual(geometry.locate(frame), hits)
            with patch.dict(os.environ, DECKLENS_PRINT_INDEX="1"):
                self.assertEqual(geometry.locate(frame, 320), hits)
                self.assertEqual(geometry.locate(frame, constrained=True), hits)
                recover.assert_not_called()
                with self.assertLogs("geometry", level="ERROR"):
                    self.assertEqual(geometry.locate(frame), hits)
                recover.assert_called_once()

    def test_training_cache_tracks_the_index_flag(self):
        def fingerprint(enabled):
            with patch.dict(os.environ, DECKLENS_PRINT_INDEX=enabled):
                idle_training._scanner_code_version.cache_clear()
                return idle_training._scanner_code_version()

        self.addCleanup(idle_training._scanner_code_version.cache_clear)
        self.assertNotEqual(fingerprint("0"), fingerprint("1"))

    def test_thumbnails_are_limited_to_registered_prints(self):
        with TemporaryDirectory() as directory, patch.object(app.v, "CARDS", Path(directory)):
            key = next(iter(print_index.sources()))
            response = app.card(key)
            self.assertEqual(response.headers["location"], print_index.sources()[key])
            self.assertEqual(response.headers["referrer-policy"], "no-referrer")
            with self.assertRaises(HTTPException) as error:
                app.card("UNKNOWN-000_X")
            self.assertEqual(error.exception.status_code, 404)
