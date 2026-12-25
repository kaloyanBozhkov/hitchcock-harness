"""The measures a character is built to by hand (the Modeler, recipes/model.md): where the kit's 16 joints lie in the T-pose
at a style's head size, a part to start from for each bone, and where the face goes. Plain Python on kit/body.py.

    python tools/blender/build_guide.py <style id | path> --height <m> --kind character [--legs <times>] [--json]

prints the guide in metres: the floor on z 0, the figure facing -Y, its left on +X. --json prints the same numbers as one
line of JSON that is also a Python literal, to paste into MCP code as it is (no null, true or false in it).
The body is one of two builds (BUILDS), by the style's rig path (rig.default), at the style's modelling.head_to_height:
rigid_parts is the boxes, Minecraft's proportions within what the kit's poses allow; the others are the rounded parts, a
small child's, measured off the generated characters that pass the same gates (#36). The kit has no body of its own to
match below the head: the import fits its skeleton to the mesh. It measures the mesh (meshfit.landmarks()), rig.py moves
the shoulder out by the arm's half thickness, and body.from_landmarks() makes the joints; the guide's joints are made the
same way, the arms out straight, so a figure made of its parts is bent where the guide says (test_build_guide.py).
The parts, one for each bone, run into their neighbours, to be fused into one body before the import (recipes/model.md,
"Save, then fuse"): boxes left loose have no seams at the joints, so every overlap of a bent one counts as one part going
through another; loose rounded parts are torn apart at the knees and the elbows.
Each part has its size, and the thinnest and the thickest that still pass every gate, that part alone changed, at the
default height (RANGE; several at once, or a taller figure: change, build, look at the gates). --legs makes the legs
shorter or longer, 1 as they are (LEGS).
Built as it is, a figure passes every gate at the heights in build_heights.json, all measured: for each build the least
and the most, and the default, the height for a character nobody gave one. The gates' limits are mostly metres: a taller
one goes past them, and a smaller one walks under the floor. Outside, a WARN goes to stderr and the guide is printed all
the same. The app may read the file too: boxes for a style whose rig.default is rigid_parts, rounded for any other.
    guide(style, height, legs=1) -> dict    what --json prints, for a resolved style (style.load)
Characters only: a prop goes no further than its import yet (#121). Exit 0 ok (a WARN too), 1 a bad
height, legs out of range or a style with problems, 2 no such style. Tested by tools/blender/test_build_guide.py and the
app's scripts/blender-build-guide-test.ts; the numbers are proved in Blender by fixtures/hand_built.py."""
import argparse, json, math, os, sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), 'previz')]
import model, mouths, style as styles
from face_find import RATIO
from kit import body
from meshfit import ARM_SPLIT, HIPS, NECK

ANKLE, CROTCH = 0.06, 0.03          # meshfit.landmarks(): the ankle at this share of the height, the crotch this far under the hip
LEG_GAP = 0.02                      # the least gap between the legs, a share of the height
TUCK = 0.015                        # a box runs this share of the height into the one beside it
VOXEL = 0.0095                      # rounded parts: the voxel that fuses them, a share of the height
# The two builds, shares of the height at their own head size (head); another head size scales what is below it.
#   where the import should find the figure: arm_z, chest (the torso's half width), reach (the hand's end), crotch, leg_x, toe
#   the parts' half thickness: arm and hand (z, y), leg and shin (x, y), foot (x, height, heel), chest_y, hips (x, y), neck
BUILDS = {
    'boxes': dict(head=0.25, arm_z=0.655, chest=0.112, shoulder=0.146, reach=0.48, crotch=0.35, leg_x=0.082, toe=-0.1,
                  arm=(0.052, 0.058), farm=(0.047, 0.053), hand=(0.058, 0.064), leg=(0.062, 0.067), shin=(0.056, 0.061),
                  foot=(0.066, 0.055, 0.085), chest_y=0.085, hips=(0.145, 0.085), neck=0.045),
    'rounded': dict(head=0.30, arm_z=0.61, chest=0.115, shoulder=0.145, reach=0.44, crotch=0.31, leg_x=0.078, toe=-0.12,
                    arm=(0.044, 0.044), farm=(0.042, 0.042), hand=(0.054, 0.054), leg=(0.062, 0.064), shin=(0.06, 0.062),
                    foot=(0.064, 0.08, 0.085), chest_y=0.11, hips=(0.128, 0.11), neck=0.048)}
