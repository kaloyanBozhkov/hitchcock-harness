"""A texture mouth's images, drawn from data (#15): face.py's mouth card shows one at a time. Plain Python and numpy.

The art set follows the style's materials.texture_filter (ART): Closest draws "pixel" art, Linear "smooth" art.
    pixel   16 x 8 cells, each image a small pixel grid (PIXEL): the mouth the skin colour x 0.3, open with one row of
            teeth. blocky's closed is a 1-row line, half 2 rows, open 4 rows with the teeth, wide 3 rows as broad as closed, with the
            teeth, round a small ring's shape without any
    smooth  256 x 128, the lip-sync spike's shapes (SMOOTH: a ... h and x, and closed, half and open): the mouth dark,
            its ink line the style's outline colour when the outline is on (else the skin x 0.3), teeth and tongue
A mood has its own mouths in each set (#158): happy, sad, angry, laugh, cry and surprised, at rest, <mood>-open, and those it talks with between
the two, like happy-b (smooth: FEEL, a surprise's ovals in SMOOTH; SAID: which of them stands for which of the set's).
Every image is drawn over a backing the size of the card, which covers the painted mouth (#15's Q1): the skin colour
sampled around the mouth, or (smooth art) the face's own texture behind the card with the mouth's cells filled with it: opaque and hard-edged for pixel art, its alpha feathered over the outer FEATHER of each half
of the card for smooth art. An owner's own image (face.py --images <folder>/<name>.png) is laid over the same backing.
A blink lid (#88, face.py's <CID>-lids, one per eye) is drawn over the same backing: pixel art a 1-row dark bar across
its middle (the skin x 0.3), smooth art a downward arc in the ink colour.

    ART, PIXEL, SMOOTH, FEATHER, ASPECT, SIZE  the art sets, their shapes, the feather, a card's width to height, each set's image size
    names(shapes) -> [name]               the images a shapes map needs, the X cue's first, then in cue order (each once)
    labels(shapes, names) -> [str]        each image's letters, "C D -> open"
    said(art, mood, name) -> name         what a face in a mood shows for one of the set's images: its own, or that one
    missing(names, art, own) -> [name]    the names the art set cannot draw and no own image gives
    backing_alpha(nx, ny, art) -> array   the backing's alpha at card coordinates -1..1 (x across, y up)
    draw(name, art, skin, ink, size=None) -> (h, w, 4)   one image, rows from the top, colours 0..1 as the texture stores them
    over(own, skin, art) -> (h, w, 4)     an owner's image laid over the backing
    atlas(images) -> (h, w * n, 4)        the images side by side, image k in cell k (the card's material shows cell hh_mouth)
    lid_size(art, w, h) -> (w, h)         a lid image's size for a lid w x h (metres): LID_W wide, square texels
    lid(art, skin, ink, size) -> (h, w, 4)   a closed lid over the backing
Tested by tools/blender/test_face.py."""
import numpy as np

LETTERS = 'ABCDEFGHX'                    # the Rhubarb cues (style.LETTERS; kept here so this file needs numpy only)
ART = {'Closest': 'pixel', 'Linear': 'smooth'}
SIZE = {'pixel': (16, 8), 'smooth': (256, 128)}   # (w, h) of one image
ASPECT = 2.0                             # a card is twice as wide as it is tall, as every image is
FEATHER = 0.15                           # smooth: the backing's alpha fades over this share of each half of the card
DARK = 0.3                               # the mouth (pixel), the ink line without an outline: the skin x this
TEETH = (0.95, 0.95, 0.9)
INSIDE = (0.12, 0.03, 0.04)              # smooth: the inside of an open mouth (the spike's)
TONGUE = (0.75, 0.25, 0.3)
INK_PX = 5                               # smooth: the ink line's width (px at 256 x 128, and with the picture's size)
REACH = 0.82                             # smooth: a mood's mouth keeps this far from the card's middle, up and down: past it the card fades
LID_W = {'pixel': 16, 'smooth': 256}     # a lid image's width (px); its height keeps the lid's shape
LID_SPAN = 0.8                           # the lid's line spans this share of each half of the lid (the eye's box)
LID_SAG = 0.4                            # smooth: the arc's middle this much (card units) below its ends
LAUGH_SAG = 0.75                         # and of a laughing eye above them
LID_INK = 0.08                           # smooth: the arc this share of the lid's height wide (INK_PX at least)

