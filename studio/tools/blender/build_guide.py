"""The measures a character is built to by hand (the Modeler, recipes/model.md): where the kit's 16 joints lie in the T-pose
at a style's head size, a part to start from for each bone, and where the face goes. Plain Python on kit/body.py.

    python tools/blender/build_guide.py <style id | path> --height <m> --kind character [--json]

prints the guide in metres: the floor on z 0, the figure facing -Y, its left on +X. --json prints the same numbers as one
line of JSON that is also a Python literal, to paste into MCP code as it is (no null, true or false in it).
The body is the kit's own (body.MANNEQUIN) below the head, scaled so that the head takes the style's
modelling.head_to_height (a style that gives none: the kit's). The joints are the ones the import finds: it measures a
mesh (meshfit.landmarks()) and body.from_landmarks() makes the joints of what it measured, so the guide starts from the
measures ("landmarks") and makes the joints the same way, the arms out straight. A figure made of the guide's parts is
measured to the guide's joints (test_build_guide.py).
The parts, one for each bone, by the style's rig path (rig.default), each running into its neighbours, to be fused into
one body before the import (recipes/model.md, "Save, then fuse"; the numbers below are what the gates asked for, #36):
  rigid_parts   boxes, path A. rig.py cuts the body at the joints itself; boxes left loose have no seams there, and every
                overlap of a bent joint counts as one part going through another;
  the others    rounded parts, path B: capsules that run past their joints, and a round head. Left loose, the weights tear
                them apart at the knees and the elbows.
What the import reads off the mesh limits what may be changed ("limits"): thicker arms, or legs that touch, move the
joints it finds.
    guide(style, height) -> dict        what --json prints, for a resolved style (style.load)
Characters only: a prop goes no further than its import yet (#121). Exit 0 ok, 1 a bad height or a style with problems, 2
no such style. Tested by tools/blender/test_build_guide.py and the app's scripts/blender-build-guide-test.ts."""
import argparse, json, math, os, sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), 'previz')]
import model, mouths, style as styles
from face_find import RATIO
from kit import body
from meshfit import ARM_SPLIT, HIPS, NECK

M = body.MANNEQUIN
ANKLE, CROTCH = 0.06, 0.03          # meshfit.landmarks(): the ankle at this share of the height, the crotch this far under the hip
FOOT = 0.04                         # a foot's height, share of the figure's: under the band the import reads the ankle line in
TUCK = 0.015                        # a box runs this share of the height into the thicker one beside it
# boxes: the torso's half width (the kit's body units; its shoulder joint is at 0.18, where rig.py moves this one out to) and
# the hips' (times leg_x). Wider at the chest, a folded arm's elbow goes into the ribs; narrower at the hips than the two
# thighs, a raised thigh's inner corner goes into them (figure_check.py's rig.penetration_outside_joint, 0.02 m at most)
CHEST, SEAT = 0.15, 2.08
# rounded parts: the voxel that fuses them, a share of the height. Coarser, a kneeling knee's inside collapses (path B's
# joint_collapse); finer, the skin is over the 30,000 triangles both the style and the import allow
VOXEL = 0.0085
ARM_MOST, LEG_GAP = 0.04, 0.02      # the limits, shares of the height: an arm's half thickness, the gap between the legs
EYE_X, EYE = 0.22, (0.13, 0.17)     # each eye's middle off the centre line, and its width and height: shares of the head's
EYE_DEEP, EYE_SUNK = (0.16, 0.4), (0.0, 0.125)   # an eye's thickness and how far its middle lies behind the face, shares of its
                                    # width, a box and a round one. Thicker out of the face, a closed lid stands off it; a round
                                    # one all outside the head gets no bone heat, and path B's weights fall back to the proxy
MOUTH = 0.36                        # the mouth zone's width, a share of the head's (face.py's card takes 0.22 at least)


def _r(v):
    return round(float(v), 4) + 0.0


def _point(p):
    return [_r(c) for c in p]


