"""Two people's scene through every free step, under names a tag or a file name cannot hold: cast (cast_model.py's tags), the
script's lines, the previz lines, the dialogue track, the mouth cues, who opens which mouth, the take with a stand-in Blender, the
judge's pack and the captions. In each pair the one is easily taken for the other, or has no Latin letter; nobody says the other's line.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_names.py [-v]
Needs ffmpeg and ffprobe, as test_take.py, whose film and stand-in Blender these are. The app's own steps: scripts/names-test.ts."""
import json, os, shutil, subprocess, sys, unittest
from types import SimpleNamespace as NS
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); STUDIO = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, HERE)
import cast_model, dialogue, judge_pack, person, take, take_check, test_take
import script_md
sys.path.insert(0, os.path.join(STUDIO, 'tools', 'edit'))
from kit import faces
from kit.film import Film
BLENDER = next((p for p in (os.environ.get('BLENDER_BIN'), '/Applications/Blender.app/Contents/MacOS/Blender', shutil.which('blender')) if p and os.path.isfile(p)), None)
WORDS = ('Who took my spoon?', 'Not me.', 'Then who?', 'Ask the cat.')
PAIRS = (("lil jimmy jim-jam", "Jim", 'LIL_JIMMY_JIM_JAM', 'JIM'), ("Zoë O’Hara", "Мая", 'ZOE_O_HARA', 'MAYA'), ('小明', '3-piece pete', 'MODEL', 'MODEL_2'), ('Jo-Jo', 'Jo Jo', 'JO_JO', 'JO_JO_2'), ("d'arcy", 'D Arcy-Smith', 'D_ARCY', 'D_ARCY_SMITH'))
KIT = """import json, sys, types; from unittest import mock
for m in ('bpy', 'bpy.app', 'bmesh', 'mathutils', 'mathutils.bvhtree', 'mathutils.kdtree'): sys.modules[m] = mock.MagicMock()
sys.path.insert(0, sys.argv[1])
from kit import clips, figures as g, cameras as c, movements, speech; from kit.core import S; from kit.film import Film
S.film = Film(sys.argv[2]); S.film_dir = sys.argv[2]; S.fps = 24; S.dur = 9.0; out = {}; played = []; clips.act = lambda who, *a: played.append(who)
for t in sys.argv[3].split(','): g.FIGS[t] = dict(arm=types.SimpleNamespace(name=t), T={}, height=1.0)
def ask(f, *a):
    try: return f(*a)
    except SystemExit as e: return str(e)
    except KeyError: return None
for w in json.loads(sys.argv[4]):
    c.SHOTS.clear(); ask(lambda: c.shot('1', 0, 1, 40, (0, 0, 0), (0, 0, 0), in_frame=[w], focus=w)); out[w] = [ask(lambda: g.figure(w)[0].name), ask(g.speaker, dict(who=w, text='x')), ask(g.fig_name, w)] + [x for s in c.SHOTS for x in (*s['in_frame'], s['focus_fig'])]
    speech.WANTED.clear(); ask(lambda: speech.camera_move('zoom', 1, to=w)); out[w] += [m['to'] for m in speech.WANTED]
    for t, f in g.FIGS.items():                       # an own rig plays its clip: whose is it?
        f['kind'] = 'own'; played.clear(); ask(movements.play, w, 0.0, 'wave'); f['kind'] = None; out[w] += [t] * len(played)
print('KIT ' + json.dumps(out))"""


Base = type('Base', (unittest.TestCase,), {k: v for k, v in vars(test_take.Film).items() if not k.startswith('test_')})        # its film and its steps, not its cases


