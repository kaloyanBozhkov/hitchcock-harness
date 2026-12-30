"""Offline tests of the size check (precheck.py, body.shot_size()): the name goes by how much of an adult's body the frame holds, and with a
big head by how large the face is, in the warning and in the kit's line.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/previz/test_precheck.py [-v]
The scene's facts are made up here; the films are temporary."""
import json, os, subprocess, sys, tempfile, unittest
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from kit import body


class Names(unittest.TestCase):
    def test_an_adults_go_by_the_frame_heights(self):
        for fill, name in ((7.0, 'extreme close-up'), (6.5, 'extreme close-up'), (3.4, 'close-up'), (2.3, 'medium close-up'), (2.29, 'medium'), (1.45, 'medium'), (0.85, 'full'), (0.84, 'wide'), (0.0, 'wide')):
            self.assertEqual(body.shot_size(fill), name, fill)

    def test_a_big_heads_go_by_the_face(self):
        """what close_up() and two_shot() measure on the cute and the blocky baker, whatever of the body shows"""
        for fill, face, name in ((1.07, 0.397, 'medium close-up'), (1.37, 0.397, 'medium close-up'), (0.88, 0.249, 'medium'), (0.77, 0.263, 'medium'), (0.4, 0.14, 'full'), (0.2, 0.07, 'wide')):
            self.assertEqual(body.shot_size(fill, face), name, (fill, face))
        self.assertEqual(body.shot_size(1.0), body.shot_size(1.0, body.ADULT_HEAD), 'an adult\'s face as large gives the same name')

    def test_which_head_is_big(self):
        self.assertFalse(body.big_head(body.MANNEQUIN))
        for name, big in (('cute', True), ('blocky', True)):
            with open(os.path.join(HERE, 'fixtures', 'talking', name + '.json')) as fh: d = json.load(fh)
            self.assertEqual(body.big_head(body.from_record(d['proportions'], d['height'], d['extents'], d['rigid'])), big, name)


class Check(unittest.TestCase):
    def run_it(self, size, fill, face=None):
        """(the size warnings, the kit's line) of a film of one shot"""
        with tempfile.TemporaryDirectory() as film:
            fig = dict(head=[0.5, 0.3, 2.0], eyes=[0.5, 0.3, 1.9], in_frame=True, head_px=300.0, face_to_lens=0.0, look='into the lens', look_x=0.0, dist=2.0, height=1.0, fill=fill, hands={}, **({'face': face} if face else {}))
            shot = dict(id='1', t0=0.0, t1=4.0, in_frame=['ANNA'], subject='ANNA', focus='ANNA', size=body.shot_size(fill, face), fill=fill, **({'face': face} if face else {}), diag=38, lens_ff_mm=60, cam=[0, -2, 1],
                        yaw=90.0, pitch=0.0, facing='N', move=False, handheld=False, board='', moments=[dict(t=t, figures={'ANNA': fig}, seen={'ANNA': True}) for t in (0.1, 2.0, 3.9)], panels=[])
            facts = dict(generation='S1', title='', duration=4.0, ratio='9:16', res=[1080, 1920], written='2026-12-26T00:00:00', script=None, built_from={}, shots=[shot], panels=[], moves=[], lines=[], people={'ANNA': dict(height=1.0, tag='ANNA')})
            for p, text in (('previz/S1/S1-facts.json', json.dumps(facts)), ('generations/S1/S1-scene.md', '# S1\n\n### SHOT 1 (0.0 to 4.0 s)\n**Size:** %s of Anna\nShe looks into the lens.\n' % size)):
                os.makedirs(os.path.join(film, os.path.dirname(p)), exist_ok=True)
                with open(os.path.join(film, p), 'w') as fh: fh.write(text)
            r = subprocess.run([sys.executable, os.path.join(HERE, 'precheck.py'), film, 'S1', '--write', '--json', os.path.join(film, 'out.json')], capture_output=True, text=True); self.assertIn(r.returncode, (0, 1), r.stderr); self.assertIn('PRECHECK', r.stdout, r.stderr)
            with open(os.path.join(film, 'out.json')) as fh: items = json.load(fh)['items']
            with open(os.path.join(film, 'generations/S1/S1-scene.md')) as fh: line = next(x for x in fh if x.startswith('*Previz numbers'))
            return [x['msg'] for x in items if x['check'] == 'size'], line

    def test_a_chibis_close_shot_is_one(self):
        for size in ('medium close-up', 'close-up'):
            said, line = self.run_it(size, 1.07, 0.397); self.assertEqual(said, [], size)
        self.assertIn('medium close-up of ANNA (its face fills 40 % of the frame\'s height)', line)
        self.assertTrue(self.run_it('medium close-up', 0.4, 0.14)[0], 'one that is far off still shows')

    def test_an_adults_keeps_its_names(self):
        said, line = self.run_it('close-up', 1.07); self.assertIn('the frame is a full: ANNA makes 1.1 frame heights', said[0]); self.assertIn('full of ANNA (1.1 frame heights)', line)
        self.assertEqual(self.run_it('medium close-up', 2.27)[0], [])