def landmarks(head_to_height, rounded):
    """What the import should measure, shares of the height: the kit's body below the head, scaled to the height the head leaves"""
    k = (1 - head_to_height) / M['head_base']
    hip, head = k * M['hip_h'], 1 - head_to_height
    return {'H': 1.0, 'arm_z': k * M['shoulder_h'], 'arm_y': 0.0, 'shoulder_x': k * (M['shoulder_x'] if rounded else CHEST),
            'hand_x': k * (M['shoulder_x'] + M['arm']), 'crotch': hip - CROTCH, 'hip': hip, 'knee': (hip + ANKLE) / 2,
            'ankle': ANKLE, 'leg_x': k * M['hip_x'], 'leg_y': 0.0, 'toe_y': k * body.BONES['foot.L'][1][1],
            'neck': max(k * M['shoulder_h'], head - NECK), 'head': head}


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


def parts(L, rounded):
    """{bone: its part}, shares of the height. Every part runs into its neighbour: a box the thinner into the thicker
    (TUCK), a capsule by its own round end, so that fused they are one body with no two faces in one plane"""
    k = L['head'] / M['head_base']
    sx, reach = L['shoulder_x'], L['hand_x'] - L['shoulder_x']
    elbow, wrist = (sx + f * reach for f in ARM_SPLIT)
    waist, tall = L['hip'] + HIPS, 1 - L['head']
    leg = L['leg_x'] - LEG_GAP / 2
    room = max(L['neck'] - L['arm_z'], k * body.BODY['uarm'])              # a big head leaves none: the kit's own arm then
    arm = (1.15 if rounded else 0.92) * room                              # a box arm's top just under the torso's
    shape, past = ('capsule', arm) if rounded else ('box', TUCK)
    into = past if rounded else 0.0                                      # a box ends at the joint where its neighbour is the thinner
    limb = lambda name, a, b, r: _pair(name, shape, (a, -r, L['arm_z'] - r), (b, r, L['arm_z'] + r), 'x')
    long = lambda name, a, b, r: _pair(name, shape, (L['leg_x'] - r, -r, a), (L['leg_x'] + r, r, b))
    deep, neck = 1.15 * k * body.BODY['chest'][1], (1.1 if rounded else 1.3) * k * body.BODY['uarm']
    seat = 0.96 * sx if rounded else SEAT * L['leg_x']
    out = {'hips': _part(shape, (-seat, -0.94 * deep, L['crotch']), (seat, 0.94 * deep, waist + (into or -TUCK / 2))),
           'spine': _part(shape, (-sx, -deep, waist - (into or 1.5 * TUCK)), (sx, deep, L['neck'])),
           'neck': _part(shape, (-neck, -neck, L['neck'] - past), (neck, neck, L['head'] + past)),
           'head': _head(L, neck) if rounded else _part('box', (-tall / 2, -tall / 2, L['head']), (tall / 2, tall / 2, 1.0))}
    out.update(limb('uarm', sx - past, elbow + into, arm))
    out.update(limb('farm', elbow - past, wrist + past, 0.9 * arm))
    out.update(limb('hand', wrist - into, L['hand_x'], arm))
    out.update(long('thigh', L['knee'] - into, L['crotch'] + past, leg))
    out.update(long('shin', FOOT - past, L['knee'] + past, (1.0 if rounded else 0.86) * leg))
    out.update(_pair('foot', shape, (L['leg_x'] - leg, L['toe_y'], 0.0), (L['leg_x'] + leg, k * body.THIGH_R, FOOT), 'y'))
    return {n: out[n] for n in body.BONES}


def _head(L, neck):
    """A round head: an ellipsoid with its top at the height that is as wide as the neck at the head base, so the import
    finds the base there"""
    tall = 1 - L['head']
    w = 0.52 * tall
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