# How thin and how thick a part may be across, times the guide's own, with every gate passed (figure_check.py's too)
RANGE = {
    'boxes': dict(hips=(0.8, 1.25), spine=(0.6, 1.1), neck=(0.6, 1.25), head=(0.8, 1.25), uarm=(0.6, 1.1), farm=(0.6, 1.25),
                  hand=(0.6, 1.25), thigh=(0.6, 1.1), shin=(0.6, 1.25), foot=(0.6, 1.1)),
    'rounded': dict(hips=(0.7, 1.25), spine=(0.7, 1.1), neck=(0.7, 1.25), head=(0.8, 1.2), uarm=(0.7, 1.25), farm=(0.7, 1.25),
                    hand=(0.7, 1.25), thigh=(0.7, 1.05), shin=(0.7, 1.05), foot=(0.7, 1.1))}
LEGS = {'boxes': (0.85, 1.1), 'rounded': (0.75, 1.13)}      # the legs' length, times the guide's own, the same way
with open(os.path.join(HERE, 'build_heights.json'), encoding='utf-8') as fh:
    HEIGHTS = json.load(fh)         # {build: {default, least, most}}, metres, the guide as it is and the bakers; "received"
                                    # holds the same for a body that was generated or came in a file (#115), which the app reads
EYE_X, EYE = 0.22, (0.13, 0.17)     # each eye's middle off the centre line, and its width and height: shares of the head's
EYE_DEEP, EYE_SUNK = (0.16, 0.55), (0.0, 0.2)   # an eye's thickness and how far its middle lies behind the face, shares of its
                                    # width, a box and a round one. Thicker out of the face, a closed lid stands off it; a round
                                    # one all outside the head gets no bone heat, and path B's weights fall back to the proxy
MOUTH = 0.36                        # the mouth zone's width, a share of the head's (face.py's card takes the style's face.mouth_width, 0.22 or more)


def _r(v):
    return round(float(v), 4) + 0.0


def _point(p):
    return [_r(c) for c in p]


def build(style, legs=1):
    """(the build's name, its numbers at the style's head size, its legs that many times as long)"""
    name = 'boxes' if style['rig']['default'] == 'rigid_parts' else 'rounded'
    B = BUILDS[name]
    k = (1 - (style['modelling']['head_to_height'] or B['head'])) / (1 - B['head'])
    scaled = {n: tuple(k * x for x in v) if isinstance(v, tuple) else k * v for n, v in B.items()}
    return name, dict(scaled, head=1 - k * (1 - B['head']), crotch=legs * scaled['crotch'])


def landmarks(B):
    """What the import should measure of the build B, shares of the height"""
    hip, head = B['crotch'] + CROTCH, 1 - B['head']
    return {'H': 1.0, 'arm_z': B['arm_z'], 'arm_y': 0.0, 'shoulder_x': B['shoulder'], 'hand_x': B['reach'], 'crotch': B['crotch'],
            'hip': hip, 'knee': (hip + ANKLE) / 2, 'ankle': ANKLE, 'leg_x': B['leg_x'], 'leg_y': 0.0, 'toe_y': B['toe'],
            'neck': max(B['arm_z'], head - NECK), 'head': head}


def rigged(L, B):
    """The landmarks as rig.py bends the figure: the shoulder joint moved out by the arm's half thickness (both paths:
    meshfit.clearance()), and the elbow and the wrist with it"""
    return dict(L, shoulder_x=L['shoulder_x'] + B['arm'][0])


