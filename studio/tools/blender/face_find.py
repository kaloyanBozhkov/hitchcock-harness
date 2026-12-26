"""A face's painted features found on its face map (#15): plain Python and numpy, the core of face.py.

The face map is face.py's: a grid of front rays over the head box (rows from the top, columns from the figure's right,
-x, to its left, +x), each hit's base colour as the texture stores it (sRGB, 0..1). Head-local metres: x across (0 the
figure's centre line), z above the head base.
    the skin   the median colour of the hits
    features   hits more than DELTA_E (CIE76, in Lab) from the skin, grouped into 4-connected components
    pairs      two components mirrored about x = 0 within MIRROR of the head width, at about the same height, of
               similar size (eyes, brows, cheeks)
    the eyes   the best pair in the upper (1 - EYES_UP) of the head; when that pair is thin (brows: each no taller than
               BROW of its width) and a pair clearly more like eyes sits right under it (each over its side's box,
               within BROW_GAP of the head's height below, reaching into the upper part of the head, not thin itself
               and at least UNDER_H times as tall), the pair under it ("eyes_rule": "under_brows"; face.py WARNs).
               When the best pair is kept but such a pair sits right under it, at least as far from the skin
               (median ΔE; blush is not), "eyes_rule" is "best_near_brows" and face.py WARNs: the best may be brows
               a little too tall for BROW. No eyes so, or only specks at the head's edge: again, EYES_LOW in the head and for what is DARK_E from the skin ("low ..." rules)
    the brows  brows(): over the eyes, a pair of their own or the broad top of the eyes' pieces, not grown into hair or a hat
    the mouth  the largest component below the eyes (below MOUTH_UP of the head without them) that is in no pair, its
               centre within MOUTH_X of the head width of the centre line (an off-centre mouth too), no wider than
               MOUTH_W of it
Not found: the mouth at the art set's RATIO of the head's height above its base (pixel 0.23, blocky; smooth 0.30,
cute), "found_by": "ratio"; face.py prints a WARN.

    DELTA_E, EYES_UP, MIRROR, BROW, BROW_GAP, UNDER_H, MOUTH_X, MOUTH_W, MOUTH_UP, MIN_CELLS, RATIO
    lab(rgb) -> Lab                      sRGB 0..1 to CIE Lab (D65)
    skin(rgb, hit) -> [r, g, b]          the median of the hits
    features(rgb, hit, skin) -> bool     the hits far from the skin
    components(mask) -> [[(row, col)]]   4-connected, the largest first
    box(cells, xs, zs) -> {x0, x1, z0, z1, x, z, w, h}   a component's box in head-local metres (cell edges)
    find(rgb, hit, xs, zs, head_w, head_h) -> {skin, eyes, mouth, ...}   the features, each with how it was found
    brows(rgb, hit, xs, zs, found, head_w, head_h) -> ([left, right], how) | (None, why)   the brows over the eyes
    ring(rgb, hit, mask, b, xs, zs, grow=0.5) -> [r, g, b]   the skin around a box (the backing's colour)
    mouth_depth(depth, hit, mask, xs, zs, b) -> m | None     the painted mouth's relief against the face's own shape
    behind(mask, xs, zs, centre, size) -> bool   the features whole behind a card, which its backing fills with skin
    nose(depth, hit, xs, zs, eyes, mouth_z, head_w) -> box | None   a moulded nose, by its relief
    patch(rgb, hit, mask, xs, zs, centre, size, px, fill) -> (h, w, 3)   the face behind a card (smooth art's backing)
    front_image(rgb, hit, xs, zs, marks, step) -> (h, w, 3)  the face map drawn large with a grid and the marks
Tested by tools/blender/test_face.py."""
import numpy as np

DELTA_E = 18.0
EYES_UP = 0.35          # the eyes are in the upper 65 % of the head box
EYES_LOW, DARK_E = 0.15, 36.0    # no eyes so (a tall hat makes the head box high, and shade painted on the skin joins the eyes to it): again
                        # with the eyes this low and only what is this far from the skin
MIRROR = 0.15           # the eyes mirrored about x = 0 within this share of the head width
EYES_DZ = 0.1           # and at the same height within this share of its height
EYES_SIZE = 0.4         # the smaller eye at least this share of the larger's cells
EYE_W = 0.35            # an eye no wider than this share of the head width
SPECK, FAR = 0.03, 0.35  # a pair smaller than SPECK both ways and farther than FAR off the centre line (shares of the head width) is specks at
                        # the head's edge: looked for again, and kept when there is nothing better. The second look takes neither
