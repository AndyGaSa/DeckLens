"""Public examples. Photo indices and context are human labels for evaluation only."""

from sources import EXAMPLES

# (main image, extra leader photo, placement, event, leader, manually transcribed quantities)
LABELS = [
    (
        1,
        None,
        "Top 32",
        "Regional de París",
        "EB05-010",
        "4xOP13-113 2xEB05-050 4xOP09-106 4xEB05-057 4xOP17-109 3xOP18-031 2xOP12-112 4xEB05-052 4xEB05-055 2xEB04-058 4xEB05-016 1xOP13-031 4xOP17-114 1xOP17-112 3xOP17-022 4xOP14-118",
    ),
    (
        0,
        None,
        "Ganador",
        "Regional de París",
        "OP18-021",
        "4xEB02-017 4xOP18-061 4xPRB02-005 2xOP18-031 4xOP18-027 3xEB02-035 2xOP18-072 4xOP18-034 4xOP15-078 3xOP09-078 2xOP18-038 4xOP18-075 4xOP18-076 3xOP18-077 3xOP18-078",
    ),
    (
        2,
        None,
        "Ganador",
        "Treasure Cup de Montreal",
        "OP12-061",
        "4xEB05-040 4xOP15-078 1xOP13-076 3xOP12-108 4xOP16-064 4xOP16-078 4xOP12-115 1xOP07-076 3xST10-010 4xP-093 4xP-088 4xEB04-058 4xEB04-038 4xOP16-065 1xEB03-062 1xOP14-061",
    ),
    (
        1,
        0,
        "Top 8",
        "OP Cruise",
        "OP18-060",
        "4xOP18-084 4xOP18-097 4xOP18-095 4xOP18-085 4xOP18-064 4xOP18-083 2xOP18-088 2xOP13-091 4xOP15-078 5xOP18-093 4xOP18-119 4xOP18-096 2xOP05-077 1xOP18-065 1xEB05-034 1xOP05-119",
    ),
    (
        0,
        1,
        "6–4",
        "Regional de París",
        "OP18-060",
        "4xOP18-084 4xOP18-085 3xEB05-034 4xOP18-064 4xOP18-083 2xOP18-088 3xOP16-065 4xOP18-119 1xOP05-119 6xOP18-093 4xOP15-078 4xOP18-095 3xOP18-096 4xOP18-097",
    ),
    (
        0,
        None,
        "Top 32",
        "Treasure Cup de París",
        "OP09-042",
        "4xOP09-056 3xOP17-050 4xOP09-057 1xOP16-058 4xOP09-060 2xOP18-047 2xOP18-051 2xOP17-054 4xOP16-056 4xST25-005 3xST25-002 2xOP12-049 4xOP09-048 4xST25-003 4xEB05-021 3xOP09-051",
    ),
    (
        0,
        None,
        "Top 8",
        "Luffy RP · Evento sin confirmar",
        "ST10-002",
        "4xOP09-078 4xEB04-007 3xP-107 4xOP05-119 4xOP17-074 4xEB05-033 4xEB04-002 4xOP15-078 4xOP01-016 1xOP13-016 3xST21-003 3xST18-001 4xEB01-061 4xST31-005",
    ),
    (
        2,
        None,
        "Ganador",
        "Store Treasure Cup · TCG Tavern",
        "OP14-040",
        "4xOP14-042 4xOP14-050 4xOP14-051 4xOP14-046 1xOP18-051 4xOP14-056 4xP-048 4xOP14-043 2xOP14-047 1xEB05-028 2xOP17-049 3xOP08-047 4xOP14-054 4xOP14-049 2xOP18-046 3xOP07-057",
    ),
    (
        0,
        None,
        "Top 64",
        "Florida · Franky A",
        "OP18-021",
        "4xEB02-017 4xOP18-076 3xOP18-077 4xOP18-034 4xOP18-031 4xOP18-061 4xOP18-075 3xOP18-078 4xOP18-027 1xOP18-029 4xOP18-038 4xOP15-078 3xOP09-078 4xEB02-035",
    ),
    (
        0,
        None,
        "Construcción",
        "Luffy con Alvida · Japón",
        "OP11-040",
        "4xOP13-043 4xST18-001 4xOP17-074 4xEB01-061 2xOP11-053 4xOP11-054 4xOP09-048 4xP-107 4xOP06-119 2xOP18-046 4xEB05-021 4xOP09-078 4xOP11-080 2xOP08-076",
    ),
]

# Each additional build gets its own evaluation and TXT despite a shared post.
VARIANTS = {
    "2132503403301405050": [
        (
            1,
            None,
            "Top 64",
            "Florida · Franky B",
            "OP18-021",
            "4xEB02-017 4xOP18-038 2xOP09-078 4xOP18-061 3xOP18-077 3xOP18-078 4xOP18-075 4xOP18-076 1xOP18-029 3xOP13-027 4xOP18-027 4xPRB02-005 4xOP18-034 4xOP15-078 2xOP18-072",
        ),
    ],
}


def examples():
    for url, first in zip(EXAMPLES, LABELS, strict=True):
        author, _, pid = url.split("/")
        labels = [first, *VARIANTS.get(pid, [])]
        for order, (index, extra, place, event, leader, rows) in enumerate(labels):
            deck = {
                leader: 1,
                **{v.split("x")[1]: int(v.split("x")[0]) for v in rows.split()},
            }
            yield {
                "id": pid,
                "scan_key": pid if not order else f"{pid}-{index}",
                "variant": chr(65 + order) if len(labels) > 1 else "",
                "author": author,
                "index": index,
                "extra": extra,
                "place": place,
                "event": event,
                "leader": leader,
                "deck": deck,
                "url": "https://x.com/" + url,
            }