def guide(style, height):
    """The guide for a resolved style at height, in metres"""
    h2h = style['modelling']['head_to_height'] or M['head_len'] / body.H
    rounded = style['rig']['default'] != 'rigid_parts'
    art = 'pixel' if style['materials']['texture_filter'] == 'Closest' else 'smooth'      # face.py's art_of()
    L = landmarks(h2h, rounded)
    P = parts(L, rounded)
    eyes, mouth = face(L, P['head'], art)
    m = lambda v: _r(v * height)
    pt = lambda p: [m(c) for c in p]
    return {'style': style['id'], 'style_version': style['version'], 'kind': 'character', 'height': _r(height),
            'path': 'B' if rounded else 'A', 'poly_budget': int(style['modelling']['poly_budget']), 'head_to_height': _r(h2h),
            'floor': 0.0, 'facing': '-Y', 'left': '+X',
            'joints': {n: [_point(h), _point(t)] for n, (h, t) in joints({k: v * height for k, v in L.items()}, height).items()},
            'landmarks': {k: m(v) for k, v in L.items()},
            'parts': {n: dict(p, centre=pt(p['centre']), size=pt(p['size'])) for n, p in P.items()},
            'eyes': {'line': m(eyes['line']), 'centres': [pt(c) for c in eyes['centres']], 'size': pt(eyes['size']), 'turn': _r(eyes['turn'])},
            'mouth': {'centre': pt(mouth['centre']), 'size': pt(mouth['size'])},
            'voxel': m(VOXEL) if rounded else 0.0,
            'limits': {'arm_half_thickness': m(ARM_MOST), 'leg_gap': m(LEG_GAP), 'foot_height': m(FOOT)}}


def lines(g):
    """The guide in words, one fact a line"""
    p = lambda v: '(%s)' % ', '.join(f'{c:.3f}' for c in v)
    route = ('boxes, fused into one body (path A, rigid parts)' if g['path'] == 'A' else
             f'rounded parts, fused into one skin at a voxel of {g["voxel"]:.4f} (path B, automatic weights)')
    out = [f'BUILD GUIDE {g["style"]} v{g["style_version"]}, a {g["kind"]} {g["height"]:g} m tall, in metres',
           f'floor z 0, facing {g["facing"]}, its left {g["left"]}, arms straight out (T-pose)',
           f'made of {route}, at most {g["poly_budget"]:,} triangles',
           f'head {g["head_to_height"]:g} of the height: from z {g["landmarks"]["head"]:.3f} to {g["height"]:.3f}',
           '', 'joints (head -> tail)']
    out += [f'  {n:<8} {p(h)} -> {p(t)}' for n, (h, t) in g['joints'].items()]
    out += ['', 'parts (shape, middle, size x y z)']
    out += [f'  {n:<8} {q["shape"] + (" along " + q["axis"] if q["shape"] == "capsule" else ""):<16} {p(q["centre"])} {p(q["size"])}' for n, q in g['parts'].items()]
    e, mo, li = g['eyes'], g['mouth'], g['limits']
    out += ['', f'eye line z {e["line"]:.3f}: eyes at {p(e["centres"][0])} and {p(e["centres"][1])}, each {p(e["size"])}, turned {e["turn"]:.0f} degrees outward',
            f'mouth zone, left bare for face.py: {p(mo["centre"])}, {p(mo["size"])} wide and tall',
            f'limits: an arm at most {li["arm_half_thickness"]:.3f} from its middle to its side; the legs {li["leg_gap"]:.3f} apart or more; '
            f'a foot {li["foot_height"]:.3f} high or less']
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__.split('\n\n', 1)[1])
    ap.add_argument('style', help='a style id (shipped or the library\'s) or a style.json')
    ap.add_argument('--height', type=float, required=True, help='the figure\'s standing height, metres')
    ap.add_argument('--kind', choices=('character',), required=True, help='a character (a prop has no guide yet, #121)')
    ap.add_argument('--json', action='store_true', help='the numbers as one line of JSON, also a Python literal')
    A = ap.parse_args()
    if not model.SCHEMA['height'].ok(A.height):
        print(f'--height: {model.SCHEMA["height"].want} (got {A.height:g})', file=sys.stderr)
        sys.exit(1)
    try:
        g = guide(styles.load(A.style), A.height)
    except styles.NoStyle as e:
        print(e, file=sys.stderr)
        sys.exit(2)
    except styles.StyleError as e:
        print(e, file=sys.stderr)
        sys.exit(1)
    print(json.dumps(g) if A.json else '\n'.join(lines(g)))


if __name__ == '__main__':
    main()
