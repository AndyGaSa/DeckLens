import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import idle_training as w
import sources


class Development(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.enterContext(patch.object(w, "ROOT", self.root))
        self.enterContext(patch.object(w, "DB", self.root/"test.db"))
        self.row = dict(w.development()[0], sha256=hashlib.sha256(b"original").hexdigest())
        self.owner, self.pid = sources.parse_url(self.row["url"])
        self.file = self.pid+"-0.jpg"
        self.post = dict(id=self.pid, author=self.owner, photos=[{"file": self.file}])

    def test_hash_owner_and_index(self):
        path = self.root/self.file
        path.write_bytes(b"original")
        for change in ({"protected":True},{"author":"other"},{"id":"other"},
                       {"photos":[{"file":"../"+self.file}]}):
            self.assertIsNone(w.match_reference(self.root,self.post|change,self.row))
        self.assertEqual(w.match_reference(self.root,self.post,self.row),path)
        path.write_bytes(b"different")
        self.assertIsNone(w.match_reference(self.root,self.post,self.row))

    def test_failure_is_temporary(self):
        old = sources.POSTS
        with w.database() as db, patch.object(w,"development",return_value=[self.row]), patch.object(
            sources,"post",side_effect=ValueError
        ) as fetch:
            self.assertTrue(w.try_development(db,100,None))
            self.assertFalse(w.try_development(db,101,None))
            self.assertTrue(w.try_development(db,86500,None))
            self.assertEqual(fetch.call_count,2)
            self.assertFalse(db.execute("SELECT COUNT(*) FROM labels").fetchone()[0])
        self.assertEqual(old,sources.POSTS)
        self.assertFalse(list(self.root.glob("idle-x-*")))

    def test_once_and_cleanup(self):
        def fetch(url):
            (sources.POSTS/self.file).write_bytes(b"original")
            return self.post
        truth = self.row["truth"]
        catalog = {code:{"kind":"Leader" if code=="OP15-058" else "Character"} for code in truth}
        self.assertEqual(truth["OP15-058"],1)
        with w.database() as db, patch.object(w,"development",return_value=[self.row]), patch.object(
            sources,"post",side_effect=fetch
        ), patch.object(w,"analyze_photo",return_value={"mode":"digital","items":[]}) as run:
            self.assertTrue(w.try_development(db,100,lambda:catalog))
            self.assertFalse(w.try_development(db,101,lambda:catalog))
            run.assert_called_once()
            self.assertEqual(w.quality_snapshot(db)["photos"],1)
            self.assertEqual(db.execute("SELECT state FROM queue").fetchone()[0],"checked")
        self.assertFalse(list(self.root.glob("idle-x-*")))

    def test_gallery_index_and_digest_must_both_match(self):
        second = self.file.replace("-0.jpg", "-1.jpg")
        (self.root / second).write_bytes(b"original")
        post = self.post | {"photos": [{"file": second}]}
        for index in (0, 2, 4, -1, True, "../", "1"):
            self.assertIsNone(w.match_reference(self.root, post, self.row | {"index": index}))
        self.assertEqual(w.match_reference(self.root, post, self.row | {"index": 1}), self.root / second)
        (self.root / second).write_bytes(b"altered")
        self.assertIsNone(w.match_reference(self.root, post, self.row | {"index": 1}))

    def test_development_only(self):
        rows = w.development()
        self.assertEqual(len({row["sha256"] for row in rows}),37)
        for row in rows:
            self.assertEqual(sum(row["truth"].values()),51)
            self.assertTrue(row["reference"].startswith("https://"))
            sources.parse_url(row["url"])
