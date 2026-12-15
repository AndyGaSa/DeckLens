"""Opt-in real scanner + loopback HTTP integration; no real user data."""
import json
import os
from pathlib import Path
import socket
import sqlite3
from tempfile import TemporaryDirectory
from threading import Thread
import time
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import cv2 as cv
import numpy as np
import uvicorn

import community_local as lab
import geometry


def fixture(cache):
    card = cv.imread(str(cache / 'cards' / 'OP05-119.jpg'))
    if card is None:
        raise RuntimeError('The fixture requires OP05-119 in the frozen public-art cache.')
    im = np.full((640, 710, 3), (49, 74, 57), np.uint8)
    im[100:485,160:435] = cv.resize(card, (275,385))
    return cv.imencode('.png', im)[1].tobytes()


class LocalTest(unittest.TestCase):
    def test_flag_required(self):
        with patch.dict(os.environ, {'DECKLENS_COMMUNITY_V6_LOCAL': '0'}):
            with self.assertRaises(RuntimeError):
                lab.create_app('.', 'a'*64, 'b'*64)

    @unittest.skipUnless(os.getenv('DECKLENS_COMMUNITY_QA_CACHE'), 'opt-in frozen scanner cache needed')
    def test_scanner_correction_privacy_and_review(self):
        cache = Path(os.environ['DECKLENS_COMMUNITY_QA_CACHE']).resolve()
        os.environ['DECKLENS_COMMUNITY_V6_LOCAL'] = '1'
        self.addCleanup(os.environ.pop, 'DECKLENS_COMMUNITY_V6_LOCAL')
        for module, attribute, value in [(lab.scanner.v,'ROOT',cache), (lab.scanner.v,'CARDS',cache/'cards'),
                                         (geometry,'ROOT',cache), (geometry,'CARDS',cache/'cards')]:
            self.enterContext(patch.object(module, attribute, value))
        lab.scanner.v.net.cache_clear()
        lab.scanner.v.catalog.cache_clear()
        lab.scanner.v.library.cache_clear()
        raw = fixture(cache)
        admin = 'a'*64
        owner = 'b'*64
        other = 'c'*64
        with TemporaryDirectory() as work:
            local = lab.create_app(work, lab.checksum(raw), admin)
            folder = Path(work)
            s = socket.socket()
            s.bind(('127.0.0.1', 0))
            api = 'http://127.0.0.1:' + str(s.getsockname()[1])
            server = uvicorn.Server(uvicorn.Config(local, log_level='error', access_log=False,
                                                   proxy_headers=False))
            thread = Thread(target=server.run, kwargs={'sockets':[s]}, daemon=True)
            thread.start()
            for _ in range(100):
                if server.started:
                    break
                time.sleep(.025)
            self.assertTrue(server.started)
            def call(path, fields=None, photo=None, key=owner, authenticated=False, headers=None):
                h = {'X-DeckLens-Key': key, **(headers or {})}
                if authenticated:
                    h['Authorization'] = 'Bearer ' + admin
                if photo is not None:
                    boundary = b'fixture-qa-boundary'
                    parts = [
                        b'--'+boundary+b'\r\nContent-Disposition: form-data; name="'+k.encode()+b'"\r\n\r\n'+str(v).encode()+b'\r\n'
                        for k,v in (fields or {}).items()]
                    parts += [b'--'+boundary+b'\r\nContent-Disposition: form-data; name="file"; filename="fixture.png"\r\nContent-Type: image/png\r\n\r\n'+photo+b'\r\n',
                              b'--'+boundary+b'--\r\n']
                    h['Content-Type'] = 'multipart/form-data; boundary=' + boundary.decode()
                    data = b''.join(parts)
                else:
                    data = None if fields is None else urlencode(fields).encode()
                with urlopen(Request(api+path,data=data,headers=h), timeout=10) as r:
                    return json.loads(r.read())
            def scan(key=owner):
                found = call('/api/scan', photo=raw, key=key)
                row, = [r for r in found['rows'] if r['code'] == 'OP05-119']
                self.assertEqual(row['qty'], 1)
                self.assertIn('ticket', row)
                return row['ticket']
            def validate_failure(code, func, *a, **k):
                with self.assertRaises(HTTPError) as err:
                    func(*a, **k)
                self.assertEqual(err.exception.code, code)
            def export():
                return call('/api/local/admin/export', {}, authenticated=True)
            def fix(ticket, key=owner, consent='yes', crop='no', qty=2, with_photo=False):
                return call('/api/local/correct', dict(ticket=ticket, code='OP09-119', qty=qty,
                            share=consent, crop_consent=crop), photo=raw if with_photo else None, key=key)
            db = folder/'v6-local.sqlite'
            try:
                validate_failure(403, call, '/api/scan', photo=raw, headers={'Host':'evil.test'})
                validate_failure(403, call, '/api/scan', photo=raw, headers={'Origin':'https://evil.test'})
                validate_failure(422, call, '/api/scan', photo=raw+b'not authorized')
                with patch.object(lab, 'TTL', -1):
                    expired = scan()
                validate_failure(409, fix, expired)
                token = scan()
                validate_failure(409, fix, token, key=other)
                update = fix(token, consent='no', crop='yes')
                self.assertEqual((update['code'],update['qty'], update['crop']), ('OP09-119',2,False))
                self.assertFalse(db.exists())
                validate_failure(409, fix, token)
                validate_failure(403, call, '/api/local/admin/export', {})
                validate_failure(403, call, '/api/local/admin/export', {}, authenticated=True,
                                 headers={'X-Forwarded-For':'127.0.0.1'})
                token = scan()
                validate_failure(422, fix, token, crop='yes')
                fix(token, crop='yes', with_photo=True)
                fix(scan(other), key=other) # duplicate label with independent support
                exported = export()
                self.assertEqual(exported['qa']['rows'], 1)
                self.assertEqual(exported['training']['rows'], 0)
                self.assertEqual((folder/'training.jsonl').read_bytes(), b'')
                data = json.loads((folder/'qa.jsonl').read_text())
                self.assertNotIn('author_hash', data)
                self.assertNotIn('crop', data)
                self.assertIsNotNone(data['crop_hash'])
                fix(scan(other), key=other, qty=3, crop='yes', with_photo=True)
                self.assertEqual(export()['qa']['rows'], 0)
                review = call('/api/local/admin/review', authenticated=True)
                self.assertEqual(len(review), 2)
                call('/api/local/admin/resolve', dict(region=review[0]['region_key'], code='OP09-119', qty=2), authenticated=True)
                with sqlite3.connect(db) as con:
                    self.assertIsNone(con.execute('SELECT crop FROM corrections WHERE corrected_qty=3').fetchone()[0])
                call('/api/local/forget', {}, key=owner)
                self.assertEqual(export()['qa']['rows'], 1)
                self.assertIsNone(json.loads((folder/'qa.jsonl').read_text())['crop_hash'])
                call('/api/local/forget', {}, key=other)
                self.assertEqual(export()['qa']['rows'], 0)
            finally:
                server.should_exit = True
                thread.join(10)
                s.close()


if __name__ == '__main__':
    unittest.main()
