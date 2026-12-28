"""Offline tests of a figure's proportions, kit/body.py: the mannequin keeps today's numbers exactly (its fields, its bones,
map() and hand() giving back what they were given); the fits of the spike's three landmark records
(fixtures/proportions/) give the measured hip, leg and arm, connected chains and arms hanging as the kit's, and fit= names
what wrote the record (body.from_landmarks v1 by default); the fit of the mannequin's own bones lands within 2 % of each
literal; metres and body units round-trip; map() keeps its anchors, its order and the hands inside their reach; and the
helpers' sums (sit, walk, the walk's toe pitch, reach); the lap on the thighs' top (in reach, slid back toward the hip,
out of reach), and the extents file (thigh_top from it, the grey radii without it, its check, the box the grey parts fill).
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/previz/test_body.py [-v]
No Blender: body.py is plain Python."""
import json, math, os, sys, unittest
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from kit import body

FIXTURES = os.path.join(HERE, 'fixtures', 'proportions')
# the kit's numbers before proportions (figures.py at main 9f5ec6d), written out again: MANNEQUIN must keep them
BONES_THEN = {
 'hips': ((0, 0, 0.92), (0, 0, 1.04), None), 'spine': ((0, 0, 1.04), (0, 0, 1.36), 'hips'), 'neck': ((0, 0, 1.36), (0, 0, 1.47), 'spine'),
 'head': ((0, 0, 1.47), (0, 0, 1.70), 'neck'),
 'uarm.L': ((0.18, 0, 1.36), (0.21, 0.02, 1.08), 'spine'), 'farm.L': ((0.21, 0.02, 1.08), (0.23, -0.03, 0.84), 'uarm.L'), 'hand.L': ((0.23, -0.03, 0.84), (0.245, -0.06, 0.67), 'farm.L'),
 'uarm.R': ((-0.18, 0, 1.36), (-0.21, 0.02, 1.08), 'spine'), 'farm.R': ((-0.21, 0.02, 1.08), (-0.23, -0.03, 0.84), 'uarm.R'), 'hand.R': ((-0.23, -0.03, 0.84), (-0.245, -0.06, 0.67), 'farm.R'),
 'thigh.L': ((0.09, 0, 0.92), (0.09, -0.02, 0.5), 'hips'), 'shin.L': ((0.09, -0.02, 0.5), (0.09, 0.01, 0.09), 'thigh.L'), 'foot.L': ((0.09, 0.01, 0.09), (0.09, -0.14, 0.03), 'shin.L'),
 'thigh.R': ((-0.09, 0, 0.92), (-0.09, -0.02, 0.5), 'hips'), 'shin.R': ((-0.09, -0.02, 0.5), (-0.09, 0.01, 0.09), 'thigh.R'), 'foot.R': ((-0.09, 0.01, 0.09), (-0.09, -0.14, 0.03), 'shin.R')}
LITERALS = dict(leg=0.8315, hip_h=0.92, hip_x=0.09, hip_y=0.0, thigh_r=0.062, ankle_h=0.09, kneel_drop=0.44, lie_pelvis=0.95,
                head_c=(0.11, 0.0), eyes=(0.118, 0.085), top=(0.235, 0.0), chin=(0.005, 0.07), breadth=(0.21, 0.16), raised=0.3, mid=-0.62,
                foot_x=0.1, turn_z=0.15, wk=1.0, lk=1.0, dk=1.0)
SPIKE = {'blocky': (0.528, 0.426, 0.550), 'cute': (0.255, 0.153, 0.362)}     # hip, leg, arm at 1.70 m (the spike README's)
CHAINS = (('hips', 'spine'), ('neck', 'head'), ('uarm.L', 'farm.L'), ('farm.L', 'hand.L'), ('uarm.R', 'farm.R'), ('farm.R', 'hand.R'),
          ('thigh.L', 'shin.L'), ('shin.L', 'foot.L'), ('thigh.R', 'shin.R'), ('shin.R', 'foot.R'))


def fixtures(height=1.70):
    """every fixture figure's P: the three spike fits, the mannequin's record at 1.95 m (tall) and at 1.70 m"""
    out = {n[:-5]: body.from_record(body.load(os.path.join(FIXTURES, n), height)) for n in sorted(os.listdir(FIXTURES)) if n.endswith('.json')}
    out['tall-1.95'] = body.from_record(body.mannequin_record(1.95)); out['mannequin-record'] = body.from_record(body.mannequin_record())
    return out


