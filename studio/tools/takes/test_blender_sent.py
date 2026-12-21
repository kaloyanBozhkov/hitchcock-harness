"""Offline tests of a Blender take's record and landing: record_sent.py --backend blender (the settings file, the record,
the refusals, a re-run) and land.py --backend blender (the card line, the refusals), with a Higgsfield take recorded and
landed as before (fixtures/higgsfield-sent/, written by record_sent.py before it had --backend). The Blender cases start
from fixtures/blender-sent/film, and its record is fixtures/blender-sent/expected-S1-take1-sent.json, which the app's
scripts/sent-test.ts reads.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/takes/test_blender_sent.py [-v]
Each case builds a tiny film in a folder of its own under the studio's scratch.nosync/ (a one-second clip made by ffmpeg,
no network, no spend) and runs the tool on it; the folder is removed after."""
import json, os, shutil, subprocess, sys, tempfile, unittest
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
SCRATCH = os.path.join(os.path.dirname(TOOLS), 'scratch.nosync')
ENV = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
RECORD = os.path.join(HERE, 'record_sent.py')
LAND = os.path.join(TOOLS, 'film', 'land.py')
GOLDEN = os.path.join(HERE, 'fixtures', 'higgsfield-sent')
BLENDER = os.path.join(HERE, 'fixtures', 'blender-sent')
JOB = '3f2a9c1e-5b7d-4e8f-9a0b-1c2d3e4f5a6b'
HIGGS_JOB = 'aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee'
PROMPT = 'Anna sets the loaf down and looks at the door.'
TAKE1 = os.path.join('generations', 'S1', 'takes', 'take1')
SENT = os.path.join(TAKE1, 'S1-take1-sent.json')


def wjson(obj, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w') as fh: json.dump(obj, fh)


def rjson(path):
    with open(path) as fh: return json.load(fh)


SETTINGS = rjson(os.path.join(BLENDER, 'film', TAKE1, 'S1-take1-render.json'))


def read(path):
    with open(path, encoding='utf-8') as fh: return fh.read()


def run(*args):
    r = subprocess.run([sys.executable] + list(args), capture_output=True, text=True, env=ENV)
    return r.returncode, r.stdout, r.stderr


def clip(path, secs=1):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', f'color=c=black:s=64x64:d={secs}', '-f', 'lavfi', '-i',
                    'anullsrc=r=48000:cl=mono', '-t', str(secs), '-shortest', '-c:v', 'libx264', '-c:a', 'aac', path], check=True)


class Case(unittest.TestCase):
    """The Blender fixture film: the files the settings name, a spend.md row, the action text and the settings file in
    the take's folder."""
    def setUp(self):
        os.makedirs(SCRATCH, exist_ok=True)
        self.d = tempfile.mkdtemp(prefix='blendersent-', dir=SCRATCH)
        self.film = os.path.join(self.d, 'film')
        shutil.copytree(os.path.join(BLENDER, 'film'), self.film)
        self.prompt = os.path.join(self.film, TAKE1, 'S1-take1-action.txt')
        self.settings = os.path.join(self.film, TAKE1, 'S1-take1-render.json')

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def put(self, rel, body):
        p = os.path.join(self.film, rel)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'wb' if isinstance(body, bytes) else 'w') as fh: fh.write(body)
        return p

    def refused(self, *lines):
        """The run is refused with exactly these lines, exit 2, nothing written."""
        code, out, err = self.rec()
        self.assertEqual((code, err.splitlines()), (2, list(lines)), out + err)
        self.assertNotIn('S1-take1-sent.json', self.written())

    def rec(self, *more, job=JOB, settings=True, prompt=True):
        return run(RECORD, self.film, '--backend', 'blender', '--id', 'S1', '--take', '1', '--job', job,
                   *(['--settings', self.settings] if settings else []), *(['--prompt', self.prompt] if prompt else []), *more)

    def written(self):
        return os.listdir(os.path.join(self.film, 'generations', 'S1', 'takes', 'take1'))


