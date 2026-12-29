"""DeckLens — local, single-user API."""

import hashlib
import io
import json
import re
import subprocess
from contextlib import asynccontextmanager, contextmanager
from copy import deepcopy
from functools import lru_cache
from pathlib import Path
from threading import Lock, Semaphore
from typing import Annotated, Literal

import cv2 as cv
import numpy as np
from fastapi import BackgroundTasks, FastAPI, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from starlette.middleware.gzip import GZipMiddleware
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, Field

import activity_metrics as metrics
import community
import catalog_sync
import idle_training
import learning
import sharing
import prices
import sources as src
import vision as v
from examples import examples
from deck_rules import allowed_copies

@asynccontextmanager
async def lifespan(_app):
    import regional

    regional.start()
    stop, runner = idle_training.start()
    catalog_sync.start(stop)
    try:
        yield
    finally:
        stop.set()
        if runner.is_alive():
            runner.join(timeout=3)


app = FastAPI(title="DeckLens", lifespan=lifespan)
workers = Semaphore(1)
capacity = Semaphore(3)


class FrontendFiles(StaticFiles):
    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        if re.fullmatch(r"[\w.-]+-[\w-]{8}\.(?:js|css|svg|woff2)", path):
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
        return response


# Compress static files only. Scans, shared HTML and private APIs stay separate.
app.mount("/static", GZipMiddleware(FrontendFiles(directory="static")), name="static")


@lru_cache(maxsize=1)
def build_id():
    # Fingerprint the installed code even in Docker images without .git.
    root = Path(__file__).resolve().parent
    digest = hashlib.sha256()
    for pattern in ("*.py", "*.npz", "requirements.txt", "static/*"):
        for path in sorted(root.glob(pattern)):
            if path.is_file():
                digest.update(path.relative_to(root).as_posix().encode())
                digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()[:8]


def catalog_version():
    return f"{build_id()}-{catalog_sync.revision()}"


def frontend_page():
    html = Path("static/index.html").read_text(encoding="utf-8")
    return html.replace('href="/api/catalog"', f'href="/api/catalog?rev={catalog_version()}"', 1)


@app.get("/")
def home():
    page = frontend_page()
    return HTMLResponse(page.replace("<!--BUILD-->", " · " + build_id()),
                        headers={"Cache-Control": "no-cache"})


@app.api_route("/mazo/{slug}", methods=["GET", "HEAD"])
def shared_deck_page(slug: str, request: Request):
    entry = sharing.public_entry(slug)
    if entry is None:
        raise HTTPException(404, "Este mazo público ya no está disponible.")
    # Loading a shared deck must not wait on or preload the gallery.
    page = re.sub(r'<link [^>]*href="/api/feed"[^>]*>', '', frontend_page())
    origin = sharing.public_origin(request)
    page = page.replace("<title>DeckLens · One Piece TCG</title>",
                        sharing.metadata(entry, slug, origin, v.catalog()), 1)
    return HTMLResponse(page.replace("<!--BUILD-->", " · " + build_id()),
                        headers={"Cache-Control": "no-cache"})


@app.get("/api/shared/{slug}")
def shared_deck(slug: str):
    entry = sharing.public_entry(slug)
    if entry is None:
        raise HTTPException(404, "Este mazo público ya no está disponible.")
    return entry


@app.get("/api/prices")
def deck_prices():
    return prices.market()


@app.get("/api/catalog/status")
def catalog_status():
    import regional

    return {**catalog_sync.status(), "regionalTemplates": sum(bool(digest) for _, digest in regional.signature()), "physicalV29": regional.v29_enabled()}


@app.get("/api/catalog")
def catalog(response: Response, rev: str | None = None):
    current = catalog_version()
    cards = {
        k: {**{field: c[field] for field in ("name", "kind", "color", "key", "cost")},
            "copyLimit": 1 if c["kind"] == "Leader" else allowed_copies(k)}
        for k, c in v.catalog().items()
    }
    # A rolling deployment or a sync during serialization can invalidate the URL.
    response.headers["Cache-Control"] = (
        "public, max-age=86400, immutable" if rev == current == catalog_version() else "no-store"
    )
    return cards


art_slots = Semaphore(3)


