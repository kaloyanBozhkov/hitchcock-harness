"""The background's picture as numbers, for kit/backdrop.py: a plain colour drawn (sweep), a picture blurred, and the light either
one shows. A picture here is an array (height, width, 3), linear light, its first row the BOTTOM one, as Blender keeps them.
Python with numpy only, no bpy: tools/previz/test_backdrop.py.

    lin(s), srgb(l)                 the sRGB curve, both ways
    shrunk(img, least)              smaller, whole blocks averaged, but never under `least` px high
    blurred(img, sigma)             under a gaussian of sigma px, its edges held
    deepened(img, k)                its mid tones k times as bright, its lights as they are
    look(img, side) -> {side, rgb, fill, behind}      where its light is (or the side given), and the light's colours
    COLOURS, colours(c) -> 3 x rgb  the ready-made colours by name; one name, or one to three '#rrggbb', as base, deep, glow
    sweep(w, h, three, at, soft)    the colour background: a gradient, a glow near the head, a few large blurred shapes
    rgb(c)                          one '#rrggbb', linear
    mark(path, side), marked(path)  the side a picture's light is on, 'left' or 'right', kept in the png itself (place.py)
    lies(path)                      whether a jpeg only looks upright because of its EXIF note (Blender does not read it)"""
import zlib
import numpy as np

LUMA = np.array([0.2126, 0.7152, 0.0722])
FILL = 0.4              # look()'s fill: its smallest channel, linear
# base, deep (the lower edge and the shapes), glow (the light near the head). All as bright as each other. With GLOW, both
# test characters' heads stand off on every side, close, turned and to the chest, as the look asks (look_check.py). Peach and
# butter hold for the blocky one only while the cameras are near each other: 32 degrees apart they do (0.089 and more), 54 apart,
# as look_check.py's own three shots, close and chest miss the 0.085 by a little (0.077 to 0.085), in a draft and a final alike
COLOURS = {
    'peach': ('#F7BEA3', '#D8806D', '#FFF2D6'),
    'mint': ('#A0D5C4', '#5FA39E', '#E3F9E2'),
    'lilac': ('#D3C1FC', '#9A8DDC', '#FFEEFF'),
    'sky': ('#A0D0F5', '#669ADB', '#E3F6FF'),
    'butter': ('#EAC676', '#C98B40', '#FFF4C4'),
}
# the shapes: (centre across, centre up, radius) as shares of the frame's height, across from its middle, and how much deeper
# (+) or lighter (-) than the gradient each is
SHAPES = ((-0.27, 0.80, 0.17, -0.45), (0.33, 0.66, 0.23, 0.50), (-0.33, 0.27, 0.25, 0.55), (0.22, 0.13, 0.15, -0.35), (0.10, 1.02, 0.14, 0.30))

# by whether the style is soft: the glow (across from the head, up, its width and height, its strength), and how much lower the deep
# colour starts. A soft style's glow is low beside the head's shaded side and the colour deepens early, for a white hat to stand
# out; a crisp one's goes all round the head and the deep colour begins under it, since a lit face is as light as a warm deep colour
GLOW = {True: ((-0.24, 0.60, 0.28, 0.26, 0.84), -0.16), False: ((-0.10, 0.70, 0.50, 0.42, 0.79), 0.2)}


def lin(s):
    s = np.asarray(s, float); return np.where(s <= 0.04045, s / 12.92, ((np.maximum(s, 0) + 0.055) / 1.055) ** 2.4)
def srgb(l):
    l = np.asarray(l, float); return np.where(l <= 0.0031308, l * 12.92, 1.055 * np.maximum(l, 0) ** (1 / 2.4) - 0.055)