class RecordSent(Case):
    def test_blender_record_shape(self):
        code, out, err = self.rec('--submitted', '2026-12-21T10:00:00Z')
        self.assertEqual(code, 0, out + err)
        self.assertEqual(out, read(os.path.join(BLENDER, 'expected-stdout.txt')))
        r, want = rjson(os.path.join(self.film, SENT)), rjson(os.path.join(BLENDER, 'expected-S1-take1-sent.json'))
        self.assertEqual(list(r), ['about', 'written_by', 'written', 'take', 'kind', 'id', 'take_number', 'job_id', 'submitted',
                                   'model', 'settings', 'settings_from', 'prompt', 'references', 'layout', 'lists', 'spend', 'differences'])
        r.pop('written'); want.pop('written')
        self.assertEqual(r, want)
        self.assertEqual((r['model'], r['references'], r['job_id'], r['take']), ('blender', [], JOB, 'S1-take1'))
        self.assertEqual(r['settings'], {**SETTINGS, 'final': False})
        self.assertEqual(list(r['settings']), list(SETTINGS) + ['final'])
        self.assertEqual((r['prompt']['text'], r['prompt']['version'], r['prompt']['chars'], r['prompt']['file']),
                         (PROMPT, None, len(PROMPT), 'generations/S1/takes/take1/S1-take1-action.txt'))
        self.assertEqual(r['layout'], {'previz_take': 'previz/S1/S1-previz-take-4.json', 'previz_take_number': 4, 'storyboard': None, 'storyboard_version': None})
        self.assertEqual(r['lists'], {'media_list': None, 'take_medias': None, 'settings': 'generations/S1/takes/take1/S1-take1-render.json'})
        self.assertEqual((r['spend'], r['differences']), ({'row': True, 'cost': '0 cr'}, []))
        self.assertEqual(read(os.path.join(self.film, TAKE1, 'S1-take1.jobid')), JOB + '\n')

    def test_blender_spend_row_missing(self):
        os.remove(os.path.join(self.film, 'spend.md'))
        code, out, err = self.rec()
        self.assertEqual(code, 0, out + err)
        r = rjson(os.path.join(self.film, SENT))
        self.assertEqual((r['spend'], r['differences']), ({'row': False}, ['no spend.md row with this job id yet (step 8 writes it at submission)']))
        self.assertTrue(out.endswith('  note: no spend.md row with this job id yet (step 8 writes it at submission)\n'), out)

    def test_blender_links_removed(self):
        self.put(os.path.join(TAKE1, 'S1-take1-action.txt'), 'Anna reads https://example.com/x?sig=1 aloud.\n')
        code, out, err = self.rec()
        self.assertEqual(code, 0, out + err)
        self.assertIn('warning: 1 link(s) found and removed from the record', out)
        r = rjson(os.path.join(self.film, SENT))
        self.assertEqual(r['prompt']['text'], 'Anna reads <link removed> aloud.')
        self.assertNotIn('example.com', read(os.path.join(self.film, SENT)))
        os.remove(os.path.join(self.film, SENT))
        wjson({**SETTINGS, 'set': 'https://example.com/set.blend?sig=2'}, self.settings)
        self.refused('--settings: set: a link, not a file')

    def test_blender_set_id_or_file(self):
        wjson({**SETTINGS, 'set': 'L01-bakery'}, self.settings)
        code, out, err = self.rec()
        self.assertEqual(code, 0, out + err)
        self.assertEqual(rjson(os.path.join(self.film, SENT))['settings']['set'], 'L01-bakery')
        os.remove(os.path.join(self.film, SENT))
        wjson({**SETTINGS, 'set': os.path.join(self.film, 'blender', 'sets', 'L01-bakery.blend')}, self.settings)
        code, out, err = self.rec()
        self.assertEqual(code, 0, out + err)
        self.assertEqual(rjson(os.path.join(self.film, SENT))['settings']['set'], 'blender/sets/L01-bakery.blend')
        os.remove(os.path.join(self.film, SENT))
        for home in ('/Users/anna/sets/bakery.blend', '~/sets/bakery.blend'):
            wjson({**SETTINGS, 'set': home}, self.settings)
            self.refused(f'--settings: set: {json.dumps(home)} is outside the film folder')
        wjson({**SETTINGS, 'set': 'gone.blend'}, self.settings)
        self.refused('--settings: set: no such file "gone.blend"')

    def test_blender_previz_take_is_the_takes_own(self):
        self.put('previz/S2/S2-previz-take-1.json', '{}')
        self.put('previz/S1/notes.json', '{}')
        for p in ('previz/S2/S2-previz-take-1.json', 'previz/S1/notes.json'):
            wjson({**SETTINGS, 'previz_take': p}, self.settings)
            self.refused(f'--settings: previz_take: {json.dumps(p)} is not a previz take of S1 (previz/S1/S1-previz-take-<n>.json)')

    def test_blender_integers_and_finite_numbers(self):
        wjson({**SETTINGS, 'samples': 16.0, 'fps': 24.0, 'style': {'id': 'blocky', 'version': 1.0},
               'cast': {'ANNA': {'cid': 'C01', 'version': 2.0, 'rig': 'auto_weights'}}}, self.settings)
        code, out, err = self.rec()
        self.assertEqual(code, 0, out + err)
        body = read(os.path.join(self.film, SENT))
        s = json.loads(body)['settings']
        self.assertEqual([type(x) for x in (s['samples'], s['fps'], s['style']['version'], s['cast']['ANNA']['version'])], [int] * 4)
        self.assertIn('"samples": 16,', body); self.assertIn('24 fps', out)
        os.remove(os.path.join(self.film, SENT))
        for bad in ('Infinity', 'NaN', '-Infinity'):
            self.put(os.path.join(TAKE1, 'S1-take1-render.json'), json.dumps(SETTINGS).replace('12.0', bad))
            self.refused(f'--settings: duration: a number above 0 (got {bad})')

    def test_blender_prompt_utf8_and_not_empty(self):
        self.put(os.path.join(TAKE1, 'S1-take1-action.txt'), 'Ana \xe9t\xe9\n'.encode('latin-1'))
        self.refused('--prompt: not UTF-8 text')
        self.put(os.path.join(TAKE1, 'S1-take1-action.txt'), ' \n\n')
        self.refused('--prompt: the action text is empty')

    def test_blender_settings_paths_relative_and_outside_refused(self):
        wjson({**SETTINGS, 'blend': os.path.join(self.film, 'blender', 'S1', 'S1-take1.blend'),
               'script': './previz/../previz/S1/S1.py'}, self.settings)
        code, out, err = self.rec()
        self.assertEqual(code, 0, out + err)
        s = rjson(os.path.join(self.film, SENT))['settings']
        self.assertEqual((s['blend'], s['script']), ('blender/S1/S1-take1.blend', 'previz/S1/S1.py'))
        os.remove(os.path.join(self.film, SENT)); os.remove(os.path.join(self.film, SENT.replace('-sent.json', '.jobid')))
        outside = os.path.join(self.d, 'outside.blend')
        with open(outside, 'w') as fh: fh.write('x')
        wjson({**SETTINGS, 'blend': outside, 'script': '../outside.blend', 'previz_take': 'https://example.com/p.json',
               'lipsync': {'mode': 'shapes', 'cues': ['blender/S1/none.json']}}, self.settings)
        code, out, err = self.rec()
        self.assertEqual(code, 2, out + err)
        self.assertEqual(err.splitlines(), [f'--settings: blend: {json.dumps(outside)} is outside the film folder',
                                            '--settings: script: "../outside.blend" is outside the film folder',
                                            '--settings: previz_take: a link, not a file',
                                            '--settings: lipsync.cues[1]: no such file "blender/S1/none.json"'])
        self.assertNotIn('example.com', out + err)
        self.assertNotIn('S1-take1-sent.json', self.written())

    def test_blender_settings_every_problem_named(self):
        bad = {k: v for k, v in SETTINGS.items() if k != 'fps'}
        bad.update(engine='octane', samples=0, colour='red', style={'id': 'Blocky'}, blend='blender/S1/gone.blend',
                   cast={'anna': {'cid': 'X1', 'version': 2, 'rig': 'auto_weights'}, 'BO': 'C02'}, final='yes')
        wjson(bad, self.settings)
        code, out, err = self.rec()
        self.assertEqual(code, 2, out + err)
        lines = err.splitlines()
        for want in ('--settings: engine: one of eevee, cycles, workbench (got "octane")',
                     '--settings: samples: an integer from 1 to 4096 (got 0)',
                     '--settings: colour: not a setting (the settings file has engine, samples, resolution, aspect_ratio, fps, '
                     'duration, style, blend, script, set, cast, lipsync, previz_take, final)',
                     '--settings: style.id: a style id (lower case, digits and hyphens) (got "Blocky")',
                     '--settings: style.version: missing (take.py writes every setting but final)',
                     '--settings: final: true or false (got "yes")',
                     '--settings: fps: missing (take.py writes every setting but final)',
                     '--settings: cast.anna: not a cast tag (upper case, digits and _, as ANNA)',
                     '--settings: cast.anna.cid: a character id (C01, C01a) (got "X1")',
                     '--settings: cast.BO: an object with cid, version, rig (got "C02")',
                     '--settings: blend: no such file "blender/S1/gone.blend"'):
            self.assertEqual(lines.count(want), 1, f'{want}\n{err}')
        self.assertEqual(len(lines), 11, err)
        self.assertNotIn('S1-take1-sent.json', self.written())
        for body, want in (('{ broken', '--settings: not JSON'), ('[1]', '--settings: a JSON object with engine')):
            self.put('generations/S1/takes/take1/S1-take1-render.json', body)
            code, out, err = self.rec()
            self.assertEqual(code, 2, out + err); self.assertTrue(err.startswith(want), err)

    def test_blender_refuses_higgsfield_args(self):
        code, out, err = self.rec('--version', 'v1', '--params', 'p.json', '--media-list', 'm.json', '--take-medias', 't.json',
                                  '--seed', '0', '--kind', 'element')
        self.assertEqual(code, 2, out + err)
        self.assertEqual(err.splitlines(), ['a Blender take has no prompt version: leave out --version',
                                            '--params is for a Higgsfield take', '--media-list is for a Higgsfield take',
                                            '--take-medias is for a Higgsfield take', '--seed is for a Higgsfield take',
                                            'a Blender film has no video elements'])
        code, out, err = self.rec(settings=False, prompt=False)
        self.assertEqual(code, 2, out + err)
        self.assertEqual(err.splitlines(), ['--settings is needed for a Blender take', '--prompt is needed for a Blender take'])
        self.prompt = os.path.join(self.d, 'action.txt')
        with open(self.prompt, 'w') as fh: fh.write(PROMPT)
        code, out, err = self.rec()
        self.assertEqual(code, 2, out + err); self.assertIn('--prompt: ', err); self.assertIn('is outside the film folder', err)
        self.assertNotIn('S1-take1-sent.json', self.written())

    def test_blender_job_must_be_uuid4(self):
        for job in ('job-123456', JOB.upper(), '3f2a9c1e-5b7d-1e8f-9a0b-1c2d3e4f5a6b', '3f2a9c1e-5b7d-4e8f-7a0b-1c2d3e4f5a6b'):
            code, out, err = self.rec(job=job)
            self.assertEqual((code, err), (2, f"--job: a Blender take's job id is a UUID v4 (got {job!r})\n"), job)
        self.assertNotIn('S1-take1-sent.json', self.written())

    def test_blender_rerun_same_ok_other_refused(self):
        code, out, err = self.rec('--submitted', '2026-12-21T10:00:00Z')
        self.assertEqual(code, 0, out + err)
        first = read(os.path.join(self.film, SENT))
        code, out, err = self.rec()
        self.assertEqual(code, 0, out + err)
        self.assertEqual(out, 'generations/S1/takes/take1/S1-take1-sent.json is there already with the same content\n')
        wjson({**SETTINGS, 'samples': 64}, self.settings)
        code, out, err = self.rec()
        self.assertEqual(code, 1, out + err); self.assertIn('a record is never written over', err)
        wjson(SETTINGS, self.settings)
        code, out, err = self.rec(job='0f2a9c1e-5b7d-4e8f-9a0b-1c2d3e4f5a6b')
        self.assertEqual(code, 1, out + err); self.assertIn(f'S1-take1.jobid holds another job ({JOB})', err)
        self.assertEqual(read(os.path.join(self.film, SENT)), first)

    def test_blender_holds_kept(self):
        holds = os.path.join(self.d, 'holds.json')
        wjson([{'scene': 'S1', 'shots': [], 'lines': ['Anna: Not today.'], 'new': 'a look at the door'}], holds)
        code, out, err = self.rec('--holds', holds)
        self.assertEqual(code, 0, out + err)
        r = rjson(os.path.join(self.film, SENT))
        self.assertEqual(r['holds'], [{'scene': 'S1', 'shots': [], 'lines': ['Anna: Not today.'], 'new': 'a look at the door'}])
        self.assertEqual(list(r).index('holds'), list(r).index('references') + 1)