class Names(Base):
    def scene(self, a, b, spelt=str.upper):
        """the film of a (C01) and b (C02), cast, with four lines said in turns; spelt: how the previz lines write a name. Returns [their tags]"""
        planned, pins = {}, {}
        for cid, name in (('C01', a), ('C02', b)):
            t, = cast_model._tags(planned, pins, cid, name); planned[t] = {'name': name, 'height': 1.0}; pins[t] = {'cid': cid, 'version': 1}
        self.put('blender/cast.json', {'cast': pins}); self.put('previz/film.json', {'ratio': '9:16', 'fps': 24, 'cast': planned}); self.put('voices/cast.json', {'C01': {'name': a}, 'C02': {'name': b}})
        self.put('script.md', '# x\n\n## IDs\n\n| what | IDs | this film |\n|---|---|---|\n| character | C01… | C01 %s, the first · C02 %s |\n\n## Script\n\n### S1 · The spoon · L01\n\n' % (a, b)
                 + '\n'.join('**%s:** "%s"' % ((a, b)[i % 2].upper(), w) for i, w in enumerate(WORDS)) + '\n')
        for i in range(4):
            self.put('audio/lines/V0%d.wav' % (i + 1), ''); subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', 'sine=f=%d:r=44100:d=0.3' % (300 + 100 * i), '-af', 'volume=4,adelay=100,apad=pad_dur=0.1', '-ac', '1', self.at('audio/lines/V0%d.wav' % (i + 1))], check=True)
        self.put('audio/lines.json', [dict(id='V0%d' % (i + 1), character=('C01', 'C02')[i % 2], name=(a, b)[i % 2], file='audio/lines/V0%d.wav' % (i + 1), text=w, seconds=0.5, speech_start=0.1, speech_end=0.4) for i, w in enumerate(WORDS)])
        self.previz(lines=[dict(who=spelt((a, b)[i % 2]), text=w, t=[0.1 + 0.45 * i, 0.4 + 0.45 * i]) for i, w in enumerate(WORDS)], moves=[]); return list(pins)

    def test_each_says_their_own_lines_all_the_way(self):
        for a, b, *want in PAIRS:
            with self.subTest(names=(a, b)):
                tags = self.scene(a, b); self.assertEqual(tags, want); n = len(self.takes()) + 1; self.ok()
                D = test_take.rjson(self.at('generations/S1/blender/S1-dialogue.json')); self.assertEqual([(l['id'], l['character']) for l in D['lines']], [('V01', 'C01'), ('V02', 'C02'), ('V03', 'C01'), ('V04', 'C02')])
                for cid, ids in (('C01', ['V01', 'V03']), ('C02', ['V02', 'V04'])): self.assertEqual([l['id'] for l in test_take.rjson(self.at('generations/S1/blender/S1-mouth-%s.json' % cid))['lines']], ids)
                T = test_take.rjson(self.at('previz/S1/S1-previz-take-1.json')); models = {t: dict(cid=c, version=1, data={'face': {'mouth': 'texture'}}) for t, c in zip(tags, ('C01', 'C02'))}
                got, off = faces.spoken(NS(lines=T['lines'], folder=self.at('generations/S1'), gen='S1', fps=24, frames=48, models=models), self.film)
                self.assertEqual(({t: [l['id'] for l in C['lines']] for t, C in got.items()}, off), ({tags[0]: ['V01', 'V03'], tags[1]: ['V02', 'V04']}, set()))
                J = judge_pack.read_take(self.film, 'S1', n); self.assertEqual(J['who'], {'C01': tags[0], 'C02': tags[1]}); self.assertEqual(len({judge_pack.plain(t) for t in J['who'].values()}), 2)
                p = 'previz/S1/beauty/S1-beauty-%d.json' % n; B = test_take.rjson(self.at(p)); B['beauty']['cast'].pop(tags[1]); self.put(p, B); self.assertEqual(judge_pack.read_take(self.film, 'S1', n)['who'], {'C01': tags[0], 'C02': tags[1]})      # (one with no model there)
                self.assertEqual([r['who'] for r in script_md.lines(self.at('script.md'))], [a, b, a, b])

    def kit(self, *words, figs):
        """what the kit makes of each word: [figure()'s, a line's, any other call's, in_frame's, focus's, camera_move()'s, play()'s]"""
        r = subprocess.run([sys.executable, '-c', KIT, os.path.join(STUDIO, 'tools', 'previz'), self.film, ','.join(figs), json.dumps(words)], capture_output=True, text=True, env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1'))
        self.assertIn('KIT ', r.stdout, r.stderr[-1500:]); return json.loads(r.stdout.split('KIT ')[1])

    def test_the_scene_script_and_its_lines_mean_the_same_one(self):
        for a, b, ta, tb in PAIRS:
            with self.subTest(names=(a, b)):
                tags = self.scene(a, b); got = self.kit(a, a.upper(), ta, b, b.upper(), tb, figs=tags); self.assertEqual(got, {**{w: [ta] * 7 for w in (a, a.upper(), ta)}, **{w: [tb] * 7 for w in (b, b.upper(), tb)}})
        self.put('previz/film.json', {}); self.put('blender/cast.json', {})                                  # a grey previz whose film names nobody
        got = self.kit('Jo Jo', 'jo-jo', 'the lamp boy', 'BAKER', 'tea cup', figs=['JO JO', 'JO-JO', 'THE LAMP BOY', 'BAKER'])
        self.assertEqual(got, {'Jo Jo': ['JO JO'] * 7, 'jo-jo': ['JO-JO'] * 7, 'the lamp boy': ['THE LAMP BOY'] * 7, 'BAKER': ['BAKER'] * 7, 'tea cup': [got['tea cup'][0], 'TEA_CUP', None] + ['TEA_CUP'] * 3})

    def test_lines_written_with_the_tags(self):
        for a, b, *_ in PAIRS:
            with self.subTest(names=(a, b)):
                tags = self.scene(a, b); lines = [dict(who=tags[i % 2], text=w, t=[i, i + 1]) for i, w in enumerate(WORDS)]; self.previz(lines=[dict(l, t=[0.1 + 0.45 * i, 0.4 + 0.45 * i]) for i, l in enumerate(lines)], moves=[]); self.ok()
                D = test_take.rjson(self.at('generations/S1/blender/S1-dialogue.json'))['lines']; self.assertEqual([l['id'] for l in D], ['V01', 'V02', 'V03', 'V04']); film = Film(self.film); models = {t: dict(cid=c) for t, c in zip(tags, ('C01', 'C02'))}
                self.assertEqual([faces.speaker(l, models, film) for l in D], tags * 2); self.assertEqual([l['tag'] for l in take_check.tagged(lines, film)], tags * 2)
                self.assertEqual([l['tag'] for l in take_check.tagged([dict(who=n.upper()) for n in (a, b)], film)], tags)

    def test_one_s_tag_is_the_other_s_name(self):
        """nothing is guessed: the scene stops and names both, until the line says which. What the kit hands on is its own tag, and that one's"""
        tags = self.scene('Боби', 'Bobi'); self.assertEqual(tags, ['BOBI', 'BOBI_2']); film = Film(self.film); records, cast = test_take.rjson(self.at('audio/lines.json')), test_take.rjson(self.at('voices/cast.json')); also = dialogue.tags(self.film)
        got = self.kit('Bobi', 'BOBI', 'БОБИ', 'BOBI_2', figs=tags); self.assertEqual((got['БОБИ'], got['BOBI_2'], got['BOBI'][2:]), (['BOBI'] * 7, ['BOBI_2'] * 7, ['BOBI'] * 5))
        for x in got['Bobi'] + got['BOBI'][:2]: self.assertIn("can be Боби (BOBI) or Bobi (BOBI_2): write Боби or BOBI_2. A line keeps the name and adds character='C01' or character='C02'", x)
        self.assertEqual(len(got['Bobi']), 3)
        self.assertEqual([film.fits('BOBI'), film.fits('BOBI', 'C01'), film.fits('BOBI', 'C02')], [tags, ['BOBI'], ['BOBI_2']])
        said = [dict(who='BOBI', text=w, t=[i, i + 1]) for i, w in enumerate(WORDS)]
        with self.assertRaisesRegex(dialogue.Refused, 'BOBI can be Боби or Bobi.*give the line its id'): dialogue.match('S1', said, records, cast, also)
        for more in ('id', 'character'): self.assertEqual([r['id'] for _, r in dialogue.match('S1', [dict(l, **{more: r[more]}) for l, r in zip(said, records)], records, cast, also)], ['V01', 'V02', 'V03', 'V04'])
        self.assertEqual([faces.speaker(dict(who='BOBI', character=c), {t: dict(cid=k) for t, k in zip(tags, ('C01', 'C02'))}, film) for c in ('C01', 'C02')], tags)
        three = {'ANNA': dict(cid='C01'), 'BOBI': dict(cid='C01'), 'BOBI_2': dict(cid='C02')}; self.assertEqual([faces.speaker(dict(who='BOBI', character=c), three, film) for c in ('C01', 'C02')], tags)      # (Anna has Боби's model, and stands first)

    @unittest.skipUnless(BLENDER, 'no Blender here')
    def test_a_scene_with_two_who_are_easily_taken_for_each_other(self):
        """built by the kit: each stands, is filmed, moves and says their own lines, and one alone can be built too"""
        L = lambda *said: [dict(zip(('who', 'character'), s if isinstance(s, tuple) else (s,))) for s in said]; zoe = {'ZOE': 'Zoë', 'ZOE_2': 'Zoe'}; ids = {'ZOE': 'C01', 'ZOE_2': 'C02'}
        for cast, pins, names, lines, want in ((zoe, ids, ['Zoë', 'ZOE_2'], L('ZOË', ('ZOE', 'C02'), ('ZOE', 'C01')), ['ZOE', 'ZOE_2', 'ZOE']), (zoe, {}, ['Zoë', 'ZOE_2'], L('ZOË', 'ZOE_2', 'ZOE_2'), ['ZOE', 'ZOE_2', 'ZOE_2']), (zoe, {}, ['Zoë'], L('Zoë', 'ZOË', 'zoë'), ['ZOE'] * 3),
                                               ({'BOBI': 'Боби', 'BOBI_2': 'Bobi'}, {'BOBI': 'C01', 'BOBI_2': 'C02'}, ['Боби', 'BOBI_2'], L(('БОБИ', 'C01'), ('BOBI', 'C02'), ('BOBI', 'C01')), ['BOBI', 'BOBI_2', 'BOBI']),
                                               ({'BAKER': 'Old baker', 'GUEST': 'Baker'}, {}, ['Old baker', 'GUEST'], L('OLD BAKER', 'GUEST', 'Old baker'), ['BAKER', 'GUEST', 'BAKER'])):
            with self.subTest(names=names, ids=pins):
                os.path.exists(self.at('blender/cast.json')) and os.remove(self.at('blender/cast.json')); self.put('previz/film.json', dict(ratio='9:16', fps=24, cast={t: dict(name=n, height=1.0) for t, n in cast.items()})); tags = list(dict.fromkeys(want))
                r = subprocess.run([BLENDER, '-b', '--python-exit-code', '1', '--disable-autoexec', '-P', os.path.join(HERE, 'fixtures', 'names_scene.py'), '--', '--film', self.film, '--ids', json.dumps(pins), '--as', json.dumps([names, lines]), '--facts'], capture_output=True, text=True, env=dict(os.environ, PREVIZ_SLOT='1', PYTHONDONTWRITEBYTECODE='1'))
                self.assertEqual(r.returncode, 0, r.stdout[-1500:] + r.stderr[-1500:]); got = json.loads(r.stdout.split('NAMES ')[1].splitlines()[0]); facts = test_take.rjson(self.at('previz/S1/S1-facts.json'))
                self.assertEqual(got, dict(figures=tags, in_frame=[[t] for t in tags] + [tags], to=tags[-1], says={t: [w for w, x in zip(WORDS[1:], want) if x == t] for t in tags}))
                self.assertEqual([m['who'] for m in facts['moves']], tags)

    def test_one_name_is_one_speaker(self):
        """a character's looks (C01 Ines, C01a Ines), two guards called Guard, a recording without a character: every line is found, by its id or its words"""
        self.scene('Ines', 'Bruno'); R = [dict(id='V0%d' % (i + 1), character=c, name=n, file='x.wav', text=w) for i, (c, n, w) in enumerate(zip(('C01', 'C01a', 'C02', None), ('Ines', 'Ines', 'Bruno', 'Ines'), WORDS))]
        for cast in ({'C01': {'name': 'Ines'}, 'C01a': {'name': 'Ines'}, 'C02': {'name': 'Bruno'}}, {'C01': {'name': 'Ines'}}, {}):
            for more in (True, False):
                lines = [dict({'id': r['id']} if more else {}, who=r['name'].upper(), text=r['text'], t=[i, i + 1]) for i, r in enumerate(R)]; self.assertEqual([r['id'] for _, r in dialogue.match('S1', lines, R, cast, dialogue.tags(self.film))], ['V01', 'V02', 'V03', 'V04'])
        self.assertEqual(cast_model._tags({'BAKER': {'name': 'Baker'}, 'BAKER_2': {'name': 'Baker'}}, {}, 'C03', 'Baker'), ['BAKER'])
        self.assertEqual(cast_model._tags({'JO_JO': {'name': 'Jo-Jo'}, 'JO_JO_2': {'name': 'Jo Jo'}}, {}, 'C03', 'Jo Jo'), ['JO_JO_2'])

    def test_the_first_cut_s_lines(self):
        import first_cut
        self.put('script.md', '# x\n\n## IDs\n\n| character | C01… | C01 lil jimmy jim-jam · C02 小明 |\n\n## Script\n\n### S1 · x · y\n\n**Title card:** "THE END"\n**lil jimmy jim-jam:** "Not me."\n**小明:** "Me."\n**BRUNO** *(low):* "Who?"\n')
        self.assertEqual([l['who'] for l in first_cut.script_lines(NS(dir=self.film))], ['lil jimmy jim-jam', '小明', 'BRUNO'])

    def test_one_model_two_tags(self):
        """a model cast a second time under another tag: each tag's own lines, as blender/cast.json pins them"""
        models = {t: dict(cid='C01') for t in ('JIM', 'LIL_JIMMY_JIM_JAM')}; self.put('blender/cast.json', {'cast': {t: dict(cid='C01', version=1) for t in models}}); film = Film(self.film)
        self.assertEqual([faces.speaker(dict(who=w, character='C01'), models, film) for w in ('LIL JIMMY JIM-JAM', 'JIM', 'SOMEONE')], ['LIL_JIMMY_JIM_JAM', 'JIM', 'JIM'])

    def test_however_the_scene_spells_them(self):
        """as the user writes it, in capitals, as a tag, with another hyphen or apostrophe"""
        for a, b, *_ in PAIRS[:3]:
            tags = self.scene(a, b); records, cast = test_take.rjson(self.at('audio/lines.json')), test_take.rjson(self.at('voices/cast.json')); film = Film(self.film)
            for spelt in (str, str.upper, lambda n: n.replace('-', '‑').replace('’', "'"), lambda n: '  %s ' % n.title(), lambda n: tags[n == b]):
                with self.subTest(names=(a, b), spelt=(spelt(a), spelt(b))):
                    lines = [dict(who=spelt(n).upper(), text=w, t=[i, i + 1]) for i, (n, w) in enumerate(zip((a, b, a, b), WORDS))]
                    self.assertEqual([r['id'] for _, r in dialogue.match('S1', lines, records, cast, dialogue.tags(self.film))], ['V01', 'V02', 'V03', 'V04']); self.assertEqual([film.tag(spelt(a)), film.tag(spelt(b))], tags)
            with self.assertRaisesRegex(dialogue.Refused, 'no recorded line'): dialogue.match('S1', [dict(who=b.upper(), text=WORDS[0], t=[0, 1])], records, cast, dialogue.tags(self.film))
            with self.assertRaisesRegex(dialogue.Refused, "'s line: fix the id or the speaker"): dialogue.match('S1', [dict(id='V01', who=b.upper(), text=WORDS[0], t=[0, 1])], records, cast)

    def test_the_captions_spell_the_name_as_the_user_does(self):
        self.scene('lil jimmy jim-jam', 'Jim'); subprocess.run([sys.executable, os.path.join(STUDIO, 'tools', 'release', 'make_script_json.py'), '--film', self.film, '--script', 'script.md'], check=True, capture_output=True)
        self.assertEqual([l['who'] for l in test_take.rjson(self.at('social/script.json'))], ['lil jimmy jim-jam', 'Jim'] * 2)
        self.assertEqual([script_md.who_of(n) for n in ("D'ARCY", 'JIM-JAM', "THE KING'S MAN", 'AI', 'Maren', 'МАЯ')], ["D'Arcy", 'Jim-Jam', "The King's Man", 'AI', 'Maren', 'Мая']); self.assertEqual(script_md.who_of('MAREN', {'C01': 'MAREN'}), 'Maren')


class Persons(unittest.TestCase):
    def test_who_is_who(self):
        people = {'C01': 'Lil Jimmy Jim-Jam', 'C02': 'Jim', 'C03': ['Zoë', 'ZOE_2'], 'C04': '小明', 'C05': '小红', 'C06': 'Jo-Jo', 'C07': 'Jo Jo'}
        for who, cid in (('LIL JIMMY JIM-JAM', 'C01'), ('LIL_JIMMY_JIM_JAM', 'C01'), ('jim', 'C02'), ('Jimmy', None), ('Jim-Jam', None), ('ZOE', 'C03'), ('zoe 2', 'C03'), ('小明', 'C04'), ('小', None), ('', None), ('jo‐jo', 'C06'), ('JO_JO', 'C07'), ("jo'jo", None)):
            self.assertEqual(person.find(who, people), cid, who)
        for a, b, same in (('Jim 小', 'Jim', False), ('小明', '小红', False), ("O'Hara", 'O’HARA', True), ('Straße', 'STRASSE', True), ('Мая', 'Maya', True), ('', '', False), ('!?', '!?', True)): self.assertEqual(person.same(a, b), same, (a, b))
        for name, tag in (("lil jimmy jim-jam", 'LIL_JIMMY_JIM_JAM'), ("Zoë O’Hara", 'ZOE_O_HARA'), ('小明', ''), ('3-piece pete', ''), ('Мая', 'MAYA'), ('  Jim  ', 'JIM')): self.assertEqual(person.tag(name), tag)


if __name__ == '__main__':
    unittest.main()
