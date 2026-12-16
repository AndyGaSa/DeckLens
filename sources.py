"""Public post and tournament importers. No accounts, cookies or API keys."""

import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit

from PIL import Image, ImageOps

POSTS = Path("cache/posts")
POSTS.mkdir(parents=True, exist_ok=True)
EXAMPLES = [
    "silveroptcg/status/2132538771132301440",
    "dogxwisdom/status/2132490803960504468",
    "mint_wnw/status/2131921987781963918",
    "speedroop99/status/2131140144006938760",
    "bangla__boi/status/2132033706021781812",
    "giorgioking98/status/2132197313728897033",
    "davidmelee98/status/2129893698787782803",
    "jinbeenjoyernr1/status/2131926476916236532",
    "sstorm_tcg/status/2132503403301405050",
    "ittyan_onepiece/status/2132275806915502155",
]


def read(url):
    return subprocess.check_output(
        ["curl", "-fsS", "--max-time", "15", "--max-filesize", "21000000", url],
        stderr=subprocess.DEVNULL,
    )


def parse_url(value):
    match = re.fullmatch(
        r"https?://(?:(?:www|mobile)\.)?(?:x|twitter)\.com/([\w]{1,15})/status/(\d{10,22})(?:/photo/\d)?/?(?:[?#].*)?",
        value.strip(),
        re.ASCII,
    )
    if not match:
        raise ValueError("Usa un enlace de publicación de x.com o twitter.com.")
    return match.groups()


def photo(args):
    pid, i, url = args
    obj = urlsplit(url)
    if obj.hostname != "pbs.twimg.com" or not re.fullmatch(
        r"/media/[A-Za-z0-9_-]+(?:\.\w+)?", obj.path
    ):
        return None
    base = "https://pbs.twimg.com" + obj.path
    path = POSTS / f"{pid}-{i}.jpg"
    for size in ("orig", "large", "medium"):
        try:
            if not path.exists():
                raw = read(base + "?name=" + size)
                im = Image.open(BytesIO(raw))
                if im.width * im.height > 26000000:
                    continue
                im = ImageOps.exif_transpose(im).convert("RGB")
                im.save(path, quality=96)
            with Image.open(path) as im:
                return {"file": path.name, "width": im.width, "height": im.height}
        except (OSError, ValueError, subprocess.CalledProcessError):
            continue


def post(url):
    author, pid = parse_url(url)
    path = POSTS / f"{pid}.json"
    if path.exists():
        return json.loads(path.read_text())
    for host in ("api.fxtwitter.com", "api.vxtwitter.com"):
        try:
            info = json.loads(read(f"https://{host}/{author}/status/{pid}"))
            t = info.get("tweet", info)
            if t.get("author", {}).get("protected") or t.get("protected"):
                continue
            links = [p["url"] for p in t.get("media", {}).get("photos", [])] or t.get(
                "mediaURLs", []
            )
            handle = (
                t.get("author", {}).get("screen_name")
                or t.get("user_screen_name")
                or author
            )
            if not re.fullmatch(r"\w{1,15}", handle, re.ASCII):
                continue
            if links:
                break
        except (AttributeError, KeyError, ValueError, subprocess.CalledProcessError):
            continue
    else:
        raise ValueError("No se pudo leer el post público. Prueba subiendo la foto.")
    with ThreadPoolExecutor(4) as pool:
        photos = list(
            filter(
                None, pool.map(photo, [(pid, i, l) for i, l in enumerate(links[:4])])
            )
        )
    if not photos:
        raise ValueError("No se pudo descargar ninguna foto de X.")
    result = {
        "id": pid,
        "author": handle,
        "text": t.get("text", "")[:1600],
        "date": t.get("created_at", t.get("date")),
        "photos": photos,
    }
    path.write_text(json.dumps(result, ensure_ascii=False))
    return result


if __name__ == "__main__":
    for s in EXAMPLES:
        try:
            p = post("https://x.com/" + s)
            print(p["author"], p["text"][:250], p["photos"], flush=True)
        except ValueError as e:
            print(e)


def parse_meta(html):
    raw = html.replace('\\"', '"')
    records = []
    seen = set()
    for block in re.findall(
        r'\{"region":"[^{}]{0,800}"decklist":"[^{}]{0,1600}\}', raw
    ):
        try:
            d = json.loads(block)
            if d["id"] in seen:
                continue
            if not re.fullmatch("[a-f0-9-]{36}", d["id"]):
                continue
            main = {}
            for count, code in re.findall(r"(\d+)x([A-Z]+\d*-\d{3})", d["decklist"]):
                main[code] = main.get(code, 0) + int(count)
            if sum(main.values()) != 50:
                continue
            data = {
                k: d.get(k)
                for k in (
                    "date",
                    "id",
                    "leader_id",
                    "author",
                    "country",
                    "placement",
                    "event_name",
                    "tournament_type",
                    "set",
                )
            }
            url = (
                "https://gumgum.gg/one-piece/decklists/deck/"
                + d["region"].lower()
                + "/"
                + d["set"].lower()
                + "/"
                + d["id"]
            )
            records.append(dict(**data, url=url, deck={d["leader_id"]: 1, **main}))
            seen.add(d["id"])
        except (ValueError, TypeError, KeyError):
            continue
    return records


def meta(refresh=False):
    path = POSTS.parent / "meta.json"
    if refresh or not path.exists():
        records = parse_meta(read("https://gumgum.gg/").decode())
        if not records:
            raise ValueError("GumGum no ha devuelto listas completas.")
        path.write_text(json.dumps(records))
    return json.loads(path.read_text())


def timeline(handle):
    # The public widget is rate limited; allow the user to paste a link independently.
    if not re.fullmatch(r"\w{1,15}", handle, re.ASCII):
        raise ValueError("Perfil no válido")
    page = read(
        "https://syndication.twitter.com/srv/timeline-profile/screen-name/" + handle
    ).decode()
    data = re.search(
        r'<script[^>]+id="__NEXT_DATA__"[^>]*>(.*?)</script>', page, re.DOTALL
    )
    if not data:
        raise ValueError("X no ha devuelto el perfil.")
    tweets = json.loads(data[1])["props"]["pageProps"]["timeline"]["entries"]
    urls = []
    for entry in tweets:
        t = entry.get("content", {}).get("tweet", {})
        if t.get("user", {}).get("screen_name", "").lower() != handle.lower():
            continue
        if not re.search(
            r"\b(?:won|winner|win|champion|decklist|top\s*\d+|\d+(?:st|nd|rd|th)\s+place|regionals?|1st|ganador|victoria)\b",
            t.get("full_text", ""),
            re.IGNORECASE,
        ):
            continue
        if t.get("entities", {}).get("media"):
            urls.append("https://x.com/" + handle + "/status/" + t["id_str"])
    return urls[:5]
