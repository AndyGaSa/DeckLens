import json
import re
import sqlite3
import tempfile
import threading
import unittest
from http.server import HTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from community_lab import make_lab


class LabTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        handler, self.admin = make_lab(self.folder)
        server = HTTPServer(('127.0.0.1', 0), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.url = f'http://127.0.0.1:{server.server_port}'

    def get_token(self):
        with urlopen(self.url) as reply:
            return re.search(r'name="token" value="([a-f0-9]+)"', reply.read().decode())[1]

    def post(self, path, values, admin=False):
        headers = {'Authorization': f'Bearer {self.admin}'} if admin else {}
        req = Request(self.url+path, data=urlencode(values or {'action':'view'}).encode(), headers=headers)
        with urlopen(req) as reply:
            return reply.read()

    def test_consent_review_export_and_forget(self):
        token = self.get_token()
        fix = dict(token=token, code='OP01-002', qty=3)
        self.assertEqual(self.post('/correction', {**fix, 'crop':'yes'}), b'3xOP01-002\n')
        self.assertFalse((self.folder / 'lab.sqlite').exists())
        with self.assertRaises(HTTPError) as err:
            self.post('/admin/export', {})
        self.assertEqual(err.exception.code, 403)
        with self.assertRaises(HTTPError):
            self.post('/correction', {**fix, 'share':'yes', 'provenance':'scanner_prediction'})
        for _ in range(2):
            self.post('/correction', {**fix, 'share':'yes'})
        export = lambda: json.loads(self.post('/admin/export', {}, admin=True))
        self.assertEqual(export()['rows'], 1)
        raw = (self.folder / 'labels.jsonl').read_text()
        self.assertIsNone(json.loads(raw)['crop_hash'])
        self.assertNotIn('author_hash', raw)
        self.post('/correction', {**fix, 'qty': 4, 'share':'yes', 'crop':'yes'})
        self.assertEqual(export()['rows'], 0)
        review = json.loads(self.post('/admin/review', {}, admin=True))
        self.assertEqual(len(review), 2)
        self.assertEqual({row['support'] for row in review}, {1})
        self.post('/admin/resolve', dict(region=review[0]['region_key'], code='OP01-002', qty=3), admin=True)
        self.assertEqual(export()['rows'], 1)
        # Re-submitting a rejected crop must not rehydrate it.
        self.post('/correction', {**fix, 'qty': 4, 'share':'yes', 'crop':'yes'})
        with sqlite3.connect(self.folder / 'lab.sqlite') as db:
            self.assertEqual(db.execute("SELECT status,crop FROM corrections WHERE corrected_qty=4").fetchone(),
                             ('rejected', None))
            self.assertEqual(db.execute("SELECT count(*) FROM crop_donors").fetchone()[0], 0)
        self.post('/correction', dict(token=token, action='forget'))
        self.assertEqual(export()['rows'], 0)

    def test_explicit_crop_consent(self):
        token = self.get_token()
        self.post('/correction', dict(token=token, code='OP01-003',qty=2,share='yes',crop='yes'))
        self.post('/admin/export', {}, admin=True)
        row = json.loads((self.folder / 'labels.jsonl').read_text())
        self.assertEqual(row['consent_scope'], 'fingerprints_and_crop')
        self.assertRegex(row['crop_hash'], '^[a-f0-9]{64}$')
        self.assertNotIn('crop', row)


    def test_crop_and_label_consent_are_distinct_across_supporters(self):
        token_a, token_b = self.get_token(), self.get_token()
        label = dict(code='OP01-005', qty=2, share='yes')
        self.post('/correction', dict(**label, token=token_a, crop='yes'))
        self.post('/correction', dict(**label, token=token_b))
        self.post('/correction', dict(token=token_a, action='forget'))
        self.post('/admin/export', {}, admin=True)
        row = json.loads((self.folder / 'labels.jsonl').read_text())
        self.assertIsNone(row['crop_hash'])
        self.assertEqual(row['consent_scope'], 'fingerprints')
        self.post('/correction', dict(token=token_b, action='forget'))
        result = json.loads(self.post('/admin/export', {}, admin=True))
        self.assertEqual(result['rows'], 0)


if __name__ == '__main__':
    unittest.main()
