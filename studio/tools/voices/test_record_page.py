"""Offline tests of the record page's list (record_page.py make), of the scenes it reads from script.md
(tools/lib/script_md.py scenes()), and of filing what was sent (record_page.py file).
    PYTHONDONTWRITEBYTECODE=1 python3 tools/voices/test_record_page.py [-v]
The list's tests need the standard library only, as the tool does: it is run with this python3, wherever that is. Filing goes
through own_voice.py and record.py, so its tests need numpy and ffmpeg (skipped without numpy). Whisper never runs: a stand-in for
uv gives each recording the words written beside it. Each case makes a tiny film in a temp folder, removed after."""
import hashlib, json, os, shutil, signal, subprocess, sys, tempfile, time, unittest
from unittest import mock
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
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


class Film(unittest.TestCase):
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


class TheList(Film):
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

    def test_a_narrator_nobody_sees(self):
        """a character with an id and no model, marked *(off)* in the script: their lines are the owner's, as pick.py --own says"""
        self.put('script.md', SCRIPT.replace('C03 Jim (no lines)', 'C03 Narrator, heard only').replace('Jim walks by.', '').replace('Nobody speaks.', '**NARRATOR** *(off)*: "Nobody spoke for a while."'))
        self.put('voices/spec.py', SPEC.replace(" ('V04',", " ('V06', 'C03', 'dry', [\"Nobody spoke for a while.\"]),\n ('V04',")); self.put('voices/cast.json', json.dumps({'C03': {'name': 'Narrator', 'voice_type': 'own'}}))
        self.assertIn('1 for the person to speak, as Narrator', self.make()); S = self.sheet()
        self.assertEqual((S['own'], [(l['id'], l['character']) for l in S['scenes'][1]['lines']]), (['C03'], [('V06', 'C03')]))

    def test_beats_and_directions(self):
        self.make(); L = {l['id']: l for s in self.sheet()['scenes'] for l in s['lines']}
        self.assertEqual((L['V02']['feeling'], L['V02']['words'], L['V02']['read']), ('dry', 'Not me. Never.', 'Not me. (beat) [softer] Never.'))
        self.assertEqual((L['V03']['words'], L['V03']['read']), ('Come in. Who SENT you?', 'Come in. [suddenly wary] Who SENT you?'))

    def test_where_each_line_stands_in_both_files(self):
        self.make(); L = [l for s in self.sheet()['scenes'] for l in s['lines']]
        for l in L:
            self.assertIn(l['words'].split()[0], SCRIPT.split('\n')[l['at']['script.md'] - 1]); self.assertIn(l['id'], SPEC.split('\n')[l['at']['voices/spec.py'] - 1])
        self.assertEqual([l['gap'] for l in L], [0.5] * 5); self.put('voices/spec.py', SPEC + "GAP_BEFORE = {'V03': 2.0, 'V05': -0.2}\n"); self.make()
        self.assertEqual([l['gap'] for s in self.sheet()['scenes'] for l in s['lines']], [0.5, 0.5, 2.0, 0.5, -0.2])
        self.put('voices/spec.py', SPEC.replace('LINES = [', 'LINES = [(i, *r) for i, *r in [').replace('\n]\nGAP', '\n]]\nGAP').replace("('V01',", "('V0' + '1',")); self.make()
        self.assertEqual([sorted(l['at']) for s in self.sheet()['scenes'] for l in s['lines']][0], ['script.md'])       # not written out: not guessed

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
        self.put('voices/cast.json', json.dumps({'_note': 'x', 'C01': {'voice_type': 'own'}})); self.make(); self.assertEqual(self.sheet()['own'], ['C01', 'C01a'])
        # Zoe and Zoë are two people, and each says their own
        self.put('script.md', two('C02 Zoe · C04 Zoë').replace('**AGNES** ', '**ZOE** ').replace('**AGNES:** "Not me."', '**ZOË:** "Not me."')); self.put('voices/spec.py', SPEC.replace("('V05', 'C02'", "('V05', 'C04'")); self.make()
        self.put('voices/spec.py', SPEC); self.assertIn('V05', self.make(code=1))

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


