"""The tears of a face that cries (#158), drawn for every character by face.py as its mouths are (mouths.py): the pictures of one eye's, from
the lower lid down the cheek, one a frame of FPS. Plain numpy; tests in test_face.py.

They come in this order (STEPS; kit/faces.py weeps() plays them): nothing, 'well' the water gathers on the lid, 'first' the first drop runs
down and leaves its wet line, 'run' drop after drop, which goes round, and 'dry' the last of it goes. Each begins as the one before ends."""
import numpy as np

FPS = 24
STEPS = (('well', 8), ('first', 30), ('run', 30), ('dry', 12))
COUNT = 1 + sum(n for _, n in STEPS)          # the pictures: 0 is nothing
PER_ROW = 9                                    # of the atlas
WIDE = 80                                      # smooth: a picture's width (px); its height is the card's
WATER, EDGE, GLINT, PALE = (0.76, 0.92, 1.0), (0.30, 0.56, 0.86), (1.0, 1.0, 1.0), (0.66, 0.84, 0.96)      # as the texture stores them
WET = 0.65                                     # the smooth wet line's alpha
FALL = (0.22, 0.90)                            # of its turn a drop gathers until the one, and is gone from the other on
TOP, END = 0.28, 0.30                          # a drop's way starts and ends this far from the picture's top and foot, in its widths

POOL = 0.84                                    # the water on the lid is this share of the picture's width


def step(k):
    """picture k (1 on) as (its step's name, how far into it: 0 to 1)"""
    k -= 1
    for name, n in STEPS:
        if k < n:
            return name, (k + 0.5) / n
        k -= n
    raise IndexError('there is no such tear')


def drop(p):
    """a drop at p of its turn: (how far down its way, how big, 0 to 1)"""
    a, b = FALL
    down = min(1.0, max(0.0, (p - a) / (b - a)))
    return down ** 1.35, min(1.0, p / a) ** 0.6 if p < a else max(0.0, 1 - (p - b) / (1 - b)) if p > b else 1.0


def state(k):
    """what picture k shows: (the pool on the lid, how strong; the wet line, from and to where on the way; the drop, where and how big)"""
    name, p = step(k)
    if name == 'well':
        return p, (0.0, 0.0), (0.0, 0.0)
    if name == 'dry':
        return 1 - p, (p, 1.0), (0.0, 0.0)
    at, big = drop(p)
    return 1.0, (0.0, 1.0 if name == 'run' else at), (at, big)


def _lay(px, colour, cover):
    """colour over px where cover (0 to 1) says, the alpha with it"""
    a = cover + px[..., 3] * (1 - cover)
    px[..., :3] = np.where(a[..., None] > 1e-6, (np.asarray(colour) * cover[..., None] + px[..., :3] * (px[..., 3] * (1 - cover))[..., None]) / np.maximum(a, 1e-6)[..., None], px[..., :3])
    px[..., 3] = a