def dist(a, b): return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))
def unit(a, b):
    d = [y - x for x, y in zip(a, b)]; n = math.sqrt(sum(v * v for v in d)); return [v / n for v in d]


class Mannequin(unittest.TestCase):
    def test_fields_are_todays_literals(self):
        M = body.MANNEQUIN
        self.assertTrue(M['mannequin'])
        for k, v in LITERALS.items():
            self.assertEqual(M[k], v, k)
            self.assertEqual(type(M[k]), type(v), k)

    def test_bones_are_todays(self):
        self.assertIs(body.bones(body.MANNEQUIN), body.BONES)
        self.assertEqual(body.BONES, BONES_THEN)
        self.assertEqual(list(body.BONES), list(BONES_THEN))

    def test_map_and_hand_give_back_their_point(self):
        p = (0.1, -0.6, 0.5)
        self.assertIs(body.map(body.MANNEQUIN, p), p)
        for pr, f in body.HANDS.items():
            tip, pole = f(1)
            self.assertIs(body.hand(body.MANNEQUIN, pr, 1, tip), tip)
            self.assertIs(body.elbow(body.MANNEQUIN, pr, 1, pole), pole)

    def test_sums_are_todays(self):
        M, s = body.MANNEQUIN, 1.84 / 1.70
        self.assertEqual(body.sit_root_z(M, 0.46, s), 0.46 - (0.92 - 0.062) * s)
        self.assertEqual(body.sit_feet(M, -1, 0.11, 0.42, 0.7), ((-1 * 0.11, -0.42, 0.7), False))
        self.assertEqual(body.sit_feet(M, 1, 0.11, 0.42, 9.0), ((0.11, -0.42, 9.0), False))       # the mannequin never hangs
        self.assertEqual(body.walk_defaults(M), (0.6, 0.1))
        steps = set()
        for h in (0.9, 1.2, 1.7, 1.95):        # the mannequin's record as a fitted figure: the same step at every height
            step, lift = body.walk_defaults(body.from_record(body.mannequin_record(h)))
            self.assertAlmostEqual(step, 0.6, delta=0.6 * 0.005, msg=h); self.assertAlmostEqual(lift, 0.1, delta=0.1 * 0.005, msg=h)
            steps.add(round(step, 4))                # (records keep 5 places)
        self.assertEqual(len(steps), 1, steps)


class Fits(unittest.TestCase):
    def test_spike_records(self):
        P = fixtures()
        for name, (hip, leg, arm) in SPIKE.items():
            self.assertAlmostEqual(P[name]['hip_h'], hip, delta=0.001, msg=name)
            self.assertAlmostEqual(P[name]['leg'], leg, delta=0.001, msg=name)
            self.assertAlmostEqual(P[name]['arm'], arm, delta=0.001, msg=name)
            L = json.load(open(os.path.join(FIXTURES, name + '.json')))['landmarks']    # from the raw landmarks, not from P
            want = (L['head'] + 0.118 / 0.23 * (L['H'] - L['head'])) * body.H / L['H']
            self.assertAlmostEqual(P[name]['head_base'] + P[name]['eyes'][0], want, delta=0.001, msg=name)

    def test_chains_connected_and_arms_hang_as_the_kits(self):
        for name, P in fixtures().items():
            B = body.bones(P)
            for a, b in CHAINS:
                self.assertLess(dist(B[a][1], B[b][0]), 1e-4, (name, a, b))
            for s in ('L', 'R'):
                for n in ('uarm.', 'farm.', 'hand.'):
                    got, want = unit(B[n + s][0], B[n + s][1]), unit(body.BONES[n + s][0], body.BONES[n + s][1])
                    self.assertLess(dist(got, want), 1e-3, (name, n + s))

    def test_mannequins_own_bones_within_2_percent(self):
        F, M = fixtures()['mannequin-record'], body.MANNEQUIN
        for k in ('hip_h', 'hip_x', 'knee_h', 'ankle_h', 'leg', 'shoulder_h', 'shoulder_x', 'neck_h', 'head_base', 'head_len', 'head_top',
                  'thigh_r', 'kneel_drop', 'lie_pelvis', 'raised', 'mid', 'foot_x', 'turn_z', 'half_width', 'half_depth', 'wk', 'lk', 'dk'):
            self.assertLessEqual(abs(F[k] - M[k]), 0.02 * abs(M[k]), k)
        for k in ('head_c', 'eyes', 'top', 'chin', 'breadth'):
            for a, b in zip(F[k], M[k]):
                self.assertLessEqual(abs(a - b), 0.02 * abs(b) + 1e-12, k)

    def test_fit_names_what_wrote_it(self):
        L = json.load(open(os.path.join(FIXTURES, 'blocky.json')))['landmarks']
        plain, rig = body.from_landmarks(L, 0.9), body.from_landmarks(L, 0.9, fit='rig A shoulder clearance v1')
        self.assertEqual(plain['fit'], 'body.from_landmarks v1')
        self.assertEqual(rig['fit'], 'rig A shoulder clearance v1')
        self.assertEqual(dict(rig, fit=None), dict(plain, fit=None))
        self.assertEqual(body.check(rig, 0.9), [])

    def test_records_pass_their_check(self):
        for n in sorted(os.listdir(FIXTURES)):
            for h in (0.9, 1.0, 1.7, 1.95):
                r = body.load(os.path.join(FIXTURES, n), h)
                self.assertEqual(body.check(r, h), [], (n, h))