@lru_cache(maxsize=24)
def full_art(code):
    if not art_slots.acquire(timeout=0.25):
        raise HTTPException(503)
    try:
        for url in (
            f"https://en.onepiece-cardgame.com/images/cardlist/card/{code}.png",
            f"https://optcgapi.com/media/static/Card_Images/{code}.jpg",
        ):
            try:
                content = subprocess.check_output(
                    [
                        "curl",
                        "-fs",
                        "--max-filesize",
                        "1500000",
                        "--max-time",
                        "5",
                        url,
                    ],
                    timeout=6,
                )
                with Image.open(io.BytesIO(content), formats=("JPEG", "PNG")) as im:
                    if 300 <= im.width <= 2000 and 400 <= im.height <= 3000:
                        return content, Image.MIME[im.format]
            except (
                OSError,
                ValueError,
                Image.DecompressionBombError,
                subprocess.SubprocessError,
            ):
                continue
        raise HTTPException(404)
    finally:
        art_slots.release()


@app.get("/art/{code}")
def artwork(code: str):
    if not re.fullmatch(r"[A-Z0-9]+-[0-9]{3}", code) or code not in v.catalog():
        raise HTTPException(404)
    data, mime = full_art(code)
    return Response(
        data, media_type=mime, headers={"Cache-Control": "public,max-age=86400"}
    )


@app.get("/card/{key}")
def card(key: str):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,60}", key):
        raise HTTPException(404)
    path = v.CARDS / f"{key}.jpg"
    if not path.exists():
        path = catalog_sync.ROOT / (key+".jpg")
    if path.exists():
        return FileResponse(path, headers={"Cache-Control": "public,max-age=86400"})
    from print_index import sources

    url = v.supplemental.entries().get(key, {}).get("url") or sources().get(key)
    if not url:
        raise HTTPException(404)
    return RedirectResponse(url, headers={"Referrer-Policy": "no-referrer"})


@app.get("/photo/{name}")
def photo(name: str, small: bool = False):
    if not re.fullmatch(r"\d{10,22}-[0-3]\.jpg", name):
        raise HTTPException(404)
    path = src.POSTS / name
    if not path.exists():
        raise HTTPException(404)
    if small:
        thumb = path.with_suffix(".thumb.jpg")
        if not thumb.exists():
            with Image.open(path) as im:
                im.thumbnail((840, 750))
                im.save(thumb, quality=90)
        path = thumb
    return FileResponse(path, headers={"Cache-Control": "public,max-age=86400"})


# Upgrade stale automatic readings from a persistent volume after the first
# response. Never use deck transcriptions or write over files on disk.
gallery_lock = Lock()
gallery_cache = {}


def refresh_reading(key, image_path, scan):
    from refine import refine

    if not gallery_lock.acquire(blocking=False):
        return
    try:
        if key in gallery_cache:
            return
        with scan_slot():
            image = cv.imread(str(image_path))
            if image is None:
                return
            result = deepcopy(scan)
            if max(image.shape[:2]) > 1350:
                refine(image, result)
            gallery_cache[key] = result
    except HTTPException:
        # Interactive scans take priority. Try again on a later visit.
        return
    finally:
        gallery_lock.release()


def enrich(d, tasks):

    info = src.post(d["url"])
    p = info["photos"][d["index"]]
    result = Path("cache/" + d["scan_key"] + ".json")
    scan = None
    if result.exists():
        key = (result, result.stat().st_mtime_ns)
        scan = gallery_cache.get(key)
        if scan is None:
            scan = json.loads(result.read_text())
            if (
                scan.get("mode") == "photo"
                and sum(c["qty"] for c in scan["items"] if not c["excluded"]) != 51
            ):
                tasks.add_task(refresh_reading, key, src.POSTS / p["file"], scan)
    return dict(
        **d,
        post=info,
        file=p["file"],
        scan=scan,
    )


@app.get("/api/stats")
def stats():
    return learning.stats()


@app.get("/api/activity")
def activity():
    return dict(metrics.report(), scannerVersion=idle_training.scanner_version(), catalogSync=catalog_sync.status(), worker=idle_training.summary(), quantity=learning.readiness())


class ActivityEvent(BaseModel):
    event: Literal["opens", "attempts", "results", "exports", "partial", "empty",
                   "error_import", "error_file", "error_busy", "error_other"]
    source: Literal["x", "github", "other", "direct"] | None = None


@app.post("/api/activity/event", status_code=204)
def record_activity(body: ActivityEvent, request: Request):
    # Prevent ordinary cross-site browser requests, and don't store IPs,
    # user agents, identifiers, full referrers, or a request/event log.
    if request.headers.get("sec-fetch-site") not in (None, "same-origin", "none"):
        raise HTTPException(403)
    metrics.record(body.event)
    if body.event == "opens" and body.source:
        metrics.record("from_" + body.source)
    return Response(status_code=204)


