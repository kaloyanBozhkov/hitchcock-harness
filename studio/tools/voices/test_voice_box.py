"""Offline tests of the voice box (voice_box.py) and of the lines record.py builds with it.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/voices/test_voice_box.py [-v]
The changer itself (tools/voicebox/chatterbox/say.py, with its Python and its model of a gigabyte) is not run here: a stand-in answers as it
does and gives the line back an octave of hiss brighter, so that it can be told from the plain one. No Whisper, no download, no
recording of a person. Needs numpy and ffmpeg."""
import json, os, sys, unittest
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import measure, polish, voice_box
from test_polish import InAFilm

CHANGER = '''#!{python}
import json, os, sys, time
at = {at!r}; sys.path.insert(0, {here!r}); import film, subprocess
print('a library says something', file=sys.stderr)
def answer(**k): print(json.dumps(k), flush=True)
def count(what): open(os.path.join(at, what), 'a').write('x')
if '--device' in sys.argv and sys.argv[-1] == 'mps' and not os.path.exists(os.path.join(at, 'chip')): answer(error='no graphics chip'); sys.exit()
count('loads'); answer(loaded=0.1)
for text in sys.stdin:
    j = json.loads(text); assert os.path.isfile(j['voice']) and os.path.isfile(j['line']) and j['steps'] == 10
    if os.path.exists(os.path.join(at, 'killed')): os.kill(os.getpid(), 9)
    if os.path.exists(os.path.join(at, 'dies')): sys.exit('Killed: no memory')
    if os.path.exists(os.path.join(at, 'fails')): answer(error='ValueError: too short'); continue
    count('says'); subprocess.run([film.FFMPEG, '-y', '-v', 'error', '-i', j['line'], '-af', 'highshelf=f=3000:g=12', '-ar', '24000', j['out']], check=True); time.sleep(0.05)
    answer(seconds=1.0, moved=0, took=2.0 if sys.argv[-1] == 'mps' else 9.0)
'''
WHISPER = '''#!{python}
import json, os, sys
at = {at!r}; audio, out = sys.argv[sys.argv.index('--model') - 2:][:2]; p = os.path.join(at, 'hears'); words = open(p).read().split('\\n') if os.path.exists(p) else ['Not once.']
said = words[0]; open(p, 'w').write('\\n'.join(words[1:] or words))
json.dump([dict(text=w, start=i, end=i + 1, type='word') for i, w in enumerate(said.split())], open(out, 'w'))
'''