def joints(L, height):
    """The 16 bones (head, tail) in the T-pose: body.from_landmarks()'s (L in metres, as the import measures), each arm out
    straight from its shoulder"""
    b = {n: (tuple(h), tuple(t)) for n, (h, t) in body.from_landmarks(L, height)['bones'].items()}
    for s, x in body.SIDES:
        p = b['uarm.' + s][0]
        for n in ('uarm.', 'farm.', 'hand.'):
            q = (p[0] + x * math.dist(*b[n + s]), p[1], p[2])
            b[n + s], p = (p, q), q
    return b


def _part(shape, lo, hi, axis='z'):
    """A part by the two far corners of its box; axis: a capsule's long one"""
    return {'shape': shape, 'axis': axis, 'centre': tuple((a + b) / 2 for a, b in zip(lo, hi)), 'size': tuple(b - a for a, b in zip(lo, hi))}


def _pair(name, shape, lo, hi, axis='z'):
    """A limb's part on both sides, given on the left"""
    return {name + '.L': _part(shape, lo, hi, axis),
            name + '.R': _part(shape, (-hi[0], lo[1], lo[2]), (-lo[0], hi[1], hi[2]), axis)}


def parts(L, B, rounded):
    """{bone: its part}, shares of the height. Every part runs into its neighbours, so that fused they are one body"""
    sx = B['chest']
    elbow, wrist = (L['shoulder_x'] + f * (L['hand_x'] - L['shoulder_x']) for f in ARM_SPLIT)
    waist, tall, x = L['hip'] + HIPS, 1 - L['head'], L['leg_x']
    shape, into = ('capsule', lambda r: r) if rounded else ('box', lambda r: TUCK)       # how far it runs past a joint
    limb = lambda name, a, b, r: _pair(name, shape, (a, -r[1], L['arm_z'] - r[0]), (b, r[1], L['arm_z'] + r[0]), 'x')
    long = lambda name, a, b, r: _pair(name, shape, (x - r[0], -r[1], a), (x + r[0], r[1], b))
    arm, farm, hand, leg, shin, (wide, high, heel), hips, neck = (B[k] for k in ('arm', 'farm', 'hand', 'leg', 'shin', 'foot', 'hips', 'neck'))
    neck = min(neck, 0.35 * tall)                                        # a tiny head's neck is thinner than it
    out = {'hips': _part(shape, (-hips[0], -hips[1], L['crotch']), (hips[0], hips[1], waist + (0.04 if rounded else -TUCK / 2))),
           'spine': _part(shape, (-sx, -B['chest_y'], waist - (0.05 if rounded else 1.5 * TUCK)), (sx, B['chest_y'], L['neck'])),
           'neck': _part(shape, (-neck, -neck, L['neck'] - into(neck)), (neck, neck, L['head'] + into(neck))),
           'head': _head(L, neck) if rounded else _part('box', (-tall / 2, -tall / 2, L['head']), (tall / 2, tall / 2, 1.0))}
    out.update(limb('uarm', sx - into(arm[0]), elbow + into(arm[0]), arm))
    out.update(limb('farm', elbow - into(farm[0]), wrist + into(farm[0]), farm))
    out.update(limb('hand', wrist - TUCK, L['hand_x'], hand))
    out.update(long('thigh', L['knee'] - into(leg[0]), L['crotch'] + into(leg[0]), leg))
    out.update(long('shin', high - TUCK, L['knee'] + into(shin[0]), shin))
    out.update(_pair('foot', shape, (x - wide, L['toe_y'], 0.0), (x + wide, heel, high), 'y'))
    return {n: out[n] for n in body.BONES}


def across(p):
    """The two axes a part is thin or thick along (0 x, 1 y, 2 z): not its long one (a head's is its height)"""
    return [i for i in range(3) if i != 'xyz'.index(p['axis'])]


def ranged(p, few, many):
    """The part with its thin and thick sizes"""
    times = lambda f: tuple(f * v if i in across(p) else v for i, v in enumerate(p['size']))
    return dict(p, thin=times(few), thick=times(many))


