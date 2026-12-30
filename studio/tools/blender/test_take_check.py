"""Tests of the numbers from a take's own scene file (take_check.py, measures.py), the parts that are plain Python: what is in a body and what is in
front of it, an arm turned about itself, who stands still and for how long, a body that slides, a jump, a mouth that isn't its cues', and how
a number says which frames are past its limit. And, where there is a Blender (BLENDER_BIN, the Mac's own, or one on the PATH), all of it on
fixtures/take_check_scene.py: planted faults and good poses, a shot each, about 15 s; nothing is rendered.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_take_check.py [-v]"""
import ast, json, math, os, shutil, subprocess, sys, tempfile, unittest
from types import SimpleNamespace
from unittest import mock
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(HERE, 'fixtures')]
import measures as m, take_check as tc
from kit import beauty, faces
from take_check_scene import CASES
BLENDER = next((p for p in (os.environ.get('BLENDER_BIN'), '/Applications/Blender.app/Contents/MacOS/Blender', shutil.which('blender')) if p and os.path.isfile(p)), None)


def box(lo, hi):
    """a closed box's triangles, their fronts outside"""
    c = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])], float)
    return c[np.array([(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)])]
CHEST = box((-0.2, -0.1, 1.0), (0.2, 0.1, 1.5))      # its front at y -0.1


def body(tri, quick=lambda p: None):
    """measures.solid() without Blender: the distance to the chest's front, side or end, whichever is nearest"""
    lo, hi = tri.min((0, 1)), tri.max((0, 1))
    def far(p): out = np.maximum(np.maximum(lo - p, p - hi), 0); return float(np.linalg.norm(out)) if out.any() else float(min((p - lo).min(), (hi - p).min()))
    return SimpleNamespace(tri=tri, far=far, holds=quick)


