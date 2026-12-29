"""Offline tests of a movement played on a body, kit/movements.py's plain half: a track goes through its moments and never past them;
on the mannequin and the two test bakers (fixtures/talking/: a big round head on short arms, a cube one) the shipped movements begin and
end where the person was, never jump, keep their hands out of the head and the body, and are the same on the other side; a cube arm stays
straight; a loop fills the time; a smaller one goes less far; a part is let go of; what play() can't do yet is named.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/previz/test_movements.py [-v]
Where there is a Blender, scenes with a grey figure too: what one was built from, and what is written in the wrong order. Over a talk, a walk and a seat on real meshes it is measured by tools/blender/take_check.py."""
import json, math, os, shutil, subprocess, sys, tempfile, unittest
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from kit import body, movements as V, talk as K
from test_talk import BODIES
FPS = 24
BLENDER = next((p for p in (os.environ.get('BLENDER_BIN'), '/Applications/Blender.app/Contents/MacOS/Blender', shutil.which('blender')) if p and os.path.isfile(p)), None)
FILES = V.files(); SHIPPED = {n: FILES.read(os.path.join(FILES.SHIPPED, n, n + '.json'))[0] for n in sorted(os.listdir(FILES.SHIPPED))}
PLAYS = {n: d for n, d in SHIPPED.items() if not V.missing(d) and not any((m.get(h) or {}).get('on') for m in d['moments'] for h in ('hand', 'other'))}      # (those that touch the body: test_a_hand_gets_to_its_place_on_the_body, and movement_check.py on real ones)


def rest(P):
    x = {'L': 1, 'R': -1}; at = {s: (body.hand(P, 'side', k, body.HANDS['side'](k)[0]), body.elbow(P, 'side', k, body.HANDS['side'](k)[1])) for s, k in x.items()}
    return lambda s, t: at[s]


def hands(P, S, s, t0, t1):
    """each frame's (tip, pole, wrist, its turn, w) of hand s"""
    moved = {}; under = rest(P); return [V.hand(S, s, t0 + i / FPS, under, moved) for i in range(round((t1 - t0) * FPS) + 1)]


class Tracks(unittest.TestCase):
    def test_through_its_values_and_never_past_them(self):
        ts, vs = [0.0, 0.3, 0.5, 1.0, 1.4], [0.0, 1.0, 1.2, 0.2, 0.2]; ms = V.slopes(ts, vs); at = lambda t: V.through(ts, vs, ms, t)
        for t, v in zip(ts, vs): self.assertAlmostEqual(at(t), v)
        self.assertGreater(ms[1], 0, 'it does not stop at each moment on its way'); self.assertEqual((ms[0], ms[2], ms[-1]), (0, 0, 0))
        way = [at(i / 100) for i in range(-10, 160)]; self.assertLessEqual(max(way), 1.2 + 1e-9); self.assertGreaterEqual(min(way), -1e-9)
        self.assertTrue(all(abs(at(t - 1e-6) - at(t + 1e-6)) < 1e-4 for t in ts))

    def test_let_go_of_and_taken_up_again(self):
        d = dict(SHIPPED['wave'], loop=None, length=3.0, moments=[{'t': 0.5, 'hand': {'at': [0.3, 0.2, 0.4]}}, {'t': 1.0, 'hand': None}, {'t': 2.0, 'hand': {'at': [0.3, 0.4, 0.0]}}]); d.update({'in': 0.3, 'out': 0.4})
        S = V.plan(body.MANNEQUIN, d, 'L', 10.0); on = lambda t: max(w for w, _ in V.part_at(S['parts']['L'], 10 + t))
        self.assertEqual([round(on(t), 3) for t in (0.0, 0.2, 0.5, 1.0, 1.4, 1.7, 2.0, 2.6, 3.0)], [0, 0, 1, 1, 0, 0, 1, 1, 0])