SIDE = 0.05             # each of a pair at least this share of the head width off the centre line
BROW = 0.35             # a pair this thin (height to width) with an eye-like pair right under it is the brows
BROW_GAP = 0.1          # that pair at most this share of the head's height under them
UNDER_H = 2.0           # and each of it at least this many times as tall as the brows (almond eyes over blush stay)
MOUTH_X = 0.20          # the mouth's centre within this share of the head width of the centre line
MOUTH_W = 0.6           # and no wider than this share of it (a band across the face is not a mouth)
MOUTH_LEAST = 0.01      # nor smaller than this both ways: a speck
MOUTH_UP = 0.5          # without eyes, the mouth's centre below this share of the head's height
NOSE = 0.01             # a moulded nose stands this share of the head width in front of the cheeks beside it, or more
MIN_CELLS = 3           # a feature has at least this many cells
RATIO = {'pixel': 0.23, 'smooth': 0.30}    # not found: the mouth this share of the head's height above its base


def lab(rgb):
    """sRGB (0..1, the last axis) to CIE Lab, D65"""
    c = np.clip(np.asarray(rgb, float), 0.0, 1.0)
    c = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    xyz = c @ np.array([[0.4124, 0.2126, 0.0193], [0.3576, 0.7152, 0.1192], [0.1805, 0.0722, 0.9505]])
    xyz = xyz / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > 0.008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack([116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])], axis=-1)


def skin(rgb, hit):
    """The median colour of the hits"""
    return np.median(np.asarray(rgb, float)[hit], axis=0).tolist()


def features(rgb, hit, skin_, far=DELTA_E):
    """The hits more than far from the skin"""
    d = np.linalg.norm(lab(rgb) - lab(np.asarray(skin_, float)), axis=-1)
    return hit & (d > far)


def components(mask):
    """The 4-connected components of mask, each a list of (row, col), the largest first"""
    seen = np.zeros(mask.shape, bool)
    out = []
    rows, cols = mask.shape
    for r0, c0 in zip(*np.nonzero(mask)):
        if seen[r0, c0]:
            continue
        seen[r0, c0] = True
        todo, comp = [(int(r0), int(c0))], []
        while todo:
            r, c = todo.pop()
            comp.append((r, c))
            for rr, cc in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)):
                if 0 <= rr < rows and 0 <= cc < cols and mask[rr, cc] and not seen[rr, cc]:
                    seen[rr, cc] = True
                    todo.append((rr, cc))
        out.append(comp)
    return sorted(out, key=len, reverse=True)


def _step(a):
    return abs(float(a[1] - a[0])) if len(a) > 1 else 0.0


def box(cells, xs, zs):
    """A component's box in head-local metres, to its cells' outer edges: {x0, x1, z0, z1, x, z, w, h, cells}"""
    r = np.array([c[0] for c in cells])
    c = np.array([c[1] for c in cells])
    dx, dz = _step(xs) / 2, _step(zs) / 2
    x0, x1 = float(xs[c.min()]) - dx, float(xs[c.max()]) + dx
    z0, z1 = float(zs[r.max()]) - dz, float(zs[r.min()]) + dz
    return {'x0': round(x0, 5), 'x1': round(x1, 5), 'z0': round(z0, 5), 'z1': round(z1, 5),
            'x': round((x0 + x1) / 2, 5), 'z': round((z0 + z1) / 2, 5), 'w': round(x1 - x0, 5), 'h': round(z1 - z0, 5),
            'cells': len(cells)}


def _pairs(boxes, head_w, head_h):
    """Every mirrored pair of boxes, ([left, right], score), the best first: one each side of the centre line (at least
    SIDE of the head width off it), mirrored about x = 0 within MIRROR of the head width, at the same height within
    EYES_DZ of its height, the smaller at least EYES_SIZE of the larger. Left is the figure's left, +x"""
    out = []
    for a in boxes:
        for b in boxes:
            if not (a['x'] > SIDE * head_w and b['x'] < -SIDE * head_w):
                continue
            mirror = abs(a['x'] + b['x']) / (MIRROR * head_w)
            dz = abs(a['z'] - b['z']) / (EYES_DZ * head_h)
            size = min(a['cells'], b['cells']) / max(a['cells'], b['cells'])
            if mirror <= 1 and dz <= 1 and size >= EYES_SIZE:
                out.append(([a, b], round(size * (1 - mirror) * (1 - dz), 4)))
    return sorted(out, key=lambda p: -p[1])


