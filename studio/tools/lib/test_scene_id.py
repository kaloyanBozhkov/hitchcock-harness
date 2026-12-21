"""Offline tests of part-numbered scene ids (S2.1) in the kit: the shared helper, land.py, record_sent.py,
script_md.py and make_script_json.py's --skip keys.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/lib/test_scene_id.py [-v]
Each tool case builds a tiny film in a folder of its own under the studio's scratch.nosync/ (a one-second clip made by
ffmpeg, no network, no spend) and runs the tool on it; the folder is removed after."""
import json, os, shutil, subprocess, sys, tempfile, unittest
sys.dont_write_bytecode = True
LIB = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(LIB)
sys.path.insert(0, LIB)
import scene_id, script_md
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
SCRATCH = os.path.join(os.path.dirname(TOOLS), 'scratch.nosync')


def tmpdir(prefix):
    os.makedirs(SCRATCH, exist_ok=True)
    return tempfile.mkdtemp(prefix=prefix, dir=SCRATCH)


def wjson(obj, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w') as fh: json.dump(obj, fh)


def rjson(path):
    with open(path) as fh: return json.load(fh)


def run(*args):
    r = subprocess.run([sys.executable] + list(args), capture_output=True, text=True, env=ENV)
    return r.returncode, r.stdout + r.stderr


class Helper(unittest.TestCase):
    def test_ids(self):
        for s in ('S2', 'S2b', 'S2.1', 'S2.1b', 'S10', 'S2B'):
            self.assertTrue(scene_id.is_scene_id(s), s)
        for s in ('S', 'S2.', 'S2.1.1', 'S2bb', 'FIX-door-S4', 's2', 'S2-take1', 'C01', 'S\u0663', 'S2.\u0661'):   # ASCII digits only, as the app's
            self.assertFalse(scene_id.is_scene_id(s), s)
        self.assertEqual(scene_id.parse_scene_id('S2.1b'), (2, 1, 'b'))
        self.assertEqual(scene_id.parse_scene_id('S2'), (2, None, None))
        self.assertEqual([scene_id.parse_scene_id('S\u0663'), scene_id.scene_id_key('s\u0663'), scene_id.scene_lineage('S\u0663b')], [None, None, []])

    def test_key_and_lineage(self):
        self.assertEqual([scene_id.scene_id_key(s) for s in ('s3', 'S03', 'S2.1B', 'S02.01b', 'x3', 'S2.1.1', None)],
                         ['S3', 'S3', 'S2.1b', 'S2.1b', None, None, None])
        self.assertEqual([scene_id.scene_lineage(s) for s in ('S2.1b', 'S2b', 'S2.1', 'S2', 's02.1B', 'FIX-door-S2')],
                         [['S2.1b', 'S2.1', 'S2'], ['S2b', 'S2'], ['S2.1', 'S2'], ['S2'], ['S2.1b', 'S2.1', 'S2'], []])

    def test_film_order(self):
        ids = ['S10', 'S2b', 'S3', 'FIX-door-S4', 'S2.10', 'S2', 'S2.2', 'S2.1', 'S1']
        self.assertEqual(sorted(ids, key=scene_id.scene_sort_key),
                         ['S1', 'S2', 'S2.1', 'S2.2', 'S2.10', 'S2b', 'S3', 'S10', 'FIX-door-S4'])

    def test_word_in_a_text(self):
        import re
        w = re.compile(r'(?:^|[^A-Za-z0-9])(' + scene_id.SCENE_WORD + ')')
        self.assertEqual(w.search('S2.1 · take 1').group(1), 'S2.1')
        self.assertEqual(w.search('S2 · take 1').group(1), 'S2')
        self.assertIsNone(w.search('S2b · take 1'))           # a lettered id is not read as a word, as before
        self.assertEqual(re.match(scene_id.FIX_NAME, 'FIX-door-S2.1-take1').group(0), 'FIX-door-S2.1-take1')

    def test_script_headings(self):
        d = tmpdir('sceneid-')
        try:
            p = os.path.join(d, 'script.md')
            with open(p, 'w') as fh:
                fh.write('## Script\n### S2 · one\n**BO:** "First."\n### S2.1 · split\n**BO:** "Second."\n'
                         '### S2b · lettered\n**BO:** "Third."\n### FIX-door-S2.1\n**BO:** "Fourth."\n')
            self.assertEqual([r['gen'] for r in script_md.lines(p)], ['S2', 'S2.1', 'S2b', 'FIX-door-S2.1'])
            film = os.path.join(d, 'film'); os.makedirs(os.path.join(film, 'generations'))
            shutil.copy(p, os.path.join(film, 'script.md'))
            code, out = run(os.path.join(TOOLS, 'release', 'make_script_json.py'), '--film', film, '--skip', 'S2.1')
            self.assertEqual(code, 0, out)
            got = rjson(os.path.join(film, 'social', 'script.json'))
            self.assertEqual([x['line'] for x in got], ['First.', 'Third.', 'Fourth.'])    # "S2.1" is the scene, not S2's line 1
            code, out = run(os.path.join(TOOLS, 'release', 'make_script_json.py'), '--film', film, '--skip', 'S2:1')
            got = rjson(os.path.join(film, 'social', 'script.json'))
            self.assertEqual([x['line'] for x in got], ['Second.', 'Third.', 'Fourth.'])
        finally:
            shutil.rmtree(d, ignore_errors=True)


def clip(path, secs=1):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'color=c=black:s=64x64:d={secs}', '-f', 'lavfi', '-i',
                    'anullsrc=r=48000:cl=mono', '-t', str(secs), '-shortest', '-c:v', 'libx264', '-c:a', 'aac', path], check=True)