class Bodies(unittest.TestCase):
    HAND = np.array([[0.0, 0.0, 1.2], [0.02, -0.01, 1.22], [0.0, -0.03, 1.19]])
    def test_in_a_body_and_in_front_of_it(self):
        """the acceptance of J5: 5 cm in fails, 2 cm in front doesn't; also when the arm's hole is open, and through two shells"""
        deep = lambda y, tri=CHEST: m.depth(body(tri), self.HAND + [0, y, 0])
        self.assertAlmostEqual(deep(-0.05), 0.05); self.assertAlmostEqual(deep(-0.12), -0.02)      # the hand's deepest point is at y 0 of its own
        self.assertAlmostEqual(deep(-0.05, CHEST[2:]), 0.05); self.assertAlmostEqual(deep(-0.12, CHEST[2:]), -0.02)      # one side is open
        coat = np.concatenate([box((-0.2, -0.1, 1.0), (0.2, 0.1, 1.5)), box((-0.17, -0.07, 1.0), (0.17, 0.07, 1.5))]); self.assertAlmostEqual(deep(-0.05, coat), 0.05)
        lim = m.scaled(m.INSIDE, 1.0); self.assertAlmostEqual(lim, 0.02 / 1.7)
        N = tc.number('hand_depth', 'ANNA', 'hand-through-body', [(deep(y), f, None) for f, y in enumerate((-0.14, -0.12, -0.06, -0.05, -0.12), 1)], lim, 'm'); self.assertEqual((N['ok'], N['frame'], N['frames'], N['value']), (False, 4, [[3, 4]], 0.05))

    def test_what_covers_a_head(self):
        round_ = lambda x, y, r: m.outline(np.array([[x + r * math.cos(a), y + r * math.sin(a)] for a in np.linspace(0, math.tau, 40)] + [[x, y]])); head = round_(0.5, 0.5, 0.2)
        self.assertEqual(m.covered(head, round_(0.85, 0.5, 0.1)), 0); self.assertAlmostEqual(m.covered(head, round_(0.5, 0.45, 0.1)), 0.25, 1); self.assertEqual(m.covered(head, None), 0)

    def test_how_far_round_a_place_is_still_that_place(self):
        """6 cm on 1.70 m, but on a small head no more than 0.3 of its width: the ear is no brow there either"""
        self.assertAlmostEqual(tc.around(1.7), 0.06); self.assertAlmostEqual(tc.around(0.85), 0.03); self.assertAlmostEqual(tc.around(1.7, 0.3), 0.06); self.assertAlmostEqual(tc.around(1.7, 0.1), 0.03)

    def test_a_rod_through_a_body(self):
        """its corners are outside on both sides: what lies between them counts"""
        rod = box((-0.01, -0.4, 1.2), (0.01, 0.4, 1.22)); v, tris = rod.reshape(-1, 3), np.arange(36).reshape(-1, 3)
        self.assertLess(m.depth(body(CHEST), v), 0); pts = m.skin(v, tris); self.assertTrue((pts == m.skin(v, tris)).all()); self.assertGreater(m.depth(body(CHEST), pts), 0.08); self.assertLess(m.depth(body(CHEST), pts + [0, 0.52, 0]), 0)

    def test_the_quick_answer_is_taken_where_there_is_one(self):
        asked = []; quick = lambda p: asked.append(tuple(p)) or None if p[1] < -0.06 else p[1] < 0.5
        self.assertAlmostEqual(m.depth(body(CHEST, quick), self.HAND + [0, -0.05, 0]), 0.05); self.assertEqual(asked, [])      # the deepest first, and no more than needed
        self.assertAlmostEqual(m.depth(body(CHEST, lambda p: False), self.HAND), -0.07)

    def test_an_arm_turned_about_its_own_length(self):
        axis = np.array([0.1, 0.05, -1.0]); axis /= np.linalg.norm(axis); turn = lambda deg, ax: np.array([math.cos(math.radians(deg) / 2), *(math.sin(math.radians(deg) / 2) * np.asarray(ax))])
        def times(a, b): w, v, x, u = a[0], a[1:], b[0], b[1:]; return np.array([w * x - v @ u, *(w * u + x * v + np.cross(v, u))])
        side = np.cross(axis, [1, 0, 0]); side /= np.linalg.norm(side)
        for deg in (0, 40, 66, -74): self.assertAlmostEqual(m.twist(turn(deg, axis), axis), deg); self.assertAlmostEqual(m.twist(times(turn(35, side), turn(deg, axis)), axis), deg)      # a swing is none
        self.assertAlmostEqual(m.twist(-turn(66, axis), axis), 66)

    def test_an_arm_that_stands_out(self):
        way = lambda deg: (math.sin(math.radians(deg)), 0.2, -math.cos(math.radians(deg)))
        for deg in (0, 35, 90, -20): self.assertAlmostEqual(m.out(way(deg), 'L'), deg); self.assertAlmostEqual(m.out(way(deg), 'R'), -deg)

    def test_past_the_lens_and_past_the_other(self):
        way = lambda deg: (math.sin(math.radians(deg)), -math.cos(math.radians(deg)), 0.0); lens, other = way(0), way(70)
        self.assertAlmostEqual(m.off(way(35), lens), 35); self.assertLess(m.off(way(35), lens, [other]), 2); self.assertAlmostEqual(m.off(way(-35), lens, [other]), 35); self.assertAlmostEqual(m.off(way(95), lens, [other]), 25)