class Higgsfield(unittest.TestCase):
    """A Higgsfield take is recorded as before: the fixture film gives the record and the output main's tool gave."""
    def setUp(self):
        os.makedirs(SCRATCH, exist_ok=True)
        self.d = tempfile.mkdtemp(prefix='higgssent-', dir=SCRATCH)
        self.film = os.path.join(self.d, 'film')
        shutil.copytree(os.path.join(GOLDEN, 'film'), self.film)

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_higgsfield_golden_unchanged(self):
        code, out, err = run(RECORD, self.film, '--kind', 'take', '--id', 'S1', '--take', '1', '--version', 'v3', '--job', HIGGS_JOB,
                             '--submitted', '2026-12-21T10:00:00Z', '--holds', os.path.join(GOLDEN, 'holds.json'))
        self.assertEqual(code, 0, out + err)
        self.assertEqual(out, read(os.path.join(GOLDEN, 'expected-stdout.txt')))
        got, want = rjson(os.path.join(self.film, SENT)), rjson(os.path.join(GOLDEN, 'expected-S1-take1-sent.json'))
        self.assertEqual(list(got), list(want))
        got.pop('written'); want.pop('written')
        self.assertEqual(json.dumps(got, indent=1, ensure_ascii=False), json.dumps(want, indent=1, ensure_ascii=False))

    def test_higgsfield_version_still_required(self):
        code, out, err = run(RECORD, self.film, '--id', 'S1', '--take', '1', '--job', HIGGS_JOB)
        self.assertEqual(code, 2, out + err)
        self.assertEqual(err.splitlines()[-1], 'record_sent.py: error: the following arguments are required: --version')
        self.assertFalse(os.path.exists(os.path.join(self.film, 'generations', 'S1', 'takes')))