def _head(L, neck):
    """A round head: an ellipsoid with its top at the height that is as wide as the neck at the head base, so the import
    finds the base there"""
    tall = 1 - L['head']
    w = 0.55 * tall
    q = math.sqrt(1 - (neck / w) ** 2)                                 # the base is this much of the half height below the middle
    a = tall / (1 + q)
    return _part('ellipsoid', (-w, -0.96 * w, 1 - 2 * a), (w, 0.96 * w, 1.0))


def _front(head, x, z):
    """The head part's front at x, z: (its y, the degrees about Z that lay a flat thing on it there)"""
    (cx, cy, cz), (a, b, c) = head['centre'], (v / 2 for v in head['size'])
    if head['shape'] == 'box':
        return cy - b, 0.0
    y = b * math.sqrt(max(0.0, 1 - ((x - cx) / a) ** 2 - ((z - cz) / c) ** 2))
    return cy - y, math.degrees(math.atan2((x - cx) / a ** 2, y / b ** 2))


def face(L, head, art):
    """The eyes and the mouth zone on the head part's front, shares of the height (turn: degrees): the eyes on the kit's
    eye line, the mouth where face.py puts one it does not find painted"""
    tall, wide = 1 - L['head'], head['size'][0]
    ez, mz, x = L['head'] + body.EYES_UP * tall, L['head'] + RATIO[art] * tall, EYE_X * wide
    (y, turn), w, e = _front(head, x, ez), MOUTH * wide, EYE[0] * wide
    deep, sunk = (v[head['shape'] != 'box'] for v in (EYE_DEEP, EYE_SUNK))
    seen = math.sqrt(1 - (2 * sunk / deep) ** 2)                       # what shows of a round eye sunk so far
    x, y = x - sunk * e * math.sin(math.radians(turn)), y + sunk * e * math.cos(math.radians(turn))
    return ({'line': ez, 'centres': [(x, y, ez), (-x, y, ez)], 'size': (e / seen, deep * e, EYE[1] * tall / seen), 'turn': turn},
            {'centre': (0.0, _front(head, 0.0, mz)[0], mz), 'size': (w, w / mouths.ASPECT)})


def guide(style, height, legs=1):
    """The guide for a resolved style at height, in metres"""
    name, B = build(style, legs)
    rounded = name == 'rounded'
    art = 'pixel' if style['materials']['texture_filter'] == 'Closest' else 'smooth'      # face.py's art_of()
    L = landmarks(B)
    R = rigged(L, B)
    P = {n: ranged(p, *RANGE[name][n.split('.')[0]]) for n, p in parts(R, B, rounded).items()}
    eyes, mouth = face(L, P['head'], art)
    m = lambda v: _r(v * height)
    pt = lambda p: [m(c) for c in p]
    return {'style': style['id'], 'style_version': style['version'], 'kind': 'character', 'height': _r(height),
            'path': 'B' if rounded else 'A', 'poly_budget': int(style['modelling']['poly_budget']), 'head_to_height': _r(B['head']),
            'floor': 0.0, 'facing': '-Y', 'left': '+X',
            'joints': {n: [_point(h), _point(t)] for n, (h, t) in joints({k: v * height for k, v in R.items()}, height).items()},
            'landmarks': {k: m(v) for k, v in L.items()},
            'parts': {n: {k: pt(v) if isinstance(v, tuple) else v for k, v in p.items()} for n, p in P.items()},
            'eyes': {'line': m(eyes['line']), 'centres': [pt(c) for c in eyes['centres']], 'size': pt(eyes['size']), 'turn': _r(eyes['turn'])},
            'mouth': {'centre': pt(mouth['centre']), 'size': pt(mouth['size'])},
            'voxel': round(VOXEL * height, 6) if rounded else 0.0,       # to 0.1 mm it is another share at each height: a knee collapsed at 0.9 and 1.1 m
            'limits': {'leg_gap': m(LEG_GAP), 'legs': list(LEGS[name]), 'heights': HEIGHTS[name]}}


