"""Repeatable, lazy simulation of public-catalog card stacks (not photos or labels from users)."""

import hashlib
import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import cv2 as cv
import numpy as np


SPLITS = ("train", "valid", "test")
WIDTH, HEIGHT = 238, 216
CARD_W, CARD_H = 69, 97
VERSION = "stacks-v2.2"
_Y, _X = np.indices((HEIGHT, WIDTH))
_WAVES = 7 * np.sin(_Y * .14 + _X * .02) + 10 * np.cos(_X * .051 + _Y * .025)


@dataclass(frozen=True)
class Art:
    code: str
    key: str
    path: Path
    digest: str


@dataclass
class Example:
    image: np.ndarray
    quad: np.ndarray
    count: int
    code: str
    print_key: str
    nuisance: dict


def catalog_groups(index_path, cards_path, seed=732) -> dict[str, list[Art]]:
    """Partition canonical codes (all variants), joining hashes shared by two codes."""
    cards_path = Path(cards_path)
    index = json.loads(Path(index_path).read_text())
    arts = []
    for key, info in sorted(index.items()):
        code = info.get("id")
        if not code or info.get("kind") == "Leader":
            continue
        path = cards_path / f"{key}.jpg"
        if path.is_file():
            arts.append(Art(code, key, path, hashlib.sha256(path.read_bytes()).hexdigest()))
    roots = {art.code: art.code for art in arts}

    def find(code):
        while roots[code] != code:
            code = roots[code]
        return code

    hashed = {}
    for art in arts:
        previous = hashed.setdefault(art.digest, art.code)
        x, y = sorted((find(previous), find(art.code)))
        roots[y] = x
    components = sorted({find(art.code) for art in arts})
    if len(components) < 6:
        raise ValueError("Need at least six independent catalog code groups")
    components.sort(key=lambda code: hashlib.sha256(f"{seed}:{code}".encode()).digest())
    n_valid = max(1, round(len(components) * .15))
    labels = {code: ("test" if i < n_valid else "valid" if i < 2 * n_valid else "train")
              for i, code in enumerate(components)}
    return {split: [art for art in arts if labels[find(art.code)] == split] for split in SPLITS}


def fingerprint(groups):
    payload = "\n".join(f"{split}:{art.code}:{art.key}:{art.digest}"
                        for split in SPLITS for art in groups[split])
    return hashlib.sha256(payload.encode()).hexdigest()


@lru_cache(maxsize=384)
def _load(path):
    art = cv.imread(str(path))
    if art is None:
        raise ValueError(f"Undecodable public art asset: {path.name}")
    return cv.resize(art, (CARD_W - 6, CARD_H - 6), interpolation=cv.INTER_AREA)


def _place(canvas, art, x, y, sleeve, shift=0.0, glare=0.0, transparent=False):
    # Draw opaque/transparent sleeve lips. Out of frame cards crop naturally.
    patch = np.full((CARD_H, CARD_W, 3), sleeve, dtype=np.uint8)
    patch[3:-3, 3:-3] = _load(art.path)
    if shift or glare:
        add = np.full_like(patch, glare, dtype=np.float32)
        coords = np.arange(CARD_W, dtype=np.float32)[None, :]
        fringe = np.exp(-.5 * ((coords - CARD_W * (.3 + shift)) / 5.) ** 2)
        add *= fringe[..., None]
        patch = np.clip(patch.astype(np.float32) + add, 0, 255).astype(np.uint8)
    l, t, r, b = max(0, x), max(0, y), min(canvas.shape[1], x + CARD_W), min(canvas.shape[0], y + CARD_H)
    if l < r and t < b:
        rows, cols = slice(t-y,b-y), slice(l-x,r-x)
        if transparent:
            # Only the sleeve's lip is transparent; the inserted card is opaque.
            alpha = np.full((CARD_H,CARD_W,1), .38, dtype=np.float32)
            alpha[3:-3,3:-3] = 1.
            a = alpha[rows, cols]
            canvas[t:b,l:r] = canvas[t:b,l:r]*(1-a) + patch[rows,cols]*a
        else:
            canvas[t:b, l:r] = patch[rows, cols]