def shrunk(img, least):
    k = img.shape[0] // least
    if k <= 1: return img
    h, w = (n // k * k for n in img.shape[:2])
    return img[:h, :w].reshape(h // k, k, w // k, k, -1).mean(axis=(1, 3))


def blurred(img, sigma):
    if sigma <= 0: return img
    p = int(np.ceil(3 * sigma)); a = np.pad(img, ((p, p), (p, p), (0, 0)), mode='edge')
    fy, fx = np.fft.fftfreq(a.shape[0])[:, None], np.fft.rfftfreq(a.shape[1])[None]
    g = np.exp(-2 * (np.pi * sigma) ** 2 * (fx ** 2 + fy ** 2))[..., None]
    out = np.fft.irfft2(np.fft.rfft2(a, axes=(0, 1)) * g, s=a.shape[:2], axes=(0, 1))
    return np.maximum(out[p:-p, p:-p], 0)


def deepened(img, k):
    """the mid tones, where a head's own brightness is, turned down to k times; what is bright (a window, a lamp) stays bright"""
    if k >= 1: return img
    return img * (k + (1 - k) * _smooth(((img @ LUMA) - 0.45) / 0.45))[..., None]


def _even(rgb):
    """a colour at full strength: its largest channel 1 (black: white)"""
    m = float(np.max(rgb)); return np.ones(3) if m < 1e-6 else np.asarray(rgb) / m


def _pale(rgb):
    """a colour at full strength mixed with white until its smallest channel is FILL"""
    low = float(np.min(rgb)); return rgb if low >= FILL else 1 - (1 - rgb) * (1 - FILL) / (1 - low)


def look(img, side=None):
    """the light in the picture. side: where its bright part is, -1 the left edge to 1 the right (bright counts double: a window
    beats a pale wall). rgb: that part's colour, a quarter as strong, so skin stays skin. fill: the whole picture's colour, no channel
    under FILL: a sunset must not turn the shadows red.
    behind: how bright it is around the head (0 to 1): the middle third, above the lower quarter. side: known already, else measured"""
    s = shrunk(img, 256); h, w = s.shape[:2]; y = s @ LUMA; bright = y ** 2 + 1e-9
    x = (np.arange(w) + 0.5) / w * 2 - 1
    if side is None: side = float((bright * x).sum() / bright.sum())
    near = bright * np.clip(1 + x * np.sign(side), 0, 1)          # the half the light is in, the other half fading out
    rgb = (s * near[..., None]).sum(axis=(0, 1)) / near.sum()
    return dict(side=side, rgb=[round(float(v), 4) for v in 0.75 + _even(rgb) / 4], fill=[round(float(v), 4) for v in _pale(_even(s.mean(axis=(0, 1))))],
                behind=round(float(y[h // 4:, w // 3:w - w // 3].mean()), 4))


# ---------------------------------------------------------------- a plain colour
_TO_LMS = np.array([[0.4122214708, 0.5363325363, 0.0514459929], [0.2119034982, 0.6806995451, 0.1073969566], [0.0883024619, 0.2817188376, 0.6299787005]])
_TO_LAB = np.array([[0.2104542553, 0.7936177850, -0.0040720468], [1.9779984951, -2.4285922050, 0.4505937099], [0.0259040371, 0.7827717662, -0.8086757660]])
_FROM_LAB, _FROM_LMS = np.linalg.inv(_TO_LAB), np.linalg.inv(_TO_LMS)
def _lab(rgb): return np.cbrt(np.asarray(rgb) @ _TO_LMS.T) @ _TO_LAB.T          # OKLab: colours mixed in it stay clean (no grey middle)
def _unlab(lab): return np.clip((lab @ _FROM_LAB.T) ** 3 @ _FROM_LMS.T, 0, 1)


def rgb(c):
    """a '#rrggbb' as linear numbers"""
    c = str(c).strip().lstrip('#')
    try:
        if len(c) != 6: raise ValueError
        return lin([int(c[i:i + 2], 16) / 255 for i in (0, 2, 4)])
    except ValueError: raise ValueError('%r is not a colour: give one like #F0B79C, or a name (%s)' % (c, ', '.join(COLOURS))) from None


def colours(c):
    """base, deep and glow (linear). A colour left out is made from the base: the deep one darker and richer, the glow lighter"""
    c = COLOURS.get(c.strip().lower(), (c,)) if isinstance(c, str) else tuple(c)
    if not 1 <= len(c) <= 3: raise ValueError('colours takes a name (%s) or one to three colours, got %d' % (', '.join(COLOURS), len(c)))
    given = [rgb(x) for x in c]; base = _lab(given[0])
    deep = given[1] if len(given) > 1 else _unlab(base * [0.80, 1.25, 1.25])
    glow = given[2] if len(given) > 2 else _unlab(np.array([base[0] + 0.65 * (0.97 - base[0]), base[1] * 0.45, base[2] * 0.45]))
    return given[0], deep, glow


def _smooth(u): u = np.clip(u, 0, 1); return u * u * (3 - 2 * u)


def sweep(w, h, three, at=(0.5, 0.6), soft=True, frame=1.0):
    """w x h px of the colour background. at: where the head is (across, up; 0 to 1), the glow beside it. frame: the height the
    frame shows, as a share of h, so that the shapes keep their size in it. soft: round shapes that melt into each other; else large
    square tiles, each its own shade, for a world of blocks"""
    y, x = np.mgrid[0:h, 0:w]
    u = ((x + 0.5) / w - at[0]) * w / (h * frame); v = ((y + 0.5) / h - at[1]) / frame + 0.62        # the frame's own units, the head at 0.62
    base, deep, glow = (_lab(c) for c in three)
    if not soft:                                          # one value a tile, 10 tiles up the frame
        u, v = (np.floor(u * 10) + 0.5) / 10, (np.floor(v * 10) + 0.5) / 10
    (gu, gv, ru, rv, k), late = GLOW[soft]
    down = 0.85 * _smooth(1 - late - v + 0.25 * u)[..., None]
    lab = base * (1 - down) + deep * down
    if soft:
        for cx, cy, r, d in SHAPES:
            m = _smooth((r - np.hypot(u - cx, v - cy)) / 0.09 + 0.5)[..., None] * abs(d)
            lab = lab * (1 - 0.5 * m) + (deep if d > 0 else glow) * 0.5 * m
    else:
        i, j = np.floor(u * 10).astype(int), np.floor(v * 10).astype(int)
        shade = np.sin(i * 12.9898 + j * 78.233) * 43758.5453
        lab = lab * [1, 1, 1] + ((shade - np.floor(shade)) - 0.5)[..., None] * [0.05, 0, 0]
    g = k * np.exp(-(((u - gu) / ru) ** 2 + ((v - gv) / rv) ** 2))[..., None]
    return _unlab(lab * (1 - g) + glow * g)


# ---------------------------------------------------------------- what a file says
PNG, NOTE = b'\x89PNG\r\n\x1a\n', b'hh-light\0'                 # a png text chunk: a copy of the file keeps it


def mark(path, side):
    with open(path, 'rb') as fh: b = fh.read()
    if b[:8] != PNG: raise ValueError('%s is not a png' % path)
    body = b'tEXt' + NOTE + side.encode(); at = 8 + 12 + int.from_bytes(b[8:12], 'big')                    # right after the header
    with open(path, 'wb') as fh: fh.write(b[:at] + (len(body) - 4).to_bytes(4, 'big') + body + zlib.crc32(body).to_bytes(4, 'big') + b[at:])


def marked(path):
    with open(path, 'rb') as fh:
        if fh.read(8) != PNG: return None
        while True:
            head = fh.read(8); n = int.from_bytes(head[:4], 'big')
            if len(head) < 8 or head[4:] in (b'IDAT', b'IEND'): return None
            if head[4:] == b'tEXt':
                body = fh.read(n); fh.seek(4, 1)
                if body.startswith(NOTE) and body[len(NOTE):] in (b'left', b'right'): return body[len(NOTE):].decode()
            else: fh.seek(n + 4, 1)


def lies(path):
    """True for a jpeg whose EXIF note says to turn it before showing it (orientation 2 to 8)"""
    with open(path, 'rb') as fh: head = fh.read(256 * 1024)
    if head[:2] != b'\xff\xd8': return False
    at = head.find(b'Exif\0\0')
    if at < 0: return False
    t = head[at + 6:]; order = 'little' if t[:2] == b'II' else 'big'
    num = lambda i, n: int.from_bytes(t[i:i + n], order)
    ifd = num(4, 4)
    return any(num(ifd + 2 + 12 * i, 2) == 0x0112 and num(ifd + 10 + 12 * i, 2) > 1 for i in range(num(ifd, 2)))