class Units(unittest.TestCase):
    def test_round_trip(self):
        for n in sorted(os.listdir(FIXTURES)) + ['mannequin']:
            for h in (0.9, 1.0, 1.70, 1.95):
                r = body.load(n if n == 'mannequin' else os.path.join(FIXTURES, n), h); P = body.from_record(r, h)
                for b in body.BONES:
                    for i in (0, 1):
                        back = [v * h / body.H for v in P['bones'][b][i]]
                        self.assertLess(dist(back, r['bones'][b][i]), 1e-9, (n, h, b))
                self.assertAlmostEqual(P['head_top'] * h / body.H, r['head_top'], delta=1e-9)
                self.assertAlmostEqual(P['thigh_r'] * h / body.H, r['thigh_r'], delta=1e-9)

    def test_a_face_of_its_own_looks_straight_ahead(self):
        """eyes read off a character's own blink may lie under the middle of its head: straight ahead is level all the same. Every other body keeps its numbers"""
        up = lambda P: math.degrees(math.atan2(P['eyes'][0] - P['head_c'][0], P['eyes'][1])); r = body.mannequin_record(1.55); low = dict(r, eyes=[r['eyes'][0], r['eyes'][1], r['bones']['head'][0][2] + 0.06])
        P = body.from_record(low, own_face=True); self.assertAlmostEqual(up(P), 0.0); self.assertLess(up(body.from_record(low)), -20)
        self.assertEqual({k for k in P if P[k] != body.from_record(low)[k]}, {'head_c'}); self.assertEqual(body.from_record(r, own_face=True), body.from_record(r))      # (eyes over the middle: as it was)
        top = dict(r, eyes=[r['eyes'][0], r['bones']['head'][0][1] - 0.06, r['head_top'] - 0.03]); self.assertGreater(up(body.from_record(top)), 45); self.assertAlmostEqual(up(body.from_record(top, own_face=True)), 0.0)          # a frog's
        behind = dict(top, eyes=[r['eyes'][0], r['bones']['head'][0][1] + 0.02, top['eyes'][2]]); self.assertEqual(body.from_record(behind, own_face=True), body.from_record(behind))          # (behind the head's joint: left as it is)
        self.assertEqual([body.own_face(m) for m in ({'face': {'mouth': 'shape_keys'}}, {'face': {'mouth': 'texture'}}, {'face': None}, {})], [True, False, False, False])

    def test_record_or_proportions(self):
        r = body.mannequin_record(0.9); P = body.from_record(r)
        self.assertIs(body.proportions(P), P)
        self.assertEqual(body.proportions(r)['hip_h'], P['hip_h'])
        self.assertIs(body.proportions(None), body.MANNEQUIN)