# pixel: '.' the backing, '#' the mouth, 'o' a tooth; 8 rows of 16
PIXEL = {
    'closed': ['................',
               '................',
               '................',
               '................',
               '...##########...',
               '................',
               '................',
               '................'],
    'half':   ['................',
               '................',
               '................',
               '....########....',
               '....########....',
               '................',
               '................',
               '................'],
    'open':   ['................',
               '................',
               '....#oooooo#....',
               '....########....',
               '....########....',
               '.....######.....',
               '................',
               '................'],
    'wide':   ['................',
               '................',
               '................',
               '...#oooooooo#...',
               '...##########...',
               '...##########...',
               '................',
               '................'],
    'round':  ['................',
               '................',
               '......####......',
               '.....######.....',
               '.....######.....',
               '......####......',
               '................',
               '................'],
}
# smooth: (mouth width, mouth height) as shares of the card, teeth from the top, tongue from the bottom (shares of the
# mouth's height), how round: 1 an oval, 0 a box, between them a box whose corners are rounded by this share of its half
# height. From the lip-sync spike's table (spike/lipsync_scene.py DRAW)
SMOOTH = {'closed': (0.7, 0.10, 0, 0, 0), 'half': (0.65, 0.35, 0, 0, 0), 'open': (0.6, 0.75, 0, 0.3, 0),
          'x': (0.45, 0.1, 0, 0, 1), 'a': (0.5, 0.12, 0, 0, 0.9), 'b': (0.65, 0.35, 0.35, 0, 0.8), 'c': (0.6, 0.55, 0.2, 0.2, 1),
          'd': (0.65, 0.85, 0.15, 0.3, 1), 'e': (0.4, 0.6, 0, 0.2, 1), 'f': (0.25, 0.3, 0, 0, 1), 'g': (0.6, 0.35, 0.5, 0, 0.8),
          'h': (0.55, 0.6, 0.15, 0.45, 1),
          'surprised': (0.24, 0.34, 0, 0, 1), 'surprised-b': (0.40, 0.24, 0.45, 0, 1), 'surprised-c': (0.38, 0.52, 0, 0.2, 1), 'surprised-open': (0.44, 0.82, 0, 0.26, 1)}      # (a mood's, below, that bends nowhere)
SHAPES = {'pixel': PIXEL, 'smooth': SMOOTH}

# the moods' mouths (#158), at rest, open and talking. smooth: (width, bend, up, down, teeth, tongue, gritted, and for some a wave): the width a share of the
# card; the middle line's ends bent up (more: a smile) by this share of the card's half height; the opening above and below that
# line, in the same; teeth and tongue shares of the opening; gritted: teeth all through, shut; wave: a trembling line, this far up and down
FEEL = {'happy': (0.52, 0.34, 0.045, 0.045, 0, 0, 0), 'happy-open': (0.66, 0.34, 0.10, 0.62, 0.24, 0.32, 0),
        'sad': (0.50, -0.36, 0.045, 0.045, 0, 0, 0), 'sad-open': (0.50, -0.34, 0.44, 0.14, 0, 0.25, 0),
        'angry': (0.56, -0.12, 0.20, 0.20, 0, 0, 1), 'angry-open': (0.68, -0.24, 0.42, 0.36, 0.2, 0.22, 0),
        'laugh': (0.70, 0.30, 0.10, 0.48, 1, 0, 0), 'laugh-open': (0.76, 0.26, 0.20, 0.80, 0.2, 0.42, 0),
        'cry': (0.56, -0.22, 0.045, 0.045, 0, 0, 0, 0.09), 'cry-open': (0.66, -0.34, 0.72, 0.24, 0, 0.34, 0),
        'happy-b': (0.62, 0.30, 0.12, 0.26, 0.55, 0, 0), 'happy-c': (0.58, 0.30, 0.10, 0.42, 0.26, 0.26, 0),
        'happy-e': (0.40, 0.16, 0.24, 0.40, 0, 0.22, 0), 'happy-g': (0.56, 0.26, 0.12, 0.20, 0.7, 0, 0),
        'sad-b': (0.50, -0.28, 0.24, 0.12, 0.5, 0, 0), 'sad-c': (0.46, -0.30, 0.32, 0.12, 0, 0.22, 0),
        'sad-e': (0.36, -0.20, 0.42, 0.18, 0, 0.22, 0), 'sad-g': (0.46, -0.26, 0.18, 0.12, 0.7, 0, 0),
        'angry-a': (0.48, -0.14, 0.045, 0.045, 0, 0, 0), 'angry-c': (0.60, -0.20, 0.28, 0.26, 0.3, 0.16, 0),
        'angry-e': (0.44, -0.16, 0.36, 0.30, 0, 0.2, 0), 'angry-g': (0.54, -0.16, 0.16, 0.18, 0.7, 0, 0)}
