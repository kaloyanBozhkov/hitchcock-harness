"""Offline tests of bonemap.py, the bone maps (#13 path C, #34 path D): every map in bonemaps/ loads; the family found from
the bone names (meshy from the captured Meshy armature, fixtures/meshy-armature.json; a Mixamo-named map with
mixamorig:, mixamorig1: and no prefix, through its strip); a renamed or partial rig refused, naming its closest family
and the kit bones it leaves unmapped, with #76's hint; --map forcing a family; two maps that fit one rig named; drive;
the VRM 0.x and 1.0 humanoid tables (fixtures/vrm0-humanoid.json, vrm1-humanoid.json, wrapped as glTF binaries) and a
map read through them; a rig facing +Y named (its left on -x); names that strip to one; the legs hung straight down for
path C's rest pose. The captured armatures (fixtures/<family>-armature.json: Meshy, Mixamo from Xbot.glb, VRM 1.0 from
pixiv's sample with its node constraints, Rigify from make_rigify.py's fixtures) each found by its own map, facing the
kit and mirrored; VRoid's aim bones joining their bone and its roll bones riding their parents (bonemap.helpers), and
Rigify's DEF bones hung from its controls (bonemap.loose), the Human meta-rig's fingers and face by their counterparts; and the kit bone a scene counts each rig bone for
(kit/cast.py kit_of()) the map's own on every family; a rig left in its own rest told from one in the kit's (misposed).
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_bonemap.py [-v]
Its test maps and files live in a folder of their own under the studio's scratch.nosync/, removed after."""
import json, math, os, shutil, struct, sys, tempfile, unittest
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import bonemap
from bonemap import MapError, body
from kit import cast

FIXTURES = os.path.join(HERE, 'fixtures')
HINT = 'add a bone map (bonemaps/<id>.json), or keep it as its own rig: import the file again with --own (#76: animals, creatures, own clips)'
SIDE = {'L': 'Left', 'R': 'Right'}
# a Mixamo-named map, from the published names (bonemaps/mixamo.json is the real one, CapturedFamilies tests it)
MIXAMO = {'id': 'test-mixamo', 'family': 'Mixamo', 'strip': '^mixamorig[0-9]*[:_]',
          'bones': {'hips': ['Hips'], 'spine': ['Spine', 'Spine1', 'Spine2', 'LeftShoulder', 'RightShoulder'], 'neck': ['Neck'],
                    'head': ['Head', 'HeadTop_End'],
                    **{k + s: [SIDE[s] + b for b in bs] for s in 'LR' for k, bs in (
                        ('uarm.', ['Arm']), ('farm.', ['ForeArm']), ('hand.', ['Hand']), ('thigh.', ['UpLeg']), ('shin.', ['Leg']),
                        ('foot.', ['Foot', 'ToeBase', 'Toe_End']))}},
          'fingers': {'hand.L': 'LeftHand', 'hand.R': 'RightHand'},
          'joints': {'hips': {'head': 'Hips'}, 'spine': {'head': 'Spine'}, 'neck': {'head': 'Neck'},
                     'head': {'head': 'Head', 'tail': 'HeadTop_End'},
                     **{k + s: j for s in 'LR' for k, j in (
                         ('uarm.', {'head': SIDE[s] + 'Arm'}), ('farm.', {'head': SIDE[s] + 'ForeArm'}),
                         ('hand.', {'head': SIDE[s] + 'Hand', 'tail': {'extent': [SIDE[s] + 'ForeArm', SIDE[s] + 'Hand']}}),
                         ('thigh.', {'head': SIDE[s] + 'UpLeg'}), ('shin.', {'head': SIDE[s] + 'Leg'}),
                         ('foot.', {'head': SIDE[s] + 'Foot', 'tail': {'extent': [SIDE[s] + 'Foot', SIDE[s] + 'ToeBase']}}))}}}
MIXAMO_NAMES = sorted({b for bs in MIXAMO['bones'].values() for b in bs} | {'LeftHandIndex1', 'RightHandThumb1'})
VRM_HUMAN = {'hips': 'hips', 'spine': 'spine', 'neck': 'neck', 'head': 'head',
             **{k + s: (('left' if s == 'L' else 'right') + v) for s in 'LR' for k, v in (
                 ('uarm.', 'UpperArm'), ('farm.', 'LowerArm'), ('hand.', 'Hand'), ('thigh.', 'UpperLeg'), ('shin.', 'LowerLeg'),
                 ('foot.', 'Foot'))}}
