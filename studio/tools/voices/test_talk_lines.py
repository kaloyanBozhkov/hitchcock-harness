"""Offline tests of the lines that are out of a talk (#253): which ones record_page.py make --talk finds, and what talk_lines.py cuts.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/voices/test_talk_lines.py [-v]
The list needs the standard library only, as the tool does; the cuts need numpy and ffmpeg (skipped without numpy). Whisper never runs: a
stand-in for uv stops whoever asks for it. The talk is made of tones, one a word, over a room that hisses: so it can be told to the
millisecond what is in a cut."""
import hashlib, json, os, pathlib, shutil, subprocess, sys, tempfile, unittest
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
try: import numpy as np
except ImportError: np = None
FFMPEG = os.environ.get('HARNESS_FFMPEG') or 'ffmpeg'
SLUG = '2026-12-29-k7qd'
SCRIPT = '''# The Spoon

## IDs

| character | C01… | C01 Narrator, heard only; C02 Agnes |

## Script

*v1, LOCKED by the user on 2026-12-29.*

### S1 · The spoon
'''
# what was said in the talk: (part, [(words, s of pause after them)])
SAID = {'P01': [('Um so today I want to talk about', 0), ('my spoon.', 0.8), ('Somebody took my spoon,', 0.3), ('and nobody saw it.', 0.4), ('Never mind.', 1.5)],
        'P02': [('Somebody took my spoon,', 0.6), ('twenty', 0), ('five', 0), ('years ago', 0), ('in Niamh\'s kitchen.', 0.5), ('Yes.', 0.9), ('And yes it was silver', 0), ('and it was mine.', 0)],
        'P03': [('This part I leave out.', 0)]}


class Spoon(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix='talk-lines-'); self.addCleanup(shutil.rmtree, self.root, True)
        self.film = os.path.join(self.root, 'assets', 'films', 'the-spoon'); self.talk = os.path.join(self.root, 'assets', 'talks', SLUG)
        self.put(self.film, 'brief.md', '# The Spoon\n\n- Title: The Spoon\n- Video: Blender, style cute\n')
        self.page = dict(version=1, rev=3, done=True, parts=[dict(part=p, counts=f'{p}-1', recordings=[dict(id=f'{p}-1', file=f'recordings/{p}-1.m4a', seconds=20, language='en')]) for p in SAID])
        self.page['parts'][2]['out'] = True; self.put(self.talk, 'page.json', self.page)
        self.put(self.talk, 'talk.json', dict(version=1, title='Spoons', ask=[], language='en', made='2026-12-29T08:00:00.000Z')); self.words = {}
        for p, runs in SAID.items():
            at, W = 1.0, []
            for text, pause in runs:
                for w in text.split(): d = 0.12 + 0.04 * len(w); W.append(dict(text=w, start=round(at, 3), end=round(at + d, 3), type='word', probability=0.9)); at += d
                at += pause
            self.hear(p, W)

    def put(self, folder, rel, d):
        p = os.path.join(folder, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8') as fh: fh.write(d if isinstance(d, str) else json.dumps(d))

    def hear(self, part, W, **more):
        self.words[part] = W; rests = [[round(a['end'], 3), round(b['start'], 3)] for a, b in zip(W, W[1:]) if b['start'] - a['end'] > 0.15]
        self.put(self.talk, f'recordings/{part}-1.stt.json', dict(dict(language='en', words=W, rests=rests), **more))

    def lines(self, *rows, **tables):
        """The film's lines: (id, who, words)."""
        self.put(self.film, 'script.md', SCRIPT + ''.join(f'**{dict(C01="NARRATOR", C02="AGNES")[c]}** *(off)*: "{t}"\n' for _, c, t in rows))
        self.put(self.film, 'voices/spec.py', f'LINES = {[(v, c, "", [t]) for v, c, t in rows]!r}\n' + ''.join(f'{k} = {v!r}\n' for k, v in tables.items()))

    def run_(self, tool, *args, code=0, **env):
        fake = os.path.join(self.root, 'uv'); self.put(self.root, 'uv', '#!/bin/sh\necho "nobody listens in this test" >&2; exit 1\n'); os.chmod(fake, 0o755)
        env = {**{k: v for k, v in os.environ.items() if not k.startswith('HARNESS_') or k == 'HARNESS_FFMPEG'}, 'HARNESS_APP': self.root, 'HARNESS_FILM_REPO': self.root, 'HARNESS_UV': fake, 'FILM': self.film, **env}
        r = subprocess.run([sys.executable, os.path.join(HERE, tool), *args], env=env, capture_output=True, text=True)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr); return r.stdout + r.stderr

    def make(self, *args, **kw): return self.run_('record_page.py', 'make', *args, **kw)

    def list(self):
        with open(os.path.join(self.film, 'voices', 'record', 'sheet.json'), encoding='utf-8') as fh: return json.load(fh)

    def places(self, runs_on=False):
        """{line: what the talk says there}, of those that can be cut out of it, or of those that run on"""
        S = self.list(); at = lambda t: (t['recording'], ' '.join(w['text'] for w in self.words[t['recording'][:3]][t['first']:t['last'] + 1]))
        return S.get('talk'), {l['id']: at(l['talk']) for s in S['scenes'] for l in s['lines'] if 'talk' in l and ('runs_on' in l['talk']) == runs_on}


