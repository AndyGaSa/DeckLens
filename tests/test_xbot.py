import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import app
import community
import sources
import xbot


class Mentions(unittest.TestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.client = Mock()
        self.worker = xbot.Worker(self.db, self.client, "https://example.org", True)
        self.worker.bot = {"id": "1", "username": "Lens"}
        self.pid = "123456789012"
        self.tweet = {"id": "123456789013", "author_id": "2",
                      "entities": {"mentions": [{"username": "lens"}]},
                      "referenced_tweets": [{"type": "replied_to", "id": self.pid}]}
        self.includes = {"users": [{"id": uid, "username": "u"+uid, "protected": False}
                                   for uid in ("2", "3")],
                         "tweets": [{"id": self.pid, "author_id": "3",
                                     "attachments": {"media_keys": ["photo"]}}]}

    def test_gallery_and_cache(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            name = self.pid + "-0.jpg"
            (root / name).touch()
            catalog = {f"OP01-{i:03}": {"kind": "Leader" if not i else "Character"}
                       for i in range(14)}
            scan = {"post": {"id": self.pid, "author": "u3", "photos": [{"file": name}]},
                    "mode": "photo", "rotation": 0, "alternatives": [], "file": name,
                    "items": [{"id": code, "qty": 4 if i else 1, "excluded": False}
                              for i, code in enumerate(catalog)]}
            with patch.object(community, "DB", root/"gallery"), patch.object(sources, "POSTS", root), \
                    patch.object(app.v, "catalog", return_value=catalog), patch.object(app, "read", return_value=scan) as read:
                self.worker.live = False
                self.worker.process(self.tweet, self.includes)
                self.assertFalse(community.DB.exists())
                self.client.post.assert_not_called()
                self.worker.live = True
                self.worker.process(self.tweet, self.includes)
                body = self.client.post.call_args.kwargs["json"]
                self.assertIn("/mazo/"+self.pid+"-0", body["text"])
                self.assertIn("52/50 *", body["text"])
                self.assertEqual(body["reply"]["in_reply_to_tweet_id"], self.tweet["id"])
                self.assertTrue(xbot.public_decks("u3", self.pid, True))
                self.assertEqual(read.call_count, 2)

    @patch("xbot.public_decks", return_value=[])
    def test_poll_and_limit(self, decks):
        self.worker.get = Mock(side_effect=[{"meta": {"newest_id": "123456789011"}},
                                           {"data": [self.tweet], "includes": self.includes}])
        self.worker.poll()
        self.client.post.assert_not_called()
        self.worker.poll()
        self.assertEqual(self.worker.get.call_args.kwargs["since_id"], "123456789011")
        self.worker.process(self.tweet, self.includes)
        self.worker.process(dict(self.tweet, id="123456789014"), self.includes)
        self.client.post.assert_called_once()
        decks.assert_called_once_with("u3", self.pid, True)

    def test_protected_and_implicit(self):
        self.assertIsNone(xbot.source(dict(self.tweet, entities={}), self.includes, self.worker.bot))
        self.includes["users"][1]["protected"] = True
        self.assertIsNone(xbot.source(self.tweet, self.includes, self.worker.bot))

    def test_multi(self):
        text = xbot.message("https://example.org", [("a", {}), ("b", {})], True)
        self.assertEqual(text.count("/mazo/"), 2)
        self.assertIn("needs review", text)
