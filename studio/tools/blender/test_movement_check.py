"""Tests of the check a movement passes on its way into the library, tools/blender/movement_check.py: what is held against it and what is the body's own; the
answer for a body; and a body kept from a film. The numbers themselves are test_take_check.py's.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_movement_check.py [-v]
Plain Python. The whole of it on the three bodies takes a Blender and the library's bodies: movement_check.py wave."""
import json, os, shutil, sys, tempfile, unittest
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import movement_check as C, style
CASES = [('standing', 1), ('the other side', 145), ('walking', 289)]


def number(name, *spans, limit=0.02, value=0.0, frame=1, hand=None, **more):
    """take_check.py's number, past its limit in spans: (first, last, value). hand: which one's"""
    apart = {'apart': {f'the {hand} hand': [[f, v] for a, b, v in spans for f in range(a, b + 1)]}} if hand and spans else {}
    return dict(name=name, who='BODY', value=value, limit=limit, unit='m', ok=not spans, frame=frame, frames=[[a, b] for a, b, _ in spans], values=[[v] * (b - a + 1) for a, b, v in spans], **apart, **more)
def said(*N, bare=(), lines=(), record=(), fades=()): return C.answer(dict(numbers=list(N)), dict(numbers=list(bare)), CASES, lines, record, fades)


class Answers(unittest.TestCase):
    def test_a_clean_one_suits(self):
        self.assertEqual(said(number('hand_depth'), number('face_covered', limit=0.01))['answer'], 'suits'); self.assertEqual(said(number('jump'), record=[dict(short=True)])['answer'], 'suits in its short way')

    def test_what_is_held_against_it(self):
        for n, words in ((number('hand_depth', (150, 153, 0.05), hand='left'), 'the other side: hand_depth 0.05 m at frame 150 (limit 0.02): the left hand'), (number('touch_gap', (20, 20, 0.05)), 'standing: touch_gap'), (number('foot_slide', (300, 310, 0.09)), 'walking: foot_slide')):
            A = said(n); self.assertEqual(A['answer'], "doesn't suit"); self.assertTrue(A['why'][0].startswith(words), A['why'])
        self.assertEqual(said(number('blown', (1, 144, 0.5)), number('framing', (1, 5, 0.9)))['answer'], 'suits', 'a test scene\'s light and framing say nothing')

    def test_the_bodys_own_faults_are_not_the_movements(self):
        bare = [number('hand_rests', (1, 100, 0.063), limit=0.04, hand='right')]; N = lambda *span, hand='right': said(number('hand_depth', span, hand=hand), bare=bare)['answer']
        self.assertEqual(N(15, 17, 0.0628), 'suits', 'it leaves the pose the body has anyway'); self.assertEqual(N(15, 17, 0.09), "doesn't suit", 'deeper than that is the movement\'s'); self.assertEqual(N(300, 303, 0.05), "doesn't suit", 'the body is clean there')

    def test_a_hand_that_comes_to_rest_where_it_always_rests(self):
        """3 cm in the body holds for a hand at rest; the movement's last frames, on the way there, are measured by the stricter limit"""
        bare = [dict(number('hand_rests', limit=0.04), apart={'the right hand': [[f, 0.026] for f in range(289, 400)]})]
        self.assertEqual(said(number('hand_depth', (310, 312, 0.026), hand='right'), bare=bare)['answer'], 'suits'); self.assertEqual(said(number('hand_depth', (310, 312, 0.026), hand='left'), bare=bare)['answer'], "doesn't suit")

    def test_the_swing_of_a_walking_arm(self):
        """a hand let go of joins the walk's own swing a quarter of a second early or late, no more; while it is held only what is there on that frame counts"""
        bare = [number('hand_depth', (356, 360, 0.05), hand='right')]; early = lambda n, **k: said(number('hand_depth', (356 - n, 356 - n, 0.05), hand='right'), bare=bare, **k)['answer']; out = dict(fades=[(340, 356)])
        self.assertEqual([early(n, **out) for n in (1, 6, 7)], ['suits', 'suits', "doesn't suit"]); self.assertEqual([early(n) for n in (1, 2, 6)], ['suits', "doesn't suit", "doesn't suit"])
        T = dict(fps=24, movements=[dict(t=[1.0, 3.0], speed=0.5), dict(t=[5.0, 6.0], speed=1.0)]); self.assertEqual(C.fades({'in': 0.25, 'out': 0.5}, T), [(25, 37), (49, 73), (121, 127), (133, 145)]); self.assertEqual(C.fades({}, T)[2], (121, 127), 'the format\'s own')

    def test_a_fault_of_the_bodys_own_excuses_no_other(self):
        """a walk that has one hand in the body hides neither the other hand nor the same one later"""
        bare = [number('hand_depth', (289, 320, 0.06), hand='left')]; both = number('hand_depth', (289, 320, 0.06), hand='left'); both['apart']['the right hand'] = [[f, 0.05] for f in range(300, 306)]
        A = said(both, bare=bare); self.assertEqual([w[:63] for w in A['why']], ['walking: hand_depth 0.05 m at frame 300 (limit 0.02): the right']); self.assertEqual(said(number('hand_depth', (400, 403, 0.05), hand='left'), bare=bare)['answer'], "doesn't suit")

    def test_a_hand_before_the_face_on_any_frame(self):
        """a take's judge lets half a second pass; the library doesn't"""
        A = said(number('face_covered', limit=0.01, value=0.2, frame=300, note='the right hand')); self.assertEqual((A['answer'], A['why'][0][:21]), ("doesn't suit", 'walking: face_covered'))

    def test_what_play_said(self):
        self.assertEqual(said(lines=['previz kit: WARN facepalm does not suit BODY: its arm is 9 cm too short for its brow'])['why'], ['facepalm does not suit BODY: its arm is 9 cm too short for its brow'])
        A = said(lines=['previz kit: BODY plays wave 0.60-2.80 s, its right hand (film), slowed to 0.95 of the speed asked for: a hand would jump']); self.assertEqual((A['answer'], len(A['notes'])), ('suits', 1))


