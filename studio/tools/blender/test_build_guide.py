"""Offline tests of build_guide.py (#36): a figure made of the parts is measured by the import's own code (meshfit.py) to
the guide's landmarks, standing, in a T-pose, facing -Y, and its joints are the ones kit/body.py makes of that once rig.py
has moved the shoulder out; a part for each bone, mirrored, each with its thinnest and thickest; what the gates asked of
the two builds, and the very numbers that passed them; the legs' length; the eyes and the mouth zone on the face; --json a
Python literal with the same numbers as the text; every head size a style may have; the refusals.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_build_guide.py [-v]
No Blender: the built figure is proved there by fixtures/hand_built.py."""
import ast, copy, json, math, os, subprocess, sys, unittest
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), 'previz')]
import numpy as np
import build_guide, face_find, meshfit, style
from kit import body

CASES = (('blocky', 0.9), ('cute', 1.0))
CUBE = np.array([(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], float)
SIDES = np.array([(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)])


def guide(sid, height):
    return build_guide.guide(style.load(sid), height)


def ball(n=24):
    """A unit sphere's vertices and triangles"""
    a, b = np.meshgrid(np.linspace(0, np.pi, n + 1), np.linspace(0, 2 * np.pi, 2 * n, endpoint=False), indexing='ij')
    v = np.stack([np.sin(a) * np.cos(b), np.sin(a) * np.sin(b), np.cos(a)], 2).reshape(-1, 3)
    i, j = (x.ravel() for x in np.meshgrid(range(n), range(2 * n), indexing='ij'))
    at = lambda r, c: r * 2 * n + c % (2 * n)
    return v, np.vstack([np.c_[at(i, j), at(i + 1, j), at(i, j + 1)], np.c_[at(i, j + 1), at(i + 1, j), at(i + 1, j + 1)]])


def solid(p):
    """A part as the recipe builds it: (vertices, triangles)"""
    half, long = np.array(p['size']) / 2, 'xyz'.index(p['axis'])
    v, t = (CUBE, SIDES) if p['shape'] == 'box' else ball()
    out = v * half
    if p['shape'] == 'capsule':
        cap = half.min()
        out[:, long] = v[:, long] * cap + np.sign(np.round(v[:, long], 5)) * (half[long] - cap)
    return out + p['centre'], t


def measured(g):
    """The guide's parts as one mesh, measured as the import measures it: (its points, its landmarks)"""
    solids, at = [solid(p) for p in g['parts'].values()], 0
    tris = []
    for v, t in solids:
        tris.append(t + at)
        at += len(v)
    p = meshfit.surface(np.vstack([v for v, _ in solids]), np.vstack(tris))
    return p, meshfit.landmarks(p)


def off(g, keys=None):
    """The landmarks the import would find farthest from the guide's, a share of the height"""
    L = measured(g)[1]
    return max(abs(L[k] - v) for k, v in g['landmarks'].items() if keys is None or k in keys) / g['height']


def span(g, n, k):
    """A part's two ends along an axis (0 x, 1 y, 2 z), shares of the height"""
    p = g['parts'][n]
    return tuple((p['centre'][k] + d * p['size'][k] / 2) / g['height'] for d in (-1, 1))


def run(*args):
    r = subprocess.run([sys.executable, os.path.join(HERE, 'build_guide.py'), *args], capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr


class Joints(unittest.TestCase):
    def test_the_import_measures_the_guides_landmarks(self):
        for sid, height in CASES:
            g = guide(sid, height)
            p, L = measured(g)
            # y: the feet pull the ankle line forward a little (the import then stands the figure on it)
            self.assertLess(off(g, set(g['landmarks']) - {'leg_y'}), 0.006, sid)
            self.assertLess(off(g, {'leg_y'}), 0.012, sid)
            self.assertLess(abs(meshfit.tpose_angle(p, L)), 1.5)
            self.assertEqual((meshfit.up_axis(p)[0], meshfit.facing(p)[0], L['head_by']), (0, 0, 'neck notch'))

    def test_the_joints_are_the_kits_for_what_the_import_measures(self):
        for sid, height in CASES:
            g = guide(sid, height)
            p, L = measured(g)
            rec = body.from_landmarks(meshfit.clearance(p, meshfit.bands(p, L)), height)      # as rig.py's path B
            self.assertEqual(body.check(rec, height), [])
            self.assertEqual(sorted(g['joints']), sorted(body.BONES))
            hung = body.hang_arms({n: (h, t) for n, (h, t) in g['joints'].items()})
            for n, (h, t) in rec['bones'].items():
                np.testing.assert_allclose(hung[n], [h, t], atol=0.012 * height, err_msg=f'{sid} {n}')

    def test_the_head_is_the_styles(self):
        for sid, height in CASES:
            g = guide(sid, height)
            self.assertAlmostEqual(1 - g['joints']['head'][0][2] / height, style.load(sid)['modelling']['head_to_height'], 3)

    def test_the_arms_are_straight_out(self):
        for sid, height in CASES:
            J = guide(sid, height)['joints']
            for n in ('uarm', 'farm', 'hand'):
                (h, t) = J[n + '.L']
                self.assertTrue(t[0] > h[0] and h[1:] == t[1:])
                self.assertEqual([[-h[0], *h[1:]], [-t[0], *t[1:]]], J[n + '.R'])


class Parts(unittest.TestCase):
    def test_one_for_each_bone_on_the_floor_and_to_the_height(self):
        for sid, height in CASES:
            g = guide(sid, height)
            self.assertEqual(list(g['parts']), list(body.BONES))
            self.assertEqual({p['shape'] for p in g['parts'].values()}, {'box'} if sid == 'blocky' else {'capsule', 'ellipsoid'})
            self.assertAlmostEqual(min(span(g, n, 2)[0] for n in g['parts']), 0, 3)
            self.assertAlmostEqual(max(span(g, n, 2)[1] for n in g['parts']), 1, 3)
            for n in body.BONES:
                if n.endswith('.L'):
                    l, r = g['parts'][n], g['parts'][n[:-1] + 'R']
                    self.assertEqual([-l['centre'][0], *l['centre'][1:]], r['centre'])
                    self.assertEqual([l[k] for k in ('size', 'thin', 'thick')], [r[k] for k in ('size', 'thin', 'thick')])

    def test_neighbours_run_into_each_other(self):
        for sid, height in CASES:
            g = guide(sid, height)
            for n, (_, _, parent) in body.BONES.items():
                if parent and n != 'head':
                    for k in range(3):
                        a, b = span(g, n, k), span(g, parent, k)
                        self.assertGreater(min(a[1], b[1]) - max(a[0], b[0]), 1e-3, f'{sid} {n} and {parent}')

    def test_thin_and_thick_are_across_the_part(self):
        for sid, height in CASES:
            for n, p in guide(sid, height)['parts'].items():
                cross = build_guide.across(p)
                self.assertEqual(len(cross), 2)
                for i in range(3):
                    if i in cross:
                        self.assertTrue(p['thin'][i] <= 0.9 * p['size'][i] and p['size'][i] < p['thick'][i], f'{sid} {n}: {p}')
                    else:
                        self.assertTrue(p['thin'][i] == p['size'][i] == p['thick'][i])

    def test_legs_that_touch_move_the_joints(self):
        for sid, height in CASES:
            g = guide(sid, height)
            shut = copy.deepcopy(g)
            for n in ('thigh', 'shin', 'foot'):
                for s in 'LR':
                    shut['parts'][f'{n}.{s}']['size'][0] = 2.1 * g['landmarks']['leg_x']
            self.assertGreater(off(shut), 0.03, sid)


class Gates(unittest.TestCase):
    """What rig.py and figure_check.py asked of the numbers (README, By hand), each with room to spare. The gates run in
    Blender only, so the numbers themselves are held too: after changing one, prove it with fixtures/hand_built.py and
    the recipe's chain, both bakers too, and change it here"""

    def test_boxes(self):
        g = guide('blocky', 0.9)
        x = lambda n: span(g, n, 0)[1]
        # a folded arm's elbow goes into a wide chest; the hips and the legs outside it move the shoulder joint out
        self.assertLess(x('spine'), 0.12)
        self.assertGreater(x('hips') - x('spine'), 0.03)
        self.assertGreater(x('thigh.L') - x('spine'), 0.03)
        # a raised thigh's corner goes into narrow or shallow hips
        self.assertGreaterEqual(x('hips'), x('thigh.L'))
        self.assertGreater(span(g, 'hips', 1)[1], span(g, 'thigh.L', 1)[1] + 0.01)
        # above the waist joint what is out past the chest is cut off with the arm: the hips end under it as measured
        self.assertLess(span(g, 'hips', 2)[1], measured(g)[1]['hip'] / 0.9 + meshfit.HIPS - 0.001)
        # an arm's top under the neck joint, or its corner is taken for the head's
        self.assertLess(span(g, 'uarm.L', 2)[1], g['landmarks']['neck'] / 0.9 - 0.005)

    def test_rounded(self):
        g = guide('cute', 1.0)
        # a coarse voxel folds the inside of a kneeling knee; two of them must fit between the legs
        self.assertLessEqual(g['voxel'], 0.01)
        self.assertGreater(2 * span(g, 'thigh.L', 0)[0], 2.4 * g['voxel'])
        # thin arms and legs collapse at the elbow and the knee
        for n in ('uarm.L', 'farm.L', 'thigh.L', 'shin.L'):
            self.assertGreater(min(g['parts'][n]['size']), 0.08, n)
        self.assertEqual(guide('blocky', 0.9)['voxel'], 0)

    def test_the_numbers_are_the_ones_that_passed(self):
        self.assertEqual((build_guide.TUCK, build_guide.VOXEL, build_guide.LEG_GAP), (0.015, 0.0095, 0.02))
        self.assertEqual((build_guide.EYE_X, build_guide.EYE, build_guide.EYE_DEEP, build_guide.EYE_SUNK),
                         (0.22, (0.13, 0.17), (0.16, 0.55), (0.0, 0.2)))
        self.assertEqual(build_guide.BUILDS, PROVED)
        self.assertEqual(build_guide.RANGE, PROVED_RANGE)
        self.assertEqual(build_guide.LEGS, PROVED_LEGS)
        self.assertEqual(build_guide.HEIGHTS, PROVED_HEIGHTS)

    def test_a_height_outside_the_proven_ones_is_warned_of(self):
        for sid, name in (('blocky', 'boxes'), ('cute', 'rounded')):
            at = PROVED_HEIGHTS[name]
            self.assertEqual(guide(sid, 1.0)['limits']['heights'], at)
            for height in (at['least'], at['default'], at['most']):
                code, _, err = run(sid, '--height', str(height), '--kind', 'character')
                self.assertEqual((code, err), (0, ''), f'{sid} {height}')
            for height in (0.4, at['least'] - 0.01, at['most'] + 0.01, 1.7):
                code, out, err = run(sid, '--height', str(height), '--kind', 'character', '--json')
                self.assertEqual((code, err.count('\n')), (0, 1))
                self.assertIn(f'WARN {height:g} m is outside {at["least"]:g} to {at["most"]:g} m', err)
                self.assertEqual(json.loads(out)['height'], height)                      # the line of JSON stays clean


PROVED = {
    'boxes': dict(head=0.25, arm_z=0.655, chest=0.112, shoulder=0.146, reach=0.48, crotch=0.35, leg_x=0.082, toe=-0.1,
                  arm=(0.052, 0.058), farm=(0.047, 0.053), hand=(0.058, 0.064), leg=(0.062, 0.067), shin=(0.056, 0.061),
                  foot=(0.066, 0.055, 0.085), chest_y=0.085, hips=(0.145, 0.085), neck=0.045),
    'rounded': dict(head=0.30, arm_z=0.61, chest=0.115, shoulder=0.145, reach=0.44, crotch=0.31, leg_x=0.078, toe=-0.12,
                    arm=(0.044, 0.044), farm=(0.042, 0.042), hand=(0.054, 0.054), leg=(0.062, 0.064), shin=(0.06, 0.062),
                    foot=(0.064, 0.08, 0.085), chest_y=0.11, hips=(0.128, 0.11), neck=0.048)}
PROVED_RANGE = {
    'boxes': dict(hips=(0.8, 1.25), spine=(0.6, 1.1), neck=(0.6, 1.25), head=(0.8, 1.25), uarm=(0.6, 1.1), farm=(0.6, 1.25),
                  hand=(0.6, 1.25), thigh=(0.6, 1.1), shin=(0.6, 1.25), foot=(0.6, 1.1)),
    'rounded': dict(hips=(0.7, 1.25), spine=(0.7, 1.1), neck=(0.7, 1.25), head=(0.8, 1.2), uarm=(0.7, 1.25), farm=(0.7, 1.25),
                    hand=(0.7, 1.25), thigh=(0.7, 1.05), shin=(0.7, 1.05), foot=(0.7, 1.1))}
PROVED_HEIGHTS = {'boxes': dict(default=0.9, least=0.7, most=1.2), 'rounded': dict(default=1.0, least=0.7, most=1.3),
                  'received': {'boxes': dict(default=0.9, least=0.8, most=1.1), 'rounded': dict(default=1.0, least=0.8, most=1.2)}}
PROVED_LEGS = {'boxes': (0.85, 1.1), 'rounded': (0.75, 1.13)}


class Legs(unittest.TestCase):
    def test_longer_and_shorter(self):
        for sid, height in CASES:
            was, few, many = guide(sid, height), *guide(sid, height)['limits']['legs']
            self.assertTrue(few < 0.9 and many > 1.05)
            for legs in (few, many):
                g = build_guide.guide(style.load(sid), height, legs)
                self.assertAlmostEqual(g['landmarks']['crotch'], legs * was['landmarks']['crotch'], 3)
                self.assertLess(off(g, set(g['landmarks']) - {'leg_y'}), 0.007, f'{sid} {legs}')
                for n in ('head', 'neck', 'uarm.L', 'hand.L', 'foot.L'):
                    self.assertEqual(g['parts'][n], was['parts'][n])
            self.assertEqual(run(sid, '--height', str(height), '--kind', 'character', '--legs', str(many))[0], 0)
            code, _, err = run(sid, '--height', str(height), '--kind', 'character', '--legs', str(many + 0.1))
            self.assertEqual(code, 1)
            self.assertIn(f'--legs: {few:g} to {many:g} times', err)


class Face(unittest.TestCase):
    def test_the_eyes_and_the_mouth_are_on_the_head_where_the_tools_look(self):
        for sid, height in CASES:
            g = guide(sid, height)
            head, (l, r) = g['parts']['head'], g['eyes']['centres']
            base, tall, wide = g['landmarks']['head'], height - g['landmarks']['head'], head['size'][0]
            self.assertEqual([-l[0], l[1], l[2]], r)
            self.assertGreater((l[2] - base) / tall, face_find.EYES_UP)
            self.assertGreater(l[0] / wide, face_find.SIDE)
            self.assertLess(g['eyes']['size'][0] / wide, face_find.EYE_W)
            self.assertLess(g['eyes']['centres'][0][0] + g['eyes']['size'][0] / 2, 0.45 * wide)
            rec = body.from_landmarks(g['landmarks'], height)
            self.assertAlmostEqual(g['eyes']['line'], rec['eyes'][2], 3)                # the kit's own eye line
            art = 'pixel' if sid == 'blocky' else 'smooth'
            self.assertAlmostEqual((g['mouth']['centre'][2] - base) / tall, face_find.RATIO[art], 2)
            # the eyes clear of the mouth zone, and all of both in front of the head's middle
            self.assertGreater(l[2] - 0.35 * g['eyes']['size'][2], g['mouth']['centre'][2] + g['mouth']['size'][1] / 2 - 0.02 * tall)
            self.assertTrue(l[1] < -0.3 * head['size'][1] and g['mouth']['centre'][1] < -0.4 * head['size'][1])

    def test_an_eye_stands_a_little_out_of_the_face(self):
        for sid, height in CASES:
            g = guide(sid, height)
            c, s, turn = np.array(g['eyes']['centres'][0]), g['eyes']['size'], math.radians(g['eyes']['turn'])
            tip = c + s[1] / 2 * np.array([math.sin(turn), -math.cos(turn), 0])
            head = g['parts']['head']
            q = (tip - head['centre']) / (np.array(head['size']) / 2)
            out = -q[1] if head['shape'] == 'box' else np.linalg.norm(q)
            self.assertTrue(1.0 < out < 1.04, f'{sid}: {out:.3f}')


class Command(unittest.TestCase):
    def test_json_is_the_guide_and_a_python_literal(self):
        for sid, height in CASES:
            code, out, _ = run(sid, '--height', str(height), '--kind', 'character', '--json')
            self.assertEqual(code, 0)
            self.assertEqual(len(out.strip().split('\n')), 1)
            self.assertEqual(ast.literal_eval(out.strip()), json.loads(out))
            self.assertEqual(json.loads(out), json.loads(json.dumps(guide(sid, height))))

    def test_the_text_gives_the_same_numbers(self):
        for sid, height in CASES:
            g = guide(sid, height)
            code, out, _ = run(sid, '--height', str(height), '--kind', 'character')
            self.assertEqual(code, 0)
            three = lambda p: '(%s)' % ', '.join(f'{c:.3f}' for c in p)
            for n, (h, t) in g['joints'].items():
                self.assertIn(f'  {n:<8} {three(h)} -> {three(t)}', out)
            for n, p in g['parts'].items():
                few, many = (' x '.join(f'{p[k][i]:.3f}' for i in build_guide.across(p)) for k in ('thin', 'thick'))
                self.assertTrue(any(x.startswith(f'  {n} ') and f'{three(p["centre"])} {three(p["size"])}' in x and x.endswith(f': {few} to {many}')
                                    for x in out.split('\n')), n)
            for words in ('floor z 0, facing -Y', f'at most {g["poly_budget"]:,} triangles', f'eye line z {g["eyes"]["line"]:.3f}',
                          f'mouth zone, left bare for face.py: {three(g["mouth"]["centre"])}'):
                self.assertIn(words, out)

    def test_every_head_size_a_style_may_have(self):
        for h2h in (None, 0.1, 0.2, 0.45, 0.7):
            for sid in ('blocky', 'cute'):
                st = copy.deepcopy(style.load(sid))
                st['modelling']['head_to_height'] = h2h
                g = build_guide.guide(st, 1.7)
                self.assertEqual(body.check(body.from_landmarks(g['landmarks'], 1.7), 1.7), [], f'{sid} {h2h}')
                self.assertTrue(all(min(p['size']) > 0 for p in g['parts'].values()), f'{sid} {h2h}')

    def test_refused(self):
        self.assertEqual(run('no-such-style', '--height', '1', '--kind', 'character')[0], 2)
        code, _, err = run('cute', '--height', '0', '--kind', 'character')
        self.assertEqual(code, 1)
        self.assertIn('--height: a number from 0.05 to 20 (got 0)', err)
        self.assertNotEqual(run('cute', '--height', '1', '--kind', 'prop')[0], 0)


if __name__ == '__main__':
    unittest.main()
