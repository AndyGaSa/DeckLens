"""One Piece deck construction limits, independent of the image model."""

from collections import defaultdict

# Card text overrides 5-1-2-3 in Bandai's Comprehensive Rules.
# https://en.onepiece-cardgame.com/cardlist/?series=569101
# https://en.onepiece-cardgame.com/cardlist/?series=569108
# https://en.onepiece-cardgame.com/cardlist/?series=569116
# https://en.onepiece-cardgame.com/cardlist/?series=569118
UNLIMITED = frozenset({"OP01-075", "OP08-072", "OP16-042", "OP18-093"})


def allowed_copies(code):
    return 50 if code in UNLIMITED else 4


def apply_copy_limits(scan):
    """Cap candidate groups by code, without adding or moving any copies."""
    groups = defaultdict(list)
    for item in scan["items"]:
        if not item["excluded"]:
            groups[item["id"]].append(item)
    for code, items in groups.items():
        remaining = allowed_copies(code)
        if sum(item["qty"] for item in items) <= remaining:
            continue
        # Keep the strongest visible groups; leave others available for review.
        for item in sorted(items, key=lambda x: (not x.get("review", True), x.get("matches", 0)), reverse=True):
            original = item["qty"]
            if original > remaining:
                item.update(review=True, rawQty=original, reason="Límite de copias por código")
                if remaining > 0:
                    item["qty"] = remaining
                else:
                    item["excluded"] = True
            remaining = max(0, remaining - original)
    return scan