class Map(unittest.TestCase):
    def test_anchors_order_and_reach(self):
        M = body.MANNEQUIN
        for name, P in fixtures().items():
            for k in ('ankle_h', 'knee_h', 'hip_h', 'shoulder_h', 'head_base', 'head_top'):
                self.assertAlmostEqual(body.map(P, (0, 0, M[k]))[2], P[k], delta=1e-9, msg=(name, k))
            zs = [body.map(P, (0.1, 0, z / 100.0))[2] for z in range(-10, 190)]
            self.assertTrue(all(b > a for a, b in zip(zs, zs[1:])), name)
            far = body.hand(P, None, 1, (2.0, -2.0, 3.0))
            self.assertLessEqual(dist(far, body.shoulder(P, 'L')), body.REACH * P['arm'] + 1e-9, name)

    def test_every_hand_preset_in_reach(self):
        for name, P in fixtures(1.0).items():
            for pr, f in body.HANDS.items():
                for s, x in body.SIDES:
                    tip = body.hand(P, pr, x, f(x)[0])
                    self.assertLessEqual(dist(tip, body.shoulder(P, s)), body.REACH * P['arm'] + 1e-9, (name, pr, s))


def extents_file(height, front=0.05, **over):
    """an extents file at `height`: every bone 0.05 m each way (the thighs' front `front`), 10 vertices each"""
    bones = {n: dict(dict.fromkeys(body.EXTENT_KEYS, 0.05), vertices=10) for n in body.BONES}
    for s in 'LR': bones['thigh.' + s]['front'] = front
    return dict(dict(fit='test', height=height, made='2026-12-22', bones=bones, **{'from': 'C01-model-v1.blend'}), **over)


class Lap(unittest.TestCase):
    def test_in_reach_near_the_knee_on_the_thighs_top(self):
        P = fixtures()['tall-1.95']
        for s, x in body.SIDES:
            tip, short = body.lap(P, x)
            self.assertEqual(short, 0.0)
            self.assertAlmostEqual(tip[2], P['hip_h'] + P['thigh_top'], delta=1e-12)
            self.assertAlmostEqual(tip[1], -body._avg(lambda s_: body._bone_len(body.bones(P), 'thigh.' + s_)) * 0.38 / 0.4205, delta=1e-12)
            self.assertEqual(body.hand(P, 'lap', x, None), tip)

    def test_short_arms_slide_back_toward_the_hip(self):
        P0 = fixtures()['tall-1.95']; P = dict(P0, arm=P0['arm'] * 0.7)
        for s, x in body.SIDES:
            far, _ = body.lap(P0, x); tip, short = body.lap(P, x)
            self.assertEqual(short, 0.0)
            self.assertAlmostEqual(tip[2], P['hip_h'] + P['thigh_top'], delta=1e-12)                  # still on the thigh's top
            self.assertTrue(P['hip_y'] <= tip[1] < far[1] or far[1] < tip[1] <= P['hip_y'])               # between the hip and the knee end
            self.assertAlmostEqual(dist(tip, body.shoulder(P, s)), body.REACH * P['arm'], delta=1e-9)  # as far toward the knee as it reaches
            self.assertEqual(body.hand(P, 'lap', x, None), tip)

    def test_a_round_belly_over_the_lap_has_the_hands_before_it(self):
        P0 = fixtures()['tall-1.95']; far = body.lap(P0, 1)[0]; E = {n: dict(dict.fromkeys(body.EXTENT_KEYS, 0.05), vertices=10) for n in body.BONES}; belly = lambda r: dict(P0, extents={**E, 'hips': dict(E['hips'], front=r, left=r, right=r)})
        self.assertEqual(body.lap(belly(0.1), 1)[0], far, 'a slim one keeps its lap'); r = 1.3 * math.hypot(*far[:2]); self.assertLess(r + 0.05, body.REACH * P0['arm'])
        for s, x in body.SIDES:
            tip, short = body.lap(belly(r), x); self.assertEqual((short, tip[2]), (0.0, far[2])); self.assertAlmostEqual(math.hypot(*tip[:2]), r + 0.05, delta=1e-9); self.assertGreater(x * tip[0], 0); self.assertLess(tip[1], 0)
        self.assertEqual(body.lap(dict(belly(r), arm=0.3), 1)[1] > 0, body.lap(dict(P0, arm=0.3), 1)[1] > 0, 'and what no arm reaches is as it was')

    def test_out_of_reach_as_low_as_the_arm_goes(self):
        P = fixtures(1.0)['cute']                     # the chibi fixture: its hanging hands are at its belly
        for s, x in body.SIDES:
            near, short = body.lap(P, x); sh = body.shoulder(P, s)
            self.assertGreater(short, 0.1)
            self.assertAlmostEqual(dist(near, sh) - body.REACH * P['arm'], short, delta=1e-9)
            tip = body.hand(P, 'lap', x, None)
            self.assertAlmostEqual(dist(tip, sh), body.REACH * P['arm'], delta=1e-9)
            self.assertAlmostEqual(dist(tip, near), short, delta=1e-9)                            # toward the shoulder from the thigh's top


