"""Offline tests of build_guide.py (#36): the joints are kit/body.py's at the style's head size (turned to hang, they are
from_landmarks()'s record, which body.check passes); a part for each bone, mirrored; a figure made of the parts is
measured by the import's own code (meshfit.py) to the guide's joints, standing, in a T-pose, facing -Y; the limits it
states are where that stops being true; the eyes and the mouth zone lie on the face; --json is a Python literal with the
same numbers as the text; every head size a style may have; the refusals.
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


def off(g):
    """The landmarks the import would find farthest from the guide's, a share of the height"""
    L = measured(g)[1]
    return max(abs(L[k] - v) for k, v in g['landmarks'].items()) / g['height']


def run(*args):
    r = subprocess.run([sys.executable, os.path.join(HERE, 'build_guide.py'), *args], capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr


class Joints(unittest.TestCase):
    def test_they_are_the_kits_at_the_styles_head_size(self):
        for sid, height in CASES:
            g, want = guide(sid, height), style.load(sid)['modelling']['head_to_height']
            self.assertEqual(sorted(g['joints']), sorted(body.BONES))
            self.assertAlmostEqual(1 - g['joints']['head'][0][2] / height, want, 3)
            rec = body.from_landmarks(g['landmarks'], height)
            self.assertEqual(body.check(rec, height), [])
            hung = body.hang_arms({n: (h, t) for n, (h, t) in g['joints'].items()})
            for n, (h, t) in rec['bones'].items():
                np.testing.assert_allclose(hung[n], [h, t], atol=3e-4, err_msg=f'{sid} {n}')
            # the kit's own body below the head, on one scale
            k = (1 - want) / body.MANNEQUIN['head_base'] * height
            M = body.MANNEQUIN
            for bone, z in (('thigh.L', M['hip_h']), ('uarm.L', M['shoulder_h'])):
                self.assertAlmostEqual(g['joints'][bone][0][2], k * z, 3)
            self.assertAlmostEqual(g['joints']['hand.L'][1][0], k * (M['shoulder_x'] + M['arm']), 3)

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
            low = min(p['centre'][2] - p['size'][2] / 2 for p in g['parts'].values())
            top = max(p['centre'][2] + p['size'][2] / 2 for p in g['parts'].values())
            self.assertAlmostEqual(low, 0, 3)
            self.assertAlmostEqual(top, height, 3)

    def test_the_import_measures_the_guides_joints(self):
        for sid, height in CASES:
            g = guide(sid, height)
            p, L = measured(g)
            self.assertLess(off(g), 0.006, sid)
            self.assertLess(abs(meshfit.tpose_angle(p, L)), 1)
            self.assertEqual((meshfit.up_axis(p)[0], meshfit.facing(p)[0], L['head_by']), (0, 0, 'neck notch'))

    def test_neighbours_run_into_each_other_and_a_box_chest_hides_no_arm(self):
        for sid, height in CASES:
            P = guide(sid, height)['parts']
            span = lambda n, k: (P[n]['centre'][k] - P[n]['size'][k] / 2, P[n]['centre'][k] + P[n]['size'][k] / 2)
            for n, (_, _, parent) in body.BONES.items():
                if parent and n != 'head':
                    for k in range(3):
                        a, b = span(n, k), span(parent, k)
                        self.assertGreater(min(a[1], b[1]) - max(a[0], b[0]), 1e-4, f'{sid} {n} and {parent}')
        P = guide('blocky', 0.9)['parts']       # above the waist joint nothing but the arms goes past the chest
        waist = guide('blocky', 0.9)['joints']['hips'][1][2]
        self.assertLess(P['hips']['centre'][2] + P['hips']['size'][2] / 2, waist - 0.004)

    def test_past_the_limits_the_import_finds_other_joints(self):
        for sid, height in CASES:
            g = guide(sid, height)
            at = copy.deepcopy(g)
            for n in ('uarm', 'farm', 'hand'):
                for s in 'LR':
                    at['parts'][f'{n}.{s}']['size'][2] = 2 * 0.95 * g['limits']['arm_half_thickness']
            self.assertLess(off(at), 0.01, f'{sid}: an arm within its limit')
            shut = copy.deepcopy(g)
            for n in ('thigh', 'shin', 'foot'):
                for s in 'LR':
                    shut['parts'][f'{n}.{s}']['size'][0] = 2.1 * g['landmarks']['leg_x']
            self.assertGreater(off(shut), 0.03, f'{sid}: legs that touch')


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
            rec = body.from_landmarks(g['landmarks'], height)
            self.assertAlmostEqual(g['eyes']['line'], rec['eyes'][2], 3)
            art = 'pixel' if sid == 'blocky' else 'smooth'
            self.assertAlmostEqual((g['mouth']['centre'][2] - base) / tall, face_find.RATIO[art], 2)
            # the eyes clear of the mouth zone, and all of both in front of the head's middle
            self.assertGreater(l[2] - g['eyes']['size'][2] / 2, g['mouth']['centre'][2] + g['mouth']['size'][1] / 2 - 0.02 * tall)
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
                self.assertTrue(any(x.startswith(f'  {n} ') and x.endswith(f'{three(p["centre"])} {three(p["size"])}') for x in out.split('\n')), n)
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