class Land(unittest.TestCase):
    """land.py --kind take --id S2.1: the clip under generations/S2.1/, the take in S2.1's boards' place on the cut."""
    def setUp(self):
        self.film = os.path.join(tmpdir('landtest-'), 'film')
        wjson({'sections': []}, os.path.join(self.film, 'review', 'cards.json'))
        board = lambda cid, scene, at: {'id': cid, 'src': f'previz/{scene}/b.png', 'in': 0, 'out': 2, 'at': at, 'plan': 'board', 'scene': scene}
        wjson({'rev': 7, 'fps': 24, 'markers': [],
               'tracks': [{'id': 'V1', 'kind': 'video', 'clips': [board('b2', 'S2', 0), board('b21', 'S2.1', 2), board('b3', 'S3', 4)]},
                          {'id': 'A1', 'kind': 'audio', 'clips': []}]}, os.path.join(self.film, 'cut', 'working.json'))
        self.src = os.path.join(os.path.dirname(self.film), 'in.mp4'); clip(self.src)

    def tearDown(self):
        shutil.rmtree(os.path.dirname(self.film), ignore_errors=True)

    def test_part_lands_as_itself(self):
        code, out = run(os.path.join(TOOLS, 'film', 'land.py'), self.film, '--kind', 'take', '--id', 'S2.1', '--take', '1',
                        '--file', self.src, '--job', 'job-123456', '--title', 't', '--section', 's', '--drop-wait', '0')
        self.assertEqual(code, 0, out)
        dest = os.path.join(self.film, 'generations', 'S2.1', 'takes', 'take1', 'S2.1-take1-480p.mp4')
        self.assertTrue(os.path.isfile(dest), out)
        self.assertTrue(os.path.isfile(os.path.join(os.path.dirname(dest), 'S2.1-take1.jobid')))
        alma = os.path.join(self.film, 'cut', 'alma')
        drops = [f for f in os.listdir(alma) if f.endswith('.json')]
        self.assertEqual(len(drops), 1, out)
        drop = rjson(os.path.join(alma, drops[0]))
        v = next(t for t in drop['tracks'] if t['id'] == 'V1')['clips']
        self.assertEqual([c.get('scene') or c['takeRef']['scene'] for c in v], ['S2', 'S2.1', 'S3'], v)
        self.assertEqual([c['id'] for c in v], ['b2', 's2.1-take', 'b3'])        # S2's boards stay; S2.1's are replaced
        self.assertEqual(v[1]['at'], 2); self.assertEqual(v[1]['takeRef'], {'scene': 'S2.1', 'take': 'take 1'})
        self.assertIn('S2.1 take 1 took the place of its boards', out)

    def test_plain_and_lettered_unchanged(self):
        code, out = run(os.path.join(TOOLS, 'film', 'land.py'), self.film, '--kind', 'take', '--id', 'S2', '--take', '1',
                        '--file', self.src, '--job', 'job-123456', '--title', 't', '--section', 's', '--drop-wait', '0')
        self.assertEqual(code, 0, out); self.assertIn('S2 take 1 took the place of its boards', out)
        clip(self.src)
        code, out = run(os.path.join(TOOLS, 'film', 'land.py'), self.film, '--kind', 'take', '--id', 'S2b', '--take', '1',
                        '--file', self.src, '--job', 'job-654321', '--title', 't', '--section', 's', '--drop-wait', '0')
        self.assertEqual(code, 0, out); self.assertIn('S2b · take 1', out)   # a pick-up's lowercase letter is read as its scene's (S2), as the app reads it