VRM = {'id': 'test-vrm', 'family': 'VRM humanoid', 'humanoid': 'vrm', 'bones': {k: [v] for k, v in VRM_HUMAN.items()},
       'joints': {k: ({'head': v, 'tail': {'extent': [VRM_HUMAN[k.replace('hand', 'farm').replace('foot', 'shin')], v]}}
                      if k[:4] in ('hand', 'foot') else {'head': v, 'tail': v} if k == 'head' else {'head': v})
                  for k, v in VRM_HUMAN.items()}}


def glb(doc, path):
    """doc written as a glTF binary's JSON chunk (no BIN chunk): what a .vrm's first chunk holds"""
    data = json.dumps(doc).encode('utf-8')
    data += b' ' * (-len(data) % 4)
    with open(path, 'wb') as fh:
        fh.write(struct.pack('<4sII', b'glTF', 2, 12 + 8 + len(data)) + struct.pack('<I4s', len(data), b'JSON') + data)
    return path


class BoneMaps(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(FIXTURES, 'meshy-armature.json'), encoding='utf-8') as fh:
            cls.arm = json.load(fh)
        cls.names = list(cls.arm['bones'])
        os.makedirs(os.path.join(STUDIO, 'scratch.nosync'), exist_ok=True)
        cls.d = tempfile.mkdtemp(prefix='bonemap-', dir=os.path.join(STUDIO, 'scratch.nosync'))
        cls.maps = os.path.join(cls.d, 'bonemaps')
        os.makedirs(cls.maps)
        shutil.copy(os.path.join(bonemap.MAPS, 'meshy.json'), cls.maps)
        for m in (MIXAMO, VRM):
            with open(os.path.join(cls.maps, m['id'] + '.json'), 'w', encoding='utf-8') as fh:
                json.dump(m, fh)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.d, ignore_errors=True)

    def test_every_map_in_bonemaps_loads(self):
        have = bonemap.maps()
        self.assertIn('meshy', have)
        for name in have:
            m = bonemap.load_map(name)
            self.assertEqual(sorted(m['bones']), sorted(body.BONES), name)
            self.assertEqual(sorted(m['joints']), sorted(body.BONES), name)
        for name in bonemap.maps(self.maps):
            bonemap.load_map(name, self.maps)

    def test_meshy_found_from_the_captured_armature(self):
        m, got, rest, alias = bonemap.detect(self.names, folder=self.maps)
        self.assertEqual((m['id'], rest), ('meshy', []))
        self.assertEqual(alias, {n: n for n in self.names})
        self.assertEqual(got['spine'], ['Spine02', 'Spine01', 'Spine', 'LeftShoulder', 'RightShoulder'])
        self.assertEqual(bonemap.detect(self.names)[0]['id'], 'meshy')            # the real folder too

    def test_mixamo_found_with_and_without_its_prefix(self):
        for prefix in ('mixamorig:', 'mixamorig1:', 'mixamorig_', ''):
            names = [prefix + n for n in MIXAMO_NAMES]
            m, got, rest, alias = bonemap.detect(names, folder=self.maps)
            self.assertEqual(m['id'], 'test-mixamo', prefix)
            self.assertEqual(got['hips'], [prefix + 'Hips'], prefix)          # the rig's own names
            self.assertEqual(got['hand.L'], [prefix + 'LeftHand', prefix + 'LeftHandIndex1'], prefix)
            self.assertEqual((rest, alias['Spine2']), ([], prefix + 'Spine2'), prefix)

    def test_a_renamed_rig_refused_with_its_closest_family(self):
        with self.assertRaises(MapError) as e:
            bonemap.detect([n for n in self.names if n != 'neck'], folder=self.maps)
        self.assertEqual(str(e.exception), 'the rig is no family the kit knows (closest: meshy: kit bones neck unmapped '
                                           f'(no neck)); {HINT}')
        with self.assertRaises(MapError) as e:
            bonemap.detect(['Bip01 ' + n for n in self.names])
        said = str(e.exception)
        self.assertTrue(said.startswith('the rig is no family the kit knows (closest: meshy: kit bones hips, spine, neck, '
                                        'head, uarm.L, '), said)
        self.assertIn('unmapped (no Head, Hips, LeftArm, ', said)
        self.assertTrue(said.endswith('(#76: animals, creatures, own clips)'), said)

    def test_map_forces_a_family(self):
        self.assertEqual(bonemap.detect(self.names, 'meshy', folder=self.maps)[0]['id'], 'meshy')
        with self.assertRaises(MapError) as e:
            bonemap.detect(self.names, 'test-mixamo', folder=self.maps)
        said = str(e.exception)
        self.assertTrue(said.startswith('the rig is not test-mixamo\'s family (Mixamo): kit bones spine, neck, head, '), said)
        self.assertTrue(said.endswith(HINT), said)
        with self.assertRaises(MapError) as e:
            bonemap.detect(self.names, 'nope', folder=self.maps)
        self.assertTrue(str(e.exception).startswith('no bone map nope ('))

    def test_two_maps_for_one_rig_are_named(self):
        shutil.copy(os.path.join(self.maps, 'meshy.json'), os.path.join(self.maps, 'meshy-copy.json'))
        try:
            with self.assertRaises(MapError) as e:
                bonemap.detect(self.names, folder=self.maps)
        finally:
            os.remove(os.path.join(self.maps, 'meshy-copy.json'))
        self.assertEqual(str(e.exception), 'the rig fits the bone maps meshy, meshy-copy: a rig is one family, so one of the '
                                           'maps is wrong (give --map <id> to choose)')

    def test_drive_is_the_first_bone_unless_named(self):
        m = bonemap.load_map('meshy')
        self.assertEqual({k: d for k, d in bonemap.drive(m).items() if k in ('spine', 'head', 'foot.L')},
                         {'spine': 'Spine02', 'head': 'Head', 'foot.L': 'LeftFoot'})
        self.assertEqual(bonemap.drive(dict(m, drive={'spine': 'Spine01'}))['spine'], 'Spine01')

    def test_a_broken_drive_or_strip_is_named(self):
        bad = dict(MIXAMO, id='test-bad', strip='^mixamorig[', drive={'spine': 'Neck'}, humanoid='mmd')
        with open(os.path.join(self.maps, 'test-bad.json'), 'w', encoding='utf-8') as fh:
            json.dump(bad, fh)
        try:
            with self.assertRaises(MapError) as e:
                bonemap.load_map('test-bad', self.maps)
        finally:
            os.remove(os.path.join(self.maps, 'test-bad.json'))
        said = str(e.exception)
        self.assertTrue(said.startswith('bonemaps/test-bad.json: drive spine: Neck is not one of its bones; strip: not a regex ('), said)
        self.assertTrue(said.endswith('; humanoid: \'mmd\' is not one of vrm'), said)

    def test_a_bone_driven_for_two_kit_bones_is_named(self):
        bad = dict(MIXAMO, id='test-twice', bones=dict(MIXAMO['bones'], neck=['Neck', 'Head']), drive={'neck': 'Head'})
        with open(os.path.join(self.maps, 'test-twice.json'), 'w', encoding='utf-8') as fh:
            json.dump(bad, fh)
        try:
            with self.assertRaises(MapError) as e:
                bonemap.load_map('test-twice', self.maps)
        finally:
            os.remove(os.path.join(self.maps, 'test-twice.json'))
        self.assertEqual(str(e.exception), 'bonemaps/test-twice.json: drive: Head takes the turn of neck, head')

    def test_the_vrm_humanoid_tables(self):
        for v, want in (('vrm0', {'hips': 'J_Bip_C_Hips', 'spine': 'J_Bip_C_Spine', 'head': 'J_Bip_C_Head',
                                  'leftUpperArm': 'J_Bip_L_UpperArm'}),          # 0.x's rightUpperArm names no node: left out
                        ('vrm1', {'hips': 'J_Bip_C_Hips', 'spine': 'J_Bip_C_Spine', 'head': 'J_Bip_C_Head',
                                  'leftUpperArm': 'J_Bip_L_UpperArm'})):
            with open(os.path.join(FIXTURES, f'{v}-humanoid.json'), encoding='utf-8') as fh:
                doc = json.load(fh)
            self.assertEqual(bonemap.vrm_names(glb(doc, os.path.join(self.d, v + '.vrm'))), want, v)
        self.assertIsNone(bonemap.vrm_names(glb({'asset': {'version': '2.0'}}, os.path.join(self.d, 'plain.vrm'))))
        with open(os.path.join(self.d, 'text.vrm'), 'w') as fh:
            fh.write('not a glb')
        with self.assertRaises(MapError) as e:
            bonemap.vrm_names(os.path.join(self.d, 'text.vrm'))
        self.assertTrue(str(e.exception).startswith('text.vrm: not a glTF binary'), str(e.exception))

    def test_a_vrm_map_reads_through_the_table(self):
        table = {h: 'J_' + h for h in VRM_HUMAN.values()}
        names = sorted(table.values()) + ['J_Sec_Hair1']
        m, got, rest, alias = bonemap.detect(names, table=table, folder=self.maps)
        self.assertEqual((m['id'], got['uarm.L'], rest), ('test-vrm', ['J_leftUpperArm'], ['J_Sec_Hair1']))
        with self.assertRaises(MapError) as e:                     # no table: the VRM map names nothing
            bonemap.detect(names, 'test-vrm', folder=self.maps)
        self.assertIn('kit bones hips, spine, neck, head, ', str(e.exception))

    def test_a_mirrored_rig_is_named(self):
        """A rig facing +Y (its left on -x) is refused before its arms are hung; one side swapped is named"""
        m = bonemap.load_map('meshy')
        joints = bonemap.kit_joints(m, self.arm['heads'], lambda k: [])
        self.assertIsNone(bonemap.sides(joints))
        flipped = {n: [-h[0], -h[1], h[2]] for n, h in self.arm['heads'].items()}     # turned 180 degrees about z
        self.assertEqual(bonemap.sides(bonemap.kit_joints(m, flipped, lambda k: [])),
                         'the rig\'s left is on -x: it faces +Y; re-import with --turn 180')
        swapped = dict(joints, **{'hand.L': joints['hand.R'], 'hand.R': joints['hand.L']})
        self.assertTrue(bonemap.sides(swapped).startswith('the rig\'s left and right are mixed (hand.L, hand.R on the wrong '
                                                          'side of the hips)'), bonemap.sides(swapped))

    def test_names_that_strip_to_one_are_named(self):
        names = ['mixamorig:Hips', 'mixamorig1:Hips'] + ['mixamorig:' + n for n in MIXAMO_NAMES if n != 'Hips']
        self.assertEqual(bonemap.clashes(MIXAMO, names), {'Hips': ['mixamorig:Hips', 'mixamorig1:Hips']})
        self.assertEqual(bonemap.aliases(MIXAMO, names)['Hips'], 'mixamorig:Hips')
        self.assertEqual(bonemap.clashes(bonemap.load_map('meshy'), self.names), {})

    def test_a_name_that_is_exactly_the_map_s_wins(self):
        names = ['mixamorig1:Hips', 'mixamorig:Hips', 'Hips', 'mixamorig:Neck']
        self.assertEqual(bonemap.aliases(MIXAMO, names), {'Hips': 'Hips', 'Neck': 'mixamorig:Neck'})
        self.assertEqual(bonemap.clashes(MIXAMO, names), {'Hips': ['Hips', 'mixamorig1:Hips', 'mixamorig:Hips']})   # the used one first

    def test_the_legs_hang_straight_down(self):
        """Path C's rest pose: each leg turned about its hip until the ankle is below it, each bone's length kept; with the
        arms hung (body.hang_arms) the captured Meshy joints make a record body.check takes"""
        m = bonemap.load_map('meshy')
        heads = self.arm['heads']
        spread = dict(heads, LeftLeg=[heads['LeftLeg'][0] + 0.03, *heads['LeftLeg'][1:]],
                      LeftFoot=[heads['LeftFoot'][0] + 0.06, *heads['LeftFoot'][1:]],
                      LeftToeBase=[heads['LeftToeBase'][0] + 0.06, *heads['LeftToeBase'][1:]])
        joints = bonemap.kit_joints(m, spread, lambda k: [])
        hung = bonemap.hang_legs(joints)
        for s in 'LR':
            hip, ankle = hung['thigh.' + s][0], hung['shin.' + s][1]
            self.assertAlmostEqual(math.hypot(ankle[0] - hip[0], ankle[1] - hip[1]), 0.0, places=9)
            self.assertLess(ankle[2], hip[2])
            for b in ('thigh.', 'shin.', 'foot.'):
                self.assertAlmostEqual(math.dist(*hung[b + s]), math.dist(*joints[b + s]), places=9)
            self.assertAlmostEqual(math.dist(hung['shin.' + s][1], hung['foot.' + s][1]),
                                   math.dist(joints['shin.' + s][1], joints['foot.' + s][1]), places=9)
        self.assertEqual({k: v for k, v in hung.items() if not k.startswith(('thigh', 'shin', 'foot'))},
                         {k: v for k, v in joints.items() if not k.startswith(('thigh', 'shin', 'foot'))})
        top = max(h[2] for h in heads.values()) + 0.1
        past = {'hand.L': [[0.44, 0.047, 0.455]], 'hand.R': [[-0.44, 0.047, 0.455]],       # each chain end's vertices past it
                'foot.L': [heads['LeftToeBase']], 'foot.R': [heads['RightToeBase']]}
        rest = bonemap.kit_joints(m, heads, lambda k: past.get(k, []))
        rest, _ = bonemap.symmetrise(bonemap.upright(bonemap.hang_legs(body.hang_arms(rest)), top))
        self.assertEqual(body.check(body.from_rest_bones(rest, top, 'rig'), top), [])


