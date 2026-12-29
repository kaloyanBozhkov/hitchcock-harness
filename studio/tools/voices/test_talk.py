"""Offline tests of a talk's tool (talk.py): the folder it makes and the link it prints, the transcript, and a recording that is written
down: how far it is, killed halfway, two runs at once, a limit, a language whose model is not there, words that nobody said.
    PYTHONDONTWRITEBYTECODE=1 python3 tools/voices/test_talk.py [-v]
new and write are run with the standard library only, as they promise; hear needs numpy and ffmpeg (skipped without). Whisper never runs: a
stand-in for uv gives each recording the words written beside it. Each case has a studio folder of its own in a temp folder, removed after."""
import json, os, shutil, signal, subprocess, sys, tempfile, time, unittest
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, 'talk.py')


class Talks(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix='talk-'); self.addCleanup(shutil.rmtree, self.root, True)

    def run_(self, *args, code=0, **env):
        env = {**{k: v for k, v in os.environ.items() if not k.startswith('HARNESS_')}, 'HARNESS_APP': self.root, 'HARNESS_FILM_REPO': self.root, **env}
        r = subprocess.run([sys.executable, '-S', TOOL, *args], env=env, capture_output=True, text=True)       # -S: no package of this Python's
        self.assertEqual(r.returncode, code, r.stdout + r.stderr); return r.stdout + r.stderr

    def talk(self, slug):
        with open(os.path.join(self.root, 'assets', 'talks', slug, 'talk.json'), encoding='utf-8') as fh: return json.load(fh)


class New(Talks):
    def test_a_talk_with_prompts(self):
        out = self.run_('new', '--title', "lil jimmy  jim-jam's spoon", '--ask', 'Where did it go?', 'Who had it last?', '--ask', 'Why does it matter?', '--language', 'bg', HARNESS_URL='http://this-mac.example/')
        t = self.talk('lil-jimmy-jim-jams-spoon'); made = t.pop('made')
        self.assertEqual(t, dict(version=1, title="lil jimmy jim-jam's spoon", ask=['Where did it go?', 'Who had it last?', 'Why does it matter?'], language='bg'))
        self.assertRegex(made, r'^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$')
        self.assertIn('\nhttp://this-mac.example/talk/lil-jimmy-jim-jams-spoon\n', out); self.assertIn('dev:remote', out)
        self.assertEqual(os.listdir(os.path.join(self.root, 'assets', 'talks', 'lil-jimmy-jim-jams-spoon')), ['talk.json'])

    def test_the_phones_address(self):
        os.makedirs(os.path.join(self.root, 'harness'))
        with open(os.path.join(self.root, 'harness', 'phone-url'), 'w') as fh: fh.write('https://my-mac.example.ts.net:8443\n')
        out = self.run_('new', '--title', 'Buns'); self.assertIn('\nhttps://my-mac.example.ts.net:8443/talk/buns\n', out); self.assertNotIn('dev:remote', out)

    def test_names(self):
        for title, slug in (('Buns', 'buns'), ('Buns', 'buns-2'), ('Мой пекар: Zoë!', 'moy-pekar-zoe'), ('中', 'talk'), ('../../etc', 'etc'), ('x' * 100, 'x' * 60)):
            self.run_('new', '--title', title); self.assertEqual(self.talk(slug)['title'], title)
        self.run_('new', '--title', 'Buns', '--slug', 'my-buns'); self.talk('my-buns')
        self.assertIn('already', self.run_('new', '--title', 'Other', '--slug', 'my-buns', code=1)); self.assertEqual(self.talk('my-buns')['title'], 'Buns')

    def test_refused(self):
        for args in (['--title', ' '], ['--title', 'x' * 121], ['--title', 'a', '--slug', '../a'], ['--title', 'a', '--slug', 'A'], ['--title', 'a', '--ask', *'abcdefghi'], ['--title', 'a', '--ask', 'x' * 301]): self.run_('new', *args, code=1)
        self.run_('new', '--title', 'a', '--language', 'xx', code=2); self.assertFalse(os.path.exists(os.path.join(self.root, 'assets')) and os.listdir(os.path.join(self.root, 'assets', 'talks')))