class TheList(Spoon):
    def test_which_lines_are_in_the_talk(self):
        """word for word, the last time it was said; not one word otherwise, not in a part that is left out, not another's line"""
        self.lines(('V01', 'C01', 'Somebody took my spoon!'), ('V02', 'C01', 'Somebody took my spoons.'), ('V03', 'C02', 'And nobody saw it.'), ('V04', 'C01', 'and yes, it was silver and it was mine'), ('V05', 'C01', 'This part I leave out.'), ('V06', 'C01', '[laughs]'), ('V07', 'C01', 'Yes.'))
        out = self.make('--own', 'C01', '--talk', SLUG)
        self.assertEqual(self.places(), (SLUG, {'V01': ('P02-1', 'Somebody took my spoon,'), 'V04': ('P02-1', 'And yes it was silver and it was mine.'), 'V07': ('P02-1', 'Yes.')}))
        self.assertIn(f'from the talk {SLUG}, no recording needed: V01 (part 2, 0:01), V04 (part 2, 0:06), V07 (part 2, 0:05)\nto record, not in the talk word for word: V02, V05\n', out)
        W = self.words['P02']; yes = next(l['talk'] for s in self.list()['scenes'] for l in s['lines'] if l['id'] == 'V07'); w = next(w for w in W if w['text'] == 'Yes.'); self.assertEqual((yes['start'], yes['end'], yes['part']), (w['start'], w['end'], 2))

    def test_a_line_that_runs_on_is_to_be_recorded(self):
        """in the middle of a sentence, at either end; and named, with its place"""
        self.lines(('V01', 'C01', 'it was silver'), ('V02', 'C01', 'talk about my spoon'), ('V03', 'C01', 'Somebody took'), ('V04', 'C01', 'and nobody saw it.')); out = self.make('--own', 'C01', '--talk', SLUG)
        self.assertEqual(self.places()[1], {'V04': ('P01-1', 'and nobody saw it.')}); self.assertEqual(self.places(True)[1], {'V01': ('P02-1', 'it was silver'), 'V02': ('P01-1', 'talk about my spoon.'), 'V03': ('P02-1', 'Somebody took')})
        self.assertRegex(out, r'to record, as they run on .*: V01 \(part 2, 0:07\), V02 \(part 1, 0:02\), V03 \(part 2, 0:01\)\. A passage beside it may do\n')

    def test_said_twice_the_one_that_can_be_cut_out(self):
        P = self.words['P02']; self.hear('P02', [dict(w, text='spoon') if w['text'] == 'spoon,' else w for w in P])                       # the last time without a comma
        self.lines(('V01', 'C01', 'Somebody took my spoon.')); self.make('--own', 'C01', '--talk', SLUG); self.assertEqual(self.places()[1], {'V01': ('P01-1', 'Somebody took my spoon,')})

    def test_where_the_voice_rests(self):
        """a stop or a comma, and a pause that is long enough for it; nothing between that no word stands for"""
        import talk
        W = lambda first, gap: [dict(text=first, start=1.0, end=2.0), dict(text='And', start=2.0 + gap, end=3.0 + gap)]; rest = lambda first, gap, *rests: talk.rest_between(W(first, gap), 1, [list(r) for r in rests])
        for first, taken in (('spoon.', True), ('spoon."', True), ('spoon?', True), ('spoon…', True), ('spoon,', False), ('spoon', False), ('spoon-', False), ("'", False)): self.assertEqual(bool(rest(first, 0.2, (2.0, 2.2))), taken, first)
        self.assertEqual((rest('spoon,', 0.3, (2.0, 2.3)), rest('spoon.', 0.1, (2.0, 2.1)), rest('spoon.', 0.5), rest('spoon.', 0.5, (9, 10))), ([(2.0, 2.3)], [], [], []))
        self.assertEqual(rest('spoon.', 1.4, (2.0, 2.3), (2.6, 3.4)), [(2.0, 2.3), (2.6, 3.4)])                                          # a short "um" that Whisper left out
        self.assertEqual(rest('spoon.', 2.0, (2.0, 2.3), (3.0, 4.0)), [])                                                                 # more than that: nobody knows what

    def test_no_word_is_in_two_lines(self):
        """two lines of the same words take the last two times, in order; a line inside a longer one finds none"""
        self.lines(('V01', 'C01', 'Somebody took my spoon.'), ('V02', 'C01', 'Somebody took my spoon.'), ('V03', 'C01', 'Somebody took my spoon.')); self.make('--own', 'C01', '--talk', SLUG)
        self.assertEqual({k: v[0] for k, v in self.places()[1].items()}, {'V02': 'P01-1', 'V03': 'P02-1'})
        self.lines(('V01', 'C01', 'it was mine'), ('V02', 'C01', 'and yes it was silver and it was mine')); self.make(); self.assertEqual((list(self.places()[1]), self.places(True)[1]), (['V02'], {}))

    def test_numbers_names_and_words_nobody_said(self):
        self.lines(('V01', 'C01', "25 years ago in Neve's kitchen."), EQUIV={"niamh's": "neve's", '25': 'twenty five'}); self.make('--own', 'C01', '--talk', SLUG)
        self.assertEqual(self.places()[1], {'V01': ('P02-1', "twenty five years ago in Niamh's kitchen.")})
        W = self.words['P02']; self.hear('P02', W, invented=[len(W) - 1], times=[[w['start'], w['end']] for w in W])
        self.lines(('V01', 'C01', 'and yes it was silver and it was mine')); self.make(); self.assertEqual((self.places()[1], self.places(True)[1]), ({}, {}))

    def test_another_language(self):
        """a Bulgarian number of three words is one; a character of another language takes nothing from an English part"""
        W = [dict(text=t, start=k, end=k + 0.7, type='word', probability=0.9) for k, t in enumerate('Да, двадесет и пет лъжици вчера.'.split())]
        self.page['parts'][0]['recordings'][0]['language'] = 'bg'; self.put(self.talk, 'page.json', self.page); self.hear('P01', W, language='bg')
        self.lines(('V01', 'C01', '25 лъжици вчера'), ('V02', 'C01', 'Yes.'), LANGUAGE='bg'); self.make('--own', 'C01', '--talk', SLUG)
        self.assertEqual(self.places()[1], {'V01': ('P01-1', 'двадесет и пет лъжици вчера.')})

    def test_words_from_before_the_rests_were_noted(self):
        W = self.words['P02']; self.put(self.talk, 'recordings/P02-1.stt.json', dict(language='en', words=W)); self.lines(('V01', 'C01', 'Yes.')); self.make('--own', 'C01', '--talk', SLUG); self.assertEqual(list(self.places(True)[1]), ['V01'])

    def test_kept_by_the_next_run_and_the_film_goes_on_without_it(self):
        rows = [('V01', 'C01', 'Yes.'), ('V02', 'C01', 'Quite new.')]; self.lines(*rows); self.make('--own', 'C01', '--talk', SLUG)
        self.lines(*rows, ('V03', 'C01', 'And nobody saw it.')); self.make(); self.assertEqual((self.places()[0], list(self.places()[1])), (SLUG, ['V01', 'V03']))
        shutil.rmtree(self.talk); self.assertIn('there is no talk', self.make()); self.assertEqual(self.places(), (SLUG, {}))

    def test_a_talk_that_is_not_there(self):
        self.lines(('V01', 'C01', 'and it was mine'))
        for slug in ('2026-12-29-none', '../x', '..'):
            self.assertIn('Nothing was written', self.make('--own', 'C01', '--talk', slug, code=1)); self.assertFalse(os.path.exists(os.path.join(self.film, 'voices', 'record')))
        os.rename(self.talk, self.talk + '-x'); os.symlink(self.talk + '-x', self.talk); self.make('--own', 'C01', '--talk', SLUG, code=1)      # no link is followed
        self.make('--own', 'C01'); self.assertEqual(self.places(), (None, {}))