def armature(family):
    """fixtures/<family>-armature.json (captured from a real file: names, parents, rest heads, the deform bones and a
    VRM's humanoid table)"""
    with open(os.path.join(FIXTURES, f'{family}-armature.json'), encoding='utf-8') as fh:
        a = json.load(fh)
    return a, a.get('deform', list(a['bones'])), a.get('humanoid')


class CapturedFamilies(unittest.TestCase):
    """The maps on the armatures captured from Xbot.glb (Mixamo), VRM1_Constraint_Twist_Sample.vrm (VRM 1.0), the
    Rigify fixture (fixtures/make_rigify.py) and Meshy's (#13, story 13c)"""

    def found(self, family):
        a, deform, table = armature(family)
        m, gmap, rest, alias = bonemap.detect(list(a['bones']), table=table)
        drive = {k: alias[b] for k, b in bonemap.drive(m).items()}
        return a, deform, m, gmap, rest, alias, drive

    def test_each_family_is_found_by_its_own_map(self):
        for family in ('meshy', 'mixamo', 'vrm', 'rigify'):
            self.assertEqual(self.found(family)[2]['id'], family, family)
        a, _, table = armature('vrm')
        with self.assertRaises(MapError):                    # a VRM's names mean nothing without its table
            bonemap.detect(list(a['bones']))
        self.assertEqual(self.found('mixamo')[4], ['mixamorig:HeadTop_End', 'mixamorig:LeftEye', 'mixamorig:RightEye',
                                                   'mixamorig:LeftToe_End', 'mixamorig:RightToe_End'])

    def test_their_joints_face_the_kit_and_are_mirrored(self):
        for family in ('mixamo', 'vrm', 'rigify'):
            a, _, m, _, _, alias, _ = self.found(family)
            joints = bonemap.kit_joints(m, {n: a['heads'][b] for n, b in alias.items()}, lambda k: [])
            self.assertIsNone(bonemap.sides(joints), family)
            self.assertEqual(bonemap.symmetrise(bonemap.hang_legs(body.hang_arms(joints)))[1], {}, family)

    def test_vroid_aim_bones_join_their_bone_and_roll_bones_ride_their_parents(self):
        """The .vrm's own node constraints (VRMC_node_constraint, which the importer drops): each aim bone joins the kit
        bone of its source's parent (J_Aim_L_Shoulder aims at the lower arm: the upper arm's); the roll bones (a share
        of a twist or a bend) are not helpers and keep riding their parents"""
        a, deform, m, gmap, _, _, drive = self.found('vrm')
        cons = a['constraints']
        self.assertEqual(cons['J_Roll_L_Hand'], {'kind': 'roll', 'source': 'J_Bip_L_Hand', 'weight': 1, 'axis': 'X'})
        got = bonemap.helpers(gmap, a['bones'], set(deform), cons)
        self.assertEqual(got, {f'J_Aim_{s}_{b}': k + s for s in 'LR' for b, k in (
            ('UpperLeg', 'thigh.'), ('Shoulder', 'uarm.'), ('TopsUpperArm', 'uarm.'))})
        self.assertEqual(bonemap.helpers(gmap, a['bones'], set(deform)), {})            # no constraints: no helpers
        for b, k in got.items():
            gmap[k].append(b)
        loose = bonemap.loose(gmap, a['bones'], drive)
        self.assertEqual(loose['hips'], ['J_Bip_C_Hips'])
        self.assertEqual(sorted(loose['uarm.L']), ['J_Aim_L_Shoulder', 'J_Aim_L_TopsUpperArm'])  # beside the arm, under the spine
        self.assertEqual((loose['thigh.L'], loose['farm.L'], loose['hand.L']), (['J_Aim_L_UpperLeg'], [], []))
        kit = bonemap.rides(gmap, a['bones'])
        self.assertEqual({b: kit[b] for b in ('J_Roll_L_UpperArm', 'J_Roll_L_UpperLeg', 'J_Roll_L_Elbow', 'J_Roll_L_Hand',
                                              'J_Roll_L_LowerArm')},
                         {'J_Roll_L_UpperArm': 'uarm.L', 'J_Roll_L_UpperLeg': 'thigh.L', 'J_Roll_L_Elbow': 'uarm.L',
                          'J_Roll_L_Hand': 'farm.L', 'J_Roll_L_LowerArm': 'farm.L'})       # their parents'

    def test_rigify_def_bones_hung_from_its_controls_are_loose(self):
        a, deform, m, gmap, _, _, drive = self.found('rigify')
        self.assertEqual(bonemap.helpers(gmap, a['bones'], set(deform), twin=bonemap.counterpart(m)), {})
        loose = {k: bs for k, bs in bonemap.loose(gmap, a['bones'], drive).items() if bs}
        self.assertEqual(loose, {'hips': ['DEF-spine', 'DEF-pelvis.L', 'DEF-pelvis.R'],
                                 'spine': ['DEF-shoulder.L', 'DEF-shoulder.R', 'DEF-breast.L', 'DEF-breast.R'],
                                 **{k + s: ['DEF-' + b + '.' + s] for s in 'LR' for k, b in (('uarm.', 'upper_arm'), ('thigh.', 'thigh'))}})
        kit = bonemap.rides(gmap, a['bones'])
        self.assertEqual((kit['DEF-forearm.L.001'], kit['DEF-toe.R'], kit['ORG-upper_arm.L'], kit['root']),
                         ('farm.L', 'foot.R', None, None))
        self.assertEqual(sorted(b for b in deform if kit[b] is None), [])            # every DEF bone rides a kit bone
        twin = bonemap.counterpart(m)
        self.assertEqual((twin('ORG-hand.L'), twin('MCH-hand.L'), twin('DEF-ORG-x')), ('DEF-hand.L', 'MCH-hand.L', 'DEF-ORG-x'))
        self.assertEqual(bonemap.rides(gmap, a['bones'], twin)['ORG-upper_arm.L'], 'uarm.L')   # by its DEF twin

    def test_rigify_human_face_rides_the_head_and_fingers_the_hand(self):
        """The Human meta-rig's rig: its face DEF bones hang from ORG-face (it never moves once its constraints are gone),
        so they join the head by their counterpart (ORG-spine.006's DEF twin) and are loose; its fingers hang from
        ORG-palm, a child of DEF-hand, so they ride the hand as they are; no DEF bone rides nothing"""
        a, deform, m, gmap, _, _, drive = self.found('rigify-human')
        got = bonemap.helpers(gmap, a['bones'], set(deform), twin=bonemap.counterpart(m))
        self.assertEqual(set(got.values()), {'head'})
        self.assertIn('DEF-forehead.L', got)
        self.assertEqual([b for b in got if 'f_' in b or 'thumb' in b or 'palm' in b], [])
        for b, k in got.items():
            gmap[k].append(b)
        kit = bonemap.rides(gmap, a['bones'])
        self.assertEqual((kit['DEF-f_index.03.L'], kit['DEF-thumb.01.R'], kit['DEF-palm.02.L']), ('hand.L', 'hand.R', 'hand.L'))
        self.assertEqual(sorted(b for b in deform if kit[b] is None), [])
        loose = bonemap.loose(gmap, a['bones'], drive)
        self.assertEqual(sorted(loose['head']), sorted(got))                         # each face bone placed from the head
        self.assertEqual((loose['hand.L'], loose['neck']), ([], []))

    def test_meshy_and_mixamo_have_only_their_hips_loose(self):
        for family, hips in (('meshy', 'Hips'), ('mixamo', 'mixamorig:Hips')):
            a, deform, m, gmap, _, _, drive = self.found(family)
            self.assertEqual(bonemap.helpers(gmap, a['bones'], set(deform)), {}, family)
            self.assertEqual({k: bs for k, bs in bonemap.loose(gmap, a['bones'], drive).items() if bs}, {'hips': [hips]}, family)

    def test_the_scene_counts_each_bone_as_its_map_does(self):
        """kit/cast.py's kit_of(), from the driven and loose bones alone (what rig.py --extents and figure_check.py read a
        skin's weights by), is the map's own answer (rides()) for every deform bone of every family: helpers, fingers, twist
        segments and extra spine bones included"""
        for family in ('meshy', 'mixamo', 'vrm', 'rigify', 'rigify-human'):
            a, deform, m, gmap, _, _, drive = self.found(family)
            for b, k in bonemap.helpers(gmap, a['bones'], set(deform), a.get('constraints'), bonemap.counterpart(m)).items():
                gmap[k].append(b)
            loose = bonemap.loose(gmap, a['bones'], drive)
            rc = {k: {'bone': drive[k], 'quaternion': [1, 0, 0, 0], 'loose': {b: [1, 0, 0, 0] for b in loose[k]}} for k in body.BONES}
            got, want = cast.kit_of(cast.drives(rc)[2], a['bones']), bonemap.rides(gmap, a['bones'])
            self.assertEqual({b: got[b] for b in deform}, {b: want[b] for b in deform}, family)

    def test_a_rig_left_in_its_own_rest_is_misposed(self):
        """misposed(), what rig.py --extents asks of a posed rig: the kit's rest pose passes against the mirrored record,
        also from a pair as far from mirrored as the rig allows; the rig's own rest (a T: the pose never took) is refused,
        its hands the worst, and so is one arm left in it"""
        for family in ('meshy', 'mixamo', 'vrm', 'rigify'):
            a, _, m, _, _, alias, _ = self.found(family)
            rest = bonemap.kit_joints(m, {n: a['heads'][b] for n, b in alias.items()}, lambda k: [])
            height = max(h[2] for h in a['heads'].values()) * 1.1
            heads = lambda j: {k: h for k, (h, _) in j.items()}
            target = bonemap.hang_legs(body.hang_arms(rest))
            record = bonemap.symmetrise(target)[0]
            self.assertIsNone(bonemap.misposed(heads(target), record, height), family)
            why = bonemap.misposed(heads(rest), record, height)
            self.assertRegex(why or '', r'the most hand\.[LR] by', family)
            self.assertIn('hand.L', bonemap.misposed(dict(heads(target), **{'hand.L': rest['hand.L'][0]}), record, height), family)
            by = 0.999 * bonemap.MIRROR_MAX * height                      # one arm that far from mirrored, on every axis
            lop = dict(target, **{'farm.L': tuple([abs(x) + by, y + by, z + by] for x, y, z in target['farm.R'])})
            self.assertIsNone(bonemap.misposed(heads(lop), bonemap.symmetrise(lop)[0], height), family)