def _thin(pair):
    return all(b['h'] <= BROW * b['w'] for b in pair)


def _under(top, low, head_h, least):
    """Pair low is the eyes under the brows top: each box over its side's in x, wholly below it, within BROW_GAP of the
    head's height, reaching into the upper head (its top at EYES_UP or above: cute-v2's eyes' middles are just under
    it), not thin, and at least UNDER_H times as tall as the brows"""
    return not _thin(low) and all(
        b['x0'] < a['x1'] and a['x0'] < b['x1'] and b['z1'] <= a['z0'] and a['z0'] - b['z1'] <= BROW_GAP * head_h
        and b['z1'] >= least * head_h and b['h'] >= UNDER_H * max(t['h'] for t in top) for a, b in zip(top, low))


def _specks(pair, head_w):
    return any(max(b['w'], b['h']) < SPECK * head_w and abs(b['x']) > FAR * head_w for b in pair)


def _eyes(pairs, head_w, head_h, least=EYES_UP, cell=0.0):
    """The best pair in the upper head, no wider than EYE_W of it each, or the eyes right under it when it is the
    brows (_thin, _under): ([left, right], score, the rule: best | under_brows | best_near_brows) or (None, 0, None)"""
    narrow = [p for p in pairs if all(b['w'] <= EYE_W * head_w for b in p[0])]
    up = [p for p in narrow if all(b['z'] >= least * head_h for b in p[0]) and (least == EYES_UP or all(max(b['w'], b['h']) >= SPECK * head_w and abs(b['x']) <= FAR * head_w for b in p[0]))]
    if not up:
        return None, 0.0, None
    fill = lambda p: min(b['cells'] * cell / (b['w'] * b['h']) for b in p[0])
    best = max(up, key=fill) if least < EYES_UP else up[0]    # (looking again: the pair that fills its boxes best, round eyes and no locks of hair)
    under = [p for p in narrow if _under(best[0], p[0], head_h, least)] if _thin(best[0]) else []
    if under:
        return max(under, key=lambda p: min(b['z1'] for b in p[0])) + ('under_brows',)
    near = [p for p in narrow if _under(best[0], p[0], head_h, least) and all(b['de'] >= a['de'] for a, b in zip(best[0], p[0]))]
    return best + ('best_near_brows' if near else 'best',)


def find(rgb, hit, xs, zs, head_w, head_h):
    """_find(), and when it finds no eyes, or only specks at the head's edge, again for eyes lower in the head and darker (EYES_LOW, DARK_E): that, when it finds some,
    with "low" before its eyes_rule, for face.py to WARN of"""
    found = _find(rgb, hit, xs, zs, head_w, head_h)
    if found['skin'] is None or found['eyes'] and not _specks(found['eyes'], head_w):
        return found
    again = _find(rgb, hit, xs, zs, head_w, head_h, DARK_E, EYES_LOW)
    if not again['eyes']:
        return found
    mask, (X, Z) = again['mask'].copy(), np.meshgrid(np.asarray(xs, float), np.asarray(zs, float))

    def whole(b, w, h, under=np.inf):                                     # a feature with its paler rim: what is no skin right round it, by the first look
        pieces = components((found['mask'] | mask) & (np.abs(X - b['x']) < w) & (np.abs(Z - b['z']) < h) & (Z < under))
        cells = [c for p in pieces if len(p) >= MIN_CELLS or len(p) == len(pieces[0]) for c in p]
        rim = (np.abs(X - b['x']) >= w - 1.5 * _step(xs)) & (np.abs(X - b['x']) < w) & (np.abs(Z - b['z']) < h) | (np.abs(Z - b['z']) >= h - 1.5 * _step(zs)) & (np.abs(Z - b['z']) < h) & (np.abs(X - b['x']) < w)
        if not cells or sum(rim[c] for c in cells) > 0.2 * rim.sum():
            return b                                        # (it runs on past there: shade on the skin, no rim)
        mask[tuple(np.array(cells).T)] = True
        return dict(b, **box(cells, xs, zs))
    eyes = [whole(e, 0.65 * e['w'], 0.65 * e['h']) for e in again['eyes']]
    mouth = again['mouth'] and whole(again['mouth'], again['mouth']['w'] + 0.03 * head_w, again['mouth']['h'] / 2 + 0.03 * head_h, min(e['z0'] for e in eyes))
    if mouth and max(mouth['w'], mouth['h']) < MOUTH_LEAST * head_w:
        mouth = None
    return dict(again, eyes=eyes, mouth=mouth, mask=mask, eyes_rule='low ' + again['eyes_rule'])


