import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from fastapi import BackgroundTasks

import app
import community


PID = "1234567890123456789"
LEADER = "OP01-001"
CARDS = {LEADER: {"kind": "Leader"}}
CARDS.update({f"OP01-{i:03d}": {"kind": "Character"} for i in range(2, 15)})


def build(pid=PID, private=False):
    items = [
        {"id": c, "qty": 1 if c == LEADER else 4, "excluded": False,
         "ticket": "DO_NOT_STORE", "_features": "DO_NOT_STORE",
         "suggestion": {"qty": 3}, "verifyQuantity": True}
        for c in CARDS
    ]
    deck = {"rotation": 0, "mode": "photo", "file": pid + "-0.jpg", "items": items}
    return dict(deck, post={"id":pid,"author":"Fixture","date":"2026-01-01",
                            "photos":[{"file":pid + "-0.jpg"}, {"file":pid + "-1.jpg"}],
                            "text":"DO_NOT_STORE","protected":private}, alternatives=[])


class CommunityTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.enterContext(patch.object(community, "DB", Path(tmp.name) / "gallery.sqlite"))

    def test_persists_only_sanitized_public_snapshot(self):
        result = community.publish(build(), CARDS)
        self.assertEqual(result["status"], "added")
        entry = community.feed()[0]
        self.assertEqual(entry["url"], "https://x.com/Fixture/status/" + PID)
        self.assertEqual(entry["place"], "Comunidad")
        self.assertEqual(entry["post"]["photos"], [{"file":PID + "-0.jpg"}])
        self.assertNotIn("DO_NOT_STORE", json.dumps(entry))
        self.assertNotIn("verifyQuantity", json.dumps(entry))
        self.assertNotIn("suggestion", json.dumps(entry))
        self.assertEqual(community.publish(build(), CARDS)["status"], "existing")
        self.assertEqual(len(community.feed()), 1)
        with patch.object(app.v, "library", return_value=(None, [])):
            self.assertEqual(app.feed(BackgroundTasks())["posts"], [entry])

    def test_protected_bad_url_curated_and_low_confidence_not_published(self):
        self.assertEqual(community.publish(build(private=True), CARDS)["status"], "ineligible")
        self.assertEqual(community.publish(build("../escape"), CARDS)["status"], "ineligible")
        few = build()
        few["items"] = few["items"][:4]
        self.assertEqual(community.publish(few, CARDS)["status"], "ineligible")
        curated = community.EXAMPLES[0].rsplit("/", 1)[1]
        self.assertEqual(community.publish(build(curated), CARDS)["status"], "curated")
        self.assertFalse(community.DB.exists())

    def test_import_must_explicitly_request_publication(self):
        scan = build()
        with (patch.object(app, "post", return_value=scan["post"]),
              patch.object(app, "scan_public_photo",
                           return_value={k: deepcopy(scan[k]) for k in ("rotation","mode","items")}),
              patch.object(app.v, "catalog", return_value=CARDS),
              patch.object(app.learning, "record_scan"),
              patch.object(app.learning, "offer")):
            url = "https://x.com/Fixture/status/" + PID
            app.import_post(app.ImportLink(url=url))
            app.read(app.Link(url=url))
            self.assertFalse(community.DB.exists())
            self.assertEqual(app.import_post(app.ImportLink(url=url, share_public=True))["shared"]["status"], "added")
            self.assertEqual(len(community.feed()), 1)

    def test_expiry_and_publication_cap(self):
        with patch.object(community, "MAX_PER_DAY", 1):
            self.assertEqual(community.publish(build(), CARDS)["status"], "added")
            self.assertEqual(community.publish(build("9876543210123456789"), CARDS)["status"], "unavailable")
        with community.database() as db:
            db.execute("UPDATE posts SET created=0")
        self.assertEqual(community.feed(), [])