class Extents(unittest.TestCase):
    def test_thigh_top_from_the_file_else_the_grey_radius(self):
        rec = body.load(os.path.join(FIXTURES, 'blocky.json'), 0.9)
        self.assertEqual(body.from_record(rec, 0.9)['thigh_top'], body.from_record(rec, 0.9)['thigh_r'])
        self.assertIsNone(body.from_record(rec, 0.9)['extents'])
        P = body.from_record(rec, 0.9, extents_file(0.9, front=0.03))
        self.assertAlmostEqual(P['thigh_top'], 0.03 * body.H / 0.9, delta=1e-12)                 # body units
        self.assertAlmostEqual(P['extents']['spine']['front'], 0.05 * body.H / 0.9, delta=1e-12)
        self.assertEqual(P['extents']['spine']['vertices'], 10)
        E = extents_file(0.9, front=0.03); E['bones']['thigh.R']['vertices'] = 0
        self.assertEqual(body.from_record(rec, 0.9, E)['thigh_top'], P['thigh_r'])                 # a thigh with no vertex: the grey radius
        self.assertEqual(body.MANNEQUIN['thigh_top'], body.THIGH_R)

    def test_check(self):
        self.assertEqual(body.check_extents(extents_file(0.9), 0.9), [])
        self.assertEqual(body.check_extents(extents_file(0.9), 1.2), ["height: 0.900 m, not the model's 1.200 m (measured from another version?)"])
        E = extents_file(0.9, extra=1); del E['bones']['head']; E['bones']['spine']['back'] = -0.1; E['bones']['tail'] = {}
        self.assertEqual(body.check_extents(E), ['extra: not an extents key (fit, height, made, from, bones)', 'bones: missing head (all 16 kit bones are needed)',
                                                 'bones: tail not a kit bone', 'bones.spine: back not a number of 0 or more'])
        self.assertEqual(body.check_extents([]), ['an object with fit, height, made, from, bones'])