def _find(rgb, hit, xs, zs, head_w, head_h, far=None, least=EYES_UP):
    """The skin, the eyes and the mouth on a face map (rgb (rows, cols, 3), hit (rows, cols); xs the columns' x, zs
    the rows' z, head-local metres; each box also gives de, its cells' median ΔE from the skin). Returns {skin,
    features (cells), eyes [left, right] | None, eyes_score, eyes_rule, mouth box |
    None, mouth_cells, below (the z the mouth was looked for under)}"""
    rgb, hit = np.asarray(rgb, float), np.asarray(hit, bool)
    if not hit.any():
        return {'skin': None, 'features': 0, 'eyes': None, 'eyes_score': 0.0, 'eyes_rule': None, 'mouth': None, 'below': None, 'mask': hit}
    sk = skin(rgb, hit)
    mask = features(rgb, hit, sk, far or DELTA_E)
    comps = [c for c in components(mask) if len(c) >= MIN_CELLS]
    de = np.linalg.norm(lab(rgb) - lab(np.asarray(sk, float)), axis=-1)
    boxes = [dict(box(c, xs, zs), de=round(float(np.median([de[r, k] for r, k in c])), 2)) for c in comps]
    pairs = _pairs(boxes, head_w, head_h)
    eyes, score, rule = _eyes(pairs, head_w, head_h, least, _step(xs) * _step(zs))
    paired = {id(b) for p, _ in pairs for b in p}            # eyes, brows, cheeks: a mouth has no twin
    below = min(e['z0'] for e in eyes) if eyes else MOUTH_UP * head_h
    mouths = [b for b in boxes if b['z'] < below and abs(b['x']) <= MOUTH_X * head_w and b['w'] <= MOUTH_W * head_w and max(b['w'], b['h']) >= MOUTH_LEAST * head_w
              and id(b) not in paired]
    mouth = max(mouths, key=lambda b: b['cells']) if mouths else None
    return {'skin': [round(float(v), 4) for v in sk], 'features': int(mask.sum()), 'eyes': eyes, 'eyes_score': score, 'eyes_rule': rule,
            'mouth': mouth, 'below': round(float(below), 5), 'mask': mask}


def brows(rgb, hit, xs, zs, found, head_w, head_h):
    """The brows over find()'s eyes ([left, right], how): each {box keys, tilt (degrees, more: its inner end lower), thick (m), rgb,
    cells}; how "over": a pair of features of their own right over the eyes, or "joined": the broad top of the eyes' own
    pieces (a pixel face's brow and pupil are one). The eyes may be given ones, no box of a piece. (None, why) when there are none to find"""
    eyes = found.get('eyes')
    if not eyes:
        return None, 'no eyes to look over'
    rgb, mask = np.asarray(rgb, float), np.asarray(found['mask'], bool)
    comps = [c for c in components(mask) if len(c) >= MIN_CELLS]
    boxed = [(c, box(c, xs, zs)) for c in comps]
    out, how = [], None
    for e in eyes:
        near = [(c, b) for c, b in boxed if b['z'] > e['z1'] - 0.25 * e['h'] and b['z0'] - e['z1'] <= BROW_GAP * head_h
                and b['x0'] < e['x1'] and e['x0'] < b['x1'] and b['x'] * e['x'] > 0 and 0.45 * e['w'] <= b['w'] <= EYE_W * head_w and b['h'] <= 0.8 * b['w']]
        if near:
            c, way = max(near, key=lambda cb: len(cb[0]))[0], 'over'
        else:
            on = lambda c: sum(e['x0'] < xs[k] < e['x1'] and e['z0'] < zs[r] < e['z1'] for r, k in c)                       # (its cells in the eye's box)
            c, way = _broad_top(max((c for c, b in boxed if b['w'] <= EYE_W * head_w), key=on, default=[])), 'joined'
        if not c or how not in (None, way):
            return None, 'nothing over the eyes that looks like a pair of eyebrows'
        if _grown(c, features(rgb, np.asarray(hit, bool), found['skin']), np.asarray(hit, bool)) > 0.3:
            return None, 'what is over the eyes is grown together with hair or a hat'
        out, how = out + [_brow(c, rgb, xs, zs, e['x'])], way
    a, b = out
    if min(a['w'], b['w']) < 0.6 * max(a['w'], b['w']) or abs(a['z'] - b['z']) > max(a['h'], b['h']) or np.linalg.norm(np.subtract(a['rgb'], b['rgb'])) > 0.3:
        return None, 'what is over the two eyes is no pair of eyebrows (one may be grown together with its eye, or lie under hair)'
    return out, how


