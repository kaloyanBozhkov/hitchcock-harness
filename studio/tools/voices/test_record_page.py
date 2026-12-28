"""Offline tests of the record page's list (record_page.py make) and of the scenes it reads from script.md
(tools/lib/script_md.py scenes()).
    PYTHONDONTWRITEBYTECODE=1 python3 tools/voices/test_record_page.py [-v]
Standard library only, as the tool: the tool is run with this python3, wherever that is. Each case makes a tiny film in a
temp folder, removed after."""
import hashlib, json, os, shutil, subprocess, sys, tempfile, unittest
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, 'record_page.py')
BRIEF = '# The Spoon\n\n- Title: The Spoon\n- Video: Blender, style cute\n'
SCRIPT = '''# The Spoon: script

## IDs

| what | IDs | this film |
|---|---|---|
| character | C01, C02… | C01 lil jimmy jim-jam, the spoon's owner · C02 Agnes · C03 Jim (no lines) |
| location | L01… | L01 the kitchen |

## Script

*v2, LOCKED by the user on 2026-12-01.*

**Title card** (2 s): **THE SPOON**

### S1 · The lost spoon · L01 the kitchen
`[2 s]` LIL JIMMY JIM-JAM stands on a chair. He looks into an empty jar. Rain outside.
**LIL JIMMY JIM-JAM:** "Who has my spoon?"
`[1 s]` Agnes comes in.
**AGNES** *(from the door)*: "Not me. (beat) Never."
(beat)
**LIL JIMMY JIM-JAM:** "Come in. Who sent you?"

| generation | lines |
|---|---|
| S1 | 3 |

### S2 · A quiet minute
Nobody speaks. Jim walks by.

### S3 · L01 the kitchen
**LIL JIMMY JIM-JAM:** "I paid 40 dollars for it."
**AGNES:** "Not me."

### Timing (whole film)

| x | y |

## Earlier drafts

### S9 · An old one
**AGNES:** "Never said."
'''
SPEC = '''TITLE = 'The Spoon'
SPEC = {}
LINES = [
 ('V01', 'C01', 'worried', ["Who has my spoon?"]),
 ('V02', 'C02', 'dry', ["Not me.", ("Never.", 'softer', 1.0)]),
 ('V03', 'C01', 'flat', ["Come in. [suddenly wary] Who SENT you?"]),
 ('V04', 'C01', 'proud', ["I paid $40 for it."]),
 ('V05', 'C02', '', ["Not me."]),
]
GAP, BEAT, TEMPO = 0.5, 0.8, 1.2
EQUIV = {'100': 'a hundred'}
LANGUAGE = {'C01': 'bg', 'default': 'en'}
'''