W = lambda *ws: [dict(text=t, start=a, end=b, type='word', probability=p) for t, a, b, p in ((*w, 0.9)[:4] for w in ws)]


class Transcript(Talks):
    def setUp(self):
        super().setUp(); self.run_('new', '--title', 'The spoon', '--ask', 'Where did it go?')
        self.dir = os.path.join(self.root, 'assets', 'talks', 'the-spoon'); os.makedirs(os.path.join(self.dir, 'recordings'))
        self.parts = [self.part('P01', 65.2), self.part('P02', 10.0), self.part('P03', 5.0, cut=True)]; self.page()

    def part(self, pid, seconds, language='en', n=1, out=False, **more):
        rec = dict(id=f'{pid}-{n}', file=f'recordings/{pid}-{n}.m4a', take=f'take-{pid}-{n}', seconds=seconds, bytes=1, at='2026-12-01T10:00:00.000Z', language=language, **more)
        return dict(part=pid, counts=rec['id'], recordings=[rec], **({'out': True} if out else {}))

    def page(self, rev=1, **more):
        with open(os.path.join(self.dir, 'page.json'), 'w') as fh: json.dump(dict(version=1, rev=rev, parts=self.parts, **more), fh)

    def words(self, rid, words, language='en', invented=()):
        with open(os.path.join(self.dir, 'recordings', rid + '.stt.json'), 'w') as fh: json.dump(dict(language=language, words=words, invented=list(invented)), fh)

    def read(self, rel='transcript.json'):
        with open(os.path.join(self.dir, rel), encoding='utf-8') as fh: return fh.read() if rel.endswith('.md') else json.load(fh)

    def write(self): self.run_('write', '--talk', 'the-spoon'); return self.read()

    def test_what_is_there(self):
        self.words('P01-1', W(('It', 3.2, 3.4), ('went.', 3.4, 3.9), ('Then', 5.4, 5.6), ('Neve', 5.6, 6.0, 0.2), ('came', 6.0, 6.2), ('Thank', 9.0, 9.5), ('you.', 9.5, 9.9), ('back', 62.0, 62.5)), invented=(5, 6))
        self.words('P02-1', [])
        T = self.write()
        self.assertEqual([(p['part'], p['state']) for p in T['parts']], [('P01', 'written'), ('P02', 'nothing'), ('P03', 'waiting')])
        self.assertEqual(T['parts'][0]['text'], [dict(at=3.2, text='It went.'), dict(at=5.4, text='Then Neve came'), dict(at=62.0, text='back')])
        self.assertEqual([(w['n'], w['text'], w.get('unsure')) for w in T['parts'][0]['words']], [(0, 'It', None), (1, 'went.', None), (2, 'Then', None), (3, 'Neve', True), (4, 'came', None), (7, 'back', None)])
        self.assertEqual((T['done'], T['complete'], T['rev'], T['asked']), (False, False, 1, ['Where did it go?']))
        md = self.read('transcript.md')
        for has in ('# The spoon\n', 'done: no · complete: no · 2 of 3 parts written down · 1:20', '- Where did it go?', '## P01 · 1:05 · English\n\n[0:03] It went.\n\n[0:05] Then Neve (?) came\n\n[1:02] back\n', '## P02 · 0:10 · English\n\nNo words were heard in it.', '## P03 · 0:05 · English · cut off\n\nNot written down yet.'): self.assertIn(has, md)
        self.assertNotIn('Thank', md); self.assertFalse([f for f in os.listdir(self.dir) if f.startswith('.transcript.') and f != '.transcript.lock'])

    def test_done_and_complete(self):
        for rid in ('P01-1', 'P02-1'): self.words(rid, W(('Yes.', 0, 1)))
        self.page(done='2026-12-01T11:00:00.000Z'); T = self.write(); self.assertEqual((T['done'], T['complete']), (True, False))
        self.parts[2]['out'] = True; self.page(done='2026-12-01T11:00:00.000Z'); T = self.write()
        self.assertEqual((T['complete'], [p['part'] for p in T['parts']], [p['part'] for p in T['left_out']]), (True, ['P01', 'P02'], ['P03'])); self.assertIn('Left out by the owner: P03 (0:05). Do not use it.', self.read('transcript.md'))
        os.makedirs(os.path.join(self.dir, '.incoming')); coming = os.path.join(self.dir, '.incoming', 'take-0001.refused.json'); open(coming, 'w').close(); self.assertTrue(self.write()['complete'])
        open(os.path.join(self.dir, '.incoming', 'take-0001.json'), 'w').close(); self.assertFalse(self.write()['complete'])

    def test_a_part_done_again_and_another_language(self):
        self.words('P01-1', W(('Old.', 0, 1))); again = self.part('P01', 4.0, n=2); self.parts[0]['recordings'] += again['recordings']; self.parts[0]['counts'] = 'P01-2'; self.page()
        self.assertEqual(self.write()['parts'][0]['state'], 'waiting'); self.words('P01-2', W(('New.', 0, 1))); T = self.write(); self.assertEqual((T['parts'][0]['recording'], T['parts'][0]['text'][0]['text']), ('P01-2', 'New.'))
        self.parts[0]['recordings'][1]['language'] = 'bg'; self.page(); self.assertEqual(self.write()['parts'][0]['state'], 'waiting')         # its words are not Bulgarian ones
        self.words('P01-2', W(('Да.', 0, 1)), language='bg'); self.assertEqual(self.write()['parts'][0]['state'], 'written'); self.assertIn('Bulgarian', self.read('transcript.md'))

    def test_nothing_recorded_and_broken_files(self):
        os.remove(os.path.join(self.dir, 'page.json')); T = self.write(); self.assertEqual((T['parts'], T['complete'], T['rev']), ([], False, 0))
        with open(os.path.join(self.dir, 'page.json'), 'w') as fh: fh.write('{"parts": [')
        self.assertIn('does not read', self.run_('write', '--talk', 'the-spoon', code=1)); self.assertEqual(self.read()['parts'], [])
        for slug in ('nobody', '../talks/the-spoon', ''): self.assertIn('no talk', self.run_('write', '--talk', slug, code=1))