class Crossed(unittest.TestCase):
    def test_without_extents_the_mapped_preset(self):
        for name, P in fixtures(1.0).items():
            for s, x in body.SIDES:
                tip, pole = body.HANDS['crossed'](x)
                self.assertEqual(body.crossed(P, x), (body.map(P, tip), body.map(P, pole)), name)
                self.assertEqual(body.elbow(P, 'crossed', x, pole), body.map(P, pole), name)
                self.assertEqual(body.elbow(P, 'side', x, pole), body.map(P, pole), name)

    def test_thick_arms_fold_in_front_of_the_torso(self):
        rec = body.load(os.path.join(FIXTURES, 'blocky.json'), 0.9); k = body.H / 0.9
        E = extents_file(0.9)
        E['bones']['spine']['front'] = 0.08; E['bones']['hips']['front'] = 0.07                 # the torso's front: the farther
        for s in 'LR': E['bones']['farm.' + s].update(front=0.06, back=0.05); E['bones']['uarm.' + s].update(front=0.05, back=0.04)
        P, P0 = body.from_record(rec, 0.9, E), body.from_record(rec, 0.9)
        h, t = body.bones(P)['spine'][:2]
        for s, x in body.SIDES:
            (tip, pole), (tip0, pole0) = body.crossed(P, x), body.crossed(P0, x); sh = body.shoulder(P, s)
            self.assertAlmostEqual(sh[2] - tip[2], 0.16 * P['arm'] / body.MANNEQUIN['arm'], delta=1e-12)   # as far below the shoulder as the mannequin's, by the arm
            spine_y = h[1] + (t[1] - h[1]) * (tip[2] - h[2]) / (t[2] - h[2])
            self.assertAlmostEqual(tip[1], spine_y - (0.08 + 0.05) * k, delta=1e-12)                   # the forearm's back on the torso's front
            self.assertLessEqual(dist(tip, sh), body.FOLD * P['arm'] + 1e-9)                            # across only as far as FOLD of the arm
            self.assertTrue(x * tip[0] >= x * tip0[0])                                                   # short of the mapped point across
            self.assertAlmostEqual(pole0[1] - pole[1], (0.08 + 0.09) * k - 0.1 - 2 * 0.045, delta=1e-12)
            self.assertEqual((pole[0], pole[2]), (pole0[0], pole0[2]))
            self.assertEqual(body.elbow(P, 'crossed', x, None), pole)
            self.assertEqual(body.hand(P, 'crossed', x, None), body.in_reach(P, s, tip))

    def test_the_other_presets_that_pass_the_torso_clear_it(self):
        rec = body.load(os.path.join(FIXTURES, 'blocky.json'), 0.9); k = body.H / 0.9
        E = extents_file(0.9); E['bones']['spine'].update(front=0.08, back=0.09)
        for s in 'LR': E['bones']['farm.' + s].update(front=0.06, back=0.05); E['bones']['uarm.' + s].update(front=0.05, back=0.04)
        P, P0 = body.from_record(rec, 0.9, E), body.from_record(rec, 0.9)
        self.assertAlmostEqual(body.clear(P, 'front', 'farm')[1], -((0.08 + 0.11) * k - 0.1 - 0.072), delta=1e-12)
        self.assertAlmostEqual(body.clear(P, 'wrists_front', 'uarm')[1], -((0.08 + 0.09) * k - 0.1 - 0.09), delta=1e-12)
        self.assertAlmostEqual(body.clear(P, 'behind', 'uarm')[1], (0.09 + 0.09) * k - 0.1 - 0.09, delta=1e-12)   # behind: back
        for pr in ('side', 'hips', 'lap', 'pockets'): self.assertEqual(body.clear(P, pr, 'uarm'), (0.0, 0.0, 0.0))
        self.assertEqual(body.clear(P0, 'front', 'uarm'), (0.0, 0.0, 0.0))                       # no extents: the grey parts
        for s, x in body.SIDES:
            tip, pole = body.HANDS['front'](x)
            self.assertEqual(body.elbow(P, 'front', x, pole), body._add(body.map(P, pole), body.clear(P, 'front', 'uarm')))
            got = body.hand(P, 'front', x, tip); want = body._add(body.map(P, tip), body.clear(P, 'front', 'farm'))
            self.assertEqual(got, body.in_reach(P, s, body.fold(P, x, want)))
            folded = body.fold(P, x, want)
            self.assertEqual(folded[1:], want[1:])                                                 # only moved toward its own side
            self.assertTrue(x * folded[0] >= x * want[0])
        thin = extents_file(0.9, front=0.01)                                                       # thinner than the grey parts: never back
        for b in thin['bones'].values(): b.update(front=0.01, back=0.01)
        self.assertEqual(body.clear(body.from_record(rec, 0.9, thin), 'front', 'farm'), (0.0, 0.0, 0.0))


class Corners(unittest.TestCase):
    def test_a_box_about_the_rest_line(self):
        rec = body.load(os.path.join(FIXTURES, 'blocky.json'), 0.9); k = body.H / 0.9
        E = extents_file(0.9); E['bones']['head'].update(front=0.1, back=0.2, past_tail=0.03)
        P = body.from_record(rec, 0.9, E); h, t = body.bones(P)['head'][:2]          # the head bone stands upright: z past each end, then down or up
        C = body.extent_corners(P, 'head')
        self.assertEqual(len(C), 16)
        for i, (lo, hi) in enumerate(((h[0] - 0.05 * k, h[0] + 0.05 * k), (h[1] - 0.1 * k, h[1] + 0.2 * k), (h[2] - (0.05 + 0.05) * k, t[2] + (0.03 + 0.05) * k))):
            self.assertAlmostEqual(min(c[i] for c in C), lo, delta=1e-9)
            self.assertAlmostEqual(max(c[i] for c in C), hi, delta=1e-9)
        E['bones']['neck']['vertices'] = 0
        self.assertEqual(body.extent_corners(body.from_record(rec, 0.9, E), 'neck'), [])
        self.assertEqual(body.extent_corners(body.from_record(rec, 0.9), 'head'), [])
        self.assertEqual(body.extent_corners(body.MANNEQUIN, 'head'), [])