class TheUniverse(Film):
    """A film starts with the voices of its universe (tools/blender/universe.py voice); what was chosen or recorded in it stays."""
    def setUp(self):
        super().setUp(); self.lib = os.path.join(self.root, 'library')
        for i, name in (('spoon-boy', 'Spoon Boy'), ('agnes', 'Agnes'), ('agnes-2', 'AGNES')):
            d = os.path.join(self.lib, 'models', i); os.makedirs(d)
            with open(os.path.join(d, 'meta.json'), 'w') as fh: json.dump({'id': i, 'kind': 'model', 'name': name, 'type': 'character', 'style': 'cute', 'made': '2026-12-31', 'tags': [], 'rounds': [{'n': 1, 'at': '2026-12-31T08:00:00Z', 'by': 'owner', 'asked': 'x'}], 'approvals': []}, fh)
        os.makedirs(os.path.join(self.film, 'blender'))

    def universe(self, voices, characters=('spoon-boy', 'agnes')):
        os.makedirs(os.path.join(self.lib, 'universes', 'sunny-bakery'), exist_ok=True)
        with open(os.path.join(self.lib, 'universes', 'sunny-bakery', 'universe.json'), 'w') as fh: json.dump({'format': 1, 'id': 'sunny-bakery', 'name': 'Sunny Bakery', 'characters': list(characters), 'voices': voices}, fh)
        self.put('brief.md', BRIEF + '- Project: Sunny Bakery\n')

    def pin(self): self.put('blender/cast.json', json.dumps({'cast': {'JIMMY': {'cid': 'C01', 'version': 1, 'from': 'library:spoon-boy@v3'}}}))
    def made(self, *args): return self.make(*args, HARNESS_LIBRARY=self.lib)
    def chosen(self):
        """voices/polish.json; None while nobody chose"""
        p = os.path.join(self.film, 'voices', 'polish.json')
        if not os.path.exists(p): return None
        with open(p, encoding='utf-8') as fh: return json.load(fh)

    def test_a_film_starts_with_them(self):
        """by the model the cast has pinned, else by the name; they are the person's to speak with no --own"""
        self.pin(); self.universe({'spoon-boy': {'voice': 'gentleman', 'how': 'studio'}, 'agnes': {'voice': 'own'}, 'narrator': {'voice': 'own'}}); out = self.made(); S = self.sheet()
        self.assertEqual((S['own'], [c.get('member') for c in S['characters']]), (['C01', 'C02'], ['spoon-boy', 'agnes', None]))
        self.assertEqual(self.chosen(), {'C01': {'how': 'studio', 'voice': 'gentleman'}, 'C02': 'clean'})
        self.assertIn('voices of Sunny Bakery: lil jimmy jim-jam: Gentleman, studio; Agnes: their own, clean', out)
        self.universe({'spoon-boy': {'voice': 'deep-man'}}); self.assertNotIn('voices of', self.made()); self.assertEqual(self.chosen()['C01'], {'how': 'studio', 'voice': 'gentleman'})      # the film's by now

    def test_a_narrator_and_a_look(self):
        self.put('script.md', SCRIPT.replace('C02 Agnes', 'C02 Narrator, heard only · C01a lil jimmy jim-jam, wet').replace('AGNES', 'NARRATOR')); self.put('voices/spec.py', SPEC.replace("('V04', 'C01'", "('V04', 'C01a'"))
        self.pin(); self.universe({'spoon-boy': {'voice': 'deep-man'}, 'narrator': {'voice': 'own', 'how': 'raw'}}); self.made()
        self.assertEqual(self.chosen(), {'C01': {'how': 'clean', 'voice': 'deep-man'}, 'C01a': {'how': 'clean', 'voice': 'deep-man'}, 'C02': 'raw'})

    def test_a_choice_of_the_films_own_stays(self):
        self.universe({'agnes': {'voice': 'gentleman'}}); self.put('voices/polish.json', '{"C02": "clean", "V05": "raw"}'); self.made(); self.assertEqual(self.chosen(), {'C02': 'clean', 'V05': 'raw'})
        self.put('voices/polish.json', '{"V05": "raw"}'); self.made(); self.assertEqual(self.chosen(), {'C02': {'how': 'clean', 'voice': 'gentleman'}, 'V05': 'raw'})      # a line's is not its character's

    def test_an_ai_voice_picked_for_the_film_stays(self):
        self.universe({'agnes': {'voice': 'gentleman'}}); self.put('voices/cast.json', json.dumps({'C02': {'name': 'Agnes', 'voice_id': 'x', 'source': 'fal'}})); self.made(); self.assertEqual((self.sheet()['own'], self.chosen()), ([], None))
        self.put('voices/cast.json', json.dumps({'C02': {'name': 'Agnes', 'voice_id': 'x', 'source': 'library: model agnes v1, its default voice'}})); self.made()                       # nobody picked that one
        self.assertEqual((self.sheet()['own'], self.chosen()), (['C02'], {'C02': {'how': 'clean', 'voice': 'gentleman'}}))

    def test_lines_built_with_an_ai_voice_stay_an_ai_s(self):
        """also with the default one that came along with the model: who speaks doesn't change by itself"""
        self.made(); self.universe({'agnes': {'voice': 'gentleman'}}); self.put('voices/cast.json', json.dumps({'C02': {'name': 'Agnes', 'voice_id': 'x', 'source': 'library: model agnes v1, its default voice'}}))
        os.makedirs(os.path.join(self.film, 'audio')); self.put('audio/lines.json', json.dumps([{'id': 'V02', 'character': 'C02', 'text': 'Not me.'}]))
        self.assertIn('with an AI voice here already, so it stays: Agnes', self.made()); self.assertEqual((self.sheet()['own'], self.chosen()), ([], None))

    def test_who_has_none_is_said(self):
        self.universe({'agnes': {'voice': 'gentleman'}}); self.assertIn('no voice in Sunny Bakery, as they are not in it, or two there have that name: lil jimmy jim-jam', self.made())
        self.pin(); self.assertIn('no voice in Sunny Bakery for: lil jimmy jim-jam', self.made())
        os.unlink(os.path.join(self.film, 'voices', 'polish.json')); out = self.made('--own', 'C01')                       # the other one is not the person's now
        self.assertNotIn('voices of Sunny Bakery:', out); self.assertIn('voices of Sunny Bakery, if the person speaks them too (--own): Agnes: Gentleman, clean', out)
        os.unlink(os.path.join(self.film, 'voices', 'polish.json')); self.universe({'agnes': {'voice': 'gentleman'}}, ('agnes', 'agnes-2')); out = self.made()
        self.assertIn('two there have that name: lil jimmy jim-jam, Agnes', out); self.assertIsNone(self.chosen())                                        # a pin outside the universe, and two Agneses
        self.put('blender/cast.json', json.dumps({'cast': {'X': {'version': 1}, 'AGNES': {'cid': 'C02b', 'version': 1, 'from': 'library:agnes@v1'}}})); self.made(); self.assertEqual(self.chosen(), {'C02': {'how': 'clean', 'voice': 'gentleman'}})      # the pin decides, a look's too; an entry that is none is passed over
        with open(os.path.join(self.lib, 'universes', 'sunny-bakery', 'universe.json'), 'w') as fh: fh.write('{')
        out = self.made(); self.assertIn('the project of this film is Sunny Bakery, and no universe that can be read has that name. Not read: sunny-bakery (', out)

    def test_the_film_was_there_before_the_voices(self):
        self.universe({}); self.made('--own', 'C01'); self.assertEqual((self.sheet()['characters'][1]['member'], self.chosen()), ('agnes', None))
        self.put('voices/record/page.json', json.dumps({'version': 1, 'rev': 1, 'voices': {}, 'lines': {'V02': {'file': 'audio/own/V02-page-1.m4a'}}}))
        self.universe({'agnes': {'voice': 'gentleman'}}); self.assertIn('recorded here already, so the voice stays as it is: Agnes', self.made()); self.assertEqual((self.sheet()['own'], self.chosen()), (['C01'], None))      # who speaks was said before, too
        os.unlink(os.path.join(self.film, 'voices', 'record', 'page.json')); os.makedirs(os.path.join(self.film, 'audio')); self.put('audio/lines.json', json.dumps([{'id': 'V02', 'character': 'C02', 'own': True, 'text': 'Not me.'}]))
        self.assertIn('recorded here already', self.made()); self.assertIsNone(self.chosen())
        self.put('audio/lines.json', '[]'); self.made(); self.assertEqual(self.chosen(), {'C02': {'how': 'clean', 'voice': 'gentleman'}})

    def test_what_does_not_fit_is_said_and_stops_nothing(self):
        self.universe({'agnes': {'voice': 'gone'}}); self.assertIn('Sunny Bakery has a voice that is not there any more for: Agnes', self.made()); self.assertIsNone(self.chosen())
        self.universe({'agnes': {'voice': 'gentleman'}}); self.put('voices/polish.json', '{'); self.assertIn('no voice was taken from Sunny Bakery: voices/polish.json can\'t be read', self.made())
        os.unlink(os.path.join(self.film, 'voices', 'polish.json')); os.makedirs(os.path.join(self.film, 'audio'))
        for rel, bad in (('voices/record/page.json', '{'), ('voices/record/page.json', '{"lines": []}'), ('voices/cast.json', '{'), ('audio/lines.json', '{'), ('audio/lines.json', '{}')):       # what it holds may be what has to stay
            os.unlink(os.path.join(self.film, 'voices', 'record', 'sheet.json')); self.put(rel, bad); self.assertIn(f"no voice was taken from Sunny Bakery: {rel} can't be read", self.made()); self.assertEqual((self.sheet()['own'], self.chosen()), ([], None), rel); os.unlink(os.path.join(self.film, rel))
        self.put('brief.md', BRIEF); self.made(); self.assertNotIn('member', self.sheet()['characters'][1])