class Land(unittest.TestCase):
    """land.py --backend blender: the card line without the job or "draft"; a Higgsfield take's line as before."""
    def setUp(self):
        os.makedirs(SCRATCH, exist_ok=True)
        self.d = tempfile.mkdtemp(prefix='blenderland-', dir=SCRATCH)
        self.film = os.path.join(self.d, 'film')
        wjson({'sections': []}, os.path.join(self.film, 'review', 'cards.json'))
        self.src = os.path.join(self.d, 'in.mp4'); clip(self.src)

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def land(self, *more, job=JOB, take='1'):
        return run(LAND, self.film, '--kind', 'take', '--id', 'S1', '--take', take, '--job', job, '--title', 't',
                   '--section', 's', '--no-timeline', *more)

    def subs(self):
        return [c['sub'] for s in rjson(os.path.join(self.film, 'review', 'cards.json'))['sections'] for c in s['cards']]

    def test_land_blender_sub(self):
        code, out, err = self.land('--backend', 'blender', '--file', self.src)
        self.assertEqual(code, 0, out + err)
        self.assertEqual(self.subs(), ['Blender · 1.0 s · 64x64'])
        self.assertEqual(read(os.path.join(self.film, 'generations', 'S1', 'takes', 'take1', 'S1-take1.jobid')), JOB + '\n')
        clip(self.src)
        code, out, err = self.land('--backend', 'blender', '--file', self.src, '--credits', '0', take='2')
        self.assertEqual(code, 0, out + err)
        self.assertEqual(self.subs()[0], 'Blender · 1.0 s · 64x64 · 0 credits')

    def test_land_blender_refuses_url_file_and_bad_job(self):
        url = os.path.join(self.d, 'url.txt')
        with open(url, 'w') as fh: fh.write('https://example.com/x.mp4\n')
        code, out, err = self.land('--backend', 'blender', '--url-file', url)
        self.assertEqual((code, err), (1, 'a Blender take is a local render: give --file\n'))
        code, out, err = self.land('--backend', 'blender', '--file', self.src, job='job-123456')
        self.assertEqual((code, err), (1, "--job: a Blender take's job id is a UUID v4 (got 'job-123456')\n"))
        self.assertTrue(os.path.exists(url) and os.path.exists(self.src))
        self.assertFalse(os.path.exists(os.path.join(self.film, 'generations')))

    def test_land_blender_refuses_an_element(self):
        for kind in (['--kind', 'element', '--id', 'C01'], ['--kind', 'pass', '--id', 'C01'], ['--kind', 'pass', '--id', 'S1', '--of', 'element']):
            code, out, err = run(LAND, self.film, *kind, '--take', '1', '--job', JOB, '--title', 't', '--section', 's',
                                 '--backend', 'blender', '--file', self.src)
            self.assertEqual((code, err), (1, 'a Blender film has no video elements\n'), kind)
        self.assertTrue(os.path.exists(self.src))
        self.assertFalse(os.path.exists(os.path.join(self.film, 'elements')))

    def test_land_higgsfield_sub_unchanged(self):
        code, out, err = self.land('--file', self.src, job='job-123456')
        self.assertEqual(code, 0, out + err)
        self.assertEqual(self.subs(), ['job job-1234 · 1.0 s · 64x64 draft'])

    def test_land_help_job_words(self):
        code, out, err = run(LAND, '--help')
        self.assertEqual(code, 0, err)
        self.assertIn("the job id (Higgsfield's, or a Blender take's UUID)", ' '.join(out.split()))


if __name__ == '__main__':
    unittest.main()