class GreyBox(unittest.TestCase):
    def setUp(self):
        self.rec = body.load(os.path.join(FIXTURES, 'blocky.json'), 0.9); self.k = body.H / 0.9

    def ends(self, P, n):
        """each axis of bone n's box: how far it goes before and past the bone's head (body units)"""
        mid, axes, half = body.extent_box(P, n); dot = lambda a, b: sum(x * y for x, y in zip(a, b))
        for i in range(3):
            for j in range(3): self.assertAlmostEqual(dot(axes[i], axes[j]), float(i == j), delta=1e-12)       # square to each other
        c = [dot(body._sub(mid, body.bones(P)[n][0]), a) for a in axes]
        return axes, [(c_ - h_, c_ + h_) for c_, h_ in zip(c, half)]

    def close(self, got, want):
        for g, w in zip(got, want):
            for a, b in zip(g, w): self.assertAlmostEqual(a, b, delta=1e-9)

    def test_an_upright_bones_box_is_its_extents(self):
        E = extents_file(0.9); E['bones']['head'].update(front=0.1, back=0.2, left=0.03, right=0.04, past_head=0.01, past_tail=0.02)
        P = body.from_record(self.rec, 0.9, E); k = self.k
        axes, ends = self.ends(P, 'head')
        self.close(axes, ((1, 0, 0), (0, 1, 0), (0, 0, 1)))                                        # the figure's left, its back, up the bone
        self.close(ends, ((-0.04 * k, 0.03 * k), (-0.1 * k, 0.2 * k), (-0.01 * k, body._bone_len(body.bones(P), 'head') + 0.02 * k)))

    def test_a_foots_box_takes_its_height_from_up_and_down(self):
        E = extents_file(0.9)
        for s in 'LR': E['bones']['foot.' + s].update(up=0.02, down=0.06, front=0.3, back=0.3)       # front and back run along a foot: not its thickness
        P = body.from_record(self.rec, 0.9, E); axes, ends = self.ends(P, 'foot.L')
        self.assertGreater(axes[1][2], abs(axes[1][1]))                                             # across the foot: up
        self.close(ends[1:2], ((-0.06 * self.k / axes[1][2], 0.02 * self.k / axes[1][2]),))         # the sole as far below the bone as measured

    def test_a_leaning_bones_sides_are_square_to_it(self):
        P = body.from_record(self.rec, 0.9, extents_file(0.9)); axes, ends = self.ends(P, 'farm.L')
        self.assertLess(axes[0][0], 1.0)                                                            # leans to the side: measured level, turned square
        self.close(ends[:1], ((-0.05 * self.k / axes[0][0], 0.05 * self.k / axes[0][0]),))

    def test_few_vertices_never_make_a_sliver_of_the_hips_or_the_neck(self):
        """cute-v2's hips: 93 vertices, 0.03 m wide between them, on a body whose torso is 0.26 m wide"""
        E = extents_file(0.9)
        E['bones']['hips'].update(left=0.02, right=0.015, front=0.04, back=0.1, vertices=93); E['bones']['neck'].update(left=0.0, right=0.01, front=0.0, back=0.2, vertices=11)
        P = body.from_record(self.rec, 0.9, E); wide, deep, _ = body.BODY['pelvis']; r = body.BODY['neck']
        self.close(self.ends(P, 'hips')[1][:2], ((-wide, wide), (-deep, 0.1 * self.k)))              # their own size, or the extents where they go farther
        self.close(self.ends(P, 'neck')[1][:2], ((-r, r), (-r, 0.2 * self.k)))
        E['bones']['spine'].update(left=0.02, right=0.02)
        self.close(self.ends(body.from_record(self.rec, 0.9, E), 'spine')[1][:1], ((-0.02 * self.k, 0.02 * self.k),))   # only those two
        self.assertEqual(max(abs(c[0]) for c in body.extent_corners(P, 'hips')), 0.02 * self.k)     # the box the moves plan on: the extents alone

    def test_no_box_keeps_the_grey_size(self):
        E = extents_file(0.9); E['bones']['hips']['vertices'] = 0
        P = body.from_record(self.rec, 0.9, E)
        self.assertIsNone(body.extent_box(P, 'hips'))                                               # a chibi's hips: no vertex mostly theirs
        self.assertIsNotNone(body.extent_box(P, 'spine'))
        for Q in (body.from_record(self.rec, 0.9), body.MANNEQUIN): self.assertIsNone(body.extent_box(Q, 'spine'))

    def test_rigid_changes_nothing_else(self):
        """a rigid-parts version's P says so, only with extents; every number the moves read is the same"""
        self.assertTrue(body.rigid_parts({'rig': {'kind': 'rigid_parts'}}))
        for m in ({}, {'rig': None}, {'rig': {'kind': 'auto_weights'}}): self.assertFalse(body.rigid_parts(m))
        E = extents_file(0.9); P = body.from_record(self.rec, 0.9, E, True)
        self.assertEqual(P, dict(body.from_record(self.rec, 0.9, E), rigid=True))
        self.assertEqual(body.from_record(self.rec, 0.9, None, True), body.from_record(self.rec, 0.9))


