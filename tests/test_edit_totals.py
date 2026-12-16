import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import HTTPException, Request
from pydantic import ValidationError

import app


class EditTotalsTest(unittest.TestCase):
    def test_strict_payload(self):
        for extra in (
            {"code": "OP01-001"},
            {"added": True},
            {"removed": -1},
            {"raised": 65},
        ):
            with self.assertRaises(ValidationError):
                app.EditTotals(
                    **(
                        dict(mode="digital", added=0, removed=0, raised=1, lowered=0)
                        | extra
                    )
                )

    def test_only_aggregate(self):
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(app.metrics, "DB", Path(tmp) / "test.db"),
        ):
            body = app.EditTotals(mode="photo", added=1, removed=0, raised=2, lowered=0)
            with self.assertRaises(HTTPException):
                app.record_edits(
                    body,
                    Request(
                        {
                            "type": "http",
                            "headers": [(b"sec-fetch-site", b"cross-site")],
                        }
                    ),
                )
            self.assertFalse(app.metrics.DB.exists())
            for _ in range(2):
                app.record_edits(body, Request({"type": "http", "headers": []}))
            day = app.metrics.report()["days"][-1]
            self.assertEqual(day["edit_photo_lists"], 2)
            self.assertEqual(day["edit_photo_raised"], 4)
            self.assertEqual(day["edit_digital_added"], 0)
            with app.metrics.database() as db:
                self.assertEqual(
                    db.execute("SELECT COUNT(*) FROM daily").fetchone()[0], 3
                )

    def test_quantity_matrix(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(app.metrics, "DB", Path(tmp)/"test.db"):
            body = app.EditTotals(mode="photo", added=0, removed=0, raised=2, lowered=1,
                                  transitions={"3_4":2,"2_1":1}, separate=1)
            app.record_edits(body, Request({"type":"http","headers":[]}))
            day = app.metrics.report()["days"][-1]
            self.assertEqual((day["edit_photo_3_4"],day["edit_photo_2_1"],day["edit_photo_separate"]), (2,1,1))
            self.assertEqual(day["edit_digital_3_4"],0)

    def test_invalid_breakdown(self):
        for change in ({"transitions":{"OP18-022":1}}, {"transitions":{"1_1":1}},
                       {"transitions":{"2_1":1}}, {"separate":2}, {"transitions":{"3_4":True}}):
            with self.assertRaises((HTTPException,ValidationError)):
                body = app.EditTotals(mode="photo",added=0,removed=0,raised=1,lowered=0,**change)
                app.record_edits(body, Request({"type":"http","headers":[]}))