def _background(rng):
    # Procedural playmat, independent of card identity and label.
    tint = rng.uniform(15, 140, 3)
    noise = rng.normal(0, 2.5, (HEIGHT, WIDTH))
    background = np.clip(tint[None, None, :] + (_WAVES + noise)[..., None], 0, 255).astype(np.uint8)
    if rng.random() < .78:
        grid = tuple(int(i) for i in np.clip(tint + rng.uniform(10, 55), 0, 255))
        cv.rectangle(background, (8, 8), (WIDTH - 9, HEIGHT - 9), grid)
        cv.line(background, (6, HEIGHT // 3), (WIDTH - 7, HEIGHT // 3), grid, 2)
    return background


def sample(pool, index, seed=42, code_members=None):
    """Index is balanced modulo four; all random variation is deterministic."""
    if len(pool) < 2:
        raise ValueError("Need at least two print assets per split")
    rng = np.random.default_rng(np.random.SeedSequence([seed, index]))
    count = index % 4 + 1
    front = pool[int(rng.integers(len(pool)))]
    siblings = (code_members[front.code] if code_members is not None else
                np.flatnonzero([art.code == front.code for art in pool]))
    canvas = _background(rng)
    px, py = 116, 77
    layout = int(rng.integers(4))  # left, right, above, below
    dx, dy = ((-1, 0), (1, 0), (0, -1), (0, 1))[layout]
    # Per-stack spacing is sometimes narrow; per-copy jitter is bounded.
    stride = int(rng.integers(8, 18))
    sleeve_style = int(rng.integers(3))
    sleeve = ((12, 12, 12), (216, 216, 216), (116, 112, 107))[sleeve_style]
    sheen = int(rng.integers(30, 116)) if rng.random() < .37 else 0
    foil = int(rng.integers(18, 87)) if rng.random() < .25 else 0
    has_neighbor = rng.random() < .63
    if has_neighbor:
        other = pool[int(rng.integers(len(pool)))]
        for _ in range(20):
            if other.code != front.code:
                break
            other = pool[int(rng.integers(len(pool)))]
        if other.code != front.code:
            position = [(28, 113), (189, 40), (104, 7), (159, 174)][int(rng.integers(4))]
            _place(canvas, other, *position, sleeve, transparent=sleeve_style == 2)
    x, y = px, py
    for i in range(count - 1, -1, -1):
        # Both repeated art and alternate art within a stack are represented.
        art = pool[int(rng.choice(siblings))] if i and rng.random() < .22 else front
        drift = 0 if i == 0 else int(rng.integers(-2, 3))
        depth = i * stride + (int(rng.integers(-2, 3)) if i else 0)
        x, y = px + dx * depth + (drift if dx == 0 else 0), py + dy * depth + (drift if dy == 0 else 0)
        _place(canvas, art, x, y, sleeve, shift=float(rng.uniform(-.17, .17)), glare=sheen+foil,
               transparent=sleeve_style == 2)
    prop = str(rng.choice(["none", "dice", "prize", "don"], p=[.59, .17, .12, .12]))
    if prop == "dice":
        xx, yy = int(rng.integers(133, 181)), int(rng.integers(125, 157))
        cv.rectangle(canvas, (xx, yy), (xx + 15, yy + 15), (90, 30, 118), -1)
        for cx, cy in ((4, 4), (11, 11), (11, 4)):
            cv.circle(canvas, (xx + cx, yy + cy), 1, (220, 222, 181), -1)
    if prop == "don":
        cv.rectangle(canvas, (18, 23), (70, 96), (220, 220, 222), -1)
        cv.putText(canvas, "DON!!", (23, 58), cv.FONT_HERSHEY_SIMPLEX, .43, (8, 8, 8), 1, cv.LINE_AA)
    if prop == "prize":
        cv.rectangle(canvas, (19, 151), (77, 201), (113, 185, 225), -1)
        cv.circle(canvas, (46, 176), 12, (50, 93, 197), -1)
    # Independent mild camera rotation, projective shift, scale and JPEG noise.
    quad = np.float32([[x, y], [x + CARD_W, y], [x + CARD_W, y + CARD_H], [x, y + CARD_H]])
    angle = float(rng.uniform(-17, 17))
    rot = np.eye(3, dtype=np.float32)
    rot[:2] = cv.getRotationMatrix2D((WIDTH / 2, HEIGHT / 2), angle, 1.)
    scene = np.float32([[0, 0], [WIDTH-1, 0], [WIDTH-1, HEIGHT-1], [0, HEIGHT-1]])
    perspective = cv.getPerspectiveTransform(scene, scene + rng.uniform(-12, 12, (4, 2)).astype(np.float32))
    matrix = perspective @ rot
    canvas = cv.warpPerspective(canvas, matrix, (WIDTH, HEIGHT), borderMode=cv.BORDER_REFLECT101)
    quad = cv.perspectiveTransform(quad[None], matrix)[0]
    level = float(rng.choice([.60, .77, 1., 1.30, 1.74], p=[.12, .20, .43, .14, .11]))
    canvas = cv.resize(canvas, None, fx=level, fy=level, interpolation=cv.INTER_AREA if level < 1 else cv.INTER_LINEAR)
    quad = quad * level + rng.normal(0, .45 * level, (4, 2)).astype(np.float32)
    if rng.random() < .28:
        canvas = cv.GaussianBlur(canvas, (3, 3), float(rng.uniform(.25, 1.3)))
    quality = int(rng.integers(48, 96))
    ok, packed = cv.imencode(".jpg", canvas, [cv.IMWRITE_JPEG_QUALITY, quality])
    if not ok:
        raise RuntimeError("JPEG encoding failed")
    canvas = cv.imdecode(packed, cv.IMREAD_COLOR)
    return Example(canvas, quad.astype(np.float32), count, front.code, front.key,
                   {"layout": layout, "sleeve": sleeve_style, "foil": bool(foil),
                    "glare": bool(sheen), "neighbor": bool(has_neighbor), "prop": prop,
                    "angle": angle, "scale": level, "jpeg": quality})


def iter_examples(groups, split, size=20_000, seed=42):
    if split not in SPLITS or size <= 0 or size % 4:
        raise ValueError("Split must be known and size must be divisible by 4")
    split_seed = seed + (SPLITS.index(split) * 991)
    pool = groups[split]
    code_members = {}
    for i, art in enumerate(pool):
        code_members.setdefault(art.code, []).append(i)
    for i in range(size):
        yield sample(pool, i, split_seed, code_members)