class EditTotals(BaseModel):
    transitions: dict[str, Annotated[int, Field(strict=True, ge=1, le=64)]] = Field(default_factory=dict, max_length=12)
    separate: int = Field(default=0, strict=True, ge=0, le=64)
    model_config = {"extra": "forbid"}
    mode: Literal["digital", "photo"]
    added: int = Field(strict=True, ge=0, le=64)
    removed: int = Field(strict=True, ge=0, le=64)
    raised: int = Field(strict=True, ge=0, le=64)
    lowered: int = Field(strict=True, ge=0, le=64)


@app.post("/api/activity/edits", status_code=204)
def record_edits(body: EditTotals, request: Request):
    if request.headers.get("sec-fetch-site") not in (None, "same-origin", "none"):
        raise HTTPException(403)
    if not set(body.transitions) <= metrics.TRANSITIONS:
        raise HTTPException(422)
    up = sum(n for k,n in body.transitions.items() if k[0] < k[2])
    if up > body.raised or sum(body.transitions.values())-up > body.lowered or body.separate > body.raised:
        raise HTTPException(422)
    metrics.record_edits(body.mode, body.model_dump(include=set(metrics.EDIT_FIELDS)),
                         body.transitions, body.separate)
    return Response(status_code=204)


@app.get("/api/feed")
def feed(tasks: BackgroundTasks):
    recent = Path("cache/recent.json")
    posts = json.loads(recent.read_text()) if recent.exists() else []
    for d in examples():
        if (src.POSTS / f"{d['id']}.json").exists():
            try:
                posts.append(enrich(d, tasks))
            except (IndexError, ValueError):
                continue
    meta = src.meta() if Path("cache/meta.json").exists() else []
    known = {str(d["post"]["id"]) for d in posts if d.get("post", {}).get("id")}
    posts.extend(sharing.context(d) for d in community.feed() if d["post"]["id"] not in known)
    return {"posts": posts, "meta": meta, "prints": len(v.library()[1])+catalog_sync.status().get("images",0)}


@app.post("/api/refresh")
def refresh():
    try:
        return src.meta(True)
    except (ValueError, OSError, subprocess.SubprocessError):
        raise HTTPException(503, "GumGum no responde. Se conserva la última copia.")


class Link(BaseModel):
    url: str = Field(max_length=1000)


@app.post("/api/post")
def post(link: Link):
    try:
        return src.post(link.url)
    except (
        ValueError,
        IndexError,
        KeyError,
        TypeError,
        subprocess.SubprocessError,
    ) as e:
        raise HTTPException(
            422, str(e) if isinstance(e, ValueError) else "No se pudo leer X."
        )


@app.get("/api/profile/{handle}")
def profile(handle: str):
    try:
        return src.timeline(handle)
    except (ValueError, KeyError, TypeError, subprocess.SubprocessError):
        raise HTTPException(
            503,
            "X ha limitado el perfil. Puedes pegar enlaces de publicaciones individuales.",
        )


@contextmanager
def scan_slot():
    """Limit decoded images to one per process, with two waiting requests."""
    idle_training.note_activity()
    busy = "Hay otro análisis en curso."
    if not capacity.acquire(blocking=False):
        raise HTTPException(429, busy)
    try:
        if not workers.acquire(timeout=45):
            raise HTTPException(429, busy)
        try:
            yield
        finally:
            workers.release()
    finally:
        capacity.release()


@lru_cache(maxsize=64)
def _public_scan(path: Path, _mtime: int, _size: int, _catalog=0, _regional=()):
    """Cache only public image results, never uploads or decoded pixels."""
    im = cv.imread(str(path))
    if im is None:
        raise HTTPException(422, "No se pudo descargar ninguna foto de X.")
    return learning.describe(im, read_print(im, "auto"))


def scan_public_photo(path):
    import regional

    with scan_slot():
        st = path.stat()
        # select_builds may attach another image's leader to the result.
        return deepcopy(_public_scan(path, st.st_mtime_ns, st.st_size, catalog_sync.revision(), regional.signature()))


LearningKey = Annotated[str | None, Header(alias="X-DeckLens-Key")]


@app.post("/api/learning")
def teach(body: learning.Submission, key: LearningKey = None):
    result = learning.contribute(body, key)
    metrics.record("labels", result["accepted"])
    return result


@app.post("/api/learning/forget")
def forget(key: LearningKey = None):
    return learning.forget(key)


