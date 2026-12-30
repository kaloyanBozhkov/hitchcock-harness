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
        self.words[part] = W; rests = [[round(a, 3), round(b, 3)] for a, b in zip([0, *(w['end'] for w in W)], [*(w['start'] for w in W), 20]) if b - a > 0.15]
        self.put(self.talk, f'recordings/{part}-1.stt.json', dict(dict(language='en', words=W, rests=rests), **more))

    def mend(self, part, was, text):
        """The owner puts words right on the talk's page, as the app writes it down"""
        W = self.words[part]; n = len(was.split()); a = next(k for k in range(len(W)) if ' '.join(w['text'] for w in W[k:k + n]) == was)
        rec = next(p for p in self.page['parts'] if p['part'] == part)['recordings'][0]; rec.setdefault('mends', []).append({'from': a, 'to': a + n - 1, 'was': was, 'at': W[a]['start'], 'text': text}); self.put(self.talk, 'page.json', self.page)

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

    def places(self, why=None):
        """{line: what the talk says there}, of those that can be cut out of it, or of those that can't, for this reason"""
        S = self.list(); at = lambda t: (t['recording'], ' '.join(w['text'] for w in self.words[t['recording'][:3]][t['first']:t['last'] + 1]))
        return S.get('talk'), {l['id']: at(l['talk']) for s in S['scenes'] for l in s['lines'] if 'talk' in l and l['talk'].get('why') == why}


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
        self.assertEqual(self.places()[1], {'V04': ('P01-1', 'and nobody saw it.')}); self.assertEqual(self.places('runs on')[1], {'V01': ('P02-1', 'it was silver'), 'V02': ('P01-1', 'talk about my spoon.'), 'V03': ('P02-1', 'Somebody took')})
        self.assertRegex(out, r'to record, as they run on .*: V01 \(part 2, 0:07\), V02 \(part 1, 0:02\), V03 \(part 2, 0:01\)\n')

    def test_said_twice_the_one_that_can_be_cut_out(self):
        P = self.words['P02']; self.hear('P02', [dict(w, text='spoon') if w['text'] == 'spoon,' else w for w in P])                       # the last time without a comma
        self.lines(('V01', 'C01', 'Somebody took my spoon.')); self.make('--own', 'C01', '--talk', SLUG); self.assertEqual(self.places()[1], {'V01': ('P01-1', 'Somebody took my spoon,')})

    def test_where_the_voice_rests(self):
        """a stop or a comma, and a pause that is long enough for it; nothing between that no word stands for"""
        import talk
        W = lambda first, gap, **more: [dict(n=0, text=first, start=1.0, end=2.0, **more), dict(n=1, text='And', start=2.0 + gap, end=3.0 + gap)]; rest = lambda first, gap, *rests, **more: talk.rest_between(W(first, gap, **more), 1, [list(r) for r in rests])
        for first, taken in (('spoon.', True), ('spoon."', True), ('spoon?', True), ('spoon…', True), ('spoon,', False), ('spoon', False), ('spoon-', False), ("'", False)): self.assertEqual(rest(first, 0.2, (2.0, 2.2)) != 'runs on', taken, first)
        self.assertEqual((rest('spoon,', 0.3, (2.0, 2.3)), rest('spoon.', 0.1, (2.0, 2.1)), rest('spoon.', 0.5), rest('spoon.', 0.5, (9, 10))), ([(2.0, 2.3)], 'runs on', 'runs on', 'runs on'))
        self.assertEqual(rest('spoon.', 1.4, (2.0, 2.3), (2.6, 3.4)), [(2.0, 2.3), (2.6, 3.4)])                                          # a short "um" that Whisper left out
        self.assertEqual(rest('spoon.', 2.0, (2.0, 2.3), (3.0, 4.0)), 'unwritten')                                                        # more than that: nobody knows what
        self.assertEqual((rest('Neve', 0.2, (2.0, 2.2), heard='Neave.'), rest('Neve.', 0.2, (2.0, 2.2), heard='Neave')), ([(2.0, 2.2)], 'runs on'))      # the owner put a name right: the stop is still Whisper's
        two = [dict(n=0, text='Niamh', start=1.0, end=1.5, heard='Neave.'), dict(n=0, text='Neve.', start=1.5, end=2.0, heard='Neave.'), dict(n=2, text='And', start=2.3, end=3.0)]
        self.assertEqual((talk.rest_between(two, 1, [[1.4, 1.6]]), talk.rest_between(two, 2, [[2.0, 2.3]])), ('runs on', [(2.0, 2.3)]))

    def test_speech_that_whisper_left_out(self):
        """in the middle of a line, or in the time of one of its words; at the part's own beginning and end it stays outside; and a long pause"""
        import talk
        W = lambda *at: [dict(n=n, text=t, start=a, end=b) for n, (t, a, b) in enumerate(at)]; span = lambda words, i, j, *rests, seconds=20, **more: talk.span(dict(words=words, rests=[list(r) for r in rests], seconds=seconds, **more), i, j)
        near = lambda got, *want: self.assertEqual([round(v, 3) for v in got], list(want))
        said = W(('Who', 1.0, 1.4), ('cares.', 4.0, 4.5), ('Me.', 6.0, 6.4)); self.assertEqual(span(said, 0, 1, (0, 1), (4.5, 6)), 'unwritten'); self.assertEqual(span(said, 0, 1, (0, 1), (1.4, 4), (4.5, 6)), 'pause'); near(span(W(('Who', 1.0, 1.4), ('cares.', 2.8, 3.3), ('Me.', 6.0, 6.4)), 0, 1, (0, 1), (1.4, 2.8), (3.3, 6)), 0.0, 4.3)
        self.assertEqual(span(W(('and', 1.0, 3.9), ('so.', 3.9, 4.2)), 0, 1, (0, 1), (4.2, 20)), 'unwritten'); near(span(W(('1984', 1.0, 3.9),), 0, 0, (0, 1), (3.9, 20)), 0.0, 4.9)
        one = W(('Yes.', 5.0, 5.4))
        near(span(one, 0, 0, (0, 5.0), (5.4, 20)), 4.0, 6.4); near(span(one, 0, 0, (0, 0.5), (4.5, 5.0), (5.4, 5.8)), 4.75, 5.6)                 # somebody speaks from 0.5 to 4.5, and from 5.8 on
        self.assertEqual((span(one, 0, 0, (0, 4.0), (5.4, 20)), span(one, 0, 0, (0, 5.0)), span(one, 0, 0, (0, 5.0), (6.5, 20))), ('runs on',) * 3)      # …and up to the word itself, or on from it
        near(span(W(('Yes.', 0.1, 0.5)), 0, 0, (0.5, 0.9), seconds=0.9), 0, 0.9); near(span(W(('Yes.', 0.1, 0.5)), 0, 0, seconds=0.6), 0, 0.6); self.assertEqual(span(W(('Yes.', 0.1, 0.5)), 0, 0, seconds=0.6, cut=True), 'runs on')      # the call came in the middle of it, perhaps

    def test_a_name_that_the_owner_put_right(self):
        """one word mended to two at a line's end, and two to one: in the line, whose stop is still Whisper's, and never cut between the two"""
        self.mend('P02', 'spoon,', 'Niamh Neve'); self.mend('P02', "in Niamh's", 'at'); rows = [('V01', 'C01', 'Somebody took my Niamh Neve.'), ('V02', 'C01', 'Twenty five years ago at kitchen.'), ('V03', 'C01', 'and yes it was')]
        self.lines(*rows); self.make('--own', 'C01', '--talk', SLUG); P = [l.get('talk') for s in self.list()['scenes'] for l in s['lines']]
        self.assertEqual([(p['first'], p['last'], p.get('why')) for p in P], [(0, 4, None), (5, 10, None), (12, 15, 'runs on')]); self.assertEqual((P[0]['end'], P[1]['start']), (self.words['P02'][3]['end'], self.words['P02'][4]['start']))
        self.lines(('V01', 'C01', 'Somebody took my Niamh'), ('V02', 'C01', 'Neve.')); self.make(); self.assertEqual([l['talk']['why'] for s in self.list()['scenes'] for l in s['lines']], ['runs on', 'runs on'])
        self.lines(('V01', 'C01', 'Somebody took my spoon.')); self.make(); self.assertEqual(self.places()[1], {'V01': ('P01-1', 'Somebody took my spoon,')})      # what Whisper wrote there is not in the talk any more

    def test_no_word_is_in_two_lines(self):
        """two lines of the same words take the last two times, in order; a line inside a longer one finds none"""
        self.lines(('V01', 'C01', 'Somebody took my spoon.'), ('V02', 'C01', 'Somebody took my spoon.'), ('V03', 'C01', 'Somebody took my spoon.')); self.make('--own', 'C01', '--talk', SLUG)
        self.assertEqual({k: v[0] for k, v in self.places()[1].items()}, {'V02': 'P01-1', 'V03': 'P02-1'})
        self.lines(('V01', 'C01', 'it was mine'), ('V02', 'C01', 'and yes it was silver and it was mine')); self.make(); self.assertEqual((list(self.places()[1]), self.places('runs on')[1]), (['V02'], {}))

    def test_numbers_names_and_words_nobody_said(self):
        self.lines(('V01', 'C01', "25 years ago in Neve's kitchen."), EQUIV={"niamh's": "neve's", '25': 'twenty five'}); self.make('--own', 'C01', '--talk', SLUG)
        self.assertEqual(self.places()[1], {'V01': ('P02-1', "twenty five years ago in Niamh's kitchen.")})
        W = self.words['P02']; self.hear('P02', W, invented=[len(W) - 1], times=[[w['start'], w['end']] for w in W])
        self.lines(('V01', 'C01', 'and yes it was silver and it was mine')); self.make(); self.assertEqual((self.places()[1], self.places('runs on')[1]), ({}, {}))

    def test_a_range_and_a_year(self):
        """as Whisper writes them, over several words of its own: all of them are the line's"""
        self.hear('P01', [dict(text=t, start=k, end=k + 0.7, type='word', probability=0.9) for k, t in enumerate("In 2015. 1 -4 % of people can't. Good.".split())])
        self.lines(('V01', 'C01', "One to four percent of people can't."), ('V02', 'C01', 'In twenty fifteen.'), ('V03', 'C01', "One four percent of people can't.")); self.make('--own', 'C01', '--talk', SLUG)
        got = {**self.places()[1], **self.places('unwritten')[1], **self.places('runs on')[1]}; self.assertEqual(got, {'V01': ('P01-1', "1 -4 % of people can't."), 'V02': ('P01-1', 'In 2015.')})

    def test_another_language(self):
        """a Bulgarian number of three words is one; a character of another language takes nothing from an English part"""
        W = [dict(text=t, start=k, end=k + 0.7, type='word', probability=0.9) for k, t in enumerate('Да, двадесет и пет лъжици вчера.'.split())]
        self.page['parts'][0]['recordings'][0]['language'] = 'bg'; self.put(self.talk, 'page.json', self.page); self.hear('P01', W, language='bg')
        self.lines(('V01', 'C01', '25 лъжици вчера'), ('V02', 'C01', 'Yes.'), LANGUAGE='bg'); self.make('--own', 'C01', '--talk', SLUG)
        self.assertEqual(self.places()[1], {'V01': ('P01-1', 'двадесет и пет лъжици вчера.')})

    def test_words_from_before_the_rests_were_noted(self):
        W = self.words['P02']; self.put(self.talk, 'recordings/P02-1.stt.json', dict(language='en', words=W)); self.lines(('V01', 'C01', 'Yes.')); out = self.make('--own', 'C01', '--talk', SLUG); self.assertEqual(list(self.places('unmeasured')[1]), ['V01']); self.assertRegex(out, 'the page says .*: V01')

    def test_kept_by_the_next_run_and_the_film_goes_on_without_it(self):
        rows = [('V01', 'C01', 'Yes.'), ('V02', 'C01', 'Quite new.')]; self.lines(*rows); self.make('--own', 'C01', '--talk', SLUG)
        self.lines(*rows, ('V03', 'C01', 'And nobody saw it.')); self.make(); self.assertEqual((self.places()[0], list(self.places()[1])), (SLUG, ['V01', 'V03']))
        shutil.rmtree(self.talk); self.assertIn('there is no talk', self.make()); self.assertEqual((self.places()[0], list(self.places()[1])), (SLUG, ['V01', 'V03']))      # what was found stays
        self.lines(('V01', 'C01', 'Yes, quite.')); self.make(); self.assertEqual(self.places(), (SLUG, {}))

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

    def record(self, p, room=0.002, kind='m4a', how=('-c:a', 'alac', '-movflags', 'frag_keyframe+empty_moov+default_base_moof', '-frag_duration', '5000000')):
        """The part's recording: each word a tone of its own over a hiss. As the page records it, or another kind of file."""
        R = np.random.default_rng(4); x = R.normal(0, room, 20 * self.RATE); t = np.arange(len(x)) / self.RATE
        for k, w in enumerate(self.words[p]):
            on = (t >= w['start']) & (t < w['end']); d = np.minimum(t[on] - w['start'], w['end'] - t[on]); x[on] += 0.2 * np.minimum(d / 0.01, 1) * np.sin(2 * np.pi * self.tone(k) * t[on])
        src = os.path.join(self.root, 'x.wav'); self.sound[p] = x
        subprocess.run([FFMPEG, '-y', '-v', 'error', '-f', 'f32le', '-ar', str(self.RATE), '-ac', '1', '-i', '-', '-c:a', 'pcm_s16le', src], input=x.astype('<f4').tobytes(), check=True)
        subprocess.run([FFMPEG, '-y', '-v', 'error', '-i', src, *how, os.path.join(self.talk, 'recordings', f'{p}-1.{kind}')], check=True)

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

    def test_a_part_that_was_made_elsewhere(self):
        """a voice memo, lossless or not, an mp3 of either kind, a wav (the page's Add a recording): cut out at the same place"""
        self.lines(('V01', 'C01', 'And yes it was silver and it was mine.'), ('V02', 'C01', 'Yes.')); rec = self.page['parts'][1]['recordings'][0]; os.remove(os.path.join(self.talk, rec['file']))
        for kind, *how in (('m4a', '-c:a', 'aac', '-b:a', '64k'), ('m4a', '-c:a', 'alac'), ('mp3', '-c:a', 'libmp3lame', '-q:a', '5'), ('mp3', '-c:a', 'libmp3lame', '-b:a', '128k', '-write_xing', '0'), ('wav', '-c:a', 'pcm_s16le')):
            self.record('P02', kind=kind, how=how); rec['file'] = f'recordings/P02-1.{kind}'; self.put(self.talk, 'page.json', self.page); self.make('--own', 'C01', '--talk', SLUG); W = self.words['P02']
            for lid, first, n in (('V01', 'And', 8), ('V02', 'Yes.', 1)):
                got = self.cut(lid); self.assertEqual(got['state'], 'cut', (how, got)); y = self.read(got['file']); i = next(k for k, w in enumerate(W) if w['text'] == first); self.assertEqual(sorted(self.heard(y, 'P02')), sorted({(i + k) % 8 for k in range(n)}), how)
                # where the first word begins: as in the recording, to 60 ms (an mp3 has a little silence of its own in front)
                with open(os.path.join(self.film, got['file'][:-4] + '.stt.json'), encoding='utf-8') as fh: at = json.load(fh)['words'][0]['start']
                loud = np.convolve(np.abs(y), np.ones(480) / 480, 'same'); self.assertAlmostEqual(np.argmax(loud > 0.05) / self.RATE, at, delta=0.06, msg=how)
            os.remove(os.path.join(self.talk, rec['file']))

    def test_a_part_from_before_the_rests_were_noted(self):
        """they are measured then, and nothing is written into the talk"""
        self.lines(('V01', 'C01', 'Yes.'), ('V02', 'C01', 'and yes it')); W = self.words['P02']; self.put(self.talk, 'recordings/P02-1.stt.json', dict(language='en', words=W)); self.make('--own', 'C01', '--talk', SLUG); before = self.folder()
        got = self.cut('V01'); self.assertEqual((got['state'], round(got['seconds'], 1)), ('cut', 1.0)); self.assertEqual(self.cut('V02'), dict(line='V02', state='record', why='runs on')); self.assertEqual(self.folder(), before)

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

    def test_a_mended_name_is_cut_and_filed(self):
        self.mend('P02', 'spoon,', 'Niamh Neve'); self.lines(('V01', 'C01', 'Somebody took my Niamh Neve.')); self.put(self.film, 'voices/cast.json', {'C01': {'name': 'Narrator', 'voice_type': 'own'}}); self.make('--own', 'C01', '--talk', SLUG); before = self.folder()
        got = self.cut('V01'); self.assertEqual((got['state'], got['fold']), ('cut', 'somebody took my niamh neve')); y = self.read(got['file']); self.assertEqual(sorted(self.heard(y, 'P02')), [0, 1, 2, 3])      # all four that were said, and no more
        with open(os.path.join(self.film, got['file'][:-4] + '.stt.json'), encoding='utf-8') as fh: self.assertEqual([w['text'] for w in json.load(fh)['words']], ['Somebody', 'took', 'my', 'Niamh', 'Neve'])
        self.run_('own_voice.py', got['file'], '--lines', 'V01'); self.assertEqual(self.folder(), before)
        with open(os.path.join(self.film, 'audio', 'lines.json'), encoding='utf-8') as fh: l = json.load(fh)[0]
        self.assertEqual((l['verified'], l['takes'][0]['recording']), (True, got['file'])); self.assertAlmostEqual(l['speech_end'] - l['speech_start'], self.words['P02'][3]['end'] - self.words['P02'][0]['start'], delta=0.06)
        self.mend('P02', 'took', 'broke'); self.assertEqual(self.cut('V01'), dict(line='V01', state='gone'))                    # another mend since the list was made

    def test_what_the_talk_does_not_have_any_more(self):
        """other words now, a part that is left out or recorded again, no talk at all: said, and nothing is written"""
        self.lines(('V01', 'C01', 'And nobody saw it.')); self.make('--own', 'C01', '--talk', SLUG); W = self.words['P01']; gone = dict(line='V01', state='gone')
        self.hear('P01', [dict(w, text='heard') if w['text'] == 'saw' else w for w in W]); self.assertEqual(self.cut('V01'), gone); self.hear('P01', W, rests=[]); self.assertEqual(self.cut('V01'), dict(line='V01', state='record', why='runs on')); self.hear('P01', W)
        self.page['parts'][0]['out'] = True; self.put(self.talk, 'page.json', self.page); self.assertEqual(self.cut('V01'), gone); del self.page['parts'][0]['out']
        self.page['parts'][0].update(counts='P01-2', recordings=[*self.page['parts'][0]['recordings'], dict(self.page['parts'][0]['recordings'][0], id='P01-2', file='recordings/P01-2.m4a')]); self.put(self.talk, 'page.json', self.page); self.assertEqual(self.cut('V01'), gone)
        self.assertIn('no line V09', self.run_('talk_lines.py', 'cut', '--line', 'V09', code=1))
        shutil.rmtree(self.talk); self.assertIn('there is no talk', self.run_('talk_lines.py', 'cut', '--line', 'V01', code=1)); self.assertFalse(os.path.exists(os.path.join(self.film, 'audio')))

    def test_no_link_is_followed(self):
        self.lines(('V01', 'C01', 'And nobody saw it.')); self.make('--own', 'C01', '--talk', SLUG); f = os.path.join(self.talk, 'recordings', 'P01-1.m4a')
        os.rename(f, os.path.join(self.root, 'other.m4a')); os.symlink(os.path.join(self.root, 'other.m4a'), f)
        self.assertIn('link to another place', self.run_('talk_lines.py', 'cut', '--line', 'V01', code=1)); self.assertFalse(os.path.exists(os.path.join(self.film, 'audio', 'own')) and os.listdir(os.path.join(self.film, 'audio', 'own')))


if __name__ == '__main__': unittest.main()