class Played(unittest.TestCase):
    def each(self):
        for n, d in PLAYS.items():
            for b, P in BODIES.items():
                for s in 'LR': yield n, d, b, P, s

    def test_begins_and_ends_where_the_person_was_and_never_jumps(self):
        for n, d, b, P, s in self.each():
            for size, speed in ((1.0, 1.0), (0.7, 1.0), (1.3, 1.0)):
                S = V.plan(P, d, s, 2.0, size, speed); X = hands(P, S, s, 2.0, S['t1']); home = rest(P)(s, 0); tips = [home[0]] * 2 + [x[0] for x in X] + [home[0]] * 2
                self.assertEqual((X[0][:2], X[-1][4] < 1e-3), (home, True)); self.assertLess(max(math.dist(a, [2 * v - u for u, v in zip(c, q)]) for c, q, a in zip(tips, tips[1:], tips[2:])), 0.055, (n, b, s, size))

    def test_the_hand_is_out_of_the_head_and_the_body(self):
        for n, d, b, P, s in self.each():
            torso, _, head = K.regions(P); r = 0.6 * K.thick(P, 'hand')
            for size in (0.7, 1.0, 1.3):
                for shift in (V.AS_IS, (0.24, 0.16, 1.0)):
                    S = V.plan(P, d, s, 0.0, size); under = rest(P); moved = {}
                    for i in range(int(S['t1'] * FPS)):
                        tip, pole, wrist, _, w = V.hand(S, s, i / FPS, under, moved, shift)
                        if w > 0.8:
                            for q in (tip, K.arm(P, s, tip, pole, wrist)[1]):
                                for R in (torso, head): self.assertLess(math.hypot(*K.push(R, q, r, R is torso)), 0.02, (n, b, s, size, i / FPS))

    def test_a_place_moved_for_the_shot_stays_in_reach(self):
        """a hand held low, moved lower still: it neither leaves the arm's reach nor flickers"""
        P = body.MANNEQUIN; hold = {'at': [0.28, 0.12, -0.88]}; d = dict(SHIPPED['wave'], loop=None, moments=[{'t': t, 'hand': hold} for t in (0.6, 1.1, 1.6)]); S = V.plan(P, d, 'R', 0.0)
        at = [V.way(S, 'R', i / 97, rest(P)('R', 0), (0.0, 0.16, 1.0))[0] for i in range(65, 150)]; self.assertLess(max(math.dist(a, b) for a, b in zip(at, at[1:])), 1e-6); self.assertLess(math.dist(at[0], body.shoulder(P, 'R')), 0.98 * P['arm'])

    def test_the_hand_goes_round_a_head_that_leans_to_it(self):
        """talk() tilts a head by up to 15 degrees: a hand beside it gives way"""
        a = math.radians(-15); R = ((math.cos(a), 0.0, math.sin(a)), (0.0, 1.0, 0.0), (-math.sin(a), 0.0, math.cos(a)))      # to its right
        for n, d in PLAYS.items():
            for b, P in BODIES.items():
                S = V.plan(P, d, 'R', 0.0); head = K.regions(P)[2]; r = 0.9 * K.thick(P, 'hand'); under = rest(P); moved = {}; deep = 0.0
                for i in range(int(S['t1'] * FPS)):
                    tip, pole, wrist, _, w = V.hand(S, 'R', i / FPS, under, moved, (0.24, 0.0, 1.0), lambda t: R)
                    if w > 0.8: deep = max(deep, *(math.hypot(*K.push(head, V.on_head(P, R, q, True), r)) for q in (tip, K.arm(P, 'R', tip, pole, wrist)[1])))
                self.assertLess(deep, 0.035, (n, b))
        self.assertLess(math.dist(V.on_head(P, R, V.on_head(P, R, (0.2, 0.1, 1.6)), True), (0.2, 0.1, 1.6)), 1e-9)

    def test_the_other_side_is_its_mirror(self):
        for n, d in PLAYS.items():
            P = body.MANNEQUIN; L, R = (hands(P, V.plan(P, d, s, 0.0), s, 0.0, 1.5) for s in 'LR')
            for a, b in zip(L, R): self.assertLess(math.dist(a[0], (-b[0][0], *b[0][1:])), 1e-6)
            d = dict(d, moments=[dict(m, spine=dict(lean=5, turn=9, tilt=4), head=dict(nod=5, turn=9, tilt=4)) for m in d['moments']])
            for part in ('head', 'spine'): A, B = (V.angles(V.plan(P, d, s, 0.0), part, 0.9) for s in 'LR'); self.assertEqual((A[0], A[1], A[2]), (B[0], -B[1], -B[2]), part); self.assertGreater(A[1], 5, 'toward the hand')

    def test_a_cube_arm_stays_straight(self):
        P = BODIES['blocky']; far = lambda x: math.dist(x[0], body.shoulder(P, 'R')) / P['arm']
        for d in PLAYS.values():
            X = hands(P, V.plan(P, d, 'R', 0.0), 'R', 0.0, 2.0); self.assertTrue(all(far(x) > 0.97 for x in X)); self.assertEqual({x[2:4] for x in X}, {(0.0, 0.0)}, 'its hand is neither bent nor turned on it')

    def test_a_palm_faces_where_it_is_told(self):
        """an arm hanging with its elbow back has its palm inward: a quarter turn, one way or the other, and it faces forward or back"""
        P = body.MANNEQUIN
        for s, x in (('L', 1), ('R', -1)):
            tip, pole = (x * 0.19, 0.0, 0.7), (x * 0.19, 0.6, 1.1); turn = lambda *way: V.facing(P, s, tip, pole, 0.0, way)
            self.assertAlmostEqual(turn(-x, 0, 0), 0, delta=8); self.assertAlmostEqual(turn(0, -1, 0), -x * V.PALM, delta=8); self.assertAlmostEqual(turn(0, 1, 0), x * V.PALM, delta=8); self.assertEqual(turn(0, 0, 0), 0)

    def test_a_wave_goes_from_side_to_side_and_a_small_one_less(self):
        for b, P in BODIES.items():
            way = lambda size, speed=1.0: (lambda S: [x[0][0] for x in hands(P, S, 'R', 0.0, S['t1']) if x[4] > 0.95])(V.plan(P, SHIPPED['wave'], 'R', 0.0, size, speed)); X, small = way(1.0), way(0.6)
            turns = sum((b_ - a) * (c - b_) < 0 for a, b_, c in zip(X, X[1:], X[2:])); self.assertGreaterEqual(turns, 3, b); self.assertGreater(max(X) - min(X), 0.18 * P['arm'], b); self.assertLess(max(small) - min(small), max(X) - min(X), b)

    def test_a_loop_fills_the_time(self):
        for until in (3.0, 6.0, 9.7):
            S = V.plan(body.MANNEQUIN, SHIPPED['wave'], 'R', 1.0, until=until); self.assertLess(abs(S['t1'] - until), 0.26)
        self.assertEqual(V.plan(body.MANNEQUIN, SHIPPED['wave'], 'R', 1.0, until=1.1)['t1'], V.plan(body.MANNEQUIN, SHIPPED['wave'], 'R', 1.0)['t1'], 'never less than once')

    def test_a_hand_gets_to_its_place_on_the_body(self):
        """the point of it that touches is on the place, the head as the moment has it; and it is recorded for how long"""
        for b, P in BODIES.items():
            head = dict(nod=22, turn=0, tilt=0, own=True) if b == 'mannequin' else dict(nod=36, turn=28, tilt=12, own=True)
            for on, s in ((o, s) for o in ('brow', 'mouth', 'cheek', 'chest', 'belly', 'side', 'hip') for s in 'RL'):
                hold = {'on': on, 'elbow': [0.6, 0.2, -0.9]}; d = dict(SHIPPED['wave'], loop=None, moments=[{'t': 0.6, 'hand': hold, 'head': head}, {'t': 1.6, 'hand': hold, 'head': head}])
                if V.short_of(P, s, d['moments'])[0] > 1e-3: self.assertNotEqual(b, 'mannequin'); continue                     # (short arms: play() says so)
                S = V.plan(P, d, s, 5.0); R = V._turned(s, head); under = rest(P); tip, pole, wrist, _, w = V.hand(S, s, 6.1, under, {}, V.AS_IS, lambda t: R); wr = K.arm(P, s, tip, pole, wrist)[1]
                p, out = V.place(P, s, on); p = tuple(u + v * V.deep(P) for u, v in zip(p, out)); p = V.on_head(P, R, p) if on in V.FACE else p
                self.assertEqual(w, 1); self.assertLess(math.dist(K._mix(wr, tip, 0.5), p), V.NEAR, (b, on, s)); self.assertEqual(S['touches'], [dict(hand=s, on=on, t=[5.6, 6.6], **{'with': 'palm'})])

    def test_where_the_places_are(self):
        """on the hand's own side of the body, each at its height"""
        for b, P in BODIES.items():
            torso, _, head = K.regions(P); eye = body.bones(P)['head'][0][2] + P['eyes'][0]
            for s, x in (('L', 1), ('R', -1)):
                at = {on: V.place(P, s, on)[0] for on in (*V.FACE, *V.TORSO, 'hip')}; self.assertTrue(all((p[0] - (head if on in V.FACE else torso)['c'][0]) * x > 0 for on, p in at.items()), (b, s, at))
                self.assertGreater(at['brow'][2], eye); self.assertGreater(eye, at['cheek'][2]); self.assertGreater(at['cheek'][2], at['mouth'][2]); self.assertGreater(at['chest'][2], at['belly'][2]); self.assertGreater(P['shoulder_h'], at['chest'][2])
                self.assertAlmostEqual(abs(at['hip'][0]), torso['half'][0]); self.assertEqual(V.place(P, s, 'hip')[1], (x, 0.0, 0.0), 'a hip is at the side'); self.assertTrue(all(V.place(P, s, on)[1][1] < 0 for on in at if on != 'hip'), 'the others in front')

    def test_the_short_way_is_for_arms_that_are_too_short(self):
        d = SHIPPED['facepalm']; hold = {'on': 'brow', 'elbow': [0.6, 0.2, -0.9]}
        for b, P in BODIES.items():
            for s in 'LR':
                got, far, _ = V.suited(P, s, d); self.assertIs(got['moments'], d['moments'] if b == 'mannequin' else d['short'], (b, s)); self.assertLess(far, V.NEAR); self.assertIs(V.plan(P, got, s, 0.0)['short'], b != 'mannequin')
        got, far, on = V.suited(BODIES['cute'], 'R', dict(d, short=None, moments=[{'t': 0.6, 'hand': hold}, {'t': 1.0, 'hand': {'on': 'cheek'}}])); self.assertEqual(on, 'brow', 'the one it misses most'); self.assertGreater(far, 0.1)

    def test_a_long_head_has_moments_of_its_own(self):
        """a snout: its brow is before its eyes, not on its top, and a facepalm bows it only a little"""
        d = SHIPPED['facepalm']; P = BODIES['cute']; E = P['extents']; long = dict(P, eyes=(P['eyes'][0], 0.85), extents=dict(E, head=dict(E['head'], front=0.9))); self.assertEqual((K.long_head(P), K.long_head(long)), (False, True))
        self.assertIs(V.suited(long, 'R', d)[0]['moments'], d['long']); self.assertIsNot(V.suited(P, 'R', d)[0]['moments'], d['long']); self.assertIs(V.suited(long, 'R', dict(d, long=None))[0]['moments'], d['short'])
        self.assertAlmostEqual(V.place(long, 'R', 'brow')[0][2], body.bones(P)['head'][0][2] + P['eyes'][0]); self.assertLessEqual(max(m['head'].get('nod', 0) for m in d['long'] if 'head' in m), 16)

    def test_a_hand_that_cannot_get_there_stays_out_of_the_body(self):
        """a place it doesn't reach is no reason to be let into the head"""
        hold = {'on': 'brow', 'elbow': [0.6, 0.2, -0.9]}; d = dict(SHIPPED['wave'], loop=None, moments=[{'t': 0.6, 'hand': hold}, {'t': 1.6, 'hand': hold}])
        for b in ('cute', 'blocky'):
            P = BODIES[b]; S = V.plan(P, d, 'R', 0.0); self.assertFalse(S['reaches']); under = rest(P); moved = {}; torso, _, head = K.regions(P); r = 0.6 * K.thick(P, 'hand')
            for i in range(int(S['t1'] * FPS)):
                tip, pole, wrist, _, w = V.hand(S, 'R', i / FPS, under, moved)
                if w > 0.8:
                    for q in (tip, K.arm(P, 'R', tip, pole, wrist)[1]):
                        for R in (torso, head): self.assertLess(math.hypot(*K.push(R, q, r, R is torso)), 0.02, (b, i / FPS))

    def test_a_facepalm_comes_from_the_front(self):
        """the adult plays it as written, short arms the short way; no hand on its way through the head"""
        d = SHIPPED['facepalm']
        for b, P in BODIES.items():
            S = V.plan(P, V.suited(P, 'R', d)[0], 'R', 0.0); under = rest(P); moved = {}; R = lambda t: V._turned('R', dict(zip(('nod', 'turn', 'tilt'), (lambda a: (a[0], -a[1], a[2]))(V.angles(S, 'head', t)))))
            head = K.regions(P)[2]; r = 0.5 * K.thick(P, 'hand')
            for i in range(int(S['t1'] * FPS)):
                tip, pole, wrist, _, w = V.hand(S, 'R', i / FPS, under, moved, V.AS_IS, R)
                if 0.2 < w < 0.9: self.assertLess(math.hypot(*K.push(head, V.on_head(P, R(i / FPS), tip, True), r)), 0.03, (b, i / FPS))
            def before(t, lift, was=V.LIFT):
                """how far before the head the hand is then, laid on with this much of a lift"""
                V.LIFT = lift
                try: return -V.on_head(P, R(t), V.way(S, 'R', t, under('R', t), V.AS_IS, R)[0], True)[1]
                finally: V.LIFT = was
            t = S['t0'] + 0.45                                    # (well on its way in)
            self.assertGreater(before(t, V.LIFT) - before(t, 0.0), 0.2 * V.LIFT * P['arm'], (b, 'it comes from before the face')); self.assertAlmostEqual(before(1.2, V.LIFT), before(1.2, 0.0), msg='and lies where it is to lie')

    def test_what_arms_can_reach(self):
        """an adult's hand gets to its brow; a big head on short arms has to come to the hand"""
        at = lambda b, **head: V.short_of(BODIES[b], 'R', [{'t': 0, 'hand': {'on': 'brow', 'elbow': [0.6, 0.2, -0.9]}, 'head': head}])[0]
        self.assertLess(at('mannequin'), 1e-3)
        for b in ('cute', 'blocky'): self.assertGreater(at(b), 0.1); self.assertGreater(at(b, nod=36), 0.05); self.assertLess(at(b, nod=36, turn=34, tilt=12), V.NEAR, b)

    def test_a_touch_is_where_it_is_whatever_the_size(self):
        hold = {'on': 'mouth'}; d = dict(SHIPPED['wave'], loop=None, moments=[{'t': 0.6, 'hand': hold}, {'t': 1.2, 'hand': {'at': [0.4, 0.4, 0.2]}}]); P = body.MANNEQUIN
        (a, b), (c, e) = (V.plan(P, d, 'R', 0.0, size)['parts']['R'][0][1][0][0] for size in (1.0, 0.6)); self.assertEqual(a, c); self.assertNotEqual(b, e)

    def test_what_it_cannot_do_yet_is_named(self):
        sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'blender'))
        from test_movement import LATER
        self.assertEqual({n: V.missing(d) for n, d in LATER.items()}, {'facepalm': None, 'drink': 'a prop in the hand', 'high-five': 'a partner'} | dict.fromkeys(('jump', 'dance'), "the legs (part='upper' plays its upper half)"))
        self.assertIsNone(V.missing(LATER['jump'], upper=True)); self.assertEqual(V.missing(dict(LATER['jump'], body='whole'), upper=True), 'the legs'); w = SHIPPED['wave']
        for more, words in ((dict(needs=['chair']), 'a chair'), (dict(moments=[{'t': 1, 'hand': {'on': 'other hand'}}]), 'a hand on something else'), (dict(moments=[{'t': 1, 'hand': {'at': [0.3, 0.2, 0.4], 'tip': 20}}]), 'a prop'), (dict(moments=[{'t': 1, 'hand': {'at': [0.3, 0.2, 0.4], 'with': 'prop'}}]), 'a prop')): self.assertIn(words, V.missing(dict(w, **more)))