class Page(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix='record-page-'); self.addCleanup(shutil.rmtree, self.root, True)
        self.film = os.path.join(self.root, 'assets', 'films', 'the-spoon'); os.makedirs(os.path.join(self.film, 'voices'))
        self.put('brief.md', BRIEF); self.put('script.md', SCRIPT); self.put('voices/spec.py', SPEC)

    def put(self, rel, text):
        with open(os.path.join(self.film, rel), 'w', encoding='utf-8') as fh: fh.write(text)

    def make(self, *args, code=0, film=None, **env):
        env = {**{k: v for k, v in os.environ.items() if not k.startswith('HARNESS_')}, 'HARNESS_APP': self.root, 'FILM': film or self.film, **env}
        r = subprocess.run([sys.executable, TOOL, 'make', *args], env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def sheet(self):
        with open(os.path.join(self.film, 'voices', 'record', 'sheet.json'), encoding='utf-8') as fh: return json.load(fh)

    def test_every_scene_and_line_in_the_scripts_order(self):
        out = self.make('--own', 'C01'); S = self.sheet()
        self.assertEqual([(s['id'], s['title'], s['place'], [l['id'] for l in s['lines']]) for s in S['scenes']],
                         [('S1', 'The lost spoon', 'L01', ['V01', 'V02', 'V03']), ('S2', 'A quiet minute', '', []), ('S3', 'the kitchen', 'L01', ['V04', 'V05'])])
        self.assertEqual([s['happens'] for s in S['scenes']], ['LIL JIMMY JIM-JAM stands on a chair. He looks into an empty jar.', 'Nobody speaks. Jim walks by.', ''])
        self.assertEqual([s['people'] for s in S['scenes']], [['C01', 'C02'], ['C03'], ['C01', 'C02']])       # Jim is not jim-jam
        self.assertEqual([(c['id'], c['name'], c.get('language')) for c in S['characters']], [('C01', 'lil jimmy jim-jam', 'bg'), ('C02', 'Agnes', 'en'), ('C03', 'Jim', None)])
        self.assertEqual((S['own'], S['goes_on'], S['equiv']), (['C01'], 'alma', {'100': 'a hundred'}))
        for rel in ('script.md', 'voices/spec.py'):
            with open(os.path.join(self.film, rel), 'rb') as fh: self.assertEqual(S['sums'][rel], 'sha256:' + hashlib.sha256(fh.read()).hexdigest())
        self.assertIn('3 for the person to speak, as lil jimmy jim-jam', out)

    def test_beats_and_directions(self):
        self.make(); L = {l['id']: l for s in self.sheet()['scenes'] for l in s['lines']}
        self.assertEqual((L['V02']['feeling'], L['V02']['words'], L['V02']['read']), ('dry', 'Not me. Never.', 'Not me. (beat) [softer] Never.'))
        self.assertEqual((L['V03']['words'], L['V03']['read']), ('Come in. Who SENT you?', 'Come in. [suddenly wary] Who SENT you?'))

    def test_a_line_that_is_not_in_the_script_is_named_and_nothing_is_written(self):
        self.put('voices/spec.py', SPEC.replace('Who SENT you?', 'Who are you?'))
        out = self.make(code=1)
        self.assertIn('V03  lil jimmy jim-jam: "Come in. Who are you?"', out); self.assertIn('S1 line 3  lil jimmy jim-jam: "Come in. Who sent you?"', out)
        self.assertEqual(len([l for l in out.split('\n') if l.startswith('  ')]), 2)         # the lines around it are not named
        self.assertFalse(os.path.exists(os.path.join(self.film, 'voices', 'record')))

    def test_the_same_words_twice_a_line_of_another_and_the_wrong_order(self):
        self.put('voices/spec.py', SPEC.replace("('V05', 'C02'", "('V05', 'C01'"))
        self.assertIn('V05', self.make(code=1))                                              # Agnes says it, not jimmy
        a, b = " ('V01', 'C01', 'worried', [\"Who has my spoon?\"]),\n", " ('V02', 'C02', 'dry', [\"Not me.\", (\"Never.\", 'softer', 1.0)]),\n"
        self.put('voices/spec.py', SPEC.replace(a + b, b + a))
        self.assertRegex(self.make(code=1), r'V0[12] ')
        self.put('voices/spec.py', SPEC.replace("'V02', 'C02'", "'V01', 'C02'"))
        self.assertIn('an id of its own', self.make(code=1))
        self.put('voices/spec.py', SPEC.replace("'V02', 'C02'", "'../V02', 'C02'"))
        self.assertIn('an id of its own', self.make(code=1))

    def test_a_line_only_the_script_has(self):
        self.put('script.md', SCRIPT.replace('**AGNES:** "Not me."\n', '**AGNES:** "Not me."\n**AGNES:** "Ask Jim."\n'))
        self.assertIn('S3 line 3  Agnes: "Ask Jim."', self.make(code=1))

    def test_two_people_with_one_name_and_two_looks_of_one(self):
        two = lambda table: SCRIPT.replace('C02 Agnes', table)
        self.put('script.md', two('C02 Agnes · C04 Agnes')); self.put('voices/spec.py', SPEC.replace("('V05', 'C02'", "('V05', 'C04'"))
        self.make('--own', 'C04'); S = self.sheet(); self.assertEqual(([l['character'] for l in S['scenes'][2]['lines']], S['own']), (['C01', 'C04'], ['C04']))
        self.put('script.md', SCRIPT.replace("the spoon's owner", "the spoon's owner · C01a lil jimmy jim-jam, wet")); self.put('voices/spec.py', SPEC.replace("('V04', 'C01'", "('V04', 'C01a'"))
        for own in ('C01', 'C01a'):
            self.make('--own', own); self.assertEqual(self.sheet()['own'], ['C01', 'C01a'])
        self.make('--own'); self.assertEqual(self.sheet()['own'], [])
        self.put('voices/cast.json', json.dumps({'C01': {'voice_type': 'own'}})); self.make(); self.assertEqual(self.sheet()['own'], ['C01', 'C01a'])

    def test_a_scene_id_twice_or_of_other_digits_and_an_empty_line(self):
        self.put('script.md', SCRIPT.replace('### S3 ·', '### S1 ·')); self.assertIn('the heading of S1 more than once', self.make(code=1))
        self.put('script.md', SCRIPT.replace('### S3 ·', '### S٣ ·')); self.assertIn('S٣: a scene', self.make(code=1))
        self.put('script.md', SCRIPT); self.put('voices/spec.py', SPEC.replace('"Not me."]),\n]', '" "]),\n]')); self.assertIn('V05: a line with nothing in it', self.make(code=1))

    def test_who_is_own_and_who_goes_on_are_kept(self):
        self.make('--own', 'C01', 'C02', '--goes-on', 'director')
        self.put('script.md', SCRIPT.replace('A quiet minute', 'A loud minute')); self.make()
        S = self.sheet(); self.assertEqual((S['own'], S['goes_on'], S['scenes'][1]['title']), (['C01', 'C02'], 'director', 'A loud minute'))
        self.put('voices/cast.json', json.dumps({'C02': {'name': 'Agnes', 'voice_type': 'own'}}))
        self.make('--own', '--goes-on', 'alma'); S = self.sheet(); self.assertEqual((S['own'], S['goes_on']), (['C02'], 'alma'))
        self.assertIn('nobody speaks as C09', self.make('--own', 'C09', code=1))
        self.assertIn('nobody speaks as C03', self.make('--own', 'C03', code=1))

    def test_the_link(self):
        out = self.make(); self.assertIn("\n/record/the-spoon\nThis goes after the app's own address", out); self.assertIn('npm run dev:remote', out)
        out = self.make(HARNESS_URL='http://this-mac.example/'); self.assertIn('\nhttp://this-mac.example/record/the-spoon\nThis opens on this computer only', out)
        with open(os.path.join(self.root, '.env.local'), 'w') as fh: fh.write('HARNESS_PHONE_URL="https://my-mac.example.ts.net/"\n')
        out = self.make(); self.assertIn('https://my-mac.example.ts.net/record/the-spoon\n', out); self.assertNotIn('dev:remote', out)

    def test_the_link_while_dev_remote_runs(self):
        def keep(text, folder='harness'):
            os.makedirs(os.path.join(self.root, folder), exist_ok=True)
            with open(os.path.join(self.root, folder, 'phone-url'), 'wb') as fh: fh.write(text)
        keep(b'https://my-mac.example.ts.net:8443\n')
        out = self.make(HARNESS_URL='http://this-mac.example'); self.assertIn('\nhttps://my-mac.example.ts.net:8443/record/the-spoon\n', out); self.assertNotIn('dev:remote', out)
        for bad in (b'', b'http://my-mac.example.ts.net\n', b'https://a.example\nhttps://b.example\n', b'https://a.example/x', b'https://me@a.example', b'https://a.example ' + b'x' * 400, b'\xff\xfe'):
            keep(bad); self.assertIn('\nhttp://this-mac.example/record/the-spoon\n', self.make(HARNESS_URL='http://this-mac.example'), bad)
        # the app's folder of records: the environment, else .env.local, a relative one from the app's folder
        env = os.path.join(self.root, '.env.local')
        with open(env, 'w') as fh: fh.write('HARNESS_DIR=data\n')
        keep(b'https://from-the-file.example\n', 'data'); self.assertIn('\nhttps://from-the-file.example/record/', self.make())
        keep(b'https://from-the-shell.example\n', 'side'); self.assertIn('\nhttps://from-the-shell.example/record/', self.make(HARNESS_DIR=os.path.join(self.root, 'side')))
        with open(env, 'a') as fh: fh.write('HARNESS_PHONE_URL=https://set-by-hand.example\n')
        self.assertIn('\nhttps://set-by-hand.example/record/', self.make())

    def test_refused(self):
        self.put('brief.md', BRIEF.replace('Blender, style cute', 'Higgsfield')); self.assertIn('for a Blender film', self.make(code=1))
        self.put('brief.md', BRIEF); ep = os.path.join(self.film, 'ep1'); shutil.copytree(self.film, ep, ignore=lambda *_: ['ep1'])
        self.assertIn('not an episode', self.make(code=1, film=ep))
        os.remove(os.path.join(self.film, 'script.md')); self.assertIn('no script.md yet', self.make(code=1))


if __name__ == '__main__':
    unittest.main()