SHAPES['smooth'] = {**SMOOTH, **FEEL}


def _rows(*rows):
    """These rows of a pixel image, with empty ones above and below: 8 in all"""
    over = (8 - len(rows)) // 2
    return ['.' * 16] * over + list(rows) + ['.' * 16] * (8 - len(rows) - over)


PIXEL.update({
    'happy': _rows('..##........##..', '...##########...'),
    'happy-open': _rows('..############..', '..#oooooooooo#..', '...##########...', '....########....'),
    'sad': _rows('....########....', '...##......##...'),
    'sad-open': _rows('....########....', '...##########...', '...##########...', '...##......##...'),
    'angry': _rows('...##########...', '...#oo#oo#oo#...', '...##########...'),
    'angry-open': _rows('....########....', '...#oooooooo#...', '...##########...', '...##########...', '...#oo####oo#...'),
    'laugh': _rows('..#oooooooooo#..', '..#oooooooooo#..', '...##########...'),
    'laugh-open': _rows('..############..', '..#oooooooooo#..', '..############..', '...##########...', '....########....'),
    'cry': _rows('....##....##....', '...#..####..#...'),
    'cry-open': _rows('.....######.....', '....########....', '...##########...', '...##########...', '...##......##...'),
    'surprised': _rows('......####......', '.....######.....', '......####......'),
    'surprised-open': _rows('......####......', '.....######.....', '.....######.....', '.....######.....', '......####......'),
    'surprised-half': _rows('.....######.....', '.....######.....'),
    'surprised-wide': _rows('.....#oooo#.....', '.....######.....', '......####......'),
    'happy-half': _rows('...#........#...', '...##########...', '....########....'),
    'happy-wide': _rows('..#oooooooooo#..', '...##########...', '....########....'),
    'sad-half': _rows('....########....', '...##########...', '...#........#...'),
    'sad-wide': _rows('....########....', '...#oooooooo#...', '...##......##...'),
    'angry-wide': _rows('....########....', '...#oooooooo#...', '...##########...', '...#........#...'),
    'angry-half': _rows('...##########...', '...##########...', '...#........#...')})

# what a mood shows for each of the set's images as it talks (said()); any other image (a round mouth) is said as ever
SAID = {'smooth': {mood: {'a': shut, 'closed': shut, 'b': wide, 'half': wide, 'c': f'{by}-c', 'h': f'{by}-c', 'd': f'{mood}-open', 'open': f'{mood}-open', 'e': f'{by}-e', 'g': f'{by}-g'}
                   for mood, by, shut, wide in (('happy', 'happy', 'happy', 'happy-b'), ('sad', 'sad', 'sad', 'sad-b'), ('angry', 'angry', 'angry-a', 'angry'),
                                                ('laugh', 'happy', 'happy', 'happy-b'), ('cry', 'sad', 'cry', 'sad-b'))},
        'pixel': {mood: {'closed': shut, 'half': f'{by}-half', 'wide': wide, 'open': f'{mood}-open'}
                  for mood, by, shut, wide in (('happy', 'happy', 'happy', 'happy-wide'), ('sad', 'sad', 'sad', 'sad-wide'), ('angry', 'angry', 'closed', 'angry-wide'),
                                               ('laugh', 'happy', 'happy', 'happy-wide'), ('cry', 'sad', 'cry', 'sad-wide'))}}
SAID['smooth']['surprised'] = {'b': 'surprised-b', 'half': 'surprised-b', 'c': 'surprised-c', 'h': 'surprised-c', 'd': 'surprised-open', 'open': 'surprised-open'}         # (narrow and round)
SAID['pixel']['surprised'] = {'half': 'surprised-half', 'wide': 'surprised-wide', 'open': 'surprised-open'}


def said(art, mood, name):
    """The image a face in a mood shows where it would show name: the mood's own, or name itself when it has none for it"""
    return SAID[art].get(mood, {}).get(name, name)


def names(shapes):
    """The images a shapes map ({A..H, X: name}) needs: the X cue's first (the mouth at rest, hh_mouth 0), then the rest
    in cue order, each once"""
    out = [shapes['X']]
    for c in LETTERS:
        if shapes[c] not in out:
            out.append(shapes[c])
    return out