@unittest.skipUnless(np, 'needs numpy')
class TheCut(Spoon):
    RATE = 48000

    def setUp(self):
        super().setUp(); self.sound = {}
        for p in SAID: self.record(p)

    def record(self, p, room=0.002):
        """The part's recording: each word a tone of its own over a hiss."""
        R = np.random.default_rng(4); x = R.normal(0, room, 20 * self.RATE); t = np.arange(len(x)) / self.RATE
        for k, w in enumerate(self.words[p]):
            on = (t >= w['start']) & (t < w['end']); d = np.minimum(t[on] - w['start'], w['end'] - t[on]); x[on] += 0.2 * np.minimum(d / 0.01, 1) * np.sin(2 * np.pi * self.tone(k) * t[on])
        src = os.path.join(self.root, 'x.wav'); self.sound[p] = x
        subprocess.run([FFMPEG, '-y', '-v', 'error', '-f', 'f32le', '-ar', str(self.RATE), '-ac', '1', '-i', '-', '-c:a', 'pcm_s16le', src], input=x.astype('<f4').tobytes(), check=True)
        subprocess.run([FFMPEG, '-y', '-v', 'error', '-i', src, '-c:a', 'alac', '-movflags', 'frag_keyframe+empty_moov+default_base_moof', '-frag_duration', '5000000', os.path.join(self.talk, 'recordings', p + '-1.m4a')], check=True)

    @staticmethod
    def tone(k): return 300 + 130 * (k % 8)

    def read(self, rel):
        r = subprocess.run([FFMPEG, '-v', 'error', '-i', os.path.join(self.film, rel), '-ac', '1', '-ar', str(self.RATE), '-f', 'f32le', '-'], capture_output=True, check=True); return np.frombuffer(r.stdout, '<f4')

    def cut(self, lid): return json.loads(self.run_('talk_lines.py', 'cut', '--line', lid).strip().split('\n')[-1])

    def heard(self, y, p):
        """Which words of a part sound in y, and for how much of their length: {word's place: share}"""
        out, n = {}, 960
        for k in range(8):
            f = np.exp(-2j * np.pi * self.tone(k) * np.arange(n) / self.RATE) * np.hanning(n)
            on = sum(abs(np.dot(y[i:i + n], f)) * 2 / (n / 2) > 0.1 for i in range(0, len(y) - n, n // 4)) * n / 4 / self.RATE
            if on > 0.01: out[k] = on
        return out

    def folder(self): return {str(p.relative_to(self.talk)): hashlib.sha1(p.read_bytes()).hexdigest() for p in pathlib.Path(self.talk).rglob('*') if p.is_file()}

    def test_a_cut(self):
        """all of the words and nothing of those beside them, as they were recorded, in the middle of the rest at either end; the talk as it was"""
        self.lines(('V01', 'C01', 'And nobody saw it.'), ('V02', 'C01', 'Yes.')); self.make('--own', 'C01', '--talk', SLUG); before = self.folder()
        for lid, p, first, n, lead, tail in (('V01', 'P01', 'and', 4, 0.15, 0.2), ('V02', 'P02', 'Yes.', 1, 0.25, 0.45)):
            got = self.cut(lid); self.assertEqual({k: got[k] for k in ('line', 'state', 'file')}, dict(line=lid, state='cut', file=f'audio/own/{lid}-talk-1.wav')); y = self.read(got['file']); self.assertAlmostEqual(len(y) / self.RATE, got['seconds'], 2)
            W = self.words[p]; i = next(k for k, w in enumerate(W) if w['text'] == first); on = self.heard(y, p); self.assertEqual(sorted(on), sorted((i + k) % 8 for k in range(n)))
            with open(os.path.join(self.film, got['file'][:-4] + '.stt.json'), encoding='utf-8') as fh: note = json.load(fh)
            self.assertEqual([w['text'] for w in note['words']], [w['text'] for w in W[i:i + n]]); self.assertAlmostEqual(note['words'][0]['start'], lead, 2); self.assertAlmostEqual(got['seconds'] - note['words'][-1]['end'], tail, 2)
            a = round((W[i]['start'] - lead) * self.RATE); was = self.sound[p][a:a + len(y)]; k = self.RATE // 50; self.assertLess(np.abs(was - y)[k:-k].max(), 0.001); self.assertLess(np.abs(np.concatenate([y[:5], y[-5:]])).max(), 0.001)       # as it was, and no click at the edge
        self.assertEqual(self.folder(), before); self.assertEqual(sorted(os.listdir(os.path.join(self.film, 'audio', 'own'))), [f'V0{n}-talk-1.{e}' for n in (1, 2) for e in ('stt.json', 'wav')])
        self.assertEqual(self.cut('V01')['file'], 'audio/own/V01-talk-2.wav')       # never over another

    def test_the_ends_of_a_cut(self):
        """a second of a long pause at most; the first and the last words of a part; a short "um" beside the line stays out"""
        import talk_lines
        W = [dict(text=t, start=a, end=b) for t, a, b in (('So.', 0.3, 0.6), ('Who', 5.0, 5.4), ('cares.', 5.4, 6.0), ('Me.', 8.0, 8.4))]; at = lambda i, j, *rests: talk_lines.ends(dict(words=W, rests=[list(r) for r in rests], seconds=9), i, j)
        for got, want in ((at(1, 2, (0.6, 5.0), (6.0, 8.0)), (4.0, 7.0)), (at(0, 0, (0.6, 5.0)), (0.0, 1.6)), (at(3, 3, (6.0, 8.0)), (7.0, 9)), (at(1, 2, (0.6, 3.0), (3.4, 5.0), (6.0, 6.3), (6.7, 8.0)), (4.2, 6.15))): self.assertEqual([round(v, 3) for v in got], [round(v, 3) for v in want])
        self.assertIsNone(talk_lines.ends(dict(words=W, rests=[[6.0, 8.0]], seconds=9, cut=True), 3, 3))      # the call came in the middle of its last word, perhaps
        self.assertIsNone(at(1, 1, (0.6, 5.0))); self.assertIsNone(at(1, 2, (0.6, 5.0)))

    def test_filed_as_any_recording_without_hearing_it_again(self):
        """own_voice.py takes it for the line, in every edit, though nobody can listen here"""
        self.lines(('V01', 'C01', 'And nobody saw it.'), ('V02', 'C01', 'Yes.')); self.put(self.film, 'voices/cast.json', {'C01': {'name': 'Narrator', 'voice_type': 'own'}})
        self.make('--own', 'C01', '--talk', SLUG)
        for lid in ('V01', 'V02'): self.run_('own_voice.py', self.cut(lid)['file'], '--lines', lid)
        def built():
            with open(os.path.join(self.film, 'audio', 'lines.json'), encoding='utf-8') as fh: return {l['id']: l for l in json.load(fh)}
        L = built(); self.assertEqual([(L[v]['own'], L[v]['verified'], L[v]['takes'][0]['recording']) for v in ('V01', 'V02')], [(True, True, f'audio/own/{v}-talk-1.wav') for v in ('V01', 'V02')])
        said = 0.12 * 4 + 0.04 * len('andnobodysawit.'); self.assertAlmostEqual(L['V01']['speech_end'] - L['V01']['speech_start'], said, delta=0.05)
        lengths = {L['V01']['seconds']}
        for how in ('raw', 'studio'): self.run_('own_voice.py', 'audio/own/V01-talk-1.wav', '--lines', 'V01', '--how', how); lengths.add(built()['V01']['seconds'])
        self.assertEqual(len(lengths), 1)
        # in one of the voice box's voices, which a stand-in says: as long, checked by its words, the own voice kept for the mouth
        import voice_box; from test_voice_box import CHANGER, WHISPER
        box = os.path.join(self.root, 'box'); home = os.path.join(box, voice_box.CONVERTER)
        for f, text in ((os.path.join(home, 'env', 'bin', 'python'), CHANGER), (os.path.join(self.root, 'listens'), WHISPER)): self.put(os.path.dirname(f), os.path.basename(f), text.format(python=sys.executable, at=box, here=HERE)); os.chmod(f, 0o755)
        with open(os.path.join(home, voice_box.MODEL['name']), 'wb') as fh: fh.truncate(voice_box.MODEL['size'])
        self.put(box, 'installed.json', dict(converter=voice_box.CONVERTER, model=voice_box.MODEL['sha256'], parts=voice_box._parts())); self.put(box, 'hears', 'And nobody saw it.'); env = dict(HARNESS_VOICE_BOX=box, HARNESS_UV=os.path.join(self.root, 'listens'))
        self.run_('polish.py', 'voice', 'C01', 'warm-girl', **env); self.run_('record.py', '--redo', 'V01', **env); l = built()['V01']
        self.assertEqual((l['verified'], l['takes'][0]['polish']['said_as'], l['seconds'], 'plain' in l), (True, 'warm-girl', L['V01']['seconds'], True))

    def test_what_the_talk_does_not_have_any_more(self):
        """other words now, a part that is left out or recorded again, no talk at all: said, and nothing is written"""
        self.lines(('V01', 'C01', 'And nobody saw it.')); self.make('--own', 'C01', '--talk', SLUG); W = self.words['P01']; gone = dict(line='V01', state='gone')
        self.hear('P01', [dict(w, text='heard') if w['text'] == 'saw' else w for w in W]); self.assertEqual(self.cut('V01'), gone); self.hear('P01', W, rests=[]); self.assertEqual(self.cut('V01'), gone); self.hear('P01', W)
        self.page['parts'][0]['out'] = True; self.put(self.talk, 'page.json', self.page); self.assertEqual(self.cut('V01'), gone); del self.page['parts'][0]['out']
        self.page['parts'][0].update(counts='P01-2', recordings=[*self.page['parts'][0]['recordings'], dict(self.page['parts'][0]['recordings'][0], id='P01-2', file='recordings/P01-2.m4a')]); self.put(self.talk, 'page.json', self.page); self.assertEqual(self.cut('V01'), gone)
        self.assertIn('no line V09', self.run_('talk_lines.py', 'cut', '--line', 'V09', code=1))
        shutil.rmtree(self.talk); self.assertIn('there is no talk', self.run_('talk_lines.py', 'cut', '--line', 'V01', code=1)); self.assertFalse(os.path.exists(os.path.join(self.film, 'audio')))

    def test_no_link_is_followed(self):
        self.lines(('V01', 'C01', 'And nobody saw it.')); self.make('--own', 'C01', '--talk', SLUG); f = os.path.join(self.talk, 'recordings', 'P01-1.m4a')
        os.rename(f, os.path.join(self.root, 'other.m4a')); os.symlink(os.path.join(self.root, 'other.m4a'), f)
        self.assertIn('link to another place', self.run_('talk_lines.py', 'cut', '--line', 'V01', code=1)); self.assertFalse(os.path.exists(os.path.join(self.film, 'audio', 'own')) and os.listdir(os.path.join(self.film, 'audio', 'own')))


if __name__ == '__main__': unittest.main()
