"""DeckLens — local, single-user API."""

import io
import json
import re
import subprocess
from pathlib import Path
from threading import Semaphore
from typing import Literal

import cv2 as cv
import numpy as np
from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageOps, UnidentifiedImageError
from pydantic import BaseModel, Field

import sources as src
import vision as v
from examples import examples

app = FastAPI(title="DeckLens")
workers = Semaphore(1)
app.mount("/static", StaticFiles(directory="static"), name="static")


@app.get("/")
def home():
    return FileResponse("static/index.html")


@app.get("/api/catalog")
def catalog():
    return {
        k: {field: c[field] for field in ("name", "kind", "color", "key", "cost")}
        for k, c in v.catalog().items()
    }


@app.get("/card/{key}")
def card(key: str):
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,60}", key):
        raise HTTPException(404)
    path = v.CARDS / f"{key}.jpg"
    if not path.exists():
        raise HTTPException(404)
    return FileResponse(path, headers={"Cache-Control": "public,max-age=86400"})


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


def enrich(d):

    info = src.post(d["url"])
    p = info["photos"][d["index"]]
    result = Path("cache/" + d["scan_key"] + ".json")
    return dict(
        **d,
        post=info,
        file=p["file"],
        scan=json.loads(result.read_text()) if result.exists() else None,
    )


@app.get("/api/feed")
def feed():
    recent = Path("cache/recent.json")
    posts = json.loads(recent.read_text()) if recent.exists() else []
    for d in examples():
        if (src.POSTS / f"{d['id']}.json").exists():
            try:
                posts.append(enrich(d))
            except (IndexError, ValueError):
                continue
    meta = src.meta() if Path("cache/meta.json").exists() else []
    return {"posts": posts, "meta": meta, "prints": len(v.library()[1])}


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


def inference(im, mode):
    if not workers.acquire(timeout=45):
        raise HTTPException(429, "Hay otro análisis en curso.")
    try:
        return v.analyze(im, mode)
    finally:
        workers.release()


@app.post("/api/scan")
def scan(file: UploadFile, mode: Literal["auto", "digital", "photo"] = "auto"):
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
    return inference(im, mode)


@app.post("/api/read")
def read(link: Link):
    data = post(link)
    results = []
    for p in data["photos"]:
        im = cv.imread(str(src.POSTS / p["file"]))
        res = inference(im, "auto")
        results.append(dict(**res, file=p["file"]))
    return select_builds(data, results)


def select_builds(data, results):
    """Keep distinct deck photos separate, including multiple builds of one leader."""

    def score(r):
        return len({c["id"] for c in r["items"] if not c["excluded"]})

    best = max(results, key=score)
    others = [r for r in results if r is not best and score(r) >= 6]

    def isleader(item):
        return v.catalog()[item["id"]]["kind"] == "Leader"

    if not others and not any(map(isleader, best["items"])):
        other = [c for r in results if r != best for c in r["items"] if isleader(c)]
        if len(other) == 1:
            best["items"].append(
                dict(other[0], quad=None, review=True, reason="Otra foto del post")
            )
    return dict(**best, post=data, alternatives=others)
