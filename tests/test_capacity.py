import io
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Semaphore
from unittest.mock import patch

from fastapi import HTTPException, UploadFile

import app


class CapacityTests(unittest.TestCase):
    def test_public_cache_isolated_and_invalidated(self):
        self.addCleanup(app._public_scan.cache_clear)
        with (
            TemporaryDirectory() as folder,
            patch("app.cv.imread", return_value=object()),
            patch("app.v.analyze", return_value={"items": []}) as analyze,
        ):
            path = Path(folder) / "photo.jpg"
            path.write_bytes(b"first")
            app.scan_public_photo(path)["items"].append({"id": "leader"})
            self.assertEqual(app.scan_public_photo(path)["items"], [])
            self.assertEqual(analyze.call_count, 1)
            path.write_bytes(b"second")
            app.scan_public_photo(path)
            self.assertEqual(analyze.call_count, 2)

    def test_full_queue_does_not_read_upload(self):
        stream = io.BytesIO(b"image")
        with (
            patch("app.capacity", Semaphore(0)),
            self.assertRaises(HTTPException) as ctx,
        ):
            app.scan(UploadFile(stream))
        self.assertEqual(ctx.exception.status_code, 429)
        self.assertEqual(stream.tell(), 0)

    def test_slot_released_after_exception(self):
        with patch("app.capacity", Semaphore(1)), patch("app.workers", Semaphore(1)):
            with self.assertRaises(HTTPException) as ctx:
                app.scan(UploadFile(io.BytesIO(b"invalid")))
            self.assertEqual(ctx.exception.status_code, 422)
            self.assertTrue(app.capacity.acquire(blocking=False))
            self.assertTrue(app.workers.acquire(blocking=False))
