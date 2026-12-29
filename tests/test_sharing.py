"""Public sharing is read-only, scoped to a published snapshot."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi import HTTPException

import app
import community
import sharing
from test_community import build, CARDS, PID, LEADER


class SharingTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.enterContext(patch.object(community, "DB", root / "gallery.sqlite"))
        self.enterContext(patch.object(sharing.src, "POSTS", root))
        self.slug = PID + "-0"
        self.catalog = {**CARDS, LEADER: {"kind": "Leader", "name": 'Luffy & "Crew"'}}
        self.caption = 'Matchups <script>alert("x")</script> & cards'
        self.post = dict(build()["post"], text=self.caption)
        (root / (PID + ".json")).write_text(json.dumps(self.post))
        for photo in self.post["photos"]:
            (root / photo["file"]).write_bytes(b"fixture")

    def test_existing_public_snapshot_keeps_caption_all_photos_and_no_scan(self):
        community.publish(build(), CARDS)
        with (patch.object(app.v, "catalog", return_value=self.catalog),
              patch.object(app, "scan_public_photo", side_effect=AssertionError("Must not scan"))):
            entry = app.shared_deck(self.slug)
            self.assertEqual(entry["post"]["text"], self.caption)
            self.assertEqual(entry["post"]["media"], [PID + "-0.jpg", PID + "-1.jpg"])
            self.assertEqual(entry["post"]["photos"], [{"file":PID + "-0.jpg"}])
            self.assertEqual(entry["deck"], community.lookup(PID)["entries"][0]["deck"])
            response = app.shared_deck_page(self.slug, SimpleNamespace(base_url="https://example.test/"))
            html = response.body.decode()
        self.assertIn('property="og:title" content="Luffy &amp; &quot;Crew&quot;', html)
        self.assertIn('property="og:image" content="https://example.test/photo/'+self.slug+'.jpg?small=true"', html)
        self.assertIn('property="og:url" content="https://example.test/mazo/'+self.slug+'"', html)
        self.assertIn('&lt;script&gt;alert(&quot;x&quot;)&lt;/script&gt;', html)
        self.assertIn("summary_large_image", html)
        self.assertNotIn('href="/api/feed"', html)
        self.assertNotIn(self.caption, html)
        self.assertNotIn("DO_NOT_STORE", json.dumps(entry))
        self.assertEqual(community.lookup(PID)["entries"][0]["post"]["text"], "")

    def test_canonical_origin_behind_host_rewriting_proxy(self):
        community.publish(build(), CARDS)
        with (patch.dict("os.environ", {"DECKLENS_PUBLIC_ORIGIN": "https://cards.example/"}),
              patch.object(app.v, "catalog", return_value=self.catalog)):
            page = app.shared_deck_page(self.slug,
                                        SimpleNamespace(base_url="http://decklens:3000/"))
        html = page.body.decode()
        self.assertIn('property="og:url" content="https://cards.example/mazo/'+self.slug+'"', html)
        self.assertIn('property="og:image" content="https://cards.example/photo/'+self.slug+'.jpg?small=true"', html)
        self.assertNotIn("decklens:3000", html)
        for value in ("https://user:pass@cards.example", "https://cards.example/path",
                      "https://cards.example?query=1", "javascript:alert(1)"):
            with patch.dict("os.environ", {"DECKLENS_PUBLIC_ORIGIN": value}):
                with self.assertRaises(RuntimeError):
                    sharing.public_origin(SimpleNamespace(base_url="http://decklens:3000/"))

    def test_private_or_unpublished_photos_not_shareable(self):
        self.assertIsNone(sharing.public_entry(self.slug))
        scan = build()
        scan["items"].pop(0)
        self.assertEqual(community.publish(scan, CARDS, "a"*64)["status"], "draft")
        for slug in (self.slug, PID+"-1", "../escape"):
            with self.assertRaises(HTTPException) as e:
                app.shared_deck(slug)
            self.assertEqual(e.exception.status_code, 404)

    def test_public_link_independent_of_gallery_window_and_expiry(self):
        community.publish(build(), CARDS)
        with patch.object(community, "MAX_VISIBLE", 0):
            self.assertEqual(community.feed(), [])
            self.assertIsNotNone(sharing.public_entry(self.slug))
        with community.database() as db:
            db.execute("UPDATE posts SET created=0")
        self.assertIsNone(sharing.public_entry(self.slug))

    def test_missing_or_unmatched_media_do_not_leak(self):
        community.publish(build(), CARDS)
        self.post["author"] = "OtherAccount"
        (sharing.src.POSTS / (PID + ".json")).write_text(json.dumps(self.post))
        entry = sharing.public_entry(self.slug)
        self.assertEqual(entry["post"]["text"], "")
        self.assertNotIn("media", entry["post"])
        (sharing.src.POSTS / (self.slug + ".jpg")).unlink()
        self.assertIsNone(sharing.public_entry(self.slug))
