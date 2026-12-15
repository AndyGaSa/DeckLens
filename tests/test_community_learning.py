"""Standalone tests for community_learning V4 (stdlib only, no scanner)."""

import hashlib
import json
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import community_learning as cl  # noqa: E402

H = lambda seed: hashlib.sha256(seed.encode()).hexdigest()  # noqa: E731


def correction(**overrides):
    base = dict(
        author_hash=H("author-a"), source_hash=H("source-1"),
        face_hash=H("face-1"), context_hash=H("context-1"),
        original_code="OP01-001", corrected_code="OP02-002",
        original_qty=4, corrected_qty=3,
        quad=((0.30, 0.30), (0.55, 0.30), (0.55, 0.65), (0.30, 0.65)),
        context="stack", image_type="photo", counter="stack_edges",
        model_version="mobilenetv2-1.0", catalog_version="2026-12-15",
        catalog_hash=H("catalog"), scanner_version="743fffe",
        confidence=0.62, signals={"matches": 7, "review": True,
                                  "reason_code": "quantity_uncertain"},
    )
    base.update(overrides)
    return cl.Correction(**base)


def png(width=146, height=177, extra_chunks=()):
    def chunk(kind, payload):
        body = kind + payload
        return (struct.pack(">I", len(payload)) + body
                + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF))
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    raw = b"".join(b"\x00" + b"\x80" * (width * 3) for _ in range(height))
    parts = [b"\x89PNG\r\n\x1a\n", chunk(b"IHDR", ihdr)]
    parts += [chunk(kind, payload) for kind, payload in extra_chunks]
    parts += [chunk(b"IDAT", zlib.compress(raw)), chunk(b"IEND", b"")]
    return b"".join(parts)


def jpeg(width=146, height=177, exif=True):
    def segment(marker, payload):
        return b"\xff" + bytes([marker]) + struct.pack(">H", len(payload) + 2) + payload
    out = b"\xff\xd8" + segment(0xE0, b"JFIF\x00\x01\x01")
    if exif:
        out += segment(0xE1, b"Exif\x00\x00GPS-SECRET")
        out += segment(0xFE, b"a comment with a name")
    sof = struct.pack(">BHHB", 8, height, width, 1) + b"\x01\x11\x00"
    out += segment(0xC0, sof)
    out += b"\xff\xda" + struct.pack(">H", 8) + b"\x01\x01\x00\x00\x3f\x00" + b"\x00\xff\xd9"
    return out