class RecordSent(unittest.TestCase):
    """record_sent.py --id S2.1, and a holds list naming S2.1."""
    def setUp(self):
        self.film = os.path.join(tmpdir('senttest-'), 'film')
        pr = os.path.join(self.film, 'generations', 'S2.1', 'prompt')
        os.makedirs(pr)
        with open(os.path.join(pr, 'S2.1-prompt-v1.txt'), 'w') as fh: fh.write('SHOT 1: Maren waits.\n')
        wjson({'settings': {'mode': 'omni_reference', 'duration': 5}, 'media': [
            {'kind': 'IMAGE', 'tag': 'NIA', 'file': 'cast/C01/pick.png', 'n': 1, 'role': 'image_references'}]},
            os.path.join(pr, 'S2.1-media-v1.json'))
        wjson([{'role': 'image_references', 'value': 'id-nia'}], os.path.join(pr, 'S2.1-take-medias-v1.json'))
        wjson({'cast/C01/pick.png': {'media_id': 'id-nia'}}, os.path.join(self.film, 'generations', 'upload-registry.json'))
        wjson({'shots': [{'id': '1'}, {'id': '2'}]}, os.path.join(self.film, 'generations', 'S2.1', 'S2.1-shots.json'))
        self.holds = os.path.join(os.path.dirname(self.film), 'holds.json')

    def tearDown(self):
        shutil.rmtree(os.path.dirname(self.film), ignore_errors=True)

    def rec(self, *more):
        return run(os.path.join(TOOLS, 'takes', 'record_sent.py'), self.film, '--id', 'S2.1', '--take', '1', '--version', 'v1',
                   '--job', 'job-123456', *more)

    def test_part_is_recorded_under_its_own_name(self):
        wjson([{'scene': 'S2.1', 'shots': ['1', '2'], 'lines': ['Maren: wait'], 'continuous': True}], self.holds)
        code, out = self.rec('--holds', self.holds)
        self.assertEqual(code, 0, out)
        p = os.path.join(self.film, 'generations', 'S2.1', 'takes', 'take1', 'S2.1-take1-sent.json')
        r = rjson(p)
        self.assertEqual((r['take'], r['id'], r['holds'][0]['scene']), ('S2.1-take1', 'S2.1', 'S2.1'))
        self.assertEqual(r['prompt']['file'], 'generations/S2.1/prompt/S2.1-prompt-v1.txt')

    def test_holds_checks_the_parts_own_shots(self):
        wjson([{'scene': 'S2.1', 'shots': ['9'], 'lines': []}], self.holds)
        code, out = self.rec('--holds', self.holds, '--dry-run')
        self.assertNotEqual(code, 0); self.assertIn('S2.1 has no planned shot 9', out)

    def test_holds_still_refuses_a_non_scene(self):
        wjson([{'scene': 'S2.1.1', 'shots': ['1'], 'lines': []}], self.holds)
        code, out = self.rec('--holds', self.holds, '--dry-run')
        self.assertNotEqual(code, 0); self.assertIn('"scene" must be a scene id', out)
        for ok in ('S2', 'S2b'):
            wjson([{'scene': ok, 'shots': [], 'lines': [], 'new': 'x'}], self.holds)
            code, out = self.rec('--holds', self.holds, '--dry-run')
            self.assertEqual(code, 0, out)


if __name__ == '__main__':
    unittest.main()