class Bodies(unittest.TestCase):
    def setUp(self):
        scratch = os.path.join(style.STUDIO, 'scratch.nosync'); os.makedirs(scratch, exist_ok=True); self.d = tempfile.mkdtemp(prefix='bodies-', dir=scratch); self.addCleanup(shutil.rmtree, self.d, True)
        self.addCleanup(setattr, C, 'OURS', C.OURS); C.OURS = os.path.join(self.d, 'repo', '.claude', 'worktrees', 'one', 'tools', 'bodies')

    def test_a_body_is_kept_whole_and_the_film_is_left_alone(self):
        film = os.path.join(self.d, 'film'); v = os.path.join(film, 'cast', 'C01-zed', 'model', 'v2')
        for rel, words in (('model.json', '{}'), ('C01-model-v2.blend', 'x'), ('check/extents.json', '{}'), ('preview/old.blend', 'x')): p = os.path.join(v, rel); os.makedirs(os.path.dirname(p), exist_ok=True); open(p, 'w').write(words)
        os.makedirs(os.path.join(film, 'blender')); open(os.path.join(film, 'blender', 'style.json'), 'w').write('{"id": "cute"}'); before = sorted(os.walk(film))
        pin = dict(cid='C01', version=2, file=os.path.join(v, 'model.json'), dir=v, data=dict(height=1.0, name='Zed', provenance={'kind': 'generated'})); was = C.cast.pinned; C.cast.pinned = lambda f, tag: pin if tag == 'ZED' else None; self.addCleanup(setattr, C.cast, 'pinned', was)
        C.keep('cute', film, 'zed'); at = C.body_at('cute'); self.assertEqual(at, os.path.join(C.OURS, 'cute'))
        with open(os.path.join(at, 'blender', 'cast.json')) as fh: self.assertEqual(json.load(fh), {'cast': {'BODY': {'cid': 'C01', 'version': 2}}})
        self.assertTrue(os.path.isfile(os.path.join(at, 'cast', 'C01-zed', 'model', 'v2', 'check', 'extents.json'))); self.assertFalse(os.path.exists(os.path.join(at, 'cast', 'C01-zed', 'model', 'v2', 'preview'))); self.assertEqual(sorted(os.walk(film)), before)
        with self.assertRaisesRegex(C.movement.NoMovement, 'no BOB'): C.keep('cute', film, 'bob')
        with self.assertRaisesRegex(C.movement.NoMovement, r'^no blocky and no adult test body yet\. Make each from .*movement_check\.py body blocky --film <film> --tag <its tag>$'): C.check('wave', ['cute', 'blocky', 'adult'])

    def test_a_stopped_run_leaves_no_body_behind(self):
        os.makedirs(os.path.join(C.OURS, 'cute')); self.addCleanup(setattr, C, 'OUT', C.OUT); C.OUT = os.path.join(self.d, 'out'); import take
        self.addCleanup(setattr, take, 'run', take.run); take.run = lambda *a, **k: (1, ['Error: stopped'])
        with self.assertRaisesRegex(C.movement.NoMovement, 'stopped'): C.check('wave', ['cute'])
        self.assertEqual(os.listdir(os.path.join(C.OUT, 'wave')), [])

    def test_a_worktree_takes_the_main_checkouts(self):
        main = os.path.join(self.d, 'repo', 'tools', 'bodies'); self.assertEqual(C.homes(C.OURS), [C.OURS, main]); self.assertEqual(C.homes('/repo/studio/bodies'), ['/repo/studio/bodies']); self.assertIsNone(C.body_at('cute'))
        os.makedirs(os.path.join(main, 'cute')); self.assertEqual(C.body_at('cute'), os.path.join(main, 'cute'))
        os.makedirs(os.path.join(C.OURS, 'cute')); self.assertEqual(C.body_at('cute'), os.path.join(C.OURS, 'cute'), 'its own first')


if __name__ == '__main__':
    unittest.main()