def smooth(k, size, pool_w=POOL, top=TOP, end=END, under=False, trail=1.0, ink=EDGE, line=1.0):
    """picture k (h, w, 4), rows from the top, for the smooth art. pool_w: how wide the water on the lid is, of the picture; top, end: TOP
    and END; under: a drop comes out from under the eye, not over the water on it, and goes
    straight down; trail: the wet line ends this far down the picture, over a mouth say;
    ink, line: the drawn edge's colour, and how many times as thick as these thin ones"""
    w, h = size
    px = np.zeros((h, w, 4))
    px[..., :3] = WATER
    if not k:
        return px
    pool, (a, b), (at, big) = state(k)
    y, x = np.mgrid[0:h, 0:w] + 0.5
    x, u = x - w / 2, w / WIDE
    down = lambda s: top * w + (h - (top + end) * w) * s
    way = lambda s: (0.04 if under else 0.10) * w * np.sin(np.pi * np.clip(s, 0, 1) * 1.2)       # a cheek is round: down and a little out
    s = (y - down(0)) / (down(1) - down(0))
    if b > a:
        half = (4.5 - 1.5 * s) * u
        ends = np.maximum(down(a) - y, y - min(down(b), trail * h))
        d = np.maximum(np.abs(x - way(s)) - half, ends)
        _lay(px, EDGE, 0.35 * np.clip(1.5 * u + 0.5 - d, 0, 1))                  # (or it would be lost on pale skin)
        _lay(px, WATER, WET * np.clip(0.5 - d, 0, 1))
        _lay(px, GLINT, 0.55 * np.clip(0.5 - np.maximum(np.abs(x - way(s) + 1.5 * u) - 1.0 * u, ends), 0, 1))
    across = np.clip(1 - (x / (pool_w / 2 * w)) ** 2, 0, None)
    mid = w * (0.07 + 0.136 * pool_w / POOL * across)
    if pool:                                                          # a crescent on the lid, thick in the middle
        d = np.abs(y - mid) - 8.0 * u * pool * np.sqrt(across)
        d = np.where(across > 0, d, 9.0)
        _lay(px, ink, np.clip(0.5 - d, 0, 1) * min(1.0, 2 * pool))
        _lay(px, WATER, np.clip(-2.2 * line * u + 0.5 - d, 0, 1))
        _lay(px, GLINT, np.clip(0.5 - np.hypot((x + 0.13 * w) / 2.2, y - mid + 1.5 * u) + 2.4 * u * pool, 0, 1) * (across > 0))
    if big:                                                           # a round drop, its tail up the way it came
        r = 15.5 * u * big
        cy = down(at)
        cx = way(at)
        up = np.clip((cy - y) / (2.3 * r), 0, 1)
        d = np.where(y > cy, np.hypot(x - cx, y - cy) - r, np.maximum(np.abs(x - way(s) * up - cx * (1 - up)) - r * np.cos(up * np.pi / 2) ** 1.15, cy - y - 2.3 * r))
        d = np.maximum(d, mid - y) if under else d
        _lay(px, ink, np.clip(0.5 - d, 0, 1))
        _lay(px, WATER, np.clip(-2.8 * line * u + 0.5 - d, 0, 1))
        _lay(px, GLINT, np.clip(0.5 - (np.hypot((x - cx + 0.36 * r) / 0.8, (y - cy + 0.15 * r) / 1.5) - 0.26 * r), 0, 1) * ((y > mid + 6 * u) if under else 1.0))
    return px


def pixel(k, size):
    """picture k for the pixel art: (h, w, 4), a pixel each of the face's own"""
    w, h = size
    px = np.zeros((h, w, 4))
    px[..., :3] = WATER
    if not k:
        return px
    pool, (a, b), (at, big) = state(k)
    mid, down = w // 2, lambda s: 1 + int(round(s * (h - 2)))

    def put(r, c, colour, alpha=1.0):
        if 0 <= r < h and 0 <= c < w:
            px[r, c] = (*colour, alpha)
    if b > a:
        for r in range(down(a), down(b) + 1):
            put(r, mid, PALE)
    if pool > 0.25:
        for c in range(w) if pool > 0.6 else [mid]:
            put(0, c, WATER)
    if big > 0.45:
        r = down(at)
        put(r, mid, EDGE)
        put(r - 1, mid, GLINT)
    return px


def draw(k, art, size, **look):
    return pixel(k, size) if art == 'pixel' else smooth(k, size, **look)


def atlas(art, size, **look):
    """all the pictures in rows of PER_ROW, picture 0 at the top left; look: smooth()'s"""
    images = [draw(k, art, size, **look) for k in range(COUNT)]
    images += [np.zeros_like(images[0])] * (-COUNT % PER_ROW)
    return np.concatenate([np.concatenate(images[i:i + PER_ROW], axis=1) for i in range(0, len(images), PER_ROW)], axis=0)