class Sums(unittest.TestCase):
    def test_sit_puts_the_hips_on_the_cushion(self):
        for name, P in fixtures().items():
            for h in (0.9, 1.0, 1.7):
                s = h / body.H; rz = body.sit_root_z(P, 0.46, s)
                self.assertAlmostEqual(rz + P['hip_h'] * s, 0.46 + P['thigh_r'] * s, delta=1e-9, msg=(name, h))

    def test_feet_hang_when_the_floor_is_out_of_reach(self):
        P = fixtures()['cute']; s = 1.0 / body.H; rz = body.sit_root_z(P, 0.46, s); fz = (0.0 - rz) / s + P['ankle_h']
        (x, y, z), hanging = body.sit_feet(P, 1, 0.11, 0.42, fz)
        self.assertTrue(hanging)
        self.assertGreaterEqual(z, fz)                                                   # never below the floor
        hip = (P['hip_x'], P['hip_y'], P['hip_h'])
        self.assertLessEqual(dist((x, y, z), hip), body.REACH * P['leg'] + 1e-9)         # within the leg's reach
        T = fixtures()['tall-1.95']; s = 1.95 / body.H; rz = body.sit_root_z(T, 0.46, s)
        self.assertFalse(body.sit_feet(T, 1, 0.11, 0.42, (0.0 - rz) / s + T['ankle_h'])[1])   # a tall figure's feet reach

    def test_walk(self):
        for name, P in list(fixtures().items()) + [('mannequin', body.MANNEQUIN)]:
            Lr = P['leg'] * 0.985
            self.assertEqual(body.walk_drop(P, Lr, [(0.0, 0.0, P['hip_h'] - Lr)] * 2), 0.0, name)      # a foot under the hip
            self.assertGreater(body.walk_drop(P, Lr, [(0.0, 0.3 * P['leg'], P['ankle_h']), (0.0, 0.0, P['ankle_h'])]), 0.0, name)
            self.assertEqual(body.walk_drop(P, Lr, [(0.0, 0.0, 5.0)]), 0.0, name)                        # never negative
        step, lift = body.walk_defaults(fixtures()['blocky'])
        self.assertAlmostEqual(step, 0.6 * 0.4256 / 0.8315, delta=1e-3)

    def test_toe_pitch(self):
        foot = body.BONES['foot.L']; rest = math.degrees(math.atan2(0.09, 0.15))     # the mannequin's toe, 0.15 ahead and 0.09 below
        self.assertEqual(body.toe_pitch(foot, 0.0), 0.0)                              # no rise: level
        self.assertAlmostEqual(body.toe_pitch(foot, 0.05), 22.1, delta=0.2)           # the walk's full heel rise (0.05 * lk)
        self.assertAlmostEqual(body.toe_pitch(foot, 5.0), 90 - rest, delta=1e-9)      # capped: the toe straight below the ankle
        self.assertLess(body.toe_pitch(foot, 5.0), 90.0)
        for name, P in fixtures().items():
            for sd in ('L', 'R'):
                fb = body.bones(P)['foot.' + sd]
                self.assertAlmostEqual(body.toe_pitch(fb, 0.0), 0.0, delta=1e-9, msg=name)
                self.assertGreater(body.toe_pitch(fb, 0.05 * P['lk']), 0.0, name)

    def test_reach_past(self):
        P = fixtures()['blocky']; sh = body.shoulder(P, 'R')
        self.assertEqual(body.reach_past(P, sh, (sh[0], sh[1] - 0.5 * P['arm'], sh[2])), 0.0)
        self.assertAlmostEqual(body.reach_past(P, sh, (sh[0], sh[1] - 2 * P['arm'], sh[2])), (2 - body.REACH) * P['arm'], delta=1e-9)


if __name__ == '__main__':
    unittest.main()
