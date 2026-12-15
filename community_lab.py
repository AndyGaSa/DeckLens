"""Loopback-only disposable community integration; never imported by app.py."""
import argparse
import hashlib
import html
import json
import os
import secrets
import struct
import tempfile
import zlib
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs

import community_learning as learning


def digest(b):
    return hashlib.sha256(b).hexdigest()


def png(w, h, x0=0, y0=0):
    def chunk(name, data):
        payload = name + data
        return struct.pack('!I', len(data)) + payload + struct.pack('!I', zlib.crc32(payload))
    pixels = b''.join(b'\x00' + bytes((130 if (((x+x0)//12 + (y+y0)//12) % 2) else 240 for x in range(w)))
                      for y in range(h))
    return (b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('!IIBBBBB', w, h, 8, 0, 0, 0, 0))
            + chunk(b'IDAT', zlib.compress(pixels)) + chunk(b'IEND', b''))


def make_lab(folder):
    db = Path(folder) / 'lab.sqlite'
    photo, crop = png(256, 224), png(64, 96, 64, 45)
    owner_token = secrets.token_hex(32)
    sessions = set()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def send(self, code, body, kind='text/plain; charset=utf-8'):
            if isinstance(body, str):
                body = body.encode()
            self.send_response(code)
            self.send_header('Content-Type', kind)
            self.send_header('Cache-Control', 'no-store')
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('Content-Security-Policy', "default-src 'none'; img-src 'self'; form-action 'self'; frame-ancestors 'none'")
            if kind.startswith('text/plain') and code == 200 and self.path == '/correction':
                self.send_header('Content-Disposition', 'attachment; filename=decklens-corrected.txt')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def json(self, obj, code=200):
            self.send(code, json.dumps(obj), 'application/json')

        def local(self):
            return self.headers.get('Host') == f'127.0.0.1:{self.server.server_port}'

        def do_GET(self):
            if not self.local():
                return self.send(403, '')
            if self.path == '/fixture.png':
                return self.send(200, photo, 'image/png')
            if self.path != '/':
                return self.send(404, '')
            if len(sessions) >= 128:
                sessions.pop()
            token = secrets.token_hex(32)
            sessions.add(token)
            self.send(200, f'''<!doctype html><meta charset="utf-8"><title>DeckLens laboratorio</title>
<h1>Revisar detección ficticia</h1><img src="/fixture.png" alt="Foto ficticia de QA">
<p>Región de la carta: columnas 64–127, filas 45–139.</p>
<form action="/correction" method="post"><input type="hidden" name="token" value="{html.escape(token)}">
<label>Código <input name="code" value="OP01-001" required></label>
<label>Cantidad <input name="qty" type="number" min="1" max="50" value="1" required></label>
<label><input name="share" type="checkbox" value="yes"> Comparto la corrección con sus huellas; se conserva como máximo 90 días.</label>
<label><input name="crop" type="checkbox" value="yes"> También consiento guardar el recorte, nunca la foto completa.</label>
<button name="action" value="save">Guardar corrección y descargar TXT</button>
<button name="action" value="forget" formnovalidate>Borrar mis aportaciones</button></form>
<p>Sin compartir puedes corregir y descargar el TXT. Este laboratorio usa solo una imagen ficticia.</p>''',
                      'text/html; charset=utf-8')

        def do_POST(self):
            if not self.local() or (self.headers.get('Origin') not in
                                   (None, f'http://127.0.0.1:{self.server.server_port}')):
                return self.send(403, '')
            try:
                length = int(self.headers.get('Content-Length', 0))
                if not 0 < length <= 4096:
                    return self.send(413, '')
                body = parse_qs(self.rfile.read(length).decode(), max_num_fields=12)
                if any(len(values) != 1 for values in body.values()):
                    return self.send(400, 'Campo repetido')
                data = {k: v[0] for k, v in body.items()}
                if self.path.startswith('/admin/'):
                    if not secrets.compare_digest(self.headers.get('Authorization', ''), 'Bearer ' + owner_token):
                        return self.send(403, '')
                    if self.path == '/admin/review':
                        return self.json(learning.review_queue(path=db))
                    if self.path == '/admin/export':
                        return self.json(learning.export_dot(Path(folder) / 'labels.jsonl', path=db))
                    if self.path == '/admin/resolve':
                        return self.json(learning.resolve(data['region'], data['code'], int(data['qty']),
                                                          reviewer='lab-owner', path=db))
                    return self.send(404, '')
                if self.path != '/correction':
                    return self.send(404, '')
                token = data['token']
                if token not in sessions:
                    return self.send(403, '')
                author = digest(token.encode())
                if data.get('action') == 'forget':
                    # Export is a local snapshot; erase it as well to avoid stale labels.
                    for name in ('labels.jsonl', 'labels.jsonl.manifest.json'):
                        (Path(folder) / name).unlink(missing_ok=True)
                    return self.json(learning.forget(author, path=db))
                code, qty = data['code'].strip().upper(), int(data['qty'])
                if not learning.CODE_RE.fullmatch(code) or not 1 <= qty <= 50:
                    return self.send(400, 'Código o cantidad no válidos')
                if data.get('share') == 'yes':
                    if (code, qty) == ('OP01-001', 1) or 'provenance' in data:
                        return self.send(400, 'Introduce una corrección manual antes de compartir.')
                    keep = data.get('crop') == 'yes'
                    learning.store(learning.Correction(
                        author_hash=author, source_hash=digest(photo), face_hash=digest(crop),
                        context_hash=digest(b'fixture-context'), original_code='OP01-001',
                        corrected_code=code, original_qty=1, corrected_qty=qty,
                        quad=((.25,.2),(.5,.2),(.5,.625),(.25,.625)),
                        context='isolated', image_type='photo', counter='manual',
                        model_version='lab-fixture', scanner_version='lab-fixture',
                        catalog_version='lab-fixture', catalog_hash=digest(b'fixture-catalog'),
                        consent_scope='fingerprints_and_crop' if keep else 'fingerprints',
                        crop=crop if keep else None, crop_consent=keep), path=db)
                self.send(200, f'{qty}x{code}\n')
            except (ValueError, KeyError) as error:
                self.send(400, str(error) if isinstance(error, learning.Rejected) else 'Solicitud no válida')

    return Handler, owner_token


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--port', type=int, default=8765)
    args = parser.parse_args()
    if os.getenv('DECKLENS_COMMUNITY_LAB') != '1':
        parser.error('Laboratorio desactivado; DECKLENS_COMMUNITY_LAB=1 solo con datos ficticios.')
    with tempfile.TemporaryDirectory(prefix='decklens-community-lab-') as folder:
        handler, token = make_lab(folder)
        with HTTPServer(('127.0.0.1', args.port), handler) as server:
            print(f'http://127.0.0.1:{server.server_port}/', flush=True)
            print(f'Bearer administrativo temporal: {token}', flush=True)
            server.serve_forever()


if __name__ == '__main__':
    main()
