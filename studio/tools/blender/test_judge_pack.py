"""Tests of the pictures the judge of a finished Blender take looks at (judge_pack.py), on tiny films with made-up clips: a clip
whose every frame is a colour of its own, so that each tile of each picture shows which frame it is; the frames of every line, with
its cue and its word, for two speakers and across a cut; the shots from the scene's own record and not from the picture; a still
stretch of 15 frames in which only a mouth moves; the token count at 4, 15 and 30 s; what is missing, said; the extra frames; and
nothing but the pack written.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_judge_pack.py [-v]
Needs Pillow, numpy, ffmpeg and ffprobe. The films lie under the studio's scratch.nosync/ and are removed after."""
import contextlib, hashlib, io, json, os, shutil, subprocess, sys, tempfile, unittest
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import numpy as np
from PIL import Image
import judge_pack as jp
SCRATCH = os.path.join(STUDIO, 'scratch.nosync')
FPS = 24
CUES = 'BCDEFGH'


def colour(f): return np.array([f % 6, f // 6 % 6, f // 36]) * 51            # frames 1 to 215: neighbours 51 apart


def frame_shown(rgb): a, b, c = (int(round(v / 51)) for v in rgb); return a + 6 * b + 36 * c


def head(x, y, hp, H): return {'head': [x, y, 2.0], 'eyes': [x, y + 0.02, 1.9], 'head_px': hp * H, 'in_frame': True}


class Pack(unittest.TestCase):
    def setUp(self):
        os.makedirs(SCRATCH, exist_ok=True)
        self.dir = tempfile.mkdtemp(prefix='judge-pack-', dir=SCRATCH); self.film = os.path.join(self.dir, 'the-film')
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.take = 'generations/S1/takes/take2/S1-take2'

    def json(self, rel, data):
        p = os.path.join(self.film, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8') as fh: json.dump(data, fh)

    def clip(self, frames):
        """the take's clip from arrays (h, w, 3)"""
        p = os.path.join(self.film, self.take + '-480p.mp4'); os.makedirs(os.path.dirname(p), exist_ok=True); h, w = frames[0].shape[:2]
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', f'{w}x{h}', '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-crf', '4',
                        '-pix_fmt', 'yuv420p', p], input=b''.join(f.astype(np.uint8).tobytes() for f in frames), check=True)

    def scene(self, n, size=(180, 320), starts=(0.0,), lines=(), who=('ANNA', 'BEN'), moves=()):
        """the records of a take of n frames: its render's, the facts, the dialogue and the mouth cues. lines: (id, tag, words, t0, t1)"""
        W, H = size; ends = list(starts[1:]) + [n / FPS]; cid = {t: f'C{i + 1:02d}' for i, t in enumerate(who)}; built = {'/a/scene.py': 'abc'}
        self.json(self.take + '-run.json', {'beauty': 'previz/S1/beauty/S1-beauty-1.mp4'})
        self.json('previz/S1/beauty/S1-beauty-1.json', {'fps': FPS, 'frames': n, 'built_from': built, 'moves': list(moves), 'beauty': {'cast': {t: {'cid': c} for t, c in cid.items()}},
                                                        'shot_plan': [{'label': str(i + 1), 't0': a, 't1': b} for i, (a, b) in enumerate(zip(starts, ends))]})
        self.json('previz/S1/beauty/S1-facts.json', {'res': [W, H], 'built_from': {'/b/scene.py': 'abc'}, 'shots': [
            {'id': str(i + 1), 't0': a, 't1': b, 'moments': [{'t': a, 'figures': {t: head(0.3 + 0.4 * k, 0.4, 0.3, H) for k, t in enumerate(who)}}]} for i, (a, b) in enumerate(zip(starts, ends))]})
        said = [dict(id=i, character=cid[t], who=t, spoken=w, speech=[a, b]) for i, t, w, a, b in lines]
        self.json('generations/S1/blender/S1-dialogue.json', {'lines': said})
        for t, c in cid.items():
            mine = [l for l in said if l['character'] == c]; cues = []; at = 0.0
            for l in mine:                                  # a letter each 0.1 s of a line, at rest around it
                a, b = l['speech']; cues.append(dict(start=at, end=a, value='X')); k = 0
                while a < b - 1e-6: cues.append(dict(start=a, end=min(b, a + 0.1), value=CUES[k % 7])); a = min(b, a + 0.1); k += 1
                at = b
            if mine: self.json(f'generations/S1/blender/S1-mouth-{c}.json', {'lines': [dict(id=l['id'], sound=l['speech']) for l in mine], 'cues': cues + [dict(start=at, end=n / FPS, value='X')]})

    def run_it(self, *more, take='2'):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err): code = jp.main(['--film', self.film, '--id', 'S1', '--take', take, *more])
        return code, out.getvalue(), err.getvalue()

    def pack(self, *more):
        code, self.out, err = self.run_it(*more); self.assertEqual((code, err), (0, ''))
        self.folder = os.path.join(self.film, 'scratch.nosync', 'judge', 'S1-take2')
        with open(os.path.join(self.folder, 'pack.json'), encoding='utf-8') as fh: return json.load(fh)

    def picture(self, name):
        with Image.open(os.path.join(self.folder, name)) as im: return np.asarray(im.convert('RGB'))

    LINES = (('V01', 'ANNA', 'Who left flour all over my counter?', 0.5, 2.2), ('V02', 'BEN', 'Not me.', 2.5, 3.1), ('V03', 'ANNA', 'I see.', 3.4, 4.0))

    def test_every_tile_is_the_frame_it_says(self):
        for size in ((180, 320), (320, 180)):
            with self.subTest(size=size):
                self.scene(120, size, starts=(0.0, 1.905, 3.6), lines=self.LINES); self.clip([np.broadcast_to(colour(f), (size[1], size[0], 3)) for f in range(1, 121)])
                J = self.pack(); kinds = set(); wide = size[0] > size[1]
                for p in J['pictures']:
                    a = self.picture(p['file']); self.assertEqual([a.shape[1], a.shape[0]], p['size']); kinds.add(p['kind'])
                    self.assertLessEqual(max(p['size']), 2000)
                    cols = {'overview': 4 if wide else 8, 'movement': 2 if wide else 4, 'full frame': 1}.get(p['kind'], 8); cols = min(cols, len(p['tiles'])); rows = -(-len(p['tiles']) // cols)
                    for i, t in enumerate(p['tiles']):       # (its picture's top, middle and bottom, under the label)
                        x, band = int((i % cols + 0.5) * a.shape[1] / cols), 0 if p['kind'] == 'full frame' else jp.BAND
                        top = i // cols * (a.shape[0] + jp.GAP) // rows; end = top + (a.shape[0] + jp.GAP) // rows - jp.GAP
                        for y in (top + band + 2, (top + end) // 2, end - 3): self.assertEqual(frame_shown(a[y, x]), t[0], (p['file'], i, y))
                        self.assertAlmostEqual(t[1], (t[0] - 1) / FPS, places=3)
                        self.assertEqual(t[2], '1' if t[0] <= 46 else '2' if t[0] <= 86 else '3', t)      # 1.905 s is frame 47, 3.6 s frame 87
                self.assertEqual(kinds, {'overview', 'full frame', 'movement', 'speaks', 'listens'})
                full = [p['tiles'][0][0] for p in J['pictures'] if p['kind'] == 'full frame']
                self.assertEqual(full, [1, 23, 46, 47, 66, 86, 87, 103, 120])

    def test_every_frame_of_every_line_with_its_cue_and_word(self):
        self.scene(120, starts=(0.0, 1.905), lines=self.LINES); self.clip([np.broadcast_to(colour(f), (320, 180, 3)) for f in range(1, 121)])
        J = self.pack(); rows = {w: [t for p in J['pictures'] if p['kind'] == 'speaks' and p['who'] == w for t in p['tiles']] for w in ('ANNA', 'BEN')}
        for i, who, words, t0, t1 in self.LINES:
            on = {t[0]: t for t in rows[who]}; self.assertEqual(len(on), len(rows[who]), 'a frame twice')
            frames = [f for f in range(1, 121) if t0 <= (f - 0.5) / FPS < t1]
            for f in frames:
                want = CUES[int(((f - 0.5) / FPS - t0) / 0.1 + 1e-6) % 7]; self.assertEqual(on[f][3:5], [i, want], f)
            self.assertEqual(list(dict.fromkeys(on[f][5] for f in frames)), words.split())
            for f in (frames[0] - 2, frames[-1] + 2): self.assertIn(f, on, 'the mouth before and after the line')
        quiet = {w: [t[0] for p in J['pictures'] if p['kind'] == 'listens' and p['who'] == w for t in p['tiles']] for w in ('ANNA', 'BEN')}
        self.assertEqual(quiet['BEN'], [f for f in range(1, 121, 4) if f not in {t[0] for t in rows['BEN']}])
        self.assertTrue(set(quiet['ANNA']).isdisjoint(t[0] for t in rows['ANNA']))
        # a transcript's own times win
        self.json('generations/S1/takes/take2/stt.json', [{'text': 'Who', 'start': 0.0, 'end': 1.0}, {'text': 'LEFT', 'start': 1.0, 'end': 2.2}, {'text': 'Not', 'start': 2.4, 'end': 3.2}])
        self.assertIn('line V02 · BEN, frames 61 to 75: "Not me."', self.out)
        on = {t[0]: t[5] for p in self.pack()['pictures'] if p.get('who') == 'ANNA' and p['kind'] == 'speaks' for t in p['tiles']}
        self.assertEqual((on[24], on[25], on[52]), ('Who', 'LEFT', 'LEFT')); self.assertNotIn('transcript', self.out)

    def moving(self, n, still=(), jump=None, flash=None):
        """a square that goes from side to side, stands still in the frames of still while a small mouth goes on, and is thrown at jump"""
        out = []; x = 20.0
        for f in range(1, n + 1):
            if f not in still or f == still[0]: x += 3 if f // 20 % 2 else -3
            a = np.full((320, 180, 3), 120 if f != flash else 250); at = int(x) + 60 + (50 if jump and f >= jump else 0)
            a[120:200, at:at + 50] = 230; a[60:66, 85:95] = 20 if f % 4 < 2 else 200; out.append(a)
        return out

    def test_a_still_stretch_a_jump_and_the_scenes_own_shots(self):
        still = range(60, 75)                                                  # 15 frames; the flash is no cut, and the cut at frame 97 can't be seen
        self.scene(168, starts=(0.0, 4.0), moves=[{'who': 'ANNA', 'what': 'waves', 't': [6.0, 6.5]}]); self.clip(self.moving(168, still, jump=120, flash=30))
        J = self.pack(); self.assertEqual([(s['first'], s['last']) for s in J['shots']], [(1, 96), (97, 168)])
        moves = {p['why']: [t[0] for t in p['tiles']] for p in J['pictures'] if p['kind'] == 'movement'}
        why = next(w for w in moves if 'still' in w); self.assertIn('frames 60 to 74,', why); self.assertEqual((moves[why][0], moves[why][-1]), (60, 74))
        self.assertIn(120, next(f for w, f in moves.items() if 'shot 2' in w)); self.assertTrue({30, 31} & set(next(f for w, f in moves.items() if 'shot 1' in w)))
        waved = next(f for w, f in moves.items() if 'ANNA waves' in w); self.assertTrue(waved[0] <= 157 and waved[-1] >= 145)
        for f in moves.values(): self.assertEqual(len({x <= 96 for x in f}), 1, 'a strip across a cut')
        self.scene(168); self.clip(self.moving(168, range(60, 70))); self.assertNotIn('still', ' '.join(p.get('why', '') for p in self.pack()['pictures']))

    def test_a_strip_holds_its_moment_and_stays_in_its_shot(self):
        for a, b in ((1, 9), (47, 96), (97, 98)):
            for f in range(a, b + 1):
                got = jp.strip_at(f, a, b); self.assertIn(f, got); self.assertTrue(a <= got[0] and got[-1] <= b and len(got) <= 8, (a, b, f, got))
                if b - a >= 15: self.assertEqual(len(got), 8, (f, got))

    def test_the_tokens_stay_under_the_limit(self):
        self.assertEqual(jp.tokens(1080, 1920), 2691)
        for seconds, most in ((4, 45000), (15, 80000), (30, jp.LIMIT)):          # two who never stop talking, a cut each 3 s, at 1080p
            with self.subTest(seconds=seconds):
                n = seconds * FPS; self.scene(n, (1080, 1920), starts=[float(t) for t in range(0, seconds, 3)], lines=[(f'V{t:02d}', ('ANNA', 'BEN')[t % 2], 'So it goes on and on.', t + 0.05, t + 0.95) for t in range(seconds)])
                self.clip([np.zeros((32, 18, 3))] * 2); T = jp.read_take(self.film, 'S1', 2); T['size'] = (1080, 1920); share = [1.0] * n; mean = [float(i % 17) for i in range(n)]
                cost = lambda k: sum(p['tokens'] for p in jp.plan(T, n, mean, share, jp.SAVINGS[:k])[0])
                k = next(k for k in range(len(jp.SAVINGS) + 1) if cost(k) <= jp.LIMIT); self.assertLessEqual(cost(k), most); self.assertLessEqual(k, 2 if seconds == 30 else 0)

    def test_with_less_it_says_what_is_missing_and_touches_nothing_else(self):
        self.scene(48, lines=self.LINES[:1]); self.clip([np.broadcast_to(colour(f), (320, 180, 3)) for f in range(1, 49)]); self.json(self.take + '-sent.json', {})
        def state():
            out = {}
            for d, _, names in os.walk(self.film):
                for x in names:
                    p = os.path.join(d, x)
                    if 'scratch.nosync' not in os.path.relpath(p, self.film):
                        with open(p, 'rb') as fh: out[p] = (hashlib.sha1(fh.read()).hexdigest(), os.stat(p).st_mtime_ns)
            return out
        kinds = lambda J: {p['kind'] for p in J['pictures']}; gone = lambda rel: os.remove(os.path.join(self.film, rel))
        before = state(); J = self.pack(); self.assertEqual(state(), before); self.assertEqual(len(J['missing']), 1); self.assertIn('transcript', J['missing'][0])
        gone('generations/S1/blender/S1-mouth-C01.json'); J = self.pack(); self.assertIn("C01's mouth cues", J['missing']); self.assertIn('speaks', kinds(J))
        self.assertEqual({t[4] for p in J['pictures'] if p['kind'] == 'speaks' for t in p['tiles']}, {None})
        gone('generations/S1/blender/S1-dialogue.json'); J = self.pack(); self.assertIn('dialogue', ' '.join(J['missing'])); self.assertNotIn('speaks', kinds(J))
        self.json('previz/S1/beauty/S1-facts.json', dict(jp.load(os.path.join(self.film, 'previz/S1/beauty/S1-facts.json')), built_from={'/a/scene.py': 'later'}))
        self.assertIn('built again since', ' '.join(self.pack()['missing']))
        gone('previz/S1/beauty/S1-facts.json'); J = self.pack(); self.assertIn('facts', ' '.join(J['missing'])); self.assertEqual(kinds(J), {'overview', 'full frame', 'movement'})
        self.json('generations/S1/takes/take2/cuts.json', {'cuts': [1.0]}); gone('previz/S1/beauty/S1-beauty-1.json'); J = self.pack()
        self.assertEqual([s['first'] for s in J['shots']], [1, 25]); self.assertIn('cuts.json', ' '.join(J['missing']))
        self.assertEqual(self.run_it(take='7')[0], 2)

    def test_the_extra_frames(self):
        self.assertEqual(self.run_it('--frames', '3')[0], 2)
        self.scene(48, lines=self.LINES[:1]); self.clip([np.broadcast_to(colour(f), (320, 180, 3)) for f in range(1, 49)])
        self.assertEqual(self.run_it('--frames', '3')[0], 1)                     # no pack yet
        first = self.pack(); J = self.pack('--frames', '31,32', '--crop', 'face:ANNA'); self.assertEqual(J['pictures'], first['pictures'])
        J = self.pack('--frames', '33', '--crop', '0.5,0.5,0.5,0.25'); self.assertEqual([x['frame'] for x in J['extra']], [31, 32, 33]); self.assertEqual(J['extra'][2]['size'], [90, 80])
        for x in J['extra']:
            a = self.picture(x['file']); self.assertEqual(frame_shown(a[a.shape[0] // 2, a.shape[1] // 2]), x['frame'])
        for more in (['--frames', '1,2'], ['--frames', '49'], ['--frames', '4', '--crop', 'face:CARL'], ['--frames', '4', '--crop', '0.5,0.5,0.6,0.1'], ['--crop', 'face:ANNA']):
            code, _, err = self.run_it(*more); self.assertEqual(code, 1, more); self.assertTrue(err.startswith('judge_pack.py: '))


if __name__ == '__main__': unittest.main()