class CommunityLearningV4(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name) / "v4.sqlite3"
        self.tmp = Path(tmp.name)

    def store(self, **overrides):
        return cl.store(correction(**overrides), path=self.db, now=1_000_000)

    def test_verifiable_record_and_dedup_support(self):
        first = self.store()
        self.assertEqual(first["status"], "accepted")
        again = self.store()  # same author, same label: no extra support
        self.assertTrue(again["duplicate"])
        self.assertEqual(again["independent_support"], 1)
        other = self.store(author_hash=H("author-b"))
        self.assertEqual(other["independent_support"], 2)
        rows = cl.export_rows(path=self.db, now=1_000_000)
        self.assertEqual(len(rows), 1)
        row = rows[0]
        for field in ("original_code", "corrected_code", "original_qty",
                      "corrected_qty", "quad", "context", "image_type",
                      "confidence", "signals", "counter", "model_version",
                      "catalog_version", "catalog_hash", "scanner_version",
                      "dedup_hash"):
            self.assertIn(field, row)
        self.assertNotIn("author_hash", row)

    def test_never_train_on_own_predictions(self):
        for provenance in ("scanner_prediction", "suggestion_accepted"):
            with self.assertRaises(cl.Rejected):
                self.store(provenance=provenance)
        # An unchanged prediction needs explicit human verification.
        with self.assertRaises(cl.Rejected):
            self.store(corrected_code="OP01-001", corrected_qty=4)
        ok = self.store(corrected_code="OP01-001", corrected_qty=4,
                        provenance="user_verified")
        self.assertEqual(ok["status"], "accepted")

    def test_consent_and_crop_rules(self):
        with self.assertRaises(cl.Rejected):  # crop without its own consent
            self.store(crop=png())
        with self.assertRaises(cl.Rejected):  # consent scope mismatch
            self.store(crop=png(), crop_consent=True)
        ok = self.store(crop=png(extra_chunks=[(b"tEXt", b"GPS\x00secret"),
                                               (b"eXIf", b"secret")]),
                        crop_consent=True,
                        consent_scope="fingerprints_and_crop")
        self.assertTrue(ok["crop_stored"])
        with cl.database(self.db) as db:
            stored = db.execute("SELECT crop FROM corrections").fetchone()[0]
        self.assertNotIn(b"secret", stored)
        self.assertNotIn(b"tEXt", stored)
        with self.assertRaises(cl.Rejected):  # a full photo is not a crop
            self.store(source_hash=H("source-2"), crop=png(4000, 3000),
                       crop_consent=True,
                       consent_scope="fingerprints_and_crop")

    def test_jpeg_metadata_stripped(self):
        clean, fmt, width, height = cl.strip_crop_metadata(jpeg())
        self.assertEqual((fmt, width, height), ("jpeg", 146, 177))
        self.assertNotIn(b"Exif", clean)
        self.assertNotIn(b"GPS-SECRET", clean)
        self.assertNotIn(b"a comment", clean)
        self.assertIn(b"JFIF", clean)

    def test_contradictions_quarantined_until_review(self):
        self.store()
        clash = self.store(author_hash=H("author-b"),
                           corrected_code="OP03-003", corrected_qty=2)
        self.assertEqual(clash["status"], "contradicted")
        self.assertEqual(cl.export_rows(path=self.db, now=1_000_000), [])
        queue = cl.review_queue(path=self.db)
        self.assertEqual(len(queue), 2)
        cl.resolve(queue[0]["region_key"], "OP02-002", 3,
                   reviewer="maintainer", path=self.db)
        rows = cl.export_rows(path=self.db, now=1_000_000)
        self.assertEqual([r["corrected_code"] for r in rows], ["OP02-002"])

    def test_spam_bounds_and_signal_allowlist(self):
        with self.assertRaises(cl.Rejected):  # free text / identifiers banned
            self.store(signals={"filename": "my-photo.jpg"})
        with self.assertRaises(cl.Rejected):
            self.store(signals={"reason_code": "looks like my house"})
        for i in range(cl.MAX_PER_SOURCE):
            self.store(face_hash=H(f"face-{i}"),
                       quad=((0.01 * (i % 10), 0.30), (0.20, 0.30),
                             (0.20, 0.65), (0.01 * (i % 10), 0.65)))
        with self.assertRaises(cl.Rejected):
            self.store(face_hash=H("face-overflow"))

    def test_export_dot_manifest(self):
        self.store()
        self.store(author_hash=H("author-b"), corrected_code="OP03-003",
                   corrected_qty=2)  # contradicted: must not export
        target = self.tmp / "dot-export.jsonl"
        manifest = cl.export_dot(target, path=self.db, now=1_000_000)
        self.assertEqual(manifest["rows"], 0)  # both quarantined
        cl.resolve(cl.review_queue(path=self.db)[0]["region_key"],
                   "OP02-002", 3, reviewer="maintainer", path=self.db)
        manifest = cl.export_dot(target, path=self.db, now=1_000_000)
        self.assertEqual(manifest["rows"], 1)
        payload = target.read_bytes()
        self.assertEqual(hashlib.sha256(payload).hexdigest(), manifest["sha256"])
        self.assertNotIn(H("author-a").encode(), payload)
        row = json.loads(payload)
        self.assertEqual(row["corrected_code"], "OP02-002")
        self.assertTrue((self.tmp / "dot-export.jsonl.manifest.json").exists())

    def test_promotion_gate_needs_heldout_evaluation(self):
        gate = cl.promotion_gate("candidate-x", path=self.db)
        self.assertFalse(gate["eligible"])
        gate = cl.record_evaluation(
            "candidate-x", dataset_hash=H("holdout"), heldout_rows=40,
            heldout_authors=10, heldout_sources=25, baseline_errors=12,
            candidate_errors=12, regressions=1,
            trained_on_predictions=False, reviewer="maintainer", path=self.db)
        self.assertFalse(gate["eligible"])  # regression + no improvement
        gate = cl.record_evaluation(
            "candidate-x", dataset_hash=H("holdout"), heldout_rows=40,
            heldout_authors=10, heldout_sources=25, baseline_errors=12,
            candidate_errors=8, regressions=0,
            trained_on_predictions=True, reviewer="maintainer", path=self.db)
        self.assertFalse(gate["eligible"])  # trained on own predictions
        gate = cl.record_evaluation(
            "candidate-x", dataset_hash=H("holdout"), heldout_rows=40,
            heldout_authors=10, heldout_sources=25, baseline_errors=12,
            candidate_errors=8, regressions=0,
            trained_on_predictions=False, reviewer="maintainer", path=self.db)
        self.assertTrue(gate["eligible"])

    def test_forget_erases_author(self):
        self.store()
        result = cl.forget(H("author-a"), path=self.db)
        self.assertEqual(result["deleted"], 1)
        self.assertEqual(cl.export_rows(path=self.db, now=1_000_000), [])


if __name__ == "__main__":
    unittest.main()
