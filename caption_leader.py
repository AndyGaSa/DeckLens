import os
import re


def infer(text, rows, cards):
    if (
        not isinstance(text, str)
        or not text.strip()
        or os.getenv("DECKLENS_GAP_REVIEW", "1") != "1"
    ):
        return
    active = [r for r in rows if not r.get("excluded")]
    if sum(r["qty"] for r in active) != 50 or any(
        cards.get(r["id"], {}).get("kind") == "Leader" for r in rows
    ):
        return
    first = text.strip().splitlines()[0][:140]
    match = re.match(
        r"(?i)^(?:deck|leader|mazo|líder)\s*[:=-]\s*([a-z]{4,})\b|^([a-z]{4,})['’]s\s",
        first,
    )
    if not match:
        return
    token = (match[1] or match[2]).lower()
    colors = {
        color
        for emoji, color in zip(
            "🔴🟢🔵🟣⚫🟡", ("Red", "Green", "Blue", "Purple", "Black", "Yellow")
        )
        if emoji in first
    }
    if not 1 <= len(colors) <= 2 or any(
        not colors.intersection(cards.get(r["id"], {}).get("color", "").split())
        for r in active
    ):
        return
    candidates = [
        card
        for card in cards.values()
        if card["kind"] == "Leader"
        and set(card["color"].split()) == colors
        and any(
            word.startswith(token)
            for word in re.findall("[a-z]+", card["name"].split(" (")[0].lower())
        )
    ]
    standard = [card for card in candidates if not card["id"].startswith("P-")]
    if (
        len(standard) != 1
        or len({card["name"].split(" (")[0] for card in candidates}) != 1
    ):
        return
    leader = standard[0]
    return dict(
        id=leader["id"],
        key=leader["key"],
        qty=1,
        die=False,
        quad=None,
        review=True,
        excluded=False,
        matches=0,
        choices=[leader["id"]] + [c["id"] for c in candidates if c != leader],
        inferred=True,
        reason="Líder sugerido por el texto y los colores del post",
    )