def _grown(cells, mask, hit):
    """The share of a piece's columns with no skin right over them: it runs on into hair or a hat"""
    top = {}
    for r, c in cells:
        top[c] = min(r, top.get(c, r))
    return float(np.mean([r < 3 or mask[r - 3:r, c].any() or not hit[r - 3:r, c].all() for c, r in top.items()]))


def _broad_top(cells):
    """The rows at the top of a piece that are clearly broader than those under them: its brow; [] when it has none"""
    if not cells:
        return []
    rows = {}
    for r, c in cells:
        rows.setdefault(r, []).append(c)
    order = sorted(rows)
    n = [len(rows[r]) for r in order]
    top = next(i for i, m in enumerate(n) if m >= 0.7 * max(n))                        # (a ragged first row or two)
    for k in range(top + max(1, len(n) // 10), int(0.6 * len(n))):
        if min(n[top:k]) >= 0.7 * max(n) and max(n[k + 1:]) <= 0.75 * float(np.median(n[top:k])):
            return [(r, c) for r in order[:k] for c in rows[r]]
    return []


def _brow(cells, rgb, xs, zs, side):
    b = box(cells, xs, zs)
    x, z = np.array([xs[c] for _, c in cells], float), np.array([zs[r] for r, _ in cells], float)
    slope = np.polyfit(x, z, 1)[0] if len(set(x.tolist())) > 2 else 0.0
    return dict(b, tilt=round(float(np.degrees(np.arctan(slope)) * np.sign(side)), 1), thick=round(len(cells) * _step(xs) * _step(zs) / b['w'], 5),
                rgb=np.median([rgb[r, c] for r, c in cells], axis=0).round(4).tolist(), mask=cells)


def ring(rgb, hit, mask, b, xs, zs, grow=0.5):
    """The skin around box b: the median of the hits that are not features within b grown by grow of its size on each
    side (the backing's colour); None when there are none"""
    gx, gz = b['w'] * grow, b['h'] * grow
    X, Z = np.meshgrid(np.asarray(xs, float), np.asarray(zs, float))
    near = (X >= b['x0'] - gx) & (X <= b['x1'] + gx) & (Z >= b['z0'] - gz) & (Z <= b['z1'] + gz) & hit & ~mask
    return np.median(np.asarray(rgb, float)[near], axis=0).tolist() if near.any() else None


def behind(mask, xs, zs, centre, size):
    """The features of mask that are whole behind a card (centre (x, z), size (w, h), head-local metres), such as the painted
    mouth: what its backing fills with skin, and the cells right round each, where its edge shows faintly. One that runs on
    past the card, a beard or a moustache, is not among them: filled, it would have a hole in it the shape of the card"""
    out = np.zeros_like(mask)
    for cells in components(mask):
        b = box(cells, xs, zs)
        if abs(b['x'] - centre[0]) + b['w'] / 2 <= size[0] / 2 and abs(b['z'] - centre[1]) + b['h'] / 2 <= size[1] / 2:
            out[tuple(np.array(cells).T)] = True
    near = out.copy()
    near[1:] |= out[:-1]; near[:-1] |= out[1:]; near[:, 1:] |= out[:, :-1]; near[:, :-1] |= out[:, 1:]
    return near & ~(mask & ~out)


def patch(rgb, hit, mask, xs, zs, centre, size, px, fill):
    """The face map behind a card, px (w, h) texels over it (centre (x, z), size (w, h), head-local metres), rows from
    the top: bilinear over the cells, each feature or missed cell taken as fill first (the painted mouth is not
    copied onto the card). The smooth art's backing, so its feathered edge meets the face's own colours"""
    rgb = np.where((np.asarray(hit, bool) & ~np.asarray(mask, bool))[..., None], np.asarray(rgb, float), np.asarray(fill, float)[:3])
    (cx, cz), (w, h), (pw, ph) = centre, size, px
    x = cx + ((np.arange(pw) + 0.5) / pw * 2 - 1) * w / 2
    z = cz + (1 - (np.arange(ph) + 0.5) / ph * 2) * h / 2
    fx = np.clip((x - xs[0]) / (xs[-1] - xs[0]) * (len(xs) - 1), 0, len(xs) - 1)
    fz = np.clip((z - zs[0]) / (zs[-1] - zs[0]) * (len(zs) - 1), 0, len(zs) - 1)
    x0, z0 = np.minimum(fx.astype(int), len(xs) - 2), np.minimum(fz.astype(int), len(zs) - 2)
    tx, tz = (fx - x0)[None, :, None], (fz - z0)[:, None, None]
    g = lambda r, c: rgb[r[:, None], c[None, :]]
    return (g(z0, x0) * (1 - tx) + g(z0, x0 + 1) * tx) * (1 - tz) + (g(z0 + 1, x0) * (1 - tx) + g(z0 + 1, x0 + 1) * tx) * tz


def _quadric(x, z):
    return np.stack([np.ones_like(x), x, z, x * x, x * z, z * z], axis=-1)


def mouth_depth(depth, hit, mask, xs, zs, b, grow=0.5):
    """How far the painted mouth b's surface lies behind the face's own shape (m; below 0: it stands proud, a moulded
    moustache): the skin cells in b grown by grow of its size on each side fitted by a quadric in (x, z) (a plane with
    too few), and the median of the mouth's feature cells' depth (depth: each cell's y, the front ray's hit) against
    the fit. A round head's skin falling away around a flat mouth is no relief. None without cells to measure"""
    X, Z = np.meshgrid(np.asarray(xs, float), np.asarray(zs, float))
    near = lambda g: (X >= b['x0'] - g * b['w']) & (X <= b['x1'] + g * b['w']) & (Z >= b['z0'] - g * b['h']) & (Z <= b['z1'] + g * b['h'])
    m, ring = np.asarray(mask, bool) & near(0), np.asarray(hit, bool) & ~np.asarray(mask, bool) & near(grow)
    if not m.any() or ring.sum() < 3:
        return None
    A = _quadric(X[ring], Z[ring])
    if ring.sum() < 12:
        A = A[:, :3]
    coef = np.linalg.lstsq(A, np.asarray(depth, float)[ring], rcond=None)[0]
    fit = _quadric(X[m], Z[m])[:, :len(coef)] @ coef
    return round(float(np.median(np.asarray(depth, float)[m] - fit)), 5)


def nose(depth, hit, xs, zs, eyes, mouth_z, head_w):
    """A moulded nose's box, or None: the rows between the mouth's middle and the eyes' tops whose middle stands NOSE of the head's
    width or more in front of the cheeks beside it, a parabola through the row under the eyes' inner edges. One that reaches down
    to the mouth's middle is a lip or a moustache, and none"""
    xs, zs, depth = np.asarray(xs, float), np.asarray(zs, float), np.asarray(depth, float)
    left, right = max(e['x1'] for e in eyes if e['x'] == min(e['x'] for e in eyes)), min(e['x0'] for e in eyes if e['x'] == max(e['x'] for e in eyes))
    mid, half = (left + right) / 2, (right - left) / 2
    off = np.abs(xs - mid)
    rows = [i for i in range(len(zs) - 1, -1, -1) if mouth_z <= zs[i] <= max(e['z1'] for e in eyes)]      # from the mouth up
    proud = []
    for i in rows:
        side, middle = hit[i] & (off > 0.6 * half) & (off < half), hit[i] & (off < 0.45 * half)
        ok = side.sum() >= 4 and middle.any()
        proud.append(ok and np.polyval(np.polyfit(xs[side] - mid, depth[i][side], 2), 0) - depth[i][middle].min() > NOSE * head_w)
    k = next((k for k in range(1, len(rows) - 1) if proud[k] and proud[k + 1]), None)
    if k is None or proud[0]:
        return None
    end = next((j for j in range(k, len(rows)) if not proud[j]), len(rows)) - 1
    cells = [(i, c) for i in rows[k:end + 1] for c in np.nonzero(off < 0.45 * half)[0]]
    return box(cells, xs, zs)


# ---------------------------------------------------------------- the face map drawn: face-front.png
FONT = {                                 # 3 x 5 glyphs, rows from the top
    '0': '111101101101111', '1': '010110010010111', '2': '111001111100111', '3': '111001111001111',
    '4': '101101111001001', '5': '111100111001111', '6': '111100111101111', '7': '111001001001001',
    '8': '111101111101111', '9': '111101111001111', '.': '000000000000010', '-': '000000111000000',
    'x': '000101010101000', 'z': '000111010100111', ' ': '000000000000000'}
SCALE = 3                                # map cells to pixels
GLYPH = 2                                # font pixels to image pixels
MARGIN = 6 * 3 * GLYPH                   # the left and bottom margins, for the labels


def _text(img, s, top, left, colour):
    for k, ch in enumerate(s):
        g = np.array([int(b) for b in FONT.get(ch, FONT[' '])]).reshape(5, 3).astype(bool)
        g = np.kron(g, np.ones((GLYPH, GLYPH), bool))
        r0, c0 = top, left + k * 4 * GLYPH
        h, w = g.shape
        if r0 < 0 or c0 < 0 or r0 + h > img.shape[0] or c0 + w > img.shape[1]:
            continue
        img[r0:r0 + h, c0:c0 + w][g] = colour


def _rect(img, b, xs, zs, colour, ox):
    """box b drawn as a 2 px outline on the map's pixels"""
    def col(x): return int(round((x - xs[0]) / (xs[-1] - xs[0]) * (len(xs) - 1) * SCALE + SCALE / 2)) + ox
    def row(z): return int(round((zs[0] - z) / (zs[0] - zs[-1]) * (len(zs) - 1) * SCALE + SCALE / 2))
    c0, c1 = sorted((col(b['x0']), col(b['x1'])))
    r0, r1 = sorted((row(b['z1']), row(b['z0'])))
    c0, r0 = max(c0, ox), max(r0, 0)
    c1, r1 = min(c1, img.shape[1] - 1), min(r1, len(zs) * SCALE - 1)
    for a, b_ in ((r0, r0 + 2), (r1 - 1, r1 + 1)):
        img[a:b_, c0:c1 + 1] = colour
    img[r0:r1 + 1, c0:c0 + 2] = colour
    img[r0:r1 + 1, c1 - 1:c1 + 1] = colour


def front_image(rgb, hit, xs, zs, marks, step=0.05):
    """The face map drawn SCALE times larger on grey (the misses), a grid every step metres (x from the centre line, z
    from the head base) labelled on the left and bottom margins, and each mark (box, colour 0..1) outlined. (h, w, 3),
    rows from the top"""
    rows, cols = np.asarray(hit).shape
    img = np.full((rows * SCALE + MARGIN, cols * SCALE + MARGIN, 3), 0.35)
    m = np.where(np.asarray(hit)[..., None], np.asarray(rgb, float), 0.5)
    img[:rows * SCALE, MARGIN:] = np.kron(m, np.ones((SCALE, SCALE, 1)))
    lo_x, hi_x = min(xs[0], xs[-1]), max(xs[0], xs[-1])
    lo_z, hi_z = min(zs[0], zs[-1]), max(zs[0], zs[-1])
    for x in np.arange(np.ceil(lo_x / step) * step, hi_x, step):
        c = int(round((x - xs[0]) / (xs[-1] - xs[0]) * (cols - 1) * SCALE + SCALE / 2)) + MARGIN
        img[:rows * SCALE, c] = (0.1, 0.6, 0.9) if abs(x) < 1e-9 else (0.9, 0.9, 0.9)
        _text(img, f'{x:.2f}', rows * SCALE + 4, c - 8, (1, 1, 1))
    for z in np.arange(np.ceil(lo_z / step) * step, hi_z, step):
        r = int(round((zs[0] - z) / (zs[0] - zs[-1]) * (rows - 1) * SCALE + SCALE / 2))
        img[r, MARGIN:] = (0.9, 0.9, 0.9)
        _text(img, f'{z:.2f}', r - 5, 2, (1, 1, 1))
    _text(img, 'x', rows * SCALE + 4 + 6 * GLYPH, MARGIN + cols * SCALE - 8, (1, 1, 1))
    _text(img, 'z', 2, 2 + 5 * 4 * GLYPH - 8, (1, 1, 1))
    for b, colour in marks:
        if b:
            _rect(img, b, xs, zs, colour, MARGIN)
    return img