@app.post("/api/card-crop")
def card_crop(file: UploadFile):
    """Rank one user-selected front. Never add, count or store a card."""
    with scan_slot():
        raw = file.file.read(256001)
        if len(raw) > 256000:
            raise HTTPException(413, "Recorte demasiado grande.")
        try:
            with Image.open(io.BytesIO(raw), formats=("JPEG",)) as image:
                if image.size != (210, 294):
                    raise HTTPException(422, "Dimensiones incorrectas.")
                front = cv.cvtColor(np.asarray(image.convert("RGB")), cv.COLOR_RGB2BGR)
        except (OSError, ValueError, Image.DecompressionBombError) as error:
            raise HTTPException(422, "JPEG inválido.") from error
        from front_search import rank_front
        choices = [key.split("_")[0] for key, _ in v.identify([front])[0]]
        return {"choices": rank_front(front, choices)}


@app.post("/api/scan")
def scan(
    file: UploadFile,
    mode: Literal["auto", "digital", "photo", "corner"] = "auto",
    key: LearningKey = None,
):
    with scan_slot():
        result = _scan_upload(file, mode)
    learning.record_scan(result)
    if any(not c["excluded"] for c in result["items"]):
        metrics.record("scans")
    return learning.offer(result, key)


def read_print(im, mode):
    import os

    scan = _read_combined(im, mode)
    if mode not in ("photo", "auto") or scan.get("mode") != "photo" or os.getenv("DECKLENS_STACK_CNN", "1") != "1":
        return scan
    try:
        import stack_cnn

        return stack_cnn.correct(im, scan, v.catalog())
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, IndexError, cv.error):
        import logging
        logging.getLogger(__name__).exception("Optional neural pile reader unavailable")
        return scan


def _read_combined(im, mode):
    import os
    import photo_fusion

    original = _read_once(im, mode)
    if mode not in ("photo", "auto") or original.get("mode") != "photo" or os.getenv("DECKLENS_PHOTO_FUSION", "1") != "1":
        return original
    try:
        cards = v.catalog()
        alternate = None
        kind = photo_fusion.retry_kind(im, original, cards)
        if kind:
            enhanced = photo_fusion.enhance(im, kind)
            alternate = _read_once(enhanced, "photo")
            selected = photo_fusion.choose(original, alternate, cards)
            if selected is not original:
                return selected
        if os.getenv("DECKLENS_PATCH_READER", "1") == "1":
            import patch_reader
            patched = patch_reader.recover(im, original, cards)
            if patched is not original:
                return patched
        if os.getenv("DECKLENS_PRINT_ANCHORS", "1") == "1":
            import print_anchors
            candidate = print_anchors.recover(im, original, cards)
            if alternate is not None and sum(photo_fusion.inventory(candidate).values()) != 51:
                refined = print_anchors.recover(enhanced, alternate, cards)
                if refined is not alternate:
                    return photo_fusion.choose(candidate, refined, cards)
            return candidate
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, IndexError, cv.error):
        import logging
        logging.getLogger(__name__).exception("Optional second photo reading unavailable")
    return original


def _read_once(im, mode):
    from collections import Counter
    import digital_corner
    import kaizoku
    import printed_code
    scan = v.analyze(im, "digital" if mode == "corner" else mode)
    try:
        if scan.get("mode") == "digital":
            candidate = kaizoku.apply(im, scan, v.catalog())
            if candidate is not None:
                if mode == "corner":
                    candidate["cornerReview"] = candidate["cornerAuto"]
                return candidate
    except (ValueError, KeyError, TypeError, OSError, RuntimeError, cv.error):
        import logging
        logging.getLogger(__name__).warning("Optional CardKaizoku reader unavailable")
    try:
        if any(c.get("quad") and c.get("matches",0)<7 for c in scan["items"]):
            scan = printed_code.verify(im, deepcopy(scan), v.catalog())
        if mode == "corner" or (scan.get("mode") == "digital" and
                               sum(not c["excluded"] for c in scan["items"]) >= 6):
            cards = v.catalog()
            candidate = digital_corner.apply(im, deepcopy(scan), cards)
            changes = [{"index": i, "item": c} for i,c in enumerate(candidate["items"])
                       if c.get("cornerEvidence")]
            counts = Counter()
            for c in candidate["items"]:
                if not c["excluded"] and cards.get(c["id"],{}).get("kind") != "Leader":
                    counts[c["id"]] += c["qty"]
            if mode == "corner":
                scan = candidate
                scan["cornerReview"] = len(changes)
            elif changes:
                if (counts and all(k in cards and n<=allowed_copies(k) for k,n in counts.items())
                        and sum(counts.values())<=50):
                    candidate["cornerOriginal"] = scan["items"]
                    candidate["cornerAuto"] = len(changes)
                    scan = candidate
                else:
                    scan["cornerChanges"] = changes
    except (ValueError, KeyError, TypeError, OSError, RuntimeError, cv.error):
        import logging
        logging.getLogger(__name__).warning("Optional print reader unavailable")
    try:
        import physical_review

        if physical_review.enabled() and scan.get("mode") == "photo":
            scan = physical_review.apply(im, scan, v.catalog())
    except (ValueError, KeyError, TypeError, OSError, RuntimeError, cv.error):
        import logging
        logging.getLogger(__name__).warning("Optional physical review unavailable")
    return scan


