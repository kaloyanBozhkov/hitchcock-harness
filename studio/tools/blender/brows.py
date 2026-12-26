"""A character's brows as something that moves (#158): the points of a drawn brow, as its own old one stood and in each mood. Plain
Python and numpy, the shape part of face.py's <CID>-brows mesh.

A brow is a strip: smooth art COLS quads along and ROWS across; pixel art a column a cell of the mouth card's, one quad each.
Its points keep their order from pose to pose, so a mood is a shape key of the same mesh and one eases into another. All in
head-local metres, x across and z up; which way the face lies there is face.py's.

    strip(art, b, cell) -> {n, quads, uv}      the mesh of a brow b (face_find.brows()'s): its points' count, its quads, their UVs (0..1)
    own(b, xs, zs, art, cell) -> (n, 2)        its points on the old brow's own outline, so the change to a mood starts where it was
    posed(b, pose, art, cell) -> (n, 2)        its points in a mood; pose: a style's face.moods.<mood>.brows, {rise, tilt, arch}
Tested by tools/blender/test_face.py."""
import math
import numpy as np

COLS, ROWS = 24, 4          # smooth: a brow's quads along and across
PLUMP = 0.62                # smooth: a drawn brow's half thickness at its thick end, a share of the old one's mean thickness
TAPER = 0.56                # and at its thin, outer end this share of that


def _size(b, cell):
    """Pixel: (columns, rows) of cells of a brow"""
    return max(4, round(b['w'] / cell)), max(1, round(b['thick'] / cell))


def strip(art, b, cell):
    if art == 'pixel':
        n, _ = _size(b, cell)
        return {'n': 4 * n, 'quads': [(4 * i, 4 * i + 1, 4 * i + 2, 4 * i + 3) for i in range(n)], 'uv': [(0, 0), (1, 0), (1, 1), (0, 1)] * n}
    at = lambda i, j: j * (COLS + 1) + i
    corners = [((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)) for j in range(ROWS) for i in range(COLS)]
    return {'n': (COLS + 1) * (ROWS + 1), 'quads': [tuple(at(*c) for c in q) for q in corners], 'uv': [(i / COLS, j / ROWS) for q in corners for i, j in q]}


def _outline(b, xs, zs, at):
    """(the bottom, the top) of the old brow at each x of at: smooth curves through its cells' edges, a quarter of a cell in (a cell at the
    edge is only partly brow)"""
    xs, zs = np.asarray(xs, float), np.asarray(zs, float)
    dz = abs(zs[1] - zs[0]) / 2
    cols = {}
    for r, c in b['mask']:
        cols.setdefault(c, []).append(zs[r])
    keys = sorted(cols)
    low, top = (np.array([f(cols[c]) + s * dz / 2 for c in keys]) for f, s in ((min, -1), (max, 1)))
    mid, half = (xs[keys[0]] + xs[keys[-1]]) / 2, max((xs[keys[-1]] - xs[keys[0]]) / 2, dz)
    curve = lambda v: np.polyval(np.polyfit((xs[keys] - mid) / half, v, min(3, len(keys) - 1)), (np.asarray(at) - mid) / half)
    return curve(low), curve(top)


def own(b, xs, zs, art, cell):
    if art == 'pixel':
        n, _ = _size(b, cell)
        edge = np.linspace(b['x0'], b['x1'], n + 1)
        low, top = _outline(b, xs, zs, (edge[1:] + edge[:-1]) / 2)
        low, top = np.full(n, np.median(low)), np.full(n, np.median(top))       # a pixel brow is a bar
        return np.array([p for i in range(n) for p in ((edge[i], low[i]), (edge[i + 1], low[i]), (edge[i + 1], top[i]), (edge[i], top[i]))])
    x = np.linspace(b['x0'], b['x1'], COLS + 1)
    low, top = _outline(b, xs, zs, x)
    centre, end = (low + top) / 2, np.sqrt(np.clip(1 - np.abs(np.linspace(-1, 1, COLS + 1)) ** 10, 0, 1))       # rounded at its ends
    low, top = centre + (low - centre) * end - 1e-5, centre + (np.maximum(top, low) - centre) * end + 1e-5
    return np.array([(x[i], low[i] + (top[i] - low[i]) * j / ROWS) for j in range(ROWS + 1) for i in range(COLS + 1)])


def posed(b, pose, art, cell):
    way, long = (1 if b['x'] > 0 else -1), b['w']                      # way: the figure's left brow is on +x, its inner end at -x
    rise, tilt, arch = pose['rise'] * long, math.radians(pose['tilt']), pose['arch'] * long
    if art == 'pixel':
        n, high = _size(b, cell)
        step, out = long / n, []
        for i in range(n):
            u = (i + 0.5) / n * 2 - 1
            up = round((rise + math.tan(tilt) * u * way * long / 2 + arch * (0.4 - u * u)) / cell) * cell      # whole cells
            x0, top = b['x0'] + i * step, b['z1'] + up
            out += [(x0, top - high * cell), (x0 + step, top - high * cell), (x0 + step, top), (x0, top)]
        return np.array(out)
    out, turn = [], way * tilt
    for j in range(ROWS + 1):
        for i in range(COLS + 1):
            u, v = i / COLS * 2 - 1, j / ROWS * 2 - 1
            inner = (1 - u * way) / 2                                   # 1 at the nose's end, 0 at the outer one
            half = PLUMP * b['thick'] * (TAPER + (1 - TAPER) * inner) * math.sqrt(max(0.0, 1 - abs(u) ** 5)) + 1e-5
            x, z = u * long / 2, arch * (0.45 - u * u) + v * half
            out.append((b['x'] + x * math.cos(turn) - z * math.sin(turn), b['z'] + rise + x * math.sin(turn) + z * math.cos(turn)))
    return np.array(out)
