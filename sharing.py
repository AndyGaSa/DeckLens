"""Public deck links: read existing snapshots and cached X context, never scan."""

import json
import os
import re
from html import escape
from pathlib import Path
from urllib.parse import urlsplit

import community
import sources as src
from examples import examples

SLUG = re.compile(r"([0-9]{10,22})-([0-3])")


def read_json(path, default):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def context(entry):
    """Add already-public caption/photos without retaining anything new.

    Keep the accepted builds in post.photos; other media is for viewing only.
    Old snapshots may have deliberately omitted non-deck images.
    """
    post = entry.get("post") or {}
    pid = str(post.get("id", ""))
    if not re.fullmatch(r"[0-9]{10,22}", pid):
        return entry
    cached = read_json(src.POSTS / (pid + ".json"), {})
    if not isinstance(cached, dict) or cached.get("protected"):
        return entry
    if (str(cached.get("id")) != pid or
            str(cached.get("author", "")).lower() != str(post.get("author", "")).lower()):
        return entry
    media = []
    for item in (cached.get("photos") or [])[:4]:
        name = item.get("file", "") if isinstance(item, dict) else ""
        if re.fullmatch(rf"{pid}-[0-3]\.jpg", name) and (src.POSTS / name).is_file():
            if name not in media:
                media.append(name)
    return {**entry, "post": {**post, "text": str(cached.get("text") or "")[:1600],
                             "media": media}}


def public_entry(slug):
    match = SLUG.fullmatch(slug)
    if not match:
        return None
    pid, index = match.groups()
    filename = slug + ".jpg"
    if not (src.POSTS / filename).is_file():
        return None
    # Public lookup deliberately omits the publisher key, so draft/owner-only
    # snapshots never become shareable even if their file is cached.
    saved = community.lookup(pid) or {}
    for entry in saved.get("entries", []):
        if entry.get("file") == filename:
            return context(entry)
    recent = read_json(Path("cache/recent.json"), [])
    for entry in recent:
        post = entry.get("post") or {}
        if (entry.get("file") == filename and str(post.get("id")) == pid
                and not post.get("protected")):
            return context(entry)
    for entry in examples():
        if entry["id"] != pid or entry["index"] != int(index):
            continue
        post = read_json(src.POSTS / (pid + ".json"), {})
        if not post or post.get("protected") or str(post.get("id")) != pid:
            continue
        if not any(p.get("file") == filename for p in post.get("photos", [])):
            continue
        scan = read_json(Path("cache") / (entry["scan_key"] + ".json"), None)
        return context({**entry, "post": post, "file": filename, "scan": scan})
    return None


def public_origin(request):
    """Use a deployment-owned public origin behind host-rewriting proxies.

    A proxy that rewrites Host to decklens:3000 cannot supply a usable external
    URL through request.base_url. Never take a URL from a query parameter or
    caller-supplied forwarding header here; configure the canonical origin
    through the deployment environment instead.
    """
    configured = os.environ.get("DECKLENS_PUBLIC_ORIGIN", "").strip()
    if not configured:
        return str(request.base_url).rstrip("/")
    try:
        parts = urlsplit(configured)
        # Only an origin, never userinfo, paths, query strings or fragments.
        valid = (parts.scheme in ("https", "http") and bool(parts.hostname)
                 and parts.username is None and parts.password is None
                 and parts.path in ("", "/") and not parts.query and not parts.fragment
                 and not any(c.isspace() or c in '<>"\\' for c in configured))
        _ = parts.port
    except ValueError:
        valid = False
    if not valid:
        raise RuntimeError("DECKLENS_PUBLIC_ORIGIN must be an HTTP(S) origin")
    return configured.rstrip("/")


def metadata(entry, slug, origin, catalog):
    """HTML Open Graph tags for message previews; all values are escaped."""
    manual = entry.get("manual") or {}
    leader = manual.get("leader") or entry.get("leader")
    deck = manual.get("deck") or entry.get("deck") or {}
    name = catalog.get(leader, {}).get("name", leader) if leader else "One Piece TCG"
    title = f"{name} · @{entry.get('author', '')} | DeckLens"
    count = sum(q for code, q in deck.items() if code != leader)
    caption = " ".join((entry.get("post", {}).get("text") or "").split())
    status = "Revisión manual" if manual else "Escaneo sin verificar" if entry.get("raw") else "Lista de mazo"
    description = f"{count}/50 · {status} · TXT"
    if caption:
        description = caption[:265] + ("…" if len(caption) > 265 else "") + " · " + description
    url = f"{origin}/mazo/{slug}"
    image = f"{origin}/photo/{slug}.jpg?small=true"
    tags = {
        "og:type": "website", "og:site_name": "DeckLens", "og:title": title,
        "og:description": description, "og:url": url, "og:image": image,
        "og:image:alt": f"Foto del mazo de @{entry.get('author', '')}",
        "twitter:card": "summary_large_image", "twitter:title": title,
        "twitter:description": description, "twitter:image": image,
    }
    output = [f'<title>{escape(title)}</title>',
              f'<link rel="canonical" href="{escape(url, quote=True)}">',
              f'<meta name="description" content="{escape(description, quote=True)}">']
    for key, value in tags.items():
        attr = "property" if key.startswith("og:") else "name"
        output.append(f'<meta {attr}="{key}" content="{escape(value, quote=True)}">')
    return "\n    ".join(output)