try: import numpy
except ImportError: numpy = None
UV = """#!{python}
import json, os, sys, time
a = sys.argv
if '-c' in a:
    open(os.environ['FETCHED'], 'a').write(a[-1] + chr(10)); sys.exit(os.environ.get('NO_NET') and 'no way to huggingface.co')
k = next(i for i, x in enumerate(a) if x.endswith('whisper_words.py')); said = os.path.splitext(a[k + 1])[0] + '.said.json'
S = json.load(open(said)); far = a[a.index('--progress') + 1]
open(said + '.ran', 'a').write(json.dumps(a[k + 3:]) + chr(10))
for heard in S.get('far', []): json.dump(dict(heard=heard, of=100), open(far, 'w')); time.sleep(S.get('step', 1.2))
if S.get('fails'): sys.exit(S['fails'])
json.dump(S['words'], open(a[k + 2], 'w'))
"""


@unittest.skipUnless(numpy, 'needs numpy')
class Hear(Transcript):
    test_what_is_there = test_done_and_complete = test_a_part_done_again_and_another_language = test_nothing_recorded_and_broken_files = None

    def setUp(self):
        super().setUp(); self.uv = os.path.join(self.root, 'uv')
        with open(self.uv, 'w') as fh: fh.write(UV.format(python=sys.executable))
        os.chmod(self.uv, 0o755); self.hub = os.path.join(self.root, 'hub')
        for m in ('Systran--faster-whisper-small.en',): self.model(m)

    def model(self, name):
        d = os.path.join(self.hub, f'models--{name}', 'snapshots', 'x'); os.makedirs(d); open(os.path.join(d, 'model.bin'), 'w').close()

    def record(self, rid, words, voice=(), room=0.0, seconds=10, **more):
        """A recording with a voice (a tone that swells) in these stretches, over a room."""
        import wave; n = numpy.arange(48000 * seconds); t = n / 48000; x = numpy.random.default_rng(1).normal(0, 1, len(n)) * room * 32767
        for a, b in voice: k = (t >= a) & (t < b); x[k] += 9000 * numpy.sin(2 * numpy.pi * 220 * t[k]) * (0.6 + 0.4 * numpy.sin(2 * numpy.pi * 4 * t[k]))
        with wave.open(os.path.join(self.dir, 'recordings', rid + '.m4a'), 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(48000); w.writeframes(x.astype('<i2').tobytes())
        with open(os.path.join(self.dir, 'recordings', rid + '.said.json'), 'w') as fh: json.dump(dict(words=words, **more), fh)

    def env(self, **more): return {**{k: v for k, v in os.environ.items() if not k.startswith('HARNESS_') or k in ('HARNESS_FFMPEG',)}, 'HARNESS_APP': self.root, 'HARNESS_FILM_REPO': self.root, 'HARNESS_UV': self.uv, 'HF_HUB_CACHE': self.hub, 'FETCHED': os.path.join(self.root, 'fetched'), **more}
    def start(self, rid, *args, **env): return subprocess.Popen([sys.executable, TOOL, 'hear', '--talk', 'the-spoon', '--take', rid, *args], env=self.env(**env), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)

    def hear(self, rid, *args, code=0, **env):
        r = self.start(rid, *args, **env); out = r.communicate(timeout=60)[0]; self.assertEqual(r.returncode, code, out); return out

    def state(self, rid): return self.read(f'recordings/{rid}.hearing.json')
    def ran(self, rid):
        try:
            with open(os.path.join(self.dir, 'recordings', rid + '.said.json.ran')) as fh: return fh.read().splitlines()
        except OSError: return []

    def until(self, what):
        for _ in range(200):
            try:
                if what(): return
            except (OSError, ValueError, KeyError): pass
            time.sleep(0.05)
        self.fail('it did not come to it')

    def test_written_down_and_how_far_it_is(self):
        said = W(('Who', 1.0, 1.3), ('has', 1.3, 1.5), ('it?', 1.5, 2.0)); self.record('P02-1', said, voice=[(1, 2)], room=0.0005, far=[20, 60, 100])
        run = self.start('P02-1'); self.until(lambda: self.state('P02-1')['percent'] >= 60); s = self.state('P02-1')
        self.assertEqual((s['pid'], s['language'], s['tries']), (run.pid, 'en', 1)); self.assertLess(s['since'], s['until'])
        self.assertEqual(self.hear('P02-1', code=75).strip(), 'another run is writing it down')                      # two at once
        out = run.communicate()[0]; self.assertEqual((run.returncode, out), (0, '')); self.assertNotIn('pid', self.state('P02-1'))      # nothing said is printed
        self.assertEqual((self.read('recordings/P02-1.stt.json')['words'], self.read()['parts'][1]['text']), (said, [dict(at=1.0, text='Who has it?')]))
        self.hear('P02-1'); self.assertEqual(len(self.ran('P02-1')), 1); self.hear('P02-1', '--again'); self.assertEqual(len(self.ran('P02-1')), 2)

    def test_words_nobody_said(self):
        ty = lambda a: (('Thank', a, a + 0.5), ('you.', a + 0.5, a + 1))
        self.record('P02-1', W(('Hello', 1.0, 1.9), *ty(4), ('and', 6.0, 6.9), *ty(8)), voice=[(1, 2), (6, 7), (8, 9)], room=0.0005); self.hear('P02-1')
        self.assertEqual(self.read('recordings/P02-1.stt.json')['invented'], [1, 2])                                 # with a voice under it, it was said
        self.assertEqual(' '.join(p['text'] for p in self.read()['parts'][1]['text']), 'Hello and Thank you.'); self.assertEqual(len(self.read('recordings/P02-1.stt.json')['words']), 6)
        for rid, room in (('P01-1', 0.0002), ('P03-1', 0.02)):                                                       # a room alone, also a loud one
            self.record(rid, W(*ty(3), *ty(7)), room=room); self.hear(rid); self.assertEqual(self.read('recordings/%s.stt.json' % rid)['invented'], [0, 1, 2, 3], rid)
        self.assertEqual([p['state'] for p in self.read()['parts']], ['nothing', 'written', 'nothing'])

    def test_a_word_is_not_stretched_over_a_pause(self):
        self.record('P02-1', W(('process', 1.0, 7.0), ('ready', 7.0, 7.4), ('-made', 7.4, 8.0)), voice=[(1, 2), (7, 8)], room=0.0005); self.hear('P02-1'); d = self.read('recordings/P02-1.stt.json')
        self.assertEqual(d['words'][0]['end'], 7.0); self.assertAlmostEqual(d['times'][0][1], 2.0, delta=0.1)                       # what Whisper wrote stays
        T = self.read()['parts'][1]; self.assertEqual([p['text'] for p in T['text']], ['process', 'ready-made']); self.assertAlmostEqual(T['words'][0]['end'], 2.0, delta=0.1)

    def test_killed_halfway(self):
        self.record('P02-1', W(('Yes.', 1, 2)), voice=[(1, 2)], far=[10] * 50)
        for tries in (1, 2):
            run = self.start('P02-1'); self.until(lambda: self.state('P02-1').get('tries') == tries and self.state('P02-1')['percent'] == 10); os.killpg(run.pid, signal.SIGKILL); run.communicate()
        self.record('P02-1', W(('Yes.', 1, 2)), voice=[(1, 2)]); self.hear('P02-1'); self.assertEqual((self.state('P02-1')['tries'], self.read()['parts'][1]['state']), (3, 'written'))

    def test_too_long_and_whisper_that_fails(self):
        self.record('P02-1', [], far=[10] * 50); run = self.start('P02-1', HARNESS_TALK_SECONDS='2'); run.communicate(timeout=20); s = self.state('P02-1')
        self.assertEqual(s['failed'], 'It took too long, and was stopped.'); self.assertNotIn('pid', s)
        self.record('P02-1', [], fails='no space left'); self.hear('P02-1', code=1); s = self.state('P02-1')
        self.assertEqual((s['failed'], s['tries']), ('Whisper did not run on your Mac.', 1)); self.assertIn('no space left', s['detail'])
        self.assertIn('## P02 · 0:10 · English\n\nNot written down yet. Whisper did not run on your Mac.', self.read('transcript.md'))
        self.record('P02-1', W(('Yes.', 1, 2)), voice=[(1, 2)]); self.hear('P02-1', '--again'); self.assertNotIn('failed', self.state('P02-1'))

    def test_another_language(self):
        self.parts[1]['recordings'][0]['language'] = 'bg'; self.page(); self.record('P02-1', W(('Да.', 1, 2)), voice=[(1, 2)])
        with open(os.path.join(self.root, 'free.py'), 'w') as fh: fh.write(f'import shutil, sys, types; free = int(sys.argv.pop(1)); shutil.disk_usage = lambda p: types.SimpleNamespace(free=free); sys.path.insert(0, {HERE!r}); import talk; talk.main()')
        hear = lambda free, **env: subprocess.run([sys.executable, os.path.join(self.root, 'free.py'), str(int(free)), 'hear', '--talk', 'the-spoon', '--take', 'P02-1'], env=self.env(**env), capture_output=True, text=True)
        self.assertEqual(hear(4.9e9).returncode, 1); self.assertEqual(self.state('P02-1')['failed'], 'Bulgarian needs a model of 1.6 GB on your Mac first, and 5 GB free for it. Free some space, then try again.'); self.assertFalse(os.path.exists(os.path.join(self.root, 'fetched')))
        self.assertEqual(hear(9e9, NO_NET='1').returncode, 1); self.assertIn('no way to huggingface.co', self.state('P02-1')['detail']); self.assertEqual(self.ran('P02-1'), [])
        r = hear(9e9); self.assertEqual(r.returncode, 0, r.stderr); self.assertEqual(self.read()['parts'][1]['text'][0]['text'], 'Да.')
        with open(os.path.join(self.root, 'fetched')) as fh: self.assertEqual(fh.read().split(), ['large-v3-turbo'] * 2)
        self.assertIn('"--language", "bg"', self.ran('P02-1')[0]); self.model('mobiuslabsgmbh--faster-whisper-large-v3-turbo'); r = hear(1e9); self.assertEqual(r.returncode, 0, r.stderr)

    def test_no_such_recording(self):
        for rid in ('P02-9', '../page', ''): self.assertIn('no recording', self.hear(rid, code=1))

if __name__ == '__main__': unittest.main()