class Trails(unittest.TestCase):
    PARENTS = {'mixamorig:Hips': None, 'mixamorig:Head': 'mixamorig:Hips', 'mixamorig:LeftEar1': 'mixamorig:Head', 'mixamorig:LeftEar2': 'mixamorig:LeftEar1', 'mixamorig:RightEar1': 'mixamorig:Head',
               'mixamorig:Tail1': 'mixamorig:Hips', 'mixamorig:Tail2': 'mixamorig:Tail1', 'tip': 'mixamorig:Tail2', 'tuft': 'mixamorig:Tail1'}
    EXTRA = [b for b in PARENTS if b not in ('mixamorig:Hips', 'mixamorig:Head')]
    names = lambda self, name: list(bonemap.trails([name], {'Head': None, name: 'Head'}, {name}))

    def test_ears_and_tails_are_found_by_name(self):
        self.assertEqual(bonemap.trails(self.EXTRA, self.PARENTS, set(self.PARENTS)), {
            'ear.L': {'kind': 'ear', 'bones': ['mixamorig:LeftEar1', 'mixamorig:LeftEar2']}, 'ear.R': {'kind': 'ear', 'bones': ['mixamorig:RightEar1']},
            'tail': {'kind': 'tail', 'bones': ['mixamorig:Tail1', 'mixamorig:Tail2', 'tip']}})
        for name, found in (('ear_01.L', 'ear.L'), ('TAIL_01', 'tail'), ('EarR', 'ear.R'), ('LEFTEAR', 'ear.L'), ('RIGHTEAR2', 'ear.R'), ('LEFT_EAR', 'ear.L')): self.assertEqual(self.names(name), [found], name)

    def test_hair_clothes_and_jewellery_are_none(self):
        for name in ('Rear', 'Gear', 'Tear', 'Ponytail', 'PonyTail1', 'pony_tail', 'TwinTail_L', 'PigTail.R', 'CoatTail_L', 'ShirtTail', 'EarRing', 'ear_pendant_L', 'EarBud.L', 'EarPhone'): self.assertEqual(self.names(name), [], name)

    def test_only_what_the_kit_does_not_drive_and_what_has_skin(self):
        self.assertEqual(bonemap.trails([], self.PARENTS, set(self.PARENTS)), {}); self.assertEqual(bonemap.trails(self.EXTRA, self.PARENTS, set()), {})
        self.assertEqual(bonemap.trails(self.EXTRA, self.PARENTS, {'mixamorig:LeftEar1'}), {'ear.L': {'kind': 'ear', 'bones': ['mixamorig:LeftEar1']}}, 'an end bone without skin')

    def test_a_rigify_human_has_none(self):
        """its controls are called ORG-ear.L, ear.L, ear.L.002 ...; its DEF bones move the skin, and those of the face ride the head"""
        a, deform, _ = armature('rigify-human'); parents, deform = a['bones'], set(deform); m, gmap, extra, _ = bonemap.detect(list(parents))
        help_ = bonemap.helpers(gmap, parents, deform, None, bonemap.counterpart(m)); extra = [b for b in extra if b not in help_]
        self.assertTrue([b for b in extra if 'ear' in bonemap.words(b)], 'there are such names'); self.assertEqual(bonemap.trails(extra, parents, deform), {})

    def test_two_tails_have_two_names(self):
        self.assertEqual(list(bonemap.trails(['TailA', 'TailB'], {'Hips': None, 'TailA': 'Hips', 'TailB': 'Hips'}, {'TailA', 'TailB'})), ['tail', 'tail2'])

    def test_named_and_dropped_by_hand(self):
        parents = {'Head': None, 'Lug1': 'Head', 'Lug2': 'Lug1', 'Tail': 'Head', 'EarL': 'Head'}; of = lambda *given: bonemap.trails([b for b in parents if b != 'Head'], parents, set(parents), given)
        self.assertEqual(of('ear.R=Lug1,Lug2')['ear.R'], {'kind': 'ear', 'bones': ['Lug1', 'Lug2']}); self.assertEqual(set(of('ear.R=Lug1,Lug2')), {'ear.L', 'ear.R', 'tail'}); self.assertEqual(set(of('tail=')), {'ear.L'})
        self.assertEqual(of('none'), {}); self.assertEqual(set(of('none', 'tail=Lug1')), {'tail'}); self.assertEqual(of('tail2=EarL')['tail2']['kind'], 'tail'); self.assertNotIn('ear.L', of('tail2=EarL'), 'a bone is in one chain'); self.assertEqual(of('hair.bun=Lug1,Lug2')['hair.bun'], {'kind': 'hair', 'bones': ['Lug1', 'Lug2']})
        for given, says in (('wing=Lug1', 'ear.L, ear.R, tail or hair.L'), ('tail', 'drops one'), ('ear.R=', 'no such ear or tail'), ('ear.R=Lug9', 'no bone Lug9'), ('ear.R=Head', 'drives Head itself'), ('ear.R=Lug2,Lug1', 'does not hang on')):
            with self.assertRaisesRegex(MapError, says): of(given)

    def test_how_one_is_held(self):
        found = bonemap.trails(self.EXTRA, self.PARENTS, set(self.PARENTS)); held = bonemap.held(found, ['tail=-30:-10,-20:0,0:15'])
        self.assertEqual(held['tail']['rest'], [[-30, -10], [-20, 0], [0, 15]]); self.assertNotIn('rest', found['tail']); self.assertEqual(held['ear.L'], found['ear.L']); self.assertEqual(bonemap.held(found, None), found)
        for given, says in (('nose=1:1', 'no such ear or tail'), ('tail=1:1', 'each of its 3 bones'), ('tail=1:1,2,3:3', 'each of its 3 bones'), ('tail', 'each of its 3 bones'), ('ear.R=200:0', 'each of its 1 bones')):
            with self.assertRaisesRegex(MapError, says): bonemap.held(found, [given])


if __name__ == '__main__':
    unittest.main()
