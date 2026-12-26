"""Two people's scene through every free step, under names a tag or a file name cannot hold (#195): cast (cast_model.py's tags), the
script's lines, the previz lines, the dialogue track, the mouth cues, who opens which mouth, the take with a stand-in Blender, the
judge's pack and the captions. In each pair the one is easily taken for the other, or has no Latin letter; nobody says the other's line.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_names.py [-v]
Needs ffmpeg and ffprobe, as test_take.py, whose film and stand-in Blender these are. The app's own steps: scripts/names-test.ts."""
import json, os, subprocess, sys, unittest
from types import SimpleNamespace as NS
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); STUDIO = os.path.dirname(os.path.dirname(HERE)); sys.path.insert(0, HERE)
import cast_model, dialogue, judge_pack, person, take, test_take
import script_md
from kit import faces
from kit.film import Film
WORDS = ('Who took my spoon?', 'Not me.', 'Then who?', 'Ask the cat.')
PAIRS = (("lil jimmy jim-jam", "Jim", 'LIL_JIMMY_JIM_JAM', 'JIM'), ("Zoë O’Hara", "Мая", 'ZOE_O_HARA', 'MAYA'), ('小明', '3-piece pete', 'MODEL', 'MODEL_2'), ('Jo-Jo', 'Jo Jo', 'JO_JO', 'JO_JO_2'), ("d'arcy", 'D Arcy-Smith', 'D_ARCY', 'D_ARCY_SMITH'))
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
                self.assertEqual([r['who'] for r in script_md.lines(self.at('script.md'))], [a, b, a, b])

    def test_one_model_two_tags(self):
        """a model cast a second time under another tag: each tag's own lines, by the name film.json gives it"""
        film = NS(tag=Film(self.film).tag); models = {t: dict(cid='C01') for t in ('JIM', 'LIL_JIMMY_JIM_JAM')}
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
        self.assertEqual([script_md.who_of(n) for n in ("D'ARCY", 'JIM-JAM', "THE KING'S MAN", 'AI', 'Maren', 'МАЯ')], ["D'Arcy", 'Jim-Jam', "The King's Man", 'AI', 'Maren', 'Мая'])


class Persons(unittest.TestCase):
    def test_who_is_who(self):
        people = {'C01': 'Lil Jimmy Jim-Jam', 'C02': 'Jim', 'C03': ['Zoë', 'ZOE_2'], 'C04': '小明', 'C05': '小红', 'C06': 'Jo-Jo', 'C07': 'Jo Jo'}
        for who, cid in (('LIL JIMMY JIM-JAM', 'C01'), ('LIL_JIMMY_JIM_JAM', 'C01'), ('jim', 'C02'), ('Jimmy', None), ('Jim-Jam', None), ('ZOE', 'C03'), ('zoe 2', 'C03'), ('小明', 'C04'), ('小', None), ('', None), ('jo‐jo', 'C06'), ('JO_JO', 'C07'), ("jo'jo", None)):
            self.assertEqual(person.find(who, people), cid, who)
        for a, b, same in (('Jim 小', 'Jim', False), ('小明', '小红', False), ("O'Hara", 'O’HARA', True), ('Straße', 'STRASSE', True), ('Мая', 'Maya', True), ('', '', False), ('!?', '!?', True)): self.assertEqual(person.same(a, b), same, (a, b))
        for name, tag in (("lil jimmy jim-jam", 'LIL_JIMMY_JIM_JAM'), ("Zoë O’Hara", 'ZOE_O_HARA'), ('小明', ''), ('3-piece pete', ''), ('Мая', 'MAYA'), ('  Jim  ', 'JIM')): self.assertEqual(person.tag(name), tag)


if __name__ == '__main__':
    unittest.main()