SCENE = """import os, sys; sys.path.insert(0, os.environ['KIT']); from kit import *
setup('S1', 4.0); b = figure('BAKER'); stand(b, 0.0, loc=(0, 0), facing=270); SHOT; LINES = [dict(who='BAKER', text='Hello there, everybody.', t=[0.4, 2.2])]
"""


@unittest.skipUnless(BLENDER, 'no Blender here')
class InBlender(unittest.TestCase):
    """the half that keys a scene: a grey figure in a film of its own"""
    def setUp(self):
        scratch = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'scratch.nosync'); os.makedirs(scratch, exist_ok=True); self.film = tempfile.mkdtemp(prefix='moves-', dir=scratch); self.addCleanup(shutil.rmtree, self.film, True)
        os.makedirs(os.path.join(self.film, 'previz')); self.put(json.dumps(dict(cast={'BAKER': {'height': 1.7}})), 'film.json'); FILES.use(self.film, 'wave')

    def put(self, words, name):
        with open(os.path.join(self.film, 'previz', name), 'w') as fh: fh.write(words)

    def scene(self, *lines, shot="close_up(b, 'medium', 0.0, 4.0, id='1')"):
        """(whether it was built, what it said, its facts)"""
        self.put(SCENE.replace('SHOT', shot) + '\n'.join(lines) + '\nrun()\n', 'S1.py')
        r = subprocess.run([BLENDER, '-b', '--python-exit-code', '1', '--disable-autoexec', '-P', os.path.join(self.film, 'previz', 'S1.py'), '--', '--film', self.film, '--facts'],
                           env=dict(os.environ, KIT=HERE, PREVIZ_SLOT='1', PYTHONDONTWRITEBYTECODE='1'), stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=300); facts = None
        if r.returncode == 0:
            with open(os.path.join(self.film, 'previz', 'S1', 'S1-facts.json')) as fh: facts = json.load(fh)
        return r.returncode == 0, r.stdout + r.stderr, facts

    def test_a_shot_of_ones_own_that_moves(self):
        """too near for the wave: a WARN says how much farther holds it, and the scene goes on (a move's place is written as three numbers)"""
        ok, said, _ = self.scene("play(b, 0.5, 'wave')", shot="shot('1', 0.0, 4.0, 40, (0, -1.3, 1.5), (0, 0, 1.45), in_frame=['BAKER'], move=dict(pos=(0, -1.2, 1.5)))"); self.assertTrue(ok, said[-900:]); self.assertRegex(said, r'as BAKER plays wave, .* times as far holds it')

    def test_the_movement_is_what_the_scene_was_built_from(self):
        """so take.py asks for a new previz once it changes"""
        ok, said, facts = self.scene("play(b, 0.5, 'wave')"); self.assertTrue(ok, said[-900:]); self.assertIn('plays wave 0.50-2.70 s', said); self.assertIn('app:wave@v1', said)
        self.assertIn('wave.json', [os.path.basename(p) for p in facts['built_from']])

    def test_the_face_goes_along_and_a_full_hand_stays_out(self):
        FILES.use(self.film, 'anger'); ok, said, _ = self.scene("e = play(b, 0.5, 'anger', side='R')", "import json, bpy; f = json.loads(bpy.context.scene['feels'])[0]; print('FELT', f['who'], f['mood'], f['t'] == [0.5, e], f['much'])",
                                                                "from kit import movements as V; print('HANDS', V.PLAYED['BAKER'][0]['hands'])", "attach(prop_cyl('jar', 0.05, 0.1), b, 'hand.L', 0.0)", "print('LEFT', V._holding(b[0], 'L', 1)); V._reset(); play(b, 0.5, 'anger', side='R'); print('FULL', V.PLAYED['BAKER'][0]['hands'])")
        self.assertTrue(ok, said[-900:]); self.assertIn('FELT BAKER angry True [[0.5, 1.0]]', said); self.assertIn("HANDS ['L', 'R']", said); self.assertIn("FULL ['R']", said)

    def test_a_touch_is_in_the_take_and_one_too_far_is_said(self):
        far = dict(SHIPPED['wave'], name='far', loop=None, moments=[{'t': 0.6, 'hand': {'on': 'chest'}}, {'t': 1.6, 'hand': {'on': 'hip', 'off': [1.0, 0, 0]}}]); os.makedirs(os.path.join(self.film, 'previz', 'movements'), exist_ok=True)
        self.put(json.dumps(far), 'movements/far.json'); FILES.use(self.film, 'facepalm'); ok, said, _ = self.scene("play(b, 0.2, 'facepalm', side='L')", "import bpy; print('TOUCHES', bpy.context.scene['movements'])", "from kit import movements as V; V._reset(); play(b, 0.5, 'far', side='R')")
        self.assertTrue(ok, said[-900:]); p = json.loads(next(l for l in said.splitlines() if l.startswith('TOUCHES')).split(' ', 1)[1])[0]; [h] = p['touches']; self.assertEqual((p['short'], h['hand'], h['on']), (False, 'L', 'brow'))
        for t, at in zip(h['t'], (0.75, 2.35)): self.assertAlmostEqual(t, 0.2 + at / p['speed'], delta=0.01)
        self.assertRegex(said, r'WARN far does not suit BAKER: its arm is \d+ cm too short for its hip'); self.assertNotIn('facepalm does not suit', said)

    def test_a_hand_lands_on_the_models_own_skin(self):
        """a model with a deep square body and head, 1.70 m: the places are on its boxes, not on the kit's rounded ones, and nothing of its file stays in the scene"""
        v = os.path.join(self.film, 'cast', 'C01-box', 'model', 'v1'); os.makedirs(v); os.makedirs(os.path.join(self.film, 'blender')); blend = os.path.join(v, 'C01-model-v1.blend')
        ok, said, _ = self.scene("import bpy", "me = bpy.data.meshes.new('boxes'); vs = [(x * a, y * b, z + k * c) for a, b, z, c in ((0.12, 0.2, 1.6, 0.13), (0.2, 0.25, 1.1, 0.3)) for x in (-1, 1) for y in (-1, 1) for k in (-1, 1)]",
                                 "me.from_pydata(vs, [], [[q + 8 * i for q in f] for i in (0, 1) for f in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))]); o = bpy.data.objects.new('boxes', me)",
                                 "for i, n in enumerate(('head', 'spine')): o.vertex_groups.new(name=n).add(range(8 * i, 8 * i + 8), 1.0, 'REPLACE')", "bpy.data.libraries.write(%r, {o})" % blend); self.assertTrue(ok, said[-900:])
        with open(os.path.join(v, 'model.json'), 'w') as fh: json.dump(dict(id='C01', name='Box', kind='character', version=1, made='2026-12-26', height=1.7, style=dict(id='cute', version=1), provenance=dict(kind='built', by='alma'), rig=dict(kind='auto_weights', skinning='lbs'), proportions=body.mannequin_record()), fh)
        with open(os.path.join(self.film, 'blender', 'cast.json'), 'w') as fh: json.dump(dict(cast=dict(BAKER=dict(cid='C01', version=1))), fh)
        self.put(json.dumps(dict(SHIPPED['wave'], name='pats', loop=None, moments=[{'t': 0.6, 'hand': {'on': 'brow'}, 'other': {'on': 'belly'}}, {'t': 1.0, 'hand': {'on': 'hip'}}])), 'movements/pats.json')
        ok, said, _ = self.scene("import bpy; n = len(bpy.data.objects); play(b, 0.5, 'pats', side='L'); print('LEFT', len(bpy.data.objects) - n, 'skin' in bpy.data.scenes, 'boxes' in bpy.data.meshes)", "print('TOUCHES', bpy.context.scene['movements'])"); self.assertTrue(ok, said[-900:])
        self.assertIn('LEFT 0 False False', said); at = {t['on']: t['place'] for t in json.loads(next(l for l in said.splitlines() if l.startswith('TOUCHES')).split(' ', 1)[1])[0]['touches']}
        self.assertAlmostEqual(at['brow'][1], -0.2, places=3); self.assertAlmostEqual(at['belly'][1], -0.25, places=3); self.assertLess(at['belly'][0], 0); self.assertAlmostEqual(at['hip'][0], 0.2, places=3)

    def test_what_is_written_in_the_wrong_order_or_place(self):
        for lines, words, stops in ((("play(b, 0.5, 'wave')", 'talk(b, LINES)'), 'swap them', True), (("play(b, 9.0, 'wave')",), 'outside the scene', True), (("play(b, 1.0, 'wave', size='big')",), 'size is a number', True),
                                    (("e = play(b, 0.5, 'wave')", "hands(b, e, 'hips')"), 'the pose shows for one frame', False), (("play(b, 2.5, 'wave')",), 'after the scene', False), (("talk(b, LINES)", "play(b, 0.5, 'wave')"), 'plays wave', False)):
            ok, said, _ = self.scene(*lines); self.assertEqual((ok, words in said), (not stops, True), (lines, said[-900:]))

    def test_the_hand_in_the_picture(self):
        """a wave fits in a shot wide enough; a WARN says when a narrow one cuts it, and what holds it"""
        said = lambda shot: self.scene("play(b, 0.5, 'wave', side='R')", shot=shot)[1]; wide = "shot('1', 0.0, 4.0, 60, (0.0, -4.0, 1.2), (0, 0, 1.2), in_frame=['BAKER'])"
        self.assertNotIn('WARN shot', said(wide)); self.assertRegex(said("close_up(b, 'close-up', 0.0, 4.0, id='1')"), 'WARN shot 1: .* is cut by the frame .* holds it')

    def test_the_head_in_the_picture(self):
        """a movement that takes the head past the edge says by how much, and how far off holds it; a head the shot cuts anyway is the shot's"""
        bow = dict(SHIPPED['wave'], name='bow', loop=None, moments=[{'t': 0.6, 'spine': {'tilt': 35}, 'head': {'tilt': 10}}, {'t': 1.4, 'spine': {'tilt': 35}}]); self.put(json.dumps(bow), 'movements/bow.json')
        said = lambda how, name: self.scene("play(b, 0.5, '%s')" % name, shot="shot('1', 0.0, 4.0, 50, (%s, 1.5), (%s, 1.5), in_frame=['BAKER'])" % how)[1]
        self.assertRegex(said(('0.0, -1.1', '0, 0'), 'bow'), r'WARN shot 1: .* its head leaves the picture, by \d+ % of its width at .*: a shot\(\) from \d\.\d times as far holds it')
        self.assertNotIn('its head leaves', said(('0.0, -4.5', '0, 0'), 'bow')); still = dict(bow, name='still', moments=[{'t': 0.6, 'spine': {'lean': 0}}, {'t': 1.4, 'spine': {'lean': 0}}]); self.put(json.dumps(still), 'movements/still.json'); self.assertNotIn('its head leaves', said(('0.2, -1.1', '0.2, 0'), 'still'))

    def test_two_at_once_that_need_the_head(self):
        for n in ('cry', 'facepalm'): FILES.use(self.film, n)
        words = 'facepalm moves the head while the right hand of cry is on its cheek'; b = "play(b, 0.0, 'cry', side='R')"; bare = "import json; from kit import movements as V; p = os.path.join(V.files().film_file(arg('--film'), 'cry')); d = json.load(open(p)); [m.pop('other', 0) for m in d['moments']]; json.dump(d, open(p, 'w'))"
        self.assertIn(words, self.scene(bare, b, "play(b, 2.2, 'facepalm', side='L')")[1])


if __name__ == '__main__':
    unittest.main()
