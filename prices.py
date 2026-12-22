"""Public OPTCG market estimates in integer USD cents."""
import json
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from threading import Lock
from time import monotonic
from urllib.request import urlopen

_sources = ("allSetCards", "allSTCards", "allPromos")
_lock = Lock()
_cache = {}


def minimums(rows):
    prices = {}
    for row in rows:
        code = row.get("card_set_id")
        if not isinstance(code, str) or not re.fullmatch(r"[A-Z0-9]+-\d{3}", code):
            continue
        try:
            value = Decimal(str(row.get("market_price")))
            if not value.is_finite() or not 0 < value < 10**8:
                continue
            cents = int((value * 100).to_integral_value(rounding=ROUND_HALF_UP))
        except InvalidOperation:
            continue
        if cents:
            prices[code] = min(cents, prices.get(code, cents))
    return prices


def _load(source):
    try:
        with urlopen(f"https://optcgapi.com/api/{source}/", timeout=10) as response:
            return minimums(json.load(response))
    except (OSError, ValueError, TypeError, AttributeError):
        logging.warning("Price feed unavailable: %s", source, exc_info=True)
        return {}


def market():
    with _lock:
        due = [s for s in _sources if s not in _cache or _cache[s][0] <= monotonic()]
        if due:
            with ThreadPoolExecutor(max_workers=3) as pool:
                for source, data in zip(due, pool.map(_load, due)):
                    _cache[source] = (monotonic() + (21600 if data else 300), data)
        prices = {}
        for _, data in _cache.values():
            for code, cents in data.items():
                prices[code] = min(cents, prices.get(code, cents))
        return {"cents": prices, "partial": any(not data for _, data in _cache.values())}