class Moments(unittest.TestCase):
    """a Blender film's scene file says what it took from the shelf; the reminder stops nothing"""
    def run_it(self, line, brief='- Video: Blender, style cute', facts=None):
        with tempfile.TemporaryDirectory() as film:
            for p, text in (('brief.md', '# The Spoon\n\n- Title: The Spoon\n%s\n' % brief), ('generations/S1/S1-scene.md', None if line is None else '# S1\n\n%s\n\n### SHOT 1\nShe waits.\n' % line),
                            ('previz/S1/S1-facts.json', json.dumps(dict(dict(generation='S1', title='', duration=4.0, ratio='9:16', res=[1080, 1920], written='2026-12-30T00:00:00', script=None, built_from={}, shots=[], panels=[], moves=[], lines=[], people={}), **(facts or {}))))):
                if text is None: continue
                os.makedirs(os.path.join(film, os.path.dirname(p)), exist_ok=True)
                with open(os.path.join(film, p), 'w') as fh: fh.write(text)
            r = subprocess.run([sys.executable, os.path.join(HERE, 'precheck.py'), film, 'S1'], capture_output=True, text=True); self.assertIn('PRECHECK S1', r.stdout, r.stderr); return r.stdout, r.returncode

    def test_a_scene_file_without_the_line(self):
        for line in ('', 'Moments:', '**Moments:**', '`Moments:`', 'Moments: …', 'Moments: ?', 'Moments: -', 'Moments:\n- ', 'Moments:\n\nShe waits.', 'The moments: she waits', '## Shots'):
            out, code = self.run_it(line); self.assertIn('WARN  moments S1-scene.md: no "Moments:" line', out, line); self.assertIn('1 warning(s) (moments 1)', out); self.assertEqual(code, 0, line)
        late = dict(lines=[dict(who='ANNA', text='one two three four five six seven', t=[0.0, 0.5])]); out, code = self.run_it('', facts=late); self.assertIn('moments 1', out); self.assertIn('timing 1', out); self.assertEqual(code, 1)     # another one counts as ever

    def test_with_it_or_not_asked(self):
        with open(os.path.join(HERE, '..', '..', '..', 'recipes', 'blender-film.md'), encoding='utf-8') as fh: shown = [l.strip() for l in fh if l.startswith('`Moments: ')]
        self.assertTrue(shown)
        for line in (*shown, *(l.strip('`') for l in shown), 'Moments: none', '`Moments: none`', '_Moments:_ none', '### Moments: none', '+ Moments: none', 'Moments:\n- thought-bubble (V02)\n- new: a wave', '**Moments:**\n* none', '**Moments:** thought-bubble', '- **Moments**: none', 'moments: new: a wave, as nobody waves there'): self.assertNotIn('moments', self.run_it(line)[0].replace(line, ''), line)
        self.assertNotIn('moments', self.run_it('', '- Aspect ratio: 9:16')[0]); self.assertNotIn('moments', self.run_it('', '- Video: Blender, style cute\n- Video for S1: Higgsfield')[0]); self.assertIn('moments', self.run_it('', '- Video for S1: Blender, style cute')[0])
        self.assertNotIn('moments', self.run_it(None)[0])                                              # no scene file at all


if __name__ == '__main__':
    unittest.main()