def labels(shapes, names_):
    """Each image's letters, as the sheet writes them: "C D -> open" """
    return [' '.join(c for c in LETTERS if shapes[c] == n) + ' -> ' + n for n in names_]


def missing(names_, art, own=()):
    """The names the art set cannot draw and no own image (face.py --images) gives"""
    return [n for n in names_ if n not in SHAPES[art] and n not in own]


def _grid(size):
    """Card coordinates at each pixel's centre: (nx, ny), -1..1, x across, y up (rows from the top)"""
    w, h = size
    nx = (np.arange(w) + 0.5) / w * 2 - 1
    ny = 1 - (np.arange(h) + 0.5) / h * 2
    return np.meshgrid(nx, ny)


def backing_alpha(nx, ny, art):
    """The backing's alpha at card coordinates (-1..1): 1 everywhere for pixel art; smooth art fades it to 0 over the
    outer FEATHER of each half of the card"""
    nx, ny = np.asarray(nx, float), np.asarray(ny, float)
    if art == 'pixel':
        return np.ones(np.broadcast(nx, ny).shape)
    edge = np.minimum(1 - np.abs(nx), 1 - np.abs(ny))
    return np.clip(edge / FEATHER, 0.0, 1.0)


def backing(size, skin, art):
    """An image's backing alone, (h, w, 4), rows from the top: skin, one colour or (h, w, 3), with backing_alpha()"""
    nx, ny = _grid(size)
    out = np.empty(nx.shape + (4,))
    out[..., :3] = np.asarray(skin, float)[..., :3]          # one colour, or (h, w, 3): the face behind the card
    out[..., 3] = backing_alpha(nx, ny, art)
    return out


def _paint(px, colour, cover):
    """colour laid over px where cover (0..1) says, the alpha kept"""
    c = np.asarray(colour, float)[..., :3]
    px[..., :3] = px[..., :3] * (1 - cover[..., None]) + c * cover[..., None]


