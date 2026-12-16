import json
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

from fastapi import BackgroundTasks, HTTPException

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
        self.enterContext(patch.object(app.metrics, "DB", Path(tmp.name) / "usage.sqlite"))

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
            published = app.feed(BackgroundTasks())["posts"]
            self.assertEqual([d for d in published if d["post"]["id"] == PID], [entry])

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

    def test_owner_revision_defaults_for_everyone_and_keeps_raw(self):
        owner, other = "a" * 64, "b" * 64
        catalog = {**CARDS, "OP18-093": {"kind":"Character"}}
        self.assertTrue(community.publish(build(), catalog, owner)["canReview"])
        self.assertFalse(community.publish(build(), catalog, other)["canReview"])
        original = list(CARDS)
        groups = [{"code": c, "qty": 1 if c == LEADER else 4, "index": i}
                  for i, c in enumerate(original[:-2])]
        groups.append({"code": "OP18-093", "qty": 6})
        groups.append({"code": original[-1], "qty": 1})
        groups[1]["qty"] = 3
        self.assertEqual(sum(r["qty"] for r in groups), 51)
        review = community.Review(post_id=PID, file=PID+"-0.jpg", version=0, groups=groups)
        with self.assertRaises(HTTPException) as denied:
            community.save_review(review, other, catalog)
        self.assertEqual(denied.exception.status_code, 403)
        invalid = deepcopy(groups); invalid[-2]["code"] = original[-2]
        with self.assertRaises(HTTPException) as invalid_deck:
            community.save_review(community.Review(post_id=PID, file=PID+"-0.jpg", version=0, groups=invalid), owner, catalog)
        self.assertEqual(invalid_deck.exception.status_code, 422)
        community.save_review(review, owner, catalog)
        fresh = community.lookup(PID)
        self.assertFalse(fresh["canReview"])
        entry = community.feed()[0]
        self.assertEqual(entry["manual"]["deck"]["OP18-093"], 6)
        self.assertNotIn("OP18-093", entry["deck"])
        self.assertNotIn("owner", json.dumps(entry))
        with self.assertRaises(HTTPException) as stale:
            community.save_review(review, owner, catalog)
        self.assertEqual(stale.exception.status_code, 409)

    def test_existing_unowned_row_can_be_claimed_only_by_sharing(self):
        owner = "a" * 64
        self.assertFalse(community.publish(build(), CARDS)["canReview"])
        self.assertFalse(community.lookup(PID, owner)["canReview"])
        self.assertTrue(community.publish(build(), CARDS, owner)["canReview"])
        self.assertFalse(community.publish(build(), CARDS, "b"*64)["canReview"])

    def test_missing_leader_is_private_until_complete(self):
        owner, other = "a"*64, "b"*64
        scan = build()
        scan["items"].pop(0)
        result = community.publish(scan,CARDS,owner)
        self.assertEqual(result["status"],"draft")
        self.assertEqual(community.feed(),[])
        self.assertIsNone(community.lookup(PID,other))
        self.assertFalse(community.publish(scan,CARDS,other)["entries"])
        self.assertTrue(community.lookup(PID,owner)["canReview"])
        groups = [dict(code=c["id"],qty=c["qty"],index=i) for i,c in enumerate(scan["items"])]
        groups[0]["qty"] -= 2
        groups.append(dict(code=LEADER,qty=1))
        review = community.Review(post_id=PID,file=scan["file"],version=0,groups=groups)
        community.save_review(review,owner,CARDS)
        self.assertEqual(len(community.feed()),1)
        self.assertEqual(len(app.latest_review(PID,scan["file"],0)["entries"]),1)
        self.assertFalse(app.latest_review(PID,scan["file"],1)["entries"])
        self.assertFalse(app.latest_review(PID,PID+"-1.jpg",0)["entries"])