class InAVoice(InAFilm):
    """A film whose Agnes speaks with own recordings (test_polish.py's), and a voice box."""
    def setUp(self):
        super().setUp(); self.box = os.path.join(self.d, 'box'); self.home = os.path.join(self.box, voice_box.CONVERTER); os.makedirs(os.path.join(self.home, 'env', 'bin')); self.env['HARNESS_VOICE_BOX'] = self.box
        for path, text in ((os.path.join(self.home, 'env', 'bin', 'python'), CHANGER), (os.path.join(self.d, 'uv'), WHISPER)):
            with open(path, 'w') as fh: fh.write(text.format(python=sys.executable, at=self.box, here=HERE))
            os.chmod(path, 0o755)
        self.env['HARNESS_UV'] = os.path.join(self.d, 'uv')
        with open(os.path.join(self.home, voice_box.MODEL['name']), 'wb') as fh: fh.truncate(voice_box.MODEL['size'])      # as big, and empty: it takes no room
        self.installed(converter=voice_box.CONVERTER, model=voice_box.MODEL['sha256'], parts=voice_box._parts())

    def installed(self, **got):
        with open(os.path.join(self.box, 'installed.json'), 'w') as fh: json.dump(got, fh)

    def mark(self, name, text=''):
        with open(os.path.join(self.box, name), 'w') as fh: fh.write(text)

    def count(self, what):
        p = os.path.join(self.box, what); return os.path.getsize(p) if os.path.exists(p) else 0

    def bright(self, rel):
        x = measure.samples(os.path.join(self.film, rel)); f = np.abs(np.fft.rfft(x)) ** 2; at = np.fft.rfftfreq(len(x), 1 / measure.speech.RATE)
        return 10 * np.log10(f[(at > 3000) & (at < 9000)].sum() / f[(at > 200) & (at < 2000)].sum())

    def test_lines_in_another_voice_and_back(self):
        """After the edit, as long and as loud, its words where they were; the box is loaded once for all of them."""
        self.tool('record.py'); old, plain = self.lines(), {i: self.read(f'audio/lines/{i}-agnes.wav') for i in ('V01', 'V02')}; was = self.bright('audio/lines/V01-agnes.wav')
        self.tool('polish.py', 'choose', 'V02', 'studio'); self.tool('polish.py', 'voice', 'C01', 'warm-girl'); self.assertEqual(json.loads(self.read('voices/polish.json')), {'C01': {'voice': 'warm-girl'}, 'V02': 'studio'})
        self.assertIn('NOT built again (pass --redo V01 V02', self.tool('record.py')); out = self.tool('record.py', '--changed'); self.assertIn('said as warm-girl', out); new = self.lines()
        self.assertEqual((self.count('loads'), self.count('says'), self.how(), [polish.said_as(l) for l in new.values()], [l['verified'] for l in new.values()]), (1, 2, ['clean', 'studio'], ['warm-girl'] * 2, [True] * 2))
        for k in ('seconds', 'speech_start', 'speech_end'): self.assertEqual(new['V01'][k], old['V01'][k])
        self.assertGreater(self.bright('audio/lines/V01-agnes.wav'), was + 6); self.assertAlmostEqual(measure.speech_level(os.path.join(self.film, new['V01']['file'])), polish.LEVEL, delta=0.5)
        self.assertEqual({i: self.read(new[i]['plain']) for i in ('V01',)}, {'V01': plain['V01']})       # the line in her own voice, for the mouth
        self.assertIn('0 built', self.tool('record.py', '--changed'))
        self.tool('polish.py', 'choose', 'C01', 'raw'); self.assertEqual(polish.settings(self.film), ({'C01': 'raw', 'V02': 'studio'}, {'C01': 'warm-girl'}))      # each keeps the other
        self.tool('polish.py', 'choose', 'C01', 'V02', 'default'); self.tool('polish.py', 'voice', 'C01', 'own'); self.assertEqual(json.loads(self.read('voices/polish.json')), {'C01': 'clean'})      # a choice, too: no universe's voice comes in its place
        self.tool('record.py', '--changed'); self.assertEqual({i: self.read(f'audio/lines/{i}-agnes.wav') for i in plain}, plain); self.assertEqual(('plain' in self.lines()['V01'], os.listdir(os.path.join(self.film, 'audio', 'plain'))), (False, []))

    def test_other_words_are_not_used(self):
        """A line that is new in its voice has the person's own then; the next --redo goes on where that one ended."""
        self.tool('record.py'); plain = self.read('audio/lines/V01-agnes.wav'); self.tool('polish.py', 'voice', 'C01', 'easy-man'); self.mark('hears', 'Knots, once.')
        for goes in (2, 4):
            out = self.tool('record.py', '--redo', 'V01'); self.assertIn('STILL IN THEIR OWN VOICE: as easy-man it said "Knots, once."', out); l = self.lines()['V01']
            self.assertEqual((l['verified'], l['takes'][0]['polish']['tries'], self.count('says'), self.read('audio/lines/V01-agnes.wav')), (False, {'clean': {'goes': goes}}, goes, plain))
        self.tool('record.py'); self.assertEqual(self.count('says'), 4)                                      # it is not tried at every run
        self.mark('hears', 'Knots, once.\nNot once.'); self.tool('record.py', '--redo', 'V01'); l = self.lines()['V01']; self.assertEqual((l['verified'], l['takes'][0]['polish']['seed']), (True, 12)); self.assertNotEqual(self.read('audio/lines/V01-agnes.wav'), plain)       # the sixth go was right
        self.env['HARNESS_UV'] = '/nowhere/uv'; self.assertIn('Whisper does not run here', self.tool('record.py', '--redo', 'V01')); self.assertEqual((self.lines()['V01']['verified'], polish.said_as(self.lines()['V01'])), (False, 'easy-man'))

    def test_other_words_leave_the_line_in_its_voice(self):
        """The film's line is in the voice already, from the same recording: another edit, or a plain --redo, that comes out with other
        words takes nothing from it, and the edit it was good in begins with the go that was right."""
        self.tool('polish.py', 'voice', 'C01', 'warm-girl'); self.mark('hears', 'Knots, once.\nNot once.'); self.tool('record.py', '--redo', 'V01'); files = ('audio/lines/V01-agnes.wav', 'audio/plain/V01-agnes.wav'); sound = [self.read(f) for f in files]
        state = lambda: (lambda l, p: (l['verified'], p['how'], p['said_as'], p['seed'], 'other_words' in p, [self.read(f) for f in files] == sound))(self.lines()['V01'], self.lines()['V01']['takes'][0]['polish'])
        ask = lambda: json.loads(self.tool('polish.py', 'preview', self.own, '--line', 'V01', '--words=Not once.')); good = (True, 'clean', 'warm-girl', 8, False, True); kept = (False, *good[1:]); self.assertEqual(state(), good)
        self.tool('polish.py', 'choose', 'V01', 'studio'); self.mark('hears', 'Knots, once.'); out = self.tool('record.py', '--changed', '--redo', 'V01'); self.assertIn('NOT BUILT AGAIN, as warm-girl it said "Knots, once."', out); self.assertIn('still clean and not studio', out)
        no = self.lines()['V01']['takes'][0]['polish']['not_built']; self.assertEqual((state(), no['how'], no['other_words'], no['verified']), (kept, 'studio', 'Knots, once.', True)); self.assertIn('0 built', self.tool('record.py', '--changed'))
        got = ask(); self.assertEqual((got['how'], got['other_words'], got['in_film']), ('studio', 'Knots, once.', False))
        self.tool('polish.py', 'choose', 'V01', 'default'); self.tool('record.py', '--changed'); self.assertEqual(state(), good); self.mark('hears', 'Not once.')
        self.tool('record.py', '--redo', 'V01'); self.assertEqual(state(), good); got = ask(); self.assertTrue(got['in_film'])        # the go that was right, and not the one after the failed ones
        with open(got['after_file'], 'rb') as fh: self.assertEqual(fh.read(), sound[0])
        self.mark('hears', 'Knots, once.'); self.assertIn('NOT BUILT AGAIN', self.tool('record.py', '--redo', 'V01')); self.assertEqual(state(), kept); self.assertEqual(self.lines()['V01']['takes'][0]['polish']['tries'], {'clean': {'seed': 8, 'goes': 3}, 'studio': {'goes': 2}})
        self.tool('polish.py', 'choose', 'V01', 'studio'); self.mark('hears', 'Not once.'); self.tool('record.py', '--redo', 'V01'); p = self.lines()['V01']['takes'][0]['polish']; self.assertEqual((self.lines()['V01']['verified'], p['how'], p['seed'], 'not_built' in p), (True, 'studio', 9, False))
        self.tool('polish.py', 'choose', 'V01', 'default'); self.tool('record.py', '--changed'); self.assertEqual(state(), good)         # and back, through a line that was built with another edit
        # a new recording has no line to keep
        new = 'audio/raw/V01-agnes-2.own'; note = json.loads(self.read('audio/raw/V01-agnes-1.own.stt.json'))
        with open(os.path.join(self.film, new + '.wav'), 'wb') as fh: fh.write(self.read('audio/raw/V01-agnes-1.own.wav'))
        self.put(new + '.stt.json', json.dumps(dict(note, cut_from=note['cut_from'] - 0.1))); self.mark('hears', 'Knots, once.'); self.assertIn('STILL IN THEIR OWN VOICE', self.tool('record.py', '--redo', 'V01'))

    def test_a_box_that_fails_leaves_the_own_voice(self):
        """The film gets the line all the same, and the run and lines.json say why; the next one may work."""
        self.tool('record.py'); plain = self.read('audio/lines/V01-agnes.wav'); self.tool('polish.py', 'voice', 'C01', 'warm-girl'); loads = self.count('loads')
        def failed(why, n=1):
            out = self.tool('record.py', '--redo', 'V01', 'V02'); self.assertIn(f'STILL IN THEIR OWN VOICE: warm-girl could not be made: {why}', out); L = self.lines()
            self.assertEqual([(l['verified'], l['takes'][0]['polish']['said_as'], 'plain' in l) for l in L.values()], [(False, 'warm-girl', False)] * 2); self.assertEqual(self.read('audio/lines/V01-agnes.wav'), plain); self.assertEqual(self.count('loads') - loads, n)
        self.mark('dies'); failed('the voice box stopped: Killed: no memory'); self.tool('polish.py', 'preview', self.own, '--line', 'V01', code=1)      # one that died is not started anew for each line
        self.mark('killed'); failed('the voice box was killed, probably because this Mac ran out of memory', 3); os.remove(os.path.join(self.box, 'killed')); os.remove(os.path.join(self.box, 'dies'))
        self.mark('fails'); failed('the voice box could not do it: ValueError: too short', 4); os.remove(os.path.join(self.box, 'fails')); self.assertIn('0 built', self.tool('record.py', '--changed'))
        self.installed(model='another', parts=''); failed('the voice box is from before, or not whole', 4)
        self.installed(converter=voice_box.CONVERTER, model=voice_box.MODEL['sha256'], parts=voice_box._parts()); self.assertIn('said as warm-girl', self.tool('record.py', '--redo', 'V01')); self.assertTrue(self.lines()['V01']['verified'])
        self.assertIn('is no voice of the voice box: warm-girl', self.tool('polish.py', 'voice', 'C01', 'nobody', code=1)); self.assertIn('name characters', self.tool('polish.py', 'voice', 'V01', 'own', code=1))
        self.put('voices/polish.json', '{"V01": {"voice": "warm-girl"}}'); self.assertIn("a voice is a character's (C01)", self.tool('record.py', '--changed', code=1))

    def test_a_box_that_fails_leaves_the_line_in_its_voice(self):
        """The film's line is in the voice already, and another edit is wanted: without the box it stays, with the edit it had."""
        self.tool('polish.py', 'voice', 'C01', 'warm-girl'); self.tool('record.py'); files = ('audio/lines/V01-agnes.wav', 'audio/plain/V01-agnes.wav')
        good, sound = self.lines()['V01'], [self.read(f) for f in files]; self.tool('polish.py', 'choose', 'V01', 'studio')
        works = lambda: self.installed(converter=voice_box.CONVERTER, model=voice_box.MODEL['sha256'], parts=voice_box._parts())
        for what, why, fail, mend in (('missing', 'not on this Mac yet', lambda: os.remove(os.path.join(self.box, 'installed.json')), works),
                                      ('killed', 'ran out of memory', lambda: self.mark('killed'), lambda: os.remove(os.path.join(self.box, 'killed')))):
            with self.subTest(what):
                fail(); out = self.tool('record.py', *(['--changed'] if what == 'missing' else ['--redo', 'V01'])); self.assertIn('NOT BUILT AGAIN, warm-girl could not be made', out); self.assertIn('still clean and not studio', out); self.assertIn(why, out)
                l = self.lines()['V01']; p = l['takes'][0]['polish']; self.assertEqual([self.read(f) for f in files], sound)
                self.assertEqual((l['verified'], p['how'], p['said_as'], p['not_built']['how'], p['not_built']['verified'], 'no_voice' in p), (False, 'clean', 'warm-girl', 'studio', True, False)); self.assertIn(why, p['not_built']['why'])
                self.assertEqual({k: v for k, v in l.items() if k not in ('verified', 'takes', 'start')}, {k: v for k, v in good.items() if k not in ('verified', 'takes', 'start')})
                self.assertFalse(json.loads(self.tool('polish.py', 'preview', self.own, '--line', 'V01', '--voice', 'own'))['in_film'])
                out = self.tool('record.py', '--changed'); self.assertIn('0 built, 1 lines to check', out); self.assertNotIn('NOT BUILT', out); mend()
        self.assertFalse(os.path.exists(os.path.join(self.film, 'audio', 'takes'))); self.assertIn('0 built', self.tool('record.py', '--changed'))      # not by itself, though it works now
        self.tool('polish.py', 'choose', 'V01', 'default'); self.tool('record.py', '--changed'); l = self.lines()['V01']; self.assertEqual((l['verified'], l['takes']), (True, good['takes']))      # wanted as it is: nothing to check
        self.tool('polish.py', 'choose', 'V01', 'studio'); self.mark('killed'); self.tool('record.py', '--changed'); os.remove(os.path.join(self.box, 'killed'))
        self.assertIn('said as warm-girl', self.tool('record.py', '--redo', 'V01')); l = self.lines()['V01']; self.assertEqual((l['verified'], l['takes'][0]['polish']['how'], 'not_built' in l['takes'][0]['polish']), (True, 'studio', False)); self.assertNotEqual(self.read(files[0]), sound[0])
        # another voice than the line has: there is no such line to keep
        self.tool('polish.py', 'voice', 'C01', 'easy-man'); self.mark('killed'); self.assertIn('STILL IN THEIR OWN VOICE', self.tool('record.py', '--redo', 'V01'))

    def test_a_line_from_before_there_was_a_choice(self):
        """Its character has a voice now: it is built with it once, and not at every run."""
        for i in ('V01', 'V02'): self.put(f'audio/raw/{i}-agnes-1.own.stt.json', json.dumps(dict(json.loads(self.read(f'audio/raw/{i}-agnes-1.own.stt.json')), clean=True)))
        self.tool('record.py'); self.assertIn('--redo V01 V02', self.tool('polish.py', 'voice', 'C01', 'warm-girl')); self.assertIn('2 built', self.tool('record.py', '--changed')); self.assertIn('0 built', self.tool('record.py', '--changed'))

    def test_the_preview_in_a_voice_is_what_the_film_gets(self):
        ask = lambda *a: json.loads(self.tool('polish.py', 'preview', self.own, '--line', 'V01', *a)); self.tool('record.py'); mine = ask(); hers = ask('--voice', 'warm-girl'); his = ask('--voice', 'easy-man')
        self.assertEqual(len({p['after_file'] for p in (mine, hers, his)}), 3); self.assertEqual((mine['in_film'], hers['in_film'], mine['seconds'], self.count('says')), (True, False, hers['seconds'], 2))
        self.tool('polish.py', 'voice', 'C01', 'warm-girl'); self.assertEqual(ask()['after_file'], hers['after_file']); self.assertEqual(self.count('says'), 2)       # kept, not made twice
        self.tool('record.py', '--changed'); self.assertTrue(ask()['in_film']); self.assertFalse(ask('--voice', 'own')['in_film'])
        with open(hers['after_file'], 'rb') as fh: self.assertEqual(fh.read(), self.read('audio/lines/V01-agnes.wav'))
        self.mark('hears', 'Knots, once.'); got = ask('--voice', 'easy-man', '--words=Not once.'); self.assertEqual((got['said_as'], got['other_words'], got['in_film']), ('easy-man', 'Knots, once.', False))      # as the film would
        with open(got['after_file'], 'rb') as one, open(mine['after_file'], 'rb') as two: self.assertEqual(one.read(), two.read())
        self.mark('hears', 'Not once.'); self.assertNotIn('unheard', ask('--voice', 'easy-man', '--words=Not once!')); self.assertIn('unheard', ask('--voice', 'easy-man'))

    def test_measure_and_the_installer(self):
        self.assertIn('the graphics chip: not used', self.tool('voice_box.py', 'measure')); self.mark('chip'); out = self.tool('voice_box.py', 'measure'); self.assertIn('used from now on: the graphics chip', out)
        with open(os.path.join(self.box, 'speed.json')) as fh: self.assertEqual((json.load(fh)['use']), 'mps')
        kept = os.path.join(self.d, 'kept.wav')
        with open(kept, 'w') as fh: fh.write('an original')
        self.assertIn('nothing is written over', self.tool('voice_box.py', 'say', self.own, kept, '--as', 'warm-girl', code=1)); self.assertEqual(os.path.getsize(kept), 11); self.tool('voice_box.py', 'say', self.own, os.path.join(self.d, 'new.wav'), '--as', 'warm-girl')
        self.assertIn('its model is damaged', self.tool('voice_box.py', 'check', code=1)); self.assertIn('is here already', self.tool('voice_box.py', 'install'))
        self.assertIn('Nothing was done', self.tool('voice_box.py', 'remove', code=1)); self.assertTrue(os.path.exists(os.path.join(self.home, voice_box.MODEL['name'])))
        self.tool('voice_box.py', 'remove', '--yes'); self.assertIn('not on this Mac yet', self.tool('voice_box.py', 'check', code=1)); self.assertFalse(os.path.exists(self.home))

    def test_every_voice_says_where_it_is_from(self):
        for k, v in voice_box.voices().items(): self.assertTrue(v['licence'] and v['source'] and v['steps'] and os.path.isfile(voice_box.sample(k)) and 3 < measure.dur(voice_box.sample(k)) < 15, k)


for name in [n for n in dir(InAFilm) if n.startswith('test_')]: setattr(InAVoice, name, None)      # those are test_polish.py's
del InAFilm

if __name__ == '__main__': unittest.main()