def _pixel(name, skin, size):
    rows = PIXEL[name]
    w, h = size
    grid = np.array([list(r) for r in rows])
    gy = (np.arange(h) * len(rows) // h)[:, None]           # a larger size: each cell repeated (nearest)
    gx = (np.arange(w) * len(rows[0]) // w)[None, :]
    cell = grid[gy, gx]
    px = backing(size, skin, 'pixel')
    _paint(px, np.asarray(skin, float)[..., :3] * DARK, (cell == '#').astype(float))
    _paint(px, TEETH, (cell == 'o').astype(float))
    return px


def _smooth(name, skin, ink, size):
    mw, mh, teeth, tongue, round_ = SMOOTH[name]
    w, h = size
    nx, ny = _grid(size)
    hw, hh = mw * w / 2, mh * h / 2                         # the mouth's half sizes, px
    mx, my = nx * w / 2 / hw, -ny * h / 2 / hh             # mouth coordinates, -1..1, y down
    if round_ == 1:
        d = (np.hypot(mx, my) - 1) * min(hw, hh)           # px outside the mouth's edge (about)
    else:
        r = round_ * hh                                     # the corners' radius, px
        qx, qy = (np.abs(mx) - 1) * hw + r, (np.abs(my) - 1) * hh + r
        d = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r
    inside = np.clip(0.5 - d, 0.0, 1.0)                     # antialiased over a pixel
    px = backing(size, skin, 'smooth')
    _paint(px, INSIDE, inside)
    if teeth:
        _paint(px, TEETH, inside * (my < -1 + 2 * teeth))
    if tongue:
        _paint(px, TONGUE, inside * (my > 1 - 2 * tongue))
    _paint(px, ink, inside * np.clip(d + INK_PX * w / SIZE['smooth'][0] + 0.5, 0.0, 1.0))
    return px


def _feel(name, skin, ink, size):
    """A mood's mouth (FEEL): what lies between two curves over a bent middle line, inked all round"""
    mw, bend, up, down, teeth, tongue, grit, wave = (*FEEL[name], 0)[:8]
    w, h = size
    nx, ny = _grid(size)
    hw, y = mw * w / 2, ny * h / 2
    x = np.clip(nx * w / 2 / hw, -1, 1)
    end = (1 - np.abs(x) ** 2.6) ** (1 / 2.6)
    mid, slope = bend * h / 2 * (x * x - 0.5), 2 * bend * h / 2 * x / hw
    if wave:
        mid, slope = mid - wave * h / 2 * np.cos(3 * np.pi * x), slope + 3 * np.pi * wave * h / 2 * np.sin(3 * np.pi * x) / hw
    top, low = mid + up * h / 2 * end, mid - down * h / 2 * end
    on = np.abs(nx) * w / 2 <= hw; high, deep = top[on].max(), low[on].min(); edge = REACH * h / 2             # (one that reaches further is moved the other way)
    y = y + max(0.0, high - edge) - max(0.0, -edge - deep)
    d = np.maximum(y - top, low - y) / np.hypot(1, slope)
    d = np.where(np.abs(nx) * w / 2 > hw, np.hypot(np.abs(nx) * w / 2 - hw, y - mid) + 0.5, d)
    if up + down < 0.1:                                     # a line: round at its ends
        t = 0.45 + 0.55 * end
        d = np.hypot(np.maximum(np.abs(nx) * w / 2 - hw, 0), np.abs(y - mid) / np.hypot(1, slope)) - up * h / 2 * 1.5 * t
    inside = np.clip(0.5 - d, 0.0, 1.0)
    px = backing(size, skin, 'smooth')
    _paint(px, INSIDE, inside)
    tall, line = (up + down) * h / 2, w / SIZE['smooth'][0]
    if teeth or grit:
        _paint(px, TEETH, inside * (1.0 if grit or teeth == 1 else np.clip(y - (top - teeth * tall) + 0.5, 0, 1)))
    if tongue:
        _paint(px, TONGUE, inside * np.clip(low + tongue * tall * end - y + 0.5, 0, 1))
    if grit or teeth == 1:                                  # the bite, and with gritted ones the gaps
        _paint(px, ink, inside * np.clip(2.5 * line - np.abs(y - (mid if grit else mid - 0.35 * tall)), 0, 1))
        if grit:
            _paint(px, ink, inside * np.clip(2.0 * line - np.abs((nx * w / 2 + hw) % (hw / 3) - hw / 6), 0, 1))
    _paint(px, ink, inside * np.clip(d + INK_PX * w / SIZE['smooth'][0] + 0.5, 0.0, 1.0))
    return px


def draw(name, art, skin, ink, size=None):
    """One image, (h, w, 4), rows from the top, colours as the texture stores them: name's shape in art's set over the
    backing; skin the backing's colour, ink the smooth art's line (pixel art draws in the skin x DARK). size (w, h): the
    set's SIZE unless given (an owner's images' size, when some names are drawn beside them)"""
    size = tuple(size or SIZE[art])
    return _pixel(name, skin, size) if art == 'pixel' else _feel(name, skin, ink, size) if name in FEEL else _smooth(name, skin, ink, size)


def over(own, skin, art):
    """An owner's image (h, w, 4, rows from the top) laid over the backing; the alpha is the higher of the two"""
    own = np.asarray(own, float)
    px = backing((own.shape[1], own.shape[0]), skin, art)
    _paint(px, own[..., :3], own[..., 3])
    px[..., 3] = np.maximum(px[..., 3], own[..., 3])
    return px


def atlas(images):
    """The images side by side, image k in cell k: (h, w * n, 4)"""
    return np.concatenate(images, axis=1)


def lid_size(art, w, h):
    """A lid image's size (w, h) px for a lid w x h metres: LID_W wide, as tall as keeps its texels square (2 at least)"""
    return LID_W[art], max(2, int(round(LID_W[art] * h / w)))


def lid(art, skin, ink, size, up=False):
    """A closed lid, (h, w, 4), rows from the top: the backing (as draw()'s), and across its middle the lid's line over
    LID_SPAN of each half: pixel art a 1-row bar in the skin x DARK, smooth art a downward arc (its middle LID_SAG
    below its ends) LID_INK of its height wide (INK_PX at least) in ink. up: the eye of a laugh, curved up by LAUGH_SAG (pixel
    art: its middle a row higher)"""
    w, h = size
    px = backing(size, skin, art)
    nx, ny = _grid(size)
    on = np.abs(nx) <= LID_SPAN
    if art == 'pixel':
        row = h // 2 - (up & (np.abs(nx) <= 0.4 * LID_SPAN))
        _paint(px, np.asarray(skin, float)[..., :3] * DARK, ((np.arange(h)[:, None] == row) & on).astype(float))
        return px
    sag = -LAUGH_SAG if up else LID_SAG
    centre = sag * (nx / LID_SPAN) ** 2 - sag / 2
    d = np.abs(ny - centre) * h / 2                     # px from the arc, up and down
    _paint(px, ink, on * np.clip(max(INK_PX, LID_INK * h) / 2 + 0.5 - d, 0.0, 1.0))
    return px