def _scan_upload(file, mode):
    raw = file.file.read(21000001)
    if len(raw) > 21000000:
        raise HTTPException(413, "El archivo supera 21 MB.")
    try:
        im = Image.open(io.BytesIO(raw), formats=("PNG", "JPEG", "WEBP"))
        if min(im.size) < 75 or im.width * im.height > 26000000:
            raise ValueError()
        im = cv.cvtColor(
            np.asarray(ImageOps.exif_transpose(im).convert("RGB")), cv.COLOR_RGB2BGR
        )
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError):
        raise HTTPException(
            422,
            "Usa una imagen JPG, PNG o WebP de entre 75 px por lado y 26 megapíxeles.",
        )
    scan = read_print(im, mode)
    result = learning.describe(im, scan)
    if result.get("missingFronts"):
        from missing_front import prepare_feedback
        try:
            prepare_feedback(im, result)
        except (ValueError, KeyError, TypeError, OSError, RuntimeError, cv.error):
            # Suggestions can be reviewed without a learning ticket.
            import logging
            logging.getLogger(__name__).warning("Missing-front feedback unavailable")
    return result


class ImportLink(Link):
    share_public: bool = False


PublisherKey = Annotated[str | None, Header(alias="X-DeckLens-Publisher")]


@app.get("/api/community/latest/{pid}")
def latest_review(pid: str, file: str, version: int):
    if not re.fullmatch(r"[0-9]{10,22}",pid):
        raise HTTPException(404)
    published = community.lookup(pid)
    newer = [entry for entry in (published or {}).get("entries",[])
             if entry["file"] == file and entry.get("manual",{}).get("version",0)>version]
    return {"entries":[sharing.context(d) for d in newer]}


@app.post("/api/community/review")
def save_public_review(body: community.Review, publisher: PublisherKey = None):
    data = community.save_review(body, publisher, v.catalog())
    data["entries"] = [sharing.context(d) for d in data["entries"]]
    return data


@app.post("/api/read")
def import_post(link: ImportLink, key: LearningKey = None, publisher: PublisherKey = None):
    idle_training.note_activity()
    return read(link, interactive=True, key=key, share_public=link.share_public, publisher=publisher)


def read(link: Link, *, interactive=False, key=None, share_public=False, publisher=None):
    data = post(link)
    results = []
    for p in data["photos"]:
        res = scan_public_photo(src.POSTS / p["file"])
        results.append(dict(**res, file=p["file"]))
    best = select_builds(data, results)
    if interactive:
        if share_public:
            best["shared"] = community.publish(best, v.catalog(), publisher)
            if best["shared"]["status"] == "added":
                metrics.record("shared")
        else:
            published = community.lookup(data["id"], publisher)
            if published:
                best["shared"] = published
    if best.get("shared"):
        best["shared"]["entries"] = [sharing.context(d) for d in best["shared"]["entries"]]
    builds = [best, *best["alternatives"]]
    if interactive and any(not c["excluded"] for b in builds for c in b["items"]):
        metrics.record("scans")
        metrics.record("x_imports")
    for scan in builds:
        if interactive:
            learning.record_scan(scan)
            learning.offer(scan, key)
        else:
            for item in scan["items"]:
                item.pop("_features", None)
    return best


def select_builds(data, results):
    """Keep distinct deck photos separate, including multiple builds of one leader."""

    def score(r):
        return len({c["id"] for c in r["items"] if not c["excluded"]})

    best = max(results, key=score)
    others = [r for r in results if r is not best and score(r) >= 6]

    def isleader(item):
        return v.catalog().get(item["id"], {}).get("kind") == "Leader"

    if not others and not any(map(isleader, best["items"])):
        other = [c for r in results if r != best for c in r["items"] if isleader(c)]
        if len(other) == 1:
            best["items"].append(
                dict(other[0], quad=None, review=True, reason="Otra foto del post")
            )
        elif not other and best.get("mode") == "photo" and data.get("text"):
            from caption_leader import infer

            suggestion = infer(data["text"], best["items"], v.catalog())
            if suggestion:
                best["items"].append(suggestion)
    return dict(**best, post=data, alternatives=others)
