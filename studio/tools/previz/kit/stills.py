"""The numbers a look is held to, read off a still (tools/previz/look_check.py renders it and says, in seen(), what each part of
it shows; README, The look, has the reasons for the limits). Plain Python: tools/previz/test_style_look.py."""
import numpy as np
from .style import oklab

LIMITS = dict(blown=0.01, edge=0.085, edge_light=0.04, detail=1.0, busy=0.01, chin=0.65, top=0.08)      # (under busy a background is calm, however smooth the face)


def white(rgb):
    """whether a face's own colour (sRGB, None: not known) is white: then white in the picture is no burnt skin"""
    return rgb is not None and min(rgb) >= 0.95


SKIN = 0.22             # sRGB: what is on a face and this near its colour is its skin


def unlit(seen, rgb):
    """whether a face is itself drawn without light, as a flat doodle is: most of what kit/style.py's face_seen() met in the face's own colour rgb is. No
    light can burn it out. White drawn eyes on a lit face are the few"""
    own = [] if rgb is None else [flat for c, flat in seen if np.linalg.norm(np.asarray(c) - rgb) < SKIN]; return sum(own) > len(own) / 2


def measure(px, what, white=False):
    """a still's numbers from its pixels and seen(). white: the face's own colour is (white()) or it is drawn without light (unlit()), and blown says
    nothing of it: 0"""
    h, w = px.shape[:2]; gh, gw = what.shape; big = what[np.minimum(np.arange(h) * gh // h, gh - 1)][:, np.minimum(np.arange(w) * gw // w, gw - 1)]; lum = px @ np.array([0.2126, 0.7152, 0.0722]); k = max(1, w // gw)
    skin = big == 3; blown = None if not skin.any() else 0.0 if white else float((px[skin].max(1) >= 250 / 255).mean()); pool = lum[:h // k * k, :w // k * k].reshape(h // k, k, w // k, k).mean((1, 3))      # (evened to the grid: not the dither's grain)
    fine = np.maximum(0, np.abs(4 * pool[1:-1, 1:-1] - pool[:-2, 1:-1] - pool[2:, 1:-1] - pool[1:-1, :-2] - pool[1:-1, 2:]) - 0.004); inner = big[k // 2::k, k // 2::k][:h // k, :w // k][1:-1, 1:-1]
    def within(m, k=4):       # (well inside: the head's own edge is neither's detail)
        for _ in range(k): m = m & np.roll(m, 1, 0) & np.roll(m, -1, 0) & np.roll(m, 1, 1) & np.roll(m, -1, 1)
        return m
    back, face = within(inner == 0, 9), within(inner >= 2); busy = float(fine[back].mean()) if back.mean() > 0.02 else None      # (a few chinks between the hair are no background)
    detail = None if busy is None or not face.any() else busy / max(1e-6, float(fine[face].mean()))
    spots = ((np.arange(gh) * h // gh)[:, None] + h // gh // 2, np.arange(gw) * w // gw + w // gw // 2); sides = edges(oklab(px[spots]), what); rows = np.where((what >= 2).any(1))[0]
    side = min(sides, key=lambda n: sides[n][0]) if sides else None
    return dict(blown=blown, edge=sides[side][0] if side else None, edge_light=sum(e[1] * e[2] for e in sides.values()) / sum(e[2] for e in sides.values()) if sides else None, side=side, sides={n: [round(x, 3) for x in e[:2]] for n, e in sides.items()},
                detail=detail, busy=busy, top=round(1 - (rows.max() + 1) / gh, 3) if len(rows) else None)


def edges(lab, what):
    """how far a head stands off what is behind it, side by side: {left, right, top: (the middle distance, the middle distance in
    lightness alone, how many steps)}. Across each step from the head to the background, the head's three cells next to the edge against the
    background's three, with a cell left out on either side and any ink between them: the line is neither's colour, and a style
    without one is held to the same. A side that is hardly in the frame is not judged"""
    out = {}; gh, gw = what.shape
    for name, dy, dx in (('left', 0, -1), ('right', 0, 1), ('top', 1, 0)):
        steps = []
        for y, x in zip(*np.where(what >= 2)):
            if not (4 <= y - 4 * dy and y + 10 * dy < gh and 0 <= x - 4 * dx < gw and 0 <= x + 10 * dx < gw) or what[y + dy, x + dx] > 0: continue
            n = 1
            while n < 6 and what[y + n * dy, x + n * dx] == -1: n += 1          # past the ink
            far = [what[y + (n + i) * dy, x + (n + i) * dx] for i in range(4)]; own = [what[y - i * dy, x - i * dx] for i in range(4)]
            if any(far) or min(own) < 2: continue
            pick = lambda at: np.mean([lab[y + i * dy, x + i * dx] for i in at], axis=0); steps.append(pick((-1, -2, -3)) - pick((n + 1, n + 2, n + 3)))
        if len(steps) >= 12: steps = np.array(steps); out[name] = (float(np.median(np.linalg.norm(steps, axis=1))), float(np.median(np.abs(steps[:, 0]))), len(steps))
    return out


def worst(each):
    """the numbers of a still with several characters: for each number the one it is worst for"""
    low = lambda k: min((n for n in each if n[k] is not None), key=lambda n: n[k], default=each[0]); high = lambda k: max((n[k] for n in each if n[k] is not None), default=None); e = low('edge')
    return dict(blown=None if any(n['blown'] is None for n in each) else high('blown'), edge=e['edge'], edge_light=low('edge_light')['edge_light'], side=e['side'], sides=[n['sides'] for n in each], detail=high('detail'), busy=high('busy'), top=low('top')['top'])


def verdict(n, framed):
    """what of a still's numbers does not hold, in words"""
    bad = []
    if n['blown'] is None or n['blown'] > LIMITS['blown']: bad.append('blown skin')
    if n['edge'] is None or n['edge'] < LIMITS['edge']: bad.append('the head melts into the background%s: another colour behind it, or a deeper one' % (' on its %s side' % n['side'] if n['side'] in ('left', 'right') else ' at its top' if n['side'] else ''))
    elif n['edge_light'] < LIMITS['edge_light']: bad.append('only colour sets the head off, no brightness: a deeper or a paler background')
    if n['detail'] is not None and n['detail'] >= LIMITS['detail'] and n['busy'] >= LIMITS['busy']: bad.append('the background is busier than the face')
    if framed and (n['chin'] > LIMITS['chin'] or n['top'] < LIMITS['top']): bad.append('the framing')
    return bad