def unproven(style, height):
    """What to know before a figure is built at a height outside the ones that passed; None inside them"""
    at = HEIGHTS[build(style)[0]]
    if at['least'] <= height <= at['most']:
        return None
    return (f'{height:g} m is outside {at["least"]:g} to {at["most"]:g} m, the heights a {style["id"]} character built by hand passes the '
            f'gates at ({at["default"]:g} m by default): expect gates to fail that no change of a part mends')


def lines(g):
    """The guide in words, one fact a line"""
    p = lambda v: '(%s)' % ', '.join(f'{c:.3f}' for c in v)
    route = ('boxes, fused into one body (path A, rigid parts)' if g['path'] == 'A' else
             f'rounded parts, fused into one skin at a voxel of {g["voxel"]:g} (path B, automatic weights)')
    out = [f'BUILD GUIDE {g["style"]} v{g["style_version"]}, a {g["kind"]} {g["height"]:g} m tall, in metres',
           f'floor z 0, facing {g["facing"]}, its left {g["left"]}, arms straight out (T-pose)',
           f'made of {route}, at most {g["poly_budget"]:,} triangles',
           f'head {g["head_to_height"]:g} of the height: from z {g["landmarks"]["head"]:.3f} to {g["height"]:.3f}',
           '', 'joints (head -> tail)']
    out += [f'  {n:<8} {p(h)} -> {p(t)}' for n, (h, t) in g['joints'].items()]
    out += ['', f'parts (shape, middle, size x y z; across: thinnest and thickest, each passed at {g["limits"]["heights"]["default"]:g} m '
                'with that part alone changed, not all at once)']
    for n, q in g['parts'].items():
        few, many = (' x '.join(f'{q[k][i]:.3f}' for i in across(q)) for k in ('thin', 'thick'))
        out.append(f'  {n:<8} {q["shape"] + (" along " + q["axis"] if q["shape"] == "capsule" else ""):<16} {p(q["centre"])} {p(q["size"])}  '
                   f'{" and ".join("xyz"[i] for i in across(q))}: {few} to {many}')
    e, mo, li = g['eyes'], g['mouth'], g['limits']
    hs = li['heights']
    out += ['', f'eye line z {e["line"]:.3f}: eyes at {p(e["centres"][0])} and {p(e["centres"][1])}, each {p(e["size"])}, turned {e["turn"]:.0f} degrees outward',
            f'mouth zone, left bare for face.py: {p(mo["centre"])}, {p(mo["size"])} wide and tall',
            f'the legs {li["leg_gap"]:.3f} apart or more; shorter or longer with --legs {li["legs"][0]:g} to {li["legs"][1]:g}',
            f'proven {hs["least"]:g} to {hs["most"]:g} m tall']
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__.split('\n\n', 1)[1])
    ap.add_argument('style', help='a style id (shipped or the library\'s) or a style.json')
    ap.add_argument('--height', type=float, required=True, help='the figure\'s standing height, metres')
    ap.add_argument('--kind', choices=('character',), required=True, help='a character (a prop has no guide yet, #121)')
    ap.add_argument('--legs', type=float, default=1, help='the legs this many times as long')
    ap.add_argument('--json', action='store_true', help='the numbers as one line of JSON, also a Python literal')
    A = ap.parse_args()
    if not model.SCHEMA['height'].ok(A.height):
        print(f'--height: {model.SCHEMA["height"].want} (got {A.height:g})', file=sys.stderr)
        sys.exit(1)
    try:
        st = styles.load(A.style)
    except styles.NoStyle as e:
        print(e, file=sys.stderr)
        sys.exit(2)
    except styles.StyleError as e:
        print(e, file=sys.stderr)
        sys.exit(1)
    few, many = LEGS[build(st)[0]]
    if not few <= A.legs <= many:
        print(f'--legs: {few:g} to {many:g} times the {st["id"]} guide\'s own (got {A.legs:g})', file=sys.stderr)
        sys.exit(1)
    if unproven(st, A.height):
        print(f'WARN {unproven(st, A.height)}', file=sys.stderr)
    g = guide(st, A.height, A.legs)
    print(json.dumps(g) if A.json else '\n'.join(lines(g)))


if __name__ == '__main__':
    main()