class Moving(unittest.TestCase):
    def test_a_number_and_its_frames(self):
        each = [(v, f, f'w{f}') for f, v in enumerate((1, 9, 1, 6, 7, 6, 1), 1)]
        N = tc.number('x', 'A', 'k', each, 5, ''); self.assertEqual((N['value'], N['frame'], N['frames'], N['ok'], N['note']), (9, 2, [[2, 2], [4, 6]], False, 'w2')); self.assertEqual(N['values'], [[9], [6, 7, 6]])
        N = tc.number('x', 'A', 'k', each, 5, '', least=3); self.assertEqual((N['value'], N['frame'], N['frames'], N['ok']), (7, 5, [[4, 6]], False))       # one frame past it is none, and isn't the worst
        N = tc.number('x', 'A', 'k', each, 5, '', least=4); self.assertEqual((N['value'], N['frames'], N['ok']), (9, [], True))
        N = tc.number('x', 'A', 'k', [(0.2, 1, None), (0.05, 2, None)], 0.08, '', ok=lambda v, lim: v >= lim, worst=min); self.assertEqual((N['value'], N['frame'], N['ok']), (0.05, 2, False)); self.assertNotIn('note', N)
        self.assertEqual(tc.said(dict(name='hand_depth', who='ANNA', value=0.05, limit=0.0118, unit='m', ok=False, frame=81, frames=[[80, 83], [90, 90]], note='the left hand, in their own body')),
                         'hand_depth · ANNA · 0.05 m at frame 81 (limit 0.0118): past it in frames 80 to 83, 90 · the left hand, in their own body')
        self.assertIn('holds, but deep enough that your eye decides', tc.said(dict(name='hand_rests', who='ANNA', value=0.035, limit=0.04, sure=0.0118, unit='m', ok=True, frame=81, frames=[])))

    def test_a_jump_and_a_cut(self):
        way = {f: np.array([0.01 * f + (0.2 if f >= 6 else 0) + (0.5 if f >= 11 else 0), 0, 0]) for f in range(1, 21) if f != 15}      # it jumps at 6; a cut at 11; out of the picture at 15
        got = {f: round(d, 3) for d, f in tc.jumps(way, [1, 11])}; self.assertEqual({f for f, d in got.items() if d > 0.055}, {5, 6}); self.assertFalse({10, 11, 14, 15, 16} & set(got))
        run = {f: np.array([0.08 * f, 0, 0.05 * abs(math.sin(f * 0.8))]) for f in range(1, 21)}; hand = {f: p + [0.3, 0, 0.5 + (0.1 if f >= 9 else 0)] for f, p in run.items()}      # a run goes up and down with each step
        self.assertEqual({f for d, f in tc.jumps(hand, [1], run) if d > 0.055}, {8, 9}); self.assertGreater(max(d for d, _ in tc.jumps(run, [1])), 0); self.assertLess(max(d for d, _ in tc.jumps(run, [1])), 0.055)
        self.assertGreater(max(d for d, _ in tc.jumps({f: np.array([0.1 if f >= 9 else 0.0, 0, 0]) for f in range(1, 21)}, [1])), 0.055)                                    # a whole body that jumps

    def test_a_hand_at_rest(self):
        """judged apart: on the hips it presses in farther than one that goes through; across a cut it is nowhere it was"""
        each = [(0.03, f, 'w', 'L', np.array([0.1, 0, 0]) if f <= 12 else np.array([0.1 + 0.03 * (f - 12), 0, 0]) if f <= 24 else np.array([0.9, 0, 0])) for f in range(1, 37)]
        moving, still = tc.resting(each, lambda f: f > 24); self.assertEqual(([f for _, f, _ in still], [f for _, f, _ in moving]), ([*range(1, 11), *range(25, 37)], [*range(11, 25)]))

    def still(self, n, moves=(), size=0.02): w = np.zeros((n, 1, 2)); w[list(moves), 0, 0] = size; return w
    def test_who_stands_still(self):
        ANNA, BEN = {'head': self.still(96), 'hands': np.full((96, 2, 2), np.nan)}, {'head': self.still(96, range(1, 96, 2))}; shots = [('1', 1, 40), ('2', 41, 96)]
        self.assertEqual([(s['first'], s['last'], s['end']) for s in tc.still_parts(shots, {'ANNA': ANNA}, 72)], [(1, 40, False), (41, 96, False)])                       # never over a cut
        self.assertEqual(tc.still_parts(shots, {'ANNA': ANNA, 'BEN': BEN}, 72), [])                                                                                     # somebody moves
        self.assertEqual(tc.talking_still(shots, ANNA, [(11, 60, 'as they say "x"')]), [(30, 11, 'as they say "x"'), (20, 41, 'as they say "x"')]); self.assertEqual(tc.talking_still(shots, BEN, [(11, 60, 'x')])[0][0], 1)      # …but not the one who speaks
        S = tc.still_parts([('1', 1, 96)], {'ANNA': {'head': self.still(96, range(80), 0.003) + np.linspace(0, 0.001, 96)[:, None, None], 'hands': self.still(96, range(10), 0.5)}}, 72)[0]; self.assertEqual((S['first'], S['last'], sorted(S['moved']['ANNA'])), (11, 96, ['hands', 'head']))      # a breath is no movement
        slow = {'head': np.stack([np.linspace(0, 0.05, 96), np.zeros(96)], 1)[:, None]}; self.assertEqual(tc.still_parts([('1', 1, 96)], {'A': slow}, 72), [])           # slowly all the way is
        self.assertTrue(tc.still_parts([('1', 1, 96)], {'A': {'head': self.still(96, range(1, 76, 2))}}, 72)[0]['end'])

    def test_a_camera_that_cuts_inside_a_shot(self):
        """each view is a row of its own, with who is meant to be in it; and one the camera has left isn't still, nobody sees them"""
        record = [dict(id='1', follow=dict(cuts=[21], moves=[], views=[dict(first=1, last=20, on=['ANNA', 'BEN']), dict(first=21, last=40, on=['BEN'])])), dict(id='2')]
        self.assertEqual(tc.views([('1', 1, 40), ('2', 41, 96)], record)[:2], ([('1a', 1, 20), ('1b', 21, 40), ('2', 41, 96)], {'1a': '1', '1b': '1', '2': '2'}))
        on = tc.views([('1', 1, 40), ('2', 41, 96)], record)[2]; self.assertEqual((on[20], on[21], 41 in on), ({'ANNA', 'BEN'}, {'BEN'}, False)); self.assertEqual(tc.views([('1', 1, 40)], None), ([('1', 1, 40)], {'1': '1'}, {}))
        for odd in ('a word', dict(cuts=[21]), dict(cuts='21', views=[], moves=[]), dict(cuts=[21], views=[dict(first=1, last=20)], moves=[]), dict(cuts=[21], views=[], moves=[dict(first=1)])):
            bad = [dict(id='1', follow=odd), dict(id='2')]; self.assertEqual((tc.views([('1', 1, 40)], bad)[0], len(tc.unread(bad))), ([('1', 1, 40)], 1), odd)                              # one that can't be read is none, and named
        self.assertEqual((tc.unread(record), tc.unread(None), tc.views([('1', 1, 40)], 'x')[0]), ([], [], [('1', 1, 40)])); many = [dict(id='1', follow=dict(cuts=list(range(2, 30)), views=[], moves=[]))]; self.assertEqual([x[0] for x in tc.views([('1', 1, 40)], many)[0]][25:29], ['1z', '1aa', '1ab', '1ac'])
        gone = lambda a, b: np.concatenate([np.full((a, 1, 2), np.nan), self.still(96)[a:b], np.full((96 - b, 1, 2), np.nan)]); ANNA, BEN, both = {'head': gone(0, 48)}, {'head': gone(48, 96)}, {'head': self.still(96)}; spans = lambda *a: [(s['first'], s['last']) for s in tc.still_parts([('1', 1, 96)], *a)]
        self.assertEqual(spans({'ANNA': ANNA, 'BEN': BEN}, 72, {49}), [(1, 48), (49, 96)]); self.assertEqual(spans({'ANNA': both, 'BEN': BEN}, 72, {49}), [(1, 96)])                              # two who wait one after the other; a statue across the cut
        head = self.still(96); head[20:40] = np.nan; self.assertEqual(tc.talking_still([('1', 1, 96)], {'head': head}, [(5, 60, 'x')]), [(16, 5, 'x'), (20, 41, 'x')])

    def test_no_limit_is_named_twice(self):
        """a second one of the same name would take the first one's place without a word"""
        with open(tc.__file__, encoding='utf-8') as fh: tree = ast.parse(fh.read())
        names = [n.id for x in tree.body if isinstance(x, ast.Assign) for t in x.targets for n in (t.elts if isinstance(t, ast.Tuple) else [t]) if isinstance(n, ast.Name)]; self.assertEqual([n for n in names if names.count(n) > 1], [])

    def test_a_body_that_slides(self):
        self.assertEqual([(a, b, round(d, 3)) for a, b, d in m.slides({f: 0.01 if 10 <= f < 16 else 0.0002 for f in range(2, 40)})], [(10, 15, 0.06)]); self.assertAlmostEqual(m.slides({f: 0.002 for f in range(2, 42)})[0][2], 0.08)      # slowly, all the way

    def test_a_mouth_that_is_not_its_cues(self):
        """named as the tools' fault: a redo would repeat it"""
        face = dict(mouth='texture', shapes={c: c.lower() for c in 'ABCDEFGHX'}, moods=dict(sad=dict(mouth='sad', open='sad-open', eyes='open'))); cues = dict(lines=[dict(id='V01', sound=[0.0, 1.0], method='rhubarb')], cues=[dict(start=0.0, end=0.5, value='D'), dict(start=0.5, end=1.0, value='A')])
        right = faces.play(face, cues, 24, 24, 2)[1]; self.assertEqual((right[0], right[-1]), ('d', 'a'))
        def ask(shown, J={}, **more):
            missing = []
            with mock.patch('model.load', lambda p: dict(face=face)), mock.patch('model.version_file', lambda *a: 'x'), mock.patch('style.load', lambda *a, **k: dict(face=dict(min_hold_frames=2))), mock.patch.object(faces, 'spoken', lambda B, F: ({'ANNA': cues}, set())):
                return tc.mouth_numbers('/film', 'S1', '/film/generations/S1', dict(lines=[dict(who='ANNA', t=[0, 1])], beauty=dict(cast={'ANNA': dict(cid='C01', version=1)}, lipsync=dict(mode='visemes')), **more), J, {'ANNA': 1}, {'ANNA': dict(enumerate(shown, 1)) if isinstance(shown, list) else shown}, 24, 24, missing), missing
        (N,), _ = ask(right); self.assertTrue(N['ok']); late = right[:1] * 2 + right[:-2]; self.assertTrue(ask(late)[0][0]['ok'])
        (N,), _ = ask(['x'] * 24); self.assertEqual((N['ok'], N['fault'], N['value'], N['frames']), (False, None, 24, [[1, 24]])); self.assertIn('a fault of the tools', N['note'])
        there = {f: x for f, x in enumerate(right, 1) if not 5 <= f <= 14}; (N,), missing = ask(there); self.assertTrue(N['ok']); self.assertEqual(missing, ["ANNA's mouth against its cues in frames 5 to 14: hidden there"])     # the scene hides her for a while
        (N,), _ = ask({f: 'x' for f in there}); self.assertEqual((N['ok'], N['frames']), (False, [[1, 4], [15, 24]]))
        feels = [dict(who='ANNA', mood='sad', t=[0, 1], ease=[0, 0], much=[[0, 1]])]; sad = ['sad-open'] * 12 + ['a'] * 12       # what it feels is in the take's record
        self.assertEqual([ask(m, feels=f)[0][0]['ok'] for m, f in ((sad, feels), (right, feels), (sad, []))], [True, False, False])
        face = dict(mouth='shape_keys', shapes=dict(dict.fromkeys('ABCEFGHX', {}), D='aa'), moods=dict(sad=dict(brows={'brow': 1.0}, lids={'squint': 1.0}, mouth={'aa': 0.2}, talk={'aa': 0.5}, eyes='open'))); quiet = [{'aa': 1.0}] * 12 + [{'aa': 0.0}] * 12
        letters = [{'aa': 1.0}] * 12 + [{'aa': 0.5}] * 10 + [{'aa': 0.44}, {'aa': 0.4}]; felt = [dict(x, brow=1.0, squint=f % 2) for f, x in enumerate(letters)]
        self.assertEqual([ask(m, feels=f)[0][0]['ok'] for m, f in ((quiet, []), (quiet, feels), (letters, feels), (felt, []))], [True, False, False, False]); self.assertLessEqual(ask(felt, feels=feels)[0][0]['value'], 2)       # its keys, and the mood's over them: gone from the picture they are missed, and a blink's are not asked
        part = lambda **k: dict(dict(brows={}, lids={}, mouth={}, talk={}, eyes='open'), **k); face = dict(mouth='shape_keys', shapes=dict(dict.fromkeys('ABCEGHX', {}), D='aa', F='oo'), moods=dict(happy=part(brows={'up': 1.0}), laugh=part(brows={'high': 1.0})))
        cues = dict(cues, cues=[dict(start=0.0, end=0.5, value='D'), dict(start=0.5, end=1.0, value='X')], lines=[dict(cues['lines'][0], sound=[0.0, 0.5])]); wow = [dict(feels[0], mood='surprised')]; whole = faces.moods.whole(face); on = faces.play(whole, cues, 24, 24, 2, ['surprised'] * 24)[1]
        tracks = faces.key_tracks(whole, on, [{'surprised': 1.0}] * 24, cues, 24); mild = [{k: v[f] for k, v in tracks.items()} for f in range(24)]; self.assertEqual((mild[-1]['oo'], mild[-1]['up'], mild[-1]['high']), (1.0, 1.0, 1.0))
        self.assertEqual([ask(m, feels=f)[0][0]['ok'] for m, f in ((mild, wow), (mild, []))], [True, False])                  # a face from before there was a surprise, with the mild one it is given
        got, missing = ask(right, dict(cues_sha1={'gone.json': 'x'})); self.assertEqual(got, []); self.assertIn('gone.json was made again since', missing[0])       # another run's cues would call a right mouth wrong


