"""Opt-in loopback QA ASGI app. Only the test fixture digest is accepted."""
from collections import OrderedDict
from hashlib import sha256
import json
import ipaddress
import os
from pathlib import Path
import secrets
from threading import Lock
from time import monotonic
from typing import Annotated, Literal

import cv2 as cv
import numpy as np
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse

import app as scanner
import community_learning as store

LAB_VERSION = 'v6-local-synthetic'
TTL = 300
CAPACITY = 256
# Stay below Starlette's 1 MiB multipart disk-spooling threshold.
UPLIMIT = 800_000


def checksum(raw):
    return sha256(raw).hexdigest()


def create_app(folder, artifact_hash, admin_key):
    if os.getenv('DECKLENS_COMMUNITY_V6_LOCAL') != '1':
        raise RuntimeError('Community V6 local lab is off.')
    for value in (artifact_hash, admin_key):
        if not isinstance(value, str) or not store.HASH_RE.fullmatch(value):
            raise ValueError('Provide a fixture SHA-256 and a random 64-hex admin key.')
    folder = Path(folder)
    db = folder / 'v6-local.sqlite'
    tickets = OrderedDict()
    lock = Lock()
    scan_lock = Lock()
    api = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @api.middleware('http')
    async def local_only(req, call_next):
        host = req.headers.get('host', '')
        try:
            local = (req.client and ipaddress.ip_address(req.client.host).is_loopback
                     and req.url.hostname == '127.0.0.1' and req.url.scheme == 'http'
                     and not req.headers.get('forwarded') and not req.headers.get('x-forwarded-for')
                     and not req.headers.get('x-forwarded-host')
                     and req.headers.get('origin') in (None, 'http://' + host))
        except ValueError:
            local = False
        if not local or os.getenv('DECKLENS_COMMUNITY_V6_LOCAL') != '1':
            return PlainTextResponse('Local test only', status_code=403)
        if req.method == 'POST':
            length = req.headers.get('content-length', '')
            if (req.headers.get('transfer-encoding') or len(req.headers.getlist('content-length')) != 1
                    or not length.isascii() or not length.isdigit() or len(length) > 8
                    or int(length) > UPLIMIT + 65536):
                return PlainTextResponse('Bounded local upload only', status_code=413)
        response = await call_next(req)
        response.headers['Cache-Control'] = 'no-store'
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Content-Security-Policy'] = (
            "default-src 'none'; script-src 'self'; connect-src 'self'; "
            "img-src blob:; frame-ancestors 'none'; form-action 'self'; base-uri 'none'")
        return response

    def authenticate(req):
        value = req.headers.get('x-decklens-key', '')
        if not store.HASH_RE.fullmatch(value):
            raise HTTPException(403, 'Local browser key required.')
        return checksum(value.encode())

    def administrator(req):
        if not secrets.compare_digest(req.headers.get('authorization', ''), 'Bearer ' + admin_key):
            raise HTTPException(403, 'Local owner key required.')

    def decoded(file):
        raw = file.file.read(UPLIMIT + 1)
        if len(raw) > UPLIMIT:
            raise HTTPException(413, 'Local fixture is too large.')
        if not secrets.compare_digest(checksum(raw), artifact_hash):
            raise HTTPException(422, 'Only the approved synthetic fixture is allowed.')
        return scanner.decode_upload(raw)

    def signed_region(items, index):
        q = items[index].get('quad')
        if items[index].get('excluded') or not q:
            return None
        try:
            quad = store._clean_quad(q)
            return quad if cv.isContourConvex(np.float32(quad)) else None
        except store.Rejected:
            return None

    @api.get('/')
    def ui():
        return FileResponse(Path(__file__).with_name('static') / 'community-local.html')

    @api.get('/local.js')
    def js():
        return FileResponse(Path(__file__).with_name('static') / 'community-local.js')

    @api.post('/api/scan')
    def scan(req: Request, file: UploadFile, mode: Literal['photo', 'digital', 'auto'] = 'photo'):
        owner = authenticate(req)
        with scan_lock:
            image = decoded(file)
            result = scanner.v.analyze(image, mode)
            oriented = np.rot90(image, -result['rotation']).copy()
            gray = cv.cvtColor(oriented, cv.COLOR_BGR2GRAY)
            frame = oriented.shape[:2]
            catalog = scanner.v.catalog()
            catalog_hash = checksum((scanner.v.ROOT / 'catalog.json').read_bytes())
        items = result['items'][:64]
        rows = []
        now = monotonic()
        with lock:
            while tickets and next(iter(tickets.values()))[0] <= now:
                tickets.popitem(last=False)
            for i, item in enumerate(items):
                if item.get('excluded'):
                    continue
                quad = signed_region(items, i)
                meta = {'code': item['id'], 'qty': int(item['qty']),
                        'kind': catalog.get(item['id'], {}).get('kind', 'Character'), 'quad': quad}
                if quad:
                    token = secrets.token_hex(16)
                    h, w = frame
                    pixels = np.float32(np.float32(quad) * (w, h))
                    transient = scanner.v.warp(gray, pixels)
                    face_hash = checksum(scanner.learning.fingerprint(transient[:200]))
                    context_hash = checksum(scanner.learning.fingerprint(transient))
                    # Hashes only: neither the original nor rectified pixels
                    # are retained after this scan response.
                    tickets[token] = (now + TTL, owner, meta.copy(), result['rotation'],
                                      catalog_hash, frame, face_hash, context_hash)
                    meta['ticket'] = token
                rows.append(meta)
            while len(tickets) > CAPACITY:
                tickets.popitem(last=False)
        return {'rows': rows, 'rotation': result['rotation'], 'mode': result['mode']}

    @api.post('/api/local/correct')
    def correct(req: Request, ticket: Annotated[str, Form(pattern=r'^[a-f0-9]{32}$')],
                code: Annotated[str, Form(pattern=r'^[A-Z0-9]{1,8}-[0-9]{3}$')],
                qty: Annotated[int, Form(ge=1, le=50)],
                share: Annotated[Literal['no','yes'], Form()] = 'no',
                crop_consent: Annotated[Literal['no','yes'], Form()] = 'no',
                file: Annotated[UploadFile | None, File()] = None):
        owner = authenticate(req)
        with lock:
            row = tickets.get(ticket)
            if not row or row[0] <= monotonic() or row[1] != owner:
                raise HTTPException(409, 'Region ticket invalid, expired or already used.')
        _, _, original, rotation, catalog_hash, frame, face_hash, context_hash = row
        corrected = scanner.v.catalog().get(code)
        if corrected is None:
            raise HTTPException(422, 'Unknown correction code.')
        if share == 'yes' and (code, qty) == (original['code'], original['qty']):
            raise HTTPException(422, 'A scanner prediction cannot be submitted as a correction.')
        keep = share == 'yes' and crop_consent == 'yes'
        crop = None
        if keep:
            if file is None:
                raise HTTPException(422, 'Provide the original fixture for this optional crop.')
            # The request is ephemeral: re-decode only after explicit separate consent.
            im = np.rot90(decoded(file), -rotation).copy()
            h, w = im.shape[:2]
            if (h, w) != frame:
                raise HTTPException(422, 'The fixture frame differs from the scan ticket.')
            q = np.float32(original['quad']) * (w, h)
            q = np.float32(q)
            if not cv.isContourConvex(q) or cv.contourArea(q) < 400:
                raise HTTPException(422, 'Invalid crop bounds.')
            crop_im = scanner.v.warp(im, q)
            ok, buf = cv.imencode('.jpg', crop_im, [cv.IMWRITE_JPEG_QUALITY, 88])
            if not ok:
                raise HTTPException(422, 'Cannot encode crop.')
            crop = buf.tobytes()
        with lock:
            if tickets.get(ticket) != row or row[0] <= monotonic():
                raise HTTPException(409, 'Region ticket already used or expired.')
            if share == 'yes':
                try:
                    store.store(store.Correction(
                        author_hash=owner, source_hash=artifact_hash,
                        face_hash=face_hash, context_hash=context_hash,
                        original_code=original['code'], original_qty=original['qty'],
                        corrected_code=code, corrected_qty=qty, quad=original['quad'],
                        context='isolated', image_type='upload_photo', counter='manual',
                        model_version=LAB_VERSION, catalog_version=LAB_VERSION,
                        catalog_hash=catalog_hash, scanner_version=LAB_VERSION,
                        consent_scope='fingerprints_and_crop' if keep else 'fingerprints',
                        crop=crop, crop_consent=keep), path=db)
                except store.Rejected as exc:
                    raise HTTPException(422, str(exc)) from exc
            tickets.pop(ticket)
        return {'code': code, 'qty': qty, 'kind': corrected['kind'],
                'shared': share == 'yes', 'crop': keep}

    @api.post('/api/local/forget')
    def forget(req: Request):
        owner = authenticate(req)
        with lock:
            for t, r in tuple(tickets.items()):
                if r[1] == owner:
                    del tickets[t]
            for name in ('qa.jsonl', 'qa.jsonl.manifest.json'):
                (folder / name).unlink(missing_ok=True)
            return store.forget(owner, path=db) if db.exists() else {'deleted': 0}

    @api.get('/api/local/admin/review')
    def review(req: Request):
        administrator(req)
        return store.review_queue(path=db) if db.exists() else []

    @api.post('/api/local/admin/resolve')
    def resolve(req: Request, region: Annotated[str, Form(pattern=r'^[a-f0-9]{64}$')],
                code: Annotated[str, Form(pattern=r'^[A-Z0-9]{1,8}-[0-9]{3}$')],
                qty: Annotated[int, Form(ge=1, le=50)]):
        administrator(req)
        with lock:
            try:
                result = store.resolve(region, code, qty, reviewer='local-qa-owner', path=db)
            except store.Rejected as exc:
                raise HTTPException(422, str(exc)) from exc
            for name in ('qa.jsonl', 'qa.jsonl.manifest.json'):
                (folder / name).unlink(missing_ok=True)
        return result

    @api.post('/api/local/admin/export')
    def export(req: Request):
        administrator(req)
        with lock:
            qa = store.export_dot(folder / 'qa.jsonl', path=db)
        # This adapter only permits one synthetic fixture. No training rows
        # can become eligible even if a human corrected its scanner output.
        training = {'rows': 0, 'sha256': checksum(b''),
                    'excluded': 'synthetic-only local adapter'}
        (folder / 'training.jsonl').write_bytes(b'')
        (folder / 'training.jsonl.manifest.json').write_text(json.dumps(training) + '\n')
        return {'qa': qa, 'training': training}
    return api


if __name__ == '__main__':
    import tempfile
    import uvicorn
    key = secrets.token_hex(32)
    digest = os.getenv('DECKLENS_COMMUNITY_FIXTURE_SHA256', '')
    with tempfile.TemporaryDirectory(prefix='decklens-v6-local-') as folder:
        local = create_app(folder, digest, key)
        print('Local administrator bearer: ' + key, flush=True)
        uvicorn.run(local, host='127.0.0.1', port=8766, proxy_headers=False, access_log=False)