try:
    import numpy
except ImportError:
    numpy = None
UV = """#!{python}
import json, os, sys, time
a = sys.argv; k = next(i for i, x in enumerate(a) if x.endswith('whisper_words.py')); said = os.path.splitext(a[k + 1])[0] + '.said.json'
if os.path.exists(said + '.slow'): time.sleep(60)
json.dump(json.load(open(said)), open(a[k + 2], 'w'))
"""


@unittest.skipUnless(numpy, 'needs numpy')
class Filing(Film):
    """What the app runs after Send."""
    def setUp(self):
        super().setUp(); from test_own_voice import tones, write
        self.tones, self.write = tones, write
        self.put('voices/cast.json', json.dumps({'C01': dict(name='jimmy', voice_type='own'), 'C02': dict(name='Agnes', voice_type='fal', voice_id='x')}))
        self.uv = os.path.join(self.root, 'uv')
        with open(self.uv, 'w') as fh: fh.write(UV.format(python=sys.executable))
        os.chmod(self.uv, 0o755); self.make('--own', 'C01', '--goes-on', 'director')

    def record(self, line, words, n=1, loud=0.3):
        """A recording as the page keeps it, and what Whisper hears in it."""
        rel = f'audio/own/{line}-page-{n}.wav'; p = os.path.join(self.film, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
        x, W = self.tones([0.5, words or 'hm', 0.5], loud=loud); self.write(p, x)
        with open(p[:-4] + '.said.json', 'w') as fh: json.dump(W if words else [], fh)
        return dict(line=line, character='C01', recording=rel, words={l['id']: l['words'] for s in self.sheet()['scenes'] for l in s['lines']}[line])

    def submit(self, n, *lines, **more):
        S = self.sheet(); self.put(f'voices/record/submitted-{n}.json', json.dumps(dict(version=1, submission=n, goes_on=S['goes_on'], sums=S['sums'], ai=[], lines=lines, **more)))

    def run_file(self, n):
        return subprocess.Popen([sys.executable, TOOL, 'file', '--film', self.film, '--submission', str(n)], env={**os.environ, 'HARNESS_APP': self.root, 'HARNESS_UV': self.uv},
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

    def file(self, n, code=0):
        p = self.run_file(n); out, _ = p.communicate(); self.assertEqual(p.returncode, code, out); return out

    def filed(self, n):
        with open(os.path.join(self.film, f'voices/record/filed-{n}.json'), encoding='utf-8') as fh: return json.load(fh)

    def test_right_other_words_another_line_and_nothing(self):
        self.submit(1, self.record('V01', 'Who has my spoon?'), self.record('V03', 'Come in. Who told you?'), self.record('V04', 'Who has my spoon?'))
        self.assertIn('V01 in, V03 words, V04 words', self.file(1, code=1)); d = self.filed(1); one, three, four = d['lines']
        self.assertEqual({k: one[k] for k in ('line', 'character', 'recording', 'state', 'file', 'transcript')},
                         dict(line='V01', character='C01', recording='audio/own/V01-page-1.wav', state='in', file='audio/lines/V01-jimmy.wav', transcript='Who has my spoon?'))
        self.assertTrue(0 < one['speech_start'] < one['speech_end'] <= one['seconds'] and os.path.isfile(os.path.join(self.film, one['file'])))
        self.assertEqual((three['state'], three['script'], three['heard']), ('words', 'Come in. Who SENT you?', 'Come in. Who told you?'))
        self.assertEqual((four['state'], four['heard']), ('words', 'Who has my spoon?'))                    # another line's words are not nothing
        self.assertEqual((d['goes_on'], d['missing'], bool(d['finished'])), ('director', ['V03', 'V04'], True))
        self.submit(2, self.record('V03', 'Come in. Who sent you?', 2), self.record('V04', '', 2)); self.file(2, code=1)
        self.assertEqual([l['state'] for l in self.filed(2)['lines']], ['in', 'nothing']); self.assertEqual(self.filed(2)['missing'], ['V04'])
        self.submit(3, self.record('V04', 'I paid 40 dollars for it.', 3)); self.file(3); self.assertEqual(self.filed(3)['missing'], [])
        self.assertEqual(self.filed(1), d)                                                                   # what was filed is never changed
        self.assertIn('was filed already', self.file(3, code=2)); self.assertIn('no submission 9', self.file(9, code=2))

    def test_an_answer_from_before_ranges_were_known(self):
        """they said that it is the script, and were shown "1 -4" then; the same recording is shown as "1 to 4" now"""
        for rel, text in (('script.md', SCRIPT), ('voices/spec.py', SPEC)): self.put(rel, text.replace('I paid $40 for it.', 'I paid one to four spoons for it.').replace('I paid 40 dollars for it.', 'I paid one to four spoons for it.'))
        self.make('--own', 'C01', 'C02'); heard = 'I paid 1 -4 spoons for that.'
        self.submit(1, dict(self.record('V04', heard), answer='script', heard=heard)); self.file(1); self.assertEqual([l['state'] for l in self.filed(1)['lines']], ['in'])
        self.submit(2, self.record('V04', 'I paid 1 -4 spoons for it.', 2)); self.file(2); self.assertEqual([l['state'] for l in self.filed(2)['lines']], ['in'])          # and nothing to answer
        self.submit(3, self.record('V04', 'I paid 1 4 spoons for it.', 3)); self.file(3, code=1); self.assertEqual([l['state'] for l in self.filed(3)['lines']], ['words'])

    def check(self, sent, code=0):
        env = {**os.environ, 'HARNESS_APP': self.root, 'HARNESS_UV': self.uv}
        r = subprocess.run([sys.executable, TOOL, 'check', '--film', self.film, '--take', sent['recording'], '--line', sent['line']], env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr); return json.loads(r.stdout) if not code else r.stderr

    def test_the_words_are_checked_without_the_films_python(self):
        self.put('voices/spec.py', f"open({os.path.join(self.root, 'ran')!r}, 'w')\n" + SPEC)
        for line, words, want in (('V01', 'Who has my spoon?', dict(state='right')), ('V04', 'I paid 40 dollars for it.', dict(state='right')),
                                  ('V01', 'Who took my spoon?', dict(state='words', heard='Who took my spoon?', fold='who took my spoon')),
                                  ('V01', 'I paid 40 dollars for it.', dict(state='words', heard='I paid 40 dollars for it.', fold='i paid forty dollars for it', another=True)),
                                  ('V01', 'Bring me the hat.', dict(state='words', heard='Bring me the hat.', fold='bring me the hat', another=True)),
                                  ('V01', '', dict(state='nothing'))):
            with self.subTest(words=words):
                before = sorted(os.listdir(os.path.join(self.film, 'voices'))); shutil.rmtree(os.path.join(self.film, 'audio'), True)
                sent = self.record(line, words); self.assertEqual(self.check(sent), dict(line=line, **want))
                self.assertEqual(sorted(os.listdir(os.path.join(self.film, 'audio', 'own'))), [f'{line}-page-1.said.json', f'{line}-page-1.stt.json', f'{line}-page-1.wav'])
                self.assertEqual(sorted(os.listdir(os.path.join(self.film, 'voices'))), before)
        self.assertFalse(os.path.exists(os.path.join(self.root, 'ran'))); self.assertIn('no line V09', self.check(dict(sent, line='V09'), code=1))
        # said twice in one go: the last one counts, and a false start does not
        x, W = self.tones([0.5, 'Who took', 1.2, 'Who has my spoon?', 0.5]); p = os.path.join(self.film, 'audio/own/V01-page-2.wav'); self.write(p, x)
        with open(p[:-4] + '.said.json', 'w') as fh: json.dump(W, fh)
        self.assertEqual(self.check(dict(line='V01', recording='audio/own/V01-page-2.wav'))['state'], 'right')

    def test_a_check_that_hangs_ends_by_itself(self):
        sent = self.record('V01', 'Who has my spoon?'); open(os.path.join(self.film, 'audio/own/V01-page-1.said.json.slow'), 'w').close(); began = time.time()
        p = subprocess.Popen([sys.executable, TOOL, 'check', '--film', self.film, '--take', sent['recording'], '--line', 'V01'], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             env={**os.environ, 'HARNESS_APP': self.root, 'HARNESS_UV': self.uv, 'HARNESS_RECORD_CHECK_SECONDS': '2'})
        self.assertNotEqual(p.wait(20), 0); self.assertLess(time.time() - began, 15); time.sleep(0.3)
        self.assertEqual(subprocess.run(['pgrep', '-f', self.film + '.*V01-page-1.wav'], capture_output=True).stdout, b'')            # Whisper went with it

    def test_a_cut_gives_way_to_a_recording_that_comes_meanwhile(self):
        """Send takes a cut out of the talk along while the chat's own run is still writing the owner's recording of that line: that one stays. A page's
        recording, and a cut in the place of a cut, go in as ever"""
        import film
        def named(line, words, name):
            sent = self.record(line, words); new = f'audio/own/{line}-{name}.wav'
            for e in ('.wav', '.said.json'): os.rename(os.path.join(self.film, sent['recording'][:-4] + e), os.path.join(self.film, new[:-4] + e))
            return dict(sent, recording=new)
        of = lambda line: next(l for l in self.lines_file() if l['id'] == line)['takes'][0]['recording']
        kitchen, cut, more = named('V01', 'Who has my spoon?', 'kitchen'), named('V01', 'Who has my spoon?', 'talk-1'), named('V03', 'Come in. Who sent you?', 'talk-1')
        self.submit(1, cut, more); lock = film.lock_lines(self.film); p = self.run_file(1); time.sleep(1.5); self.assertIsNone(p.poll())                                # it waits for the chat's run…
        subprocess.run([sys.executable, os.path.join(HERE, 'own_voice.py'), kitchen['recording'], '--lines', 'V01'], check=True, capture_output=True, pass_fds=[lock],
                       env={**os.environ, 'FILM': self.film, 'HARNESS_APP': self.root, 'HARNESS_UV': self.uv, 'HARNESS_LINES_LOCK': str(lock)}); was = self.lines_file(); os.close(lock)      # …which has filed the line
        self.assertIn('V01 in, V03 in', p.communicate()[0]); self.assertEqual((of('V01'), of('V03')), ('audio/own/V01-kitchen.wav', 'audio/own/V03-talk-1.wav')); d = self.filed(1); self.assertEqual((d['lines'][0]['transcript'], d['missing']), ('Who has my spoon?', ['V04']))
        self.assertEqual(next(l for l in self.lines_file() if l['id'] == 'V01')['sig'], next(l for l in was if l['id'] == 'V01')['sig'])
        self.submit(2, self.record('V01', 'Who has my spoon?', 2), named('V03', 'Come in. Who sent you?', 'talk-2')); self.file(2); self.assertEqual((of('V01'), of('V03')), ('audio/own/V01-page-2.wav', 'audio/own/V03-talk-2.wav'))

    def lines_file(self):
        with open(os.path.join(self.film, 'audio', 'lines.json'), encoding='utf-8') as fh: return json.load(fh)

    def test_heard_wrong_and_words_of_their_own(self):
        said = dict(self.record('V01', 'Who has my spool?'), answer='script', heard='Who has my spool'); mine = dict(self.record('V03', 'Come in. Who told you?'), answer='mine', heard='Come in. Who told you?')
        self.check(said); self.submit(1, said, mine); self.assertIn('V01 in, V03 mine', self.file(1, code=1)); one, three = self.filed(1)['lines']
        self.assertEqual((one['state'], one['transcript']), ('in', 'Who has my spool?')); self.assertEqual(self.filed(1)['missing'], ['V04'])
        self.assertEqual((three['script'], three['heard']), ('Come in. Who SENT you?', 'Come in. Who told you?'))
        # what whoever goes on with the film does: those lines of both files, the list again, and the same recording is right
        for rel, was, now in (('script.md', 'Who sent you?', 'Who told you?'), ('voices/spec.py', '[suddenly wary] Who SENT you?', 'Who told you?')):
            with open(os.path.join(self.film, rel), encoding='utf-8') as fh: L = fh.read().split('\n')
            k = three['at'][rel] - 1; self.assertIn(was, L[k]); L[k] = L[k].replace(was, now); self.put(rel, '\n'.join(L))
        self.make(); self.assertEqual(self.sheet()['own'], ['C01']); l = [l for s in self.sheet()['scenes'] for l in s['lines'] if l['id'] == 'V03'][0]
        self.assertEqual(l['fold'], 'come in who told you'); self.assertEqual(self.check(mine)['state'], 'right')
        self.submit(2, dict(line='V03', character='C01', recording=mine['recording'], words=l['words'])); self.file(2); self.assertEqual(self.filed(2)['lines'][0]['state'], 'in')
        # what Whisper hears now is not what they were shown: asked again, never filed
        self.submit(4, dict(self.record('V01', 'Who had my spoon?', 2), answer='script', heard='Who has my spoons?')); self.file(4, code=1)
        self.assertEqual({k: self.filed(4)['lines'][0].get(k) for k in ('state', 'heard')}, dict(state='words', heard='Who had my spoon?'))
        # another line's words cannot be vouched for
        other = dict(self.record('V04', 'Who has my spoon?'), answer='script', heard='Who has my spoon?'); self.submit(3, other); self.file(3, code=1)
        self.assertEqual({k: self.filed(3)['lines'][0].get(k) for k in ('state', 'another')}, dict(state='words', another=True))

    def test_a_changed_script_files_nothing(self):
        sent = self.record('V01', 'Who has my spoon?')
        for rel, text in (('script.md', SCRIPT + ' '), ('voices/spec.py', SPEC + f"open({os.path.join(self.root, 'ran')!r}, 'w')\n")):
            self.put('script.md', SCRIPT); self.put('voices/spec.py', SPEC); n = 1 if rel == 'script.md' else 2
            self.submit(n, sent); self.put(rel, text); self.file(n, code=1); l = self.filed(n)['lines'][0]
            self.assertEqual(l['state'], 'failed'); self.assertIn('changed after the lines were sent', l['why'])
        self.assertFalse(os.path.exists(os.path.join(self.root, 'ran')))                                     # another spec.py never ran
        self.assertFalse(os.path.exists(os.path.join(self.film, 'audio', 'lines.json')))

    def test_a_character_not_marked_and_an_ai_voice_alone(self):
        self.put('voices/cast.json', '{}'); self.submit(1, self.record('V01', 'Who has my spoon?')); self.file(1, code=1)
        l = self.filed(1)['lines'][0]; self.assertEqual(l['state'], 'failed'); self.assertIn('not marked as speaking with own recordings', l['why'])
        S = self.sheet(); self.put('voices/record/submitted-2.json', json.dumps(dict(submission=2, goes_on='alma', sums=S['sums'], ai=['C01'], lines=[]))); self.file(2)
        d = self.filed(2); self.assertEqual((d['ai'], d['lines'], d['missing'], bool(d['finished'])), (['C01'], [], [], True))

    def test_cut_off_halfway_one_at_a_time_and_a_line_that_hangs(self):
        a, b = self.record('V01', 'Who has my spoon?'), self.record('V03', 'Come in. Who sent you?')
        open(os.path.join(self.film, 'audio/own/V03-page-1.said.json.slow'), 'w').close(); self.submit(1, a, b)
        p = self.run_file(1); at = os.path.join(self.film, 'voices/record/filed-1.json')
        for _ in range(600):
            if os.path.exists(at) and len(self.filed(1)['lines']) == 1: break
            time.sleep(0.05)
        self.submit(2, b); two = self.run_file(2); time.sleep(0.7); self.assertIsNone(two.poll()); self.assertFalse(os.path.exists(at.replace('-1', '-2')))    # it waits
        os.remove(os.path.join(self.film, 'audio/own/V03-page-1.said.json.slow')); p.send_signal(signal.SIGTERM); p.communicate(); d = self.filed(1)
        self.assertEqual(([l['line'] for l in d['lines']], d['pid'], 'finished' in d), (['V01'], p.pid, False))
        for _ in range(40):                                                                                  # what it had started stops with it
            left = subprocess.run(['pgrep', '-f', self.film + '.*V03-page-1.wav'], capture_output=True).stdout
            if not left: break
            time.sleep(0.05)
        self.assertEqual(left, b'')
        two.communicate(); self.assertEqual(self.filed(2)['lines'][0]['state'], 'in')

    def test_ctrl_c_and_a_run_that_is_killed(self):
        l = self.record('V01', 'Who has my spoon?'); slow = os.path.join(self.film, 'audio/own/V01-page-1.said.json.slow')
        busy = lambda: subprocess.run(['pgrep', '-f', 'whisper_words.py .*' + self.film + '.*V01-page-1.wav'], capture_output=True).stdout      # Whisper itself, in its stand-in
        def wait(what):
            for _ in range(200):
                if what(): return True
                time.sleep(0.05)
        for n, sig in enumerate((signal.SIGINT, signal.SIGHUP, signal.SIGKILL), 1):
            with self.subTest(sig=sig):
                open(slow, 'w').close(); self.submit(n, l); p = self.run_file(n); self.assertTrue(wait(busy))
                p.send_signal(sig); p.wait(); p.stdout.close()
                if sig != signal.SIGKILL: self.assertTrue(wait(lambda: not busy()))
                else: self.assertTrue(busy())                                                    # nobody could stop it: the next run waits for it
        self.submit(9, l); nine = self.run_file(9); time.sleep(0.7); self.assertIsNone(nine.poll()); self.assertFalse(os.path.exists(os.path.join(self.film, 'voices/record/filed-9.json')))
        subprocess.run(['pkill', '-KILL', '-f', self.film + '.*V01-page-1']); os.remove(slow); nine.communicate(); self.assertEqual(self.filed(9)['lines'][0]['state'], 'in')

    def test_a_line_said_in_another_voice_is_in(self):
        """The recording had the right words: that nobody could listen to the line in its other voice makes it no failure."""
        import voice_box, test_voice_box; box = os.path.join(self.root, 'box'); home = os.path.join(box, voice_box.CONVERTER); os.makedirs(os.path.join(home, 'env', 'bin')); py = os.path.join(home, 'env', 'bin', 'python')
        with open(py, 'w') as fh: fh.write(test_voice_box.CHANGER.format(python=sys.executable, at=box, here=HERE))
        os.chmod(py, 0o755)
        with open(os.path.join(home, voice_box.MODEL['name']), 'wb') as fh: fh.truncate(voice_box.MODEL['size'])
        with open(os.path.join(box, 'installed.json'), 'w') as fh: json.dump(dict(converter=voice_box.CONVERTER, model=voice_box.MODEL['sha256'], parts=voice_box._parts()), fh)
        self.put('voices/polish.json', '{"C01": {"voice": "warm-girl"}}'); self.submit(1, self.record('V01', 'Who has my spoon?'))
        with mock.patch.dict(os.environ, HARNESS_VOICE_BOX=box): self.file(1)
        import film; l = film.load_lines(self.film)[0]; self.assertEqual((self.filed(1)['lines'][0]['state'], l['takes'][0]['polish']['said_as'], l['verified']), ('in', 'warm-girl', False))
        with open(os.path.join(box, 'fails'), 'w'): pass                        # it can't be made: in, in the person's own voice
        self.submit(2, self.record('V03', 'Come in. Who sent you?'))
        with mock.patch.dict(os.environ, HARNESS_VOICE_BOX=box): self.file(2)
        l = next(l for l in film.load_lines(self.film) if l['id'] == 'V03'); self.assertEqual((self.filed(2)['lines'][0]['state'], 'too short' in l['takes'][0]['polish']['no_voice']), ('in', True))

    def test_the_wait_for_another_run_counts_for_no_line(self):
        import film, record_page, threading; l = self.record('V01', 'Who has my spoon?'); held = film.lock_lines(self.film); threading.Timer(7, os.close, [held]).start(); began = time.time()
        with mock.patch.dict(os.environ, HARNESS_UV=self.uv), mock.patch.object(record_page, 'LINE_SECONDS', 6): got = record_page.one_line(self.film, l, self.sheet(), self.sheet()['sums'])
        self.assertEqual((got['state'], time.time() - began > 7), ('in', True), got); os.close(film.lock_lines(self.film, wait=False))      # and it let go of the lock

    def test_two_runs_never_write_the_lines_at_once(self):
        self.submit(1, self.record('V01', 'Who has my spoon?')); self.file(1)
        import film; held = film.lock_lines(self.film); self.submit(2, self.record('V03', 'Come in. Who sent you?')); p = self.run_file(2)
        r = subprocess.run([sys.executable, os.path.join(HERE, 'record.py'), '--film', self.film, '--redo', 'V01', '--no-wait'], capture_output=True, text=True); self.assertEqual((r.returncode, 'another run' in r.stderr), (75, True), r)
        time.sleep(3); self.assertIsNone(p.poll()); self.assertEqual([l['id'] for l in film.load_lines(self.film)], ['V01'])      # record.py waits its turn
        os.close(held); p.communicate(); self.assertEqual([l['id'] for l in film.load_lines(self.film)], ['V01', 'V03'])
        held = film.lock_lines(self.film); self.put('voices/spec.py', 'raise SystemExit("spec.py ran")'); self.addCleanup(os.close, held)      # it looks at the lock first
        self.assertEqual(subprocess.run([sys.executable, os.path.join(HERE, 'record.py'), '--film', self.film, '--redo', 'V01', '--no-wait'], capture_output=True).returncode, 75)

    def test_the_lines_are_written_whole(self):
        import film; L = [dict(id=f'V{i}', text='x' * 400) for i in range(200)]; os.makedirs(os.path.join(self.film, 'audio')); film.save_lines(self.film, L)
        code = f"import sys; sys.path.insert(0, {HERE!r}); import film\nfor _ in range(400): film.save_lines({self.film!r}, film.load_lines({self.film!r}))"
        p = subprocess.Popen([sys.executable, '-c', code]); reads = 0
        while p.poll() is None: self.assertEqual(len(film.load_lines(self.film)), 200); reads += 1
        self.assertEqual((p.returncode, reads > 20, os.listdir(os.path.join(self.film, 'audio'))), (0, True, ['lines.json']))

    def test_a_line_that_is_only_a_sound_is_not_waited_for(self):
        self.put('script.md', SCRIPT.replace('"I paid 40 dollars for it."', '"[laughs]"')); self.put('voices/spec.py', SPEC.replace('"I paid $40 for it."', '"[laughs]"')); self.make()
        self.submit(1, self.record('V01', 'Who has my spoon?'), self.record('V03', 'Come in. Who sent you?')); self.file(1); d = self.filed(1)
        self.assertEqual((d['missing'], d['sounds']), ([], ['V04']))

    def test_a_character_with_no_folder_has_their_name(self):
        os.remove(os.path.join(self.film, 'voices', 'cast.json'))
        pick = lambda *a: subprocess.run([sys.executable, os.path.join(HERE, 'pick.py'), *a], env={**os.environ, 'FILM': self.film}, capture_output=True, text=True)
        def cast():
            with open(os.path.join(self.film, 'voices', 'cast.json'), encoding='utf-8') as fh: return json.load(fh)
        pick('C01', '--own', '--name', 'lil jimmy jim-jam'); self.assertEqual(cast()['C01']['name'], 'lil jimmy jim-jam')
        os.makedirs(os.path.join(self.film, 'cast', 'C02-agnes')); pick('C02', '--own', '--name', 'somebody'); self.assertEqual(cast()['C02']['name'], 'Agnes')

    def test_a_line_has_its_time(self):
        import record_page
        l = self.record('V01', 'Who has my spoon?'); open(os.path.join(self.film, 'audio/own/V01-page-1.said.json.slow'), 'w').close()
        os.environ['HARNESS_UV'] = self.uv; self.addCleanup(os.environ.pop, 'HARNESS_UV'); was, record_page.LINE_SECONDS = record_page.LINE_SECONDS, 1; began = time.time()
        try: got = record_page.one_line(self.film, l, self.sheet(), self.sheet()['sums'])
        finally: record_page.LINE_SECONDS = was
        self.assertEqual((got['state'], time.time() - began < 20), ('failed', True)); self.assertIn('was stopped', got['why'])


if __name__ == '__main__':
    unittest.main()