@unittest.skipUnless(BLENDER, 'no Blender here')
class InBlender(unittest.TestCase):
    def test_every_case_of_the_built_scene(self):
        """each planted fault in its own shot, by its own number and no other; and none for a good pose"""
        scratch = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'scratch.nosync'); os.makedirs(scratch, exist_ok=True); d = tempfile.mkdtemp(prefix='take-check-', dir=scratch); self.addCleanup(shutil.rmtree, d, True)
        def put(rel, words):
            os.makedirs(os.path.dirname(os.path.join(d, rel)), exist_ok=True)
            with open(os.path.join(d, rel), 'w') as fh: fh.write(words)
        put('brief.md', '# The film\n\n- Aspect ratio: 9:16\n'); put('previz/film.json', '{"cast": {}}'); put('x.mp4', 'no clip'); at = lambda x: os.path.join(d, x)
        def run(script, *more, code=0):
            r = subprocess.run([BLENDER, '-b', '--python-exit-code', '1', '--disable-autoexec', '-P', script, '--', '--film', d, *more], env=dict(os.environ, PREVIZ_SLOT='1', PYTHONDONTWRITEBYTECODE='1'), capture_output=True, text=True); self.assertEqual(r.returncode, code, r.stdout[-2000:] + r.stderr[-2000:]); return r.stdout + r.stderr
        run(os.path.join(HERE, 'fixtures', 'take_check_scene.py'), '--save', at('x.blend'))
        with open(at('x.blend'), 'rb') as fh: before = fh.read()
        put('previz/film.json', '{"cast": {"ANNA": {"name": "Анна"}, "BEN": {"name": "Anna"}}}'); put('blender/cast.json', '{"cast": {"ANNA": {"cid": "C01", "version": 1}, "BEN": {"cid": "C02", "version": 1}}}')      # (one's tag is the other's name)
        with open(at('x.json')) as fh: T = json.load(fh)
        put('x.json', json.dumps(dict(T, lines=[dict(who='АННА', text='Not me.', t=[0.0, 0.9]), dict(who='ANNA', character='C02', text='Then who?', t=[2.0, 2.9])])))
        run(os.path.join(HERE, 'take_check.py'), '--id', 'S1', '--blend', at('x.blend'), '--clip', at('x.mp4'), '--out', at('x-numbers.json'))
        with open(at('x-numbers.json')) as fh: A = json.load(fh)
        with open(at('x.blend'), 'rb') as fh: self.assertEqual(before, fh.read())                                   # the scene file is as it was
        for i, (case, want) in enumerate(CASES):
            shot = range(24 * i + 1, 24 * i + 25); got = {n['name'] for n in A['numbers'] if n['name'] != 'nobody_moves' for a, b in n['frames'] if a in shot or b in shot}
            with self.subTest(case): self.assertEqual(got, set(want))
        self.assertEqual({(n['who'], n['note'][13:-1]) for n in A['numbers'] if n['name'] in ('looks', 'talks_still')}, {('ANNA', 'Not me.'), ('BEN', 'Then who?')})
        self.assertEqual((A['unseen'], A['not_measured']), (['hand-through-body'], [*('ANNA\'s left hand over the face from frame %d to %d: it belongs there (facepalm)' % (24 * i + 1, 24 * i + 24) for i, (case, _) in enumerate(CASES) if 'her brow' in case),
                                                                                       'the mouths against their cues: the scene has 2 lines and no dialogue track: run tools/blender/dialogue.py --id S1, then lipsync.py', 'the light on the faces: the clip can\'t be read']))              # the hand behind BEN
        put('generations/S1/takes/take1/S1-take1-run.json', json.dumps(dict(beauty='x.mp4', blend_sha1='of the file as it was')))
        self.assertIn('x.blend was changed since the take was rendered from it', run(os.path.join(HERE, 'take_check.py'), '--id', 'S1', '--take', '1', code=1))


if __name__ == '__main__': unittest.main()
