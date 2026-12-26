"""Tests of the pictures the judge of a finished Blender take looks at (judge_pack.py), on tiny films with made-up clips: a clip
whose every frame is a colour of its own, so that each tile of each picture shows which frame it is; the frames of every line, with
its cue and its word, for two speakers and across a cut; each one's whole mouth in each of its tiles, also when the head moves and
the camera comes closer; what stands over a tile; the shots from the scene's own record and not from the picture; a still
stretch of 15 frames in which only a mouth moves, and how far the head and a hand go in it; a blink of light; the token count at
4, 15 and 30 s and what is left out; what is missing or another run's, said; the extra frames; and
nothing but the pack written.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_judge_pack.py [-v]
Needs Pillow, numpy, ffmpeg and ffprobe. The films lie under the studio's scratch.nosync/ and are removed after."""
import contextlib, hashlib, io, json, os, shutil, subprocess, sys, tempfile, unittest
from unittest import mock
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
        cue = {t: f'generations/S1/blender/S1-mouth-{c}.json' for t, c in cid.items() if any(l[1] == t for l in lines)}
        self.json('previz/S1/beauty/S1-beauty-1.json', {'fps': FPS, 'frames': n, 'built_from': built, 'moves': list(moves), 'beauty': {'cast': {t: {'cid': c} for t, c in cid.items()}, 'lipsync': {'mode': 'visemes', 'cues': list(cue.values())}},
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

        self.json(self.take + '-run.json', {'beauty': 'previz/S1/beauty/S1-beauty-1.mp4', 'cues_sha1': {p: jp.filehash.sha1(os.path.join(self.film, p)) for p in cue.values()}})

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

    def test_the_mood_a_face_is_asked_for(self):
        """over its mouth from half strength on, talking and listening; nobody else's, and none in a take without moods"""
        self.scene(120, lines=self.LINES); self.clip([np.broadcast_to(colour(f), (320, 180, 3)) for f in range(1, 121)]); p = os.path.join(self.film, 'previz/S1/beauty/S1-beauty-1.json')
        moods = lambda: {(q['who'], t[0]): t[6] for q in self.pack()['pictures'] if q['kind'] in ('speaks', 'listens') for t in q['tiles']}
        self.assertEqual(set(moods().values()), {None})
        with open(p) as fh: J = json.load(fh)
        self.json('previz/S1/beauty/S1-beauty-1.json', dict(J, feels=[dict(who='ANNA', mood='angry', t=[1, 3], ease=[0, 0.5], much=[[1, 1]])]))
        got = moods(); self.assertEqual({f for (w, f), m in got.items() if m}, {f for w, f in got if w == 'ANNA' and 25 <= f <= 67}); self.assertEqual({got['ANNA', f] for f in (25, 40)}, {'angry'})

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

    def test_late_cues_hide_no_word(self):
        """a line said from 1 s whose cues begin half a second late: the frames in which the mouth misses its first words are the speaker's too"""
        T = dict(fps=FPS, heard=None, lines=[dict(id='V01', character='C01', speech=[1.0, 2.0], spoken='So it goes')], mouths={'C01': dict(lines=[dict(id='V01', sound=[1.5, 2.5])], cues=[dict(start=0.0, end=1.5, value='X'), dict(start=1.5, end=2.5, value='C'), dict(start=2.5, end=4.0, value='X')])})
        fs = jp.spoken_frames(T, 4 * FPS)['C01']; self.assertEqual((min(fs), max(fs)), (FPS + 1 - jp.EARLY, round(2.5 * FPS) + jp.EARLY)); self.assertEqual((fs[FPS + 1][1], fs[2 * FPS][1]), ('X', 'C'))

    def test_a_still_stretch_a_jump_and_the_scenes_own_shots(self):
        still = range(60, 75)                                                  # 15 frames; the flash is no cut, and the cut at frame 97 can't be seen
        self.scene(168, starts=(0.0, 4.0), moves=[{'who': 'ANNA', 'what': 'waves', 't': [6.0, 6.5]}]); self.clip(self.moving(168, still, jump=120, flash=30))
        J = self.pack(); self.assertEqual([(s['first'], s['last']) for s in J['shots']], [(1, 96), (97, 168)])
        moves = {p['why']: [t[0] for t in p['tiles']] for p in J['pictures'] if p['kind'] == 'movement'}
        why = next(w for w in moves if 'still' in w); self.assertIn('from frame 60 to 74', why); self.assertIn('hardly any change (a mouth may move): frames 60 to 74, 0.6 s', self.out); self.assertEqual((moves[why][0], moves[why][-1]), (60, 74))
        self.assertIn(120, next(f for w, f in moves.items() if 'shot 2, at frame 120' in w)); self.assertEqual(J['blinks'], [30]); self.assertTrue({30, 31} & set(next(f for w, f in moves.items() if 'shot 1' in w)))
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
        for seconds, every, most in ((4, 3, jp.LIMIT), (15, 3, jp.LIMIT), (30, 3, jp.LIMIT), (30, 2, jp.LIMIT)):          # two who never stop talking, at 1080p
            with self.subTest(seconds=seconds, every=every):
                n = seconds * FPS; self.scene(n, (1080, 1920), starts=[float(t) for t in range(0, seconds, every)], lines=[(f'V{t:02d}', ('ANNA', 'BEN')[t % 2], 'So it goes on and on.', t + 0.05, t + 0.95) for t in range(seconds)])
                self.clip([np.zeros((32, 18, 3))] * 2); T = jp.read_take(self.film, 'S1', 2); T['size'] = (1080, 1920); share = [1.0] * n; mean = [float(i % 17 + i // 48) for i in range(n)]
                pictures, shots, _, cost, savings = jp.fit(T, n, mean, share); self.assertLessEqual(cost, most); self.assertEqual(cost, sum(jp.tokens(*p['size']) for p in pictures)); self.assertEqual(len(shots), -(-seconds // every))
                self.assertEqual(len(savings), 2 if seconds == 30 else 0); full = {t['frame'] for p in pictures if p['kind'] == 'full frame' for t in p['tiles']}
                self.assertTrue({f for _, a, b in shots for f in (a, b)} <= full, 'both sides of every cut'); gone = jp.left_out(pictures, shots); strips = [t['frame'] for p in pictures if p['kind'] == 'movement' for t in p['tiles']]; self.assertEqual(len(strips), len(set(strips)), 'a frame on two strips')
                if seconds == 4: self.assertTrue(all({f, f + 1, f + 2, f + 3} & set(strips) for f in range(1, n - 2)), 'room for all of it')
                if seconds == 15: self.assertGreater(cost, jp.LIMIT - 2 * jp.tokens(1452, 1320)); self.assertGreater(sum(p['kind'] == 'movement' for p in pictures), 14)
                every_ = {p['file']: p['much'] for p in jp.plan(T, n, mean, share, savings)[0] if p['kind'] == 'movement'}; kept = {p['file'] for p in pictures}
                self.assertGreaterEqual(min(v for k, v in every_.items() if k in kept), max([v for k, v in every_.items() if k not in kept] or [0]))      # the smallest changes go
                self.assertEqual(len(gone), 0 if every == 3 else 15 - sum(p['kind'] == 'movement' for p in pictures)); self.assertTrue(all(x.endswith(': a movement strip') for x in gone), gone)
                if seconds == 15:                                        # with its own numbers: its shots, a still stretch, what a number asks about, and GAPS where no strip was
                    lean, _, _, less, _ = jp.fit(dict(T, counted=dict(numbers=[dict(name='jump', who='ANNA', ok=False, frame=100)], still=[])), n, mean, share); self.assertLess(less, 0.7 * cost); at = [[t['frame'] for t in p['tiles']] for p in lean if p['kind'] == 'movement']
                    self.assertTrue(all(any(a <= f <= b for fs in at for f in fs) for _, a, b in shots)); self.assertTrue(any(fs[0] <= 100 <= fs[-1] for fs in at)); self.assertEqual({p['size'] for p in lean if p['kind'] == 'full frame'}, {(720, 1280)})
                    self.assertEqual(sum('a stretch between the others' in p.get('why', '') for p in lean), jp.GAPS); self.assertEqual(sum(map(len, at)), len({f for fs in at for f in fs}), 'a frame on two strips')
        T['starts'] = [('1', 0.0)]; T['mouths'] = {}; T['lines'] = [dict(l, speech=[0, 90]) for l in T['lines'][:1]]
        with self.assertRaises(jp.Refused): jp.fit(T, 90 * FPS, [1.0] * 90 * FPS, [1.0] * 90 * FPS)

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
        before = state(); J = self.pack(); self.assertEqual(state(), before); self.assertEqual((len(J['missing']), J['lacks'], J['numbers'], J['holds']), (2, ['transcript'], None, [])); self.assertIn('whether a hand is in a body or in front of it', J['missing'][0]); self.assertIn('transcript', J['missing'][1])
        gone('generations/S1/blender/S1-mouth-C01.json'); J = self.pack(); self.assertIn("C01's mouth cues: there are none, so its tiles have no letters", J['missing']); self.assertIn('speaks', kinds(J))
        self.assertEqual({t[4] for p in J['pictures'] if p['kind'] == 'speaks' for t in p['tiles']}, {None})
        gone('generations/S1/blender/S1-dialogue.json'); J = self.pack(); self.assertIn('who speaks when', ' '.join(J['missing'])); self.assertEqual(kinds(J), {'overview', 'full frame', 'movement'})       # (nobody is said to listen)
        self.json('previz/S1/beauty/S1-facts.json', dict(jp.load(os.path.join(self.film, 'previz/S1/beauty/S1-facts.json')), built_from={'/a/scene.py': 'later'}))
        self.assertIn('built again since', ' '.join(self.pack()['missing']))
        gone('previz/S1/beauty/S1-facts.json'); J = self.pack(); self.assertIn('facts', ' '.join(J['missing'])); self.assertEqual(kinds(J), {'overview', 'full frame', 'movement'})
        self.json('generations/S1/takes/take2/cuts.json', {'cuts': [1.0]}); gone('previz/S1/beauty/S1-beauty-1.json'); J = self.pack()
        self.assertEqual([s['first'] for s in J['shots']], [1, 25]); self.assertIn('cuts.json', ' '.join(J['missing']))
        self.assertEqual(self.run_it(take='7')[0], 2)

    def test_the_numbers_of_the_takes_own_scene_file(self):
        """a head on its own frame, nobody moving while the camera does, one who talks like a statue, and a strip at a number's worst frame"""
        self.scene(96, starts=(0.0, 2.0), lines=self.LINES[:1]); self.clip([np.roll(np.random.default_rng(1).integers(0, 255, (320, 180, 3)), f, 1) for f in range(1, 97)]); p = 'previz/S1/beauty/S1-beauty-1.json'
        R = jp.load(os.path.join(self.film, p)); R['shots'] = [{'id': '1', 'move': {'t1': 2}}, {'id': '2'}]; self.json(p, R); sha1 = jp.filehash.sha1(os.path.join(self.film, self.take + '-480p.mp4'))
        number = lambda name, fault, ok, frame, frames, who='ANNA', value=0.05: dict(name=name, who=who, fault=fault, value=value, limit=0.02, unit='m', ok=ok, frame=frame, frames=frames)
        N = dict(clip_sha1=sha1, still=[dict(first=50, last=90, moved={'ANNA': {'head': 6, 'hands': 0}})], still_px=640, not_measured=['BEN\'s feet: not in the picture'],
                 numbers=[number('hand_depth', 'hand-through-body', True, 3, []), number('foot_slide', 'feet-slide-or-float', False, 37, [[30, 37]]), number('talks_still', 'frozen', False, 14, [[14, 40]], value=27)])
        heads = {'ANNA': {str(f): [0.2 + 0.006 * f, 0.4, 0.2 + 0.006 * f, 0.42, 0.3, 0.2, 0.55] for f in range(1, 97) if f != 20}}
        self.json(self.take + '-numbers.json', N); self.json(self.take + '-heads.json', dict(clip_sha1=sha1, heads=heads)); J = self.pack()
        T = jp.read_take(self.film, 'S1', 2); boxes = jp.face_boxes(T, [('1', 1, 48), ('2', 49, 96)])[0]; mid = lambda f: (boxes[f, 'ANNA'][0] + boxes[f, 'ANNA'][2]) / 2 / 180; self.assertAlmostEqual(mid(10), 0.26); self.assertAlmostEqual(mid(60), 0.56); self.assertNotIn((20, 'ANNA'), boxes)
        self.assertEqual((J['camera_moves'], J['still'], J['talks_still'], J['holds']), ([], [dict(first=50, last=90, moved={'ANNA': {'head': 3, 'hands': 0}}, still=[50, 90])], [[14, 40, 'ANNA']], ['hand-through-body'])); self.assertEqual(J['past'], ['feet-slide-or-float', 'frozen']); self.assertNotIn('own numbers', ' '.join(J['missing']))
        strips = [(p['why'], [t[0] for t in p['tiles']]) for p in J['pictures'] if p['kind'] == 'movement']; self.assertTrue(any('a number asks about frame 37' in why and fs[0] <= 37 <= fs[-1] for why, fs in strips)); self.assertTrue(any('the still stretch from frame 50 to 90' in why for why, _ in strips))
        self.assertIn('ANNA speaks and does not move: frames 14 to 40', self.out); self.assertNotIn('foot_slide', self.out)                       # (what the numbers say is for after the pictures)
        with open(os.path.join(self.folder, 'numbers.txt'), encoding='utf-8') as fh: words = fh.read()
        self.assertIn('foot_slide · ANNA · 0.05 m at frame 37 (limit 0.02): past it in frames 30 to 37', words); self.assertIn("not measured: BEN's feet", words)
        feet = [number('foot_height', 'feet-slide-or-float', True, 1, [])]; ruled = lambda more, **k: jp.holds(dict(N, numbers=N['numbers'][:1] + more, **k))        # what nobody measured isn't ruled out
        self.assertEqual(ruled(feet), ['hand-through-body']); self.assertEqual(ruled(feet + [number('foot_slide', 'feet-slide-or-float', True, 1, [])]), ['hand-through-body', 'feet-slide-or-float']); self.assertEqual(ruled(feet, unseen=['hand-through-body']), [])
        rests = lambda v: ruled([dict(number('hand_rests', 'hand-through-body', True, 1, [], value=v), limit=0.04, sure=0.0118)]); self.assertEqual((rests(0.035), rests(0.01)), ([], ['hand-through-body']))        # a small hand sunk in a belly: the eye decides
        self.json(self.take + '-numbers.json', dict(N, clip_sha1='another')); J = self.pack(); self.assertEqual((J['numbers'], J['holds'], J['camera_moves']), (None, [], ['1'])); self.assertFalse(os.path.exists(os.path.join(self.folder, 'numbers.txt')))      # another clip's numbers

    def test_letters_and_listeners_only_from_this_takes_own_run(self):
        self.scene(48, lines=self.LINES[:1]); self.clip([np.broadcast_to(colour(f), (320, 180, 3)) for f in range(1, 49)]); cue = 'generations/S1/blender/S1-mouth-C01.json'; at = lambda rel: os.path.join(self.film, rel)
        sha1 = lambda rel: jp.filehash.sha1(at(rel)); run = dict(beauty='previz/S1/beauty/S1-beauty-1.mp4'); record = 'previz/S1/beauty/S1-beauty-1.json'; R = jp.load(at(record))
        def letters(**more):
            self.json(self.take + '-run.json', dict(run, **more)); J = self.pack(); return {t[4] for p in J['pictures'] if p['kind'] == 'speaks' for t in p['tiles']} - {None}, ' '.join(J['missing']), J['lacks'], {p['kind'] for p in J['pictures']}
        with open(at('generations/S1/blender/S1-dialogue.wav'), 'w') as fh: fh.write('the sound')
        wav = sha1('generations/S1/blender/S1-dialogue.wav'); R['beauty']['lipsync'] = dict(mode='visemes', cues=[cue]); self.json(record, R); mine = {cue: sha1(cue)}
        got = letters(wav_sha1=wav, cues_sha1=mine); self.assertTrue(got[0]); self.assertNotIn('cues', got[1]); self.assertEqual(got[2], ['transcript'])
        got = letters(wav_sha1=wav); self.assertTrue(got[0]); self.assertIn("it wasn't noted", got[1])                       # a take from before the note
        got = letters(wav_sha1=wav, cues_sha1={cue: 'another'}); self.assertEqual((got[0], got[2]), (set(), ['mouth cues', 'transcript'])); self.assertIn('made again since this take', got[1])
        got = letters(wav_sha1='another', cues_sha1=mine); self.assertFalse(got[0]); self.assertIn('made again since', got[1]); self.assertIn('who speaks when', got[2]); self.assertNotIn('listens', got[3])
        os.remove(at('generations/S1/blender/S1-dialogue.wav')); self.assertIn("can't be told", letters(wav_sha1=wav, cues_sha1=mine)[1])
        R['beauty']['lipsync'] = dict(mode='none', cues=[]); self.json(record, R); got = letters(wav_sha1=wav); self.assertFalse(got[0]); self.assertIn('rendered without mouth cues', got[1])

    def test_the_whole_mouth_of_the_right_one_is_in_each_tile(self):
        W, H, n = 360, 640, 96; tint = {'ANNA': (230, 20, 20), 'BEN': (20, 20, 230)}; self.scene(n, (W, H), starts=(0.0, 2.0), lines=self.LINES)
        def face(who, f):                                         # its head at frame f: it sways, turns its eyes, and in shot 2 the camera comes closer
            s = 1 + (0.35 * (f - 49) / 47 if f > 48 else 0); way = np.sin((f - 1) / 47 * np.pi if f <= 48 else (f - 49) / 47 * np.pi) * (0.11 if who == 'ANNA' else -0.11)
            x, y = 0.27 if who == 'ANNA' else 0.73, 0.4 if who == 'ANNA' else 0.45; return {'head': [x + way, y, 2.0], 'eyes': [x + 1.5 * way, y + 0.02, 1.9], 'head_px': 0.22 * s * H, 'in_frame': True}
        F = jp.load(os.path.join(self.film, 'previz/S1/beauty/S1-facts.json'))
        for s, frames in zip(F['shots'], ((1, 24, 48), (49, 72, 96))): s['moments'] = [{'t': (f - 1) / FPS, 'figures': {w: face(w, f) for w in tint}} for f in frames]
        self.json('previz/S1/beauty/S1-facts.json', F); clip = []; size = {}
        for f in range(1, n + 1):
            a = np.full((H, W, 3), 128)
            for w, c in tint.items():                             # a mouth at a third of the way from the eyes to the chin, or at three quarters
                d = face(w, f); hp = d['head_px']; x, y = d['eyes'][0] * W, d['eyes'][1] * H + (0.13 if w == 'ANNA' else 0.29) * hp; mw, mh = 0.2 * hp, 0.08 * hp
                a[int(y - mh / 2):int(y + mh / 2), int(x - mw / 2):int(x + mw / 2)] = c; size[w, f] = int(mw) / int(mh)
            clip.append(a)
        self.clip(clip); J = self.pack(); seen = 0
        for p in J['pictures']:
            if p['kind'] not in ('speaks', 'listens'): continue
            self.assertIn(p['who'], p['file']); a = self.picture(p['file']).astype(int); own = tint[p['who']]; cw, ch = jp.MOUTH[0], a.shape[0]
            rows = -(-len(p['tiles']) // 8); h = (a.shape[0] + jp.GAP) // rows - jp.GAP - jp.BAND
            for i, t in enumerate(p['tiles']):
                x, y = i % 8 * (cw + jp.GAP), i // 8 * (h + jp.BAND + jp.GAP) + jp.BAND; on = np.argwhere(np.abs(a[y:y + h, x:x + cw] - own).max(2) < 60); seen += 1
                self.assertTrue(len(on), (p['file'], t)); (y0, x0), (y1, x1) = on.min(0), on.max(0)
                self.assertTrue(y0 > 0 and x0 > 0 and y1 < h - 1 and x1 < cw - 1, (p['file'], t, 'cut off')); self.assertAlmostEqual((x1 - x0 + 1) / (y1 - y0 + 1), size[p['who'], t[0]], delta=0.9)
                self.assertGreater(x1 - x0, 18, 'too small to read'); self.assertLess(a[y - jp.BAND:y, x:x + 60].min(), 90, 'nothing stands over it')
        self.assertGreater(seen, 100)

    def test_a_face_in_its_own_shot_and_a_speaker_nobody_sees(self):
        self.scene(96, (360, 640), starts=(0.0, 2.0), lines=self.LINES); F = jp.load(os.path.join(self.film, 'previz/S1/beauty/S1-facts.json')); one, two = (s['moments'][0]['figures'] for s in F['shots'])
        one['ANNA'] = head(0.2, 0.2, 0.2, 640); two['ANNA'] = head(0.8, 0.7, 0.2, 640); two['BEN']['in_frame'] = False; self.json('previz/S1/beauty/S1-facts.json', F)
        half = lambda f: np.where(np.arange(640)[:, None, None] < 320, np.array([200, 40, 40]), np.array([40, 40, 200])) * np.ones((640, 360, 3)); self.clip([half(f) for f in range(96)]); J = self.pack()
        for p in J['pictures']:
            if p.get('who') != 'ANNA': continue
            a = self.picture(p['file']).astype(int)
            for i, t in enumerate(p['tiles']):
                r, _, b = a[i // 8 * (a.shape[0] + jp.GAP) // -(-len(p['tiles']) // 8) + 90, i % 8 * 244 + 120]; self.assertEqual(r > b, t[2] == '1', (p['file'], t))
        self.assertEqual(J['off_screen'], ['BEN speaks out of the picture in 19 frames from 59 to 77']); self.assertIn('not in the picture: BEN speaks', self.out); self.assertFalse([p for p in J['pictures'] if p.get('who') == 'BEN' and any(t[2] == '2' for t in p['tiles'])])

    def test_the_facts_of_this_takes_own_build(self):
        self.scene(48, (360, 640), lines=self.LINES[:1]); self.clip([np.broadcast_to(colour(f), (640, 360, 3)) for f in range(1, 49)]); p = 'previz/S1/beauty/S1-facts.json'; F = jp.load(os.path.join(self.film, p))
        self.json('previz/S1/S1-facts.json', F); later = json.loads(json.dumps(F)); later['built_from'] = {'/a/scene.py': 'later'}; later['shots'][0]['moments'][0]['figures']['ANNA'] = head(0.9, 0.9, 0.1, 640); self.json(p, later)
        T = jp.read_take(self.film, 'S1', 2); self.assertEqual(T['facts'], F); self.assertNotIn('built again', ' '.join(T['missing']))      # the previz's own, not the beauty run's of a later scene

    def test_a_new_pack_leaves_nothing_of_the_old_one(self):
        self.scene(96, lines=self.LINES[:1]); self.clip([np.broadcast_to(colour(f), (320, 180, 3)) for f in range(1, 97)]); self.pack(); open(os.path.join(self.folder, 'answers-r1.json'), 'w').close(); old = set(os.listdir(self.folder))
        self.scene(24); self.clip([np.broadcast_to(colour(f), (320, 180, 3)) for f in range(1, 25)]); J = self.pack(); there = set(os.listdir(self.folder)); self.assertEqual((J['tries'], self.pack()['tries']), (1, 2))      # another clip; the same one again
        self.assertEqual(there, {p['file'] for p in J['pictures']} | {'pack.json', 'answers-r1.json'}); self.assertTrue(old - there)

    def test_a_camera_that_cuts_inside_a_shot(self):
        """each view has its two sides and no strip lies over the cut; the list says that it is meant"""
        self.scene(96, starts=(0.0, 3.0), lines=self.LINES[:1]); self.clip([np.broadcast_to(colour(f), (320, 180, 3)) for f in range(1, 97)]); self.pack(); self.assertNotIn('on purpose', self.out)
        p = 'previz/S1/beauty/S1-beauty-1.json'; R = jp.load(os.path.join(self.film, p)); R['shots'] = [dict(id='1', follow=dict(style='punchy', cuts=[31], views=[dict(first=1, last=30, on=['ANNA', 'BEN']), dict(first=31, last=72, on=['ANNA'])], moves=[dict(first=50, last=55, what='the camera shakes')])), dict(id='2')]; self.json(p, R); J = self.pack()
        self.assertEqual([(s['shot'], s['first'], s['last']) for s in J['shots']], [('1a', 1, 30), ('1b', 31, 72), ('2', 73, 96)]); self.assertIn('the camera cuts inside a shot, on purpose, at frame 31', self.out); self.assertIn('frames 50 to 55, on purpose: the camera shakes', self.out)
        self.assertTrue({30, 31} <= {t[0] for q in J['pictures'] if q['kind'] == 'full frame' for t in q['tiles']}); strips = [[t[0] for t in q['tiles']] for q in J['pictures'] if q['kind'] == 'movement']; self.assertTrue(all(fs[-1] <= 30 or fs[0] >= 31 for fs in strips), strips)
        self.assertTrue(any(q['kind'] == 'speaks' for q in J['pictures']))                                                                    # (by the facts, which know shot 1 and no 1b)

    def test_the_judge_is_told_of_a_line_drawn_anew(self):
        """a picture whose lines change every third frame while nobody moves: told on purpose, and the still body is still found"""
        self.scene(48); drawing = [np.kron(np.random.default_rng(k).integers(80, 176, (32, 18, 1)), np.ones((10, 10, 3))) for k in range(16)]; self.clip([drawing[(f - 1) // 3] for f in range(1, 49)])
        J = self.pack(); self.assertEqual((J['redraw'], J['still']), (0, [])); self.assertNotIn('drawn anew', self.out)
        p = 'previz/S1/beauty/S1-beauty-1.json'; R = jp.load(os.path.join(self.film, p)); R['beauty']['look'] = dict(drawn=dict(uneven=0.8, redraw=3)); self.json(p, R); J = self.pack()
        self.assertEqual([(s['first'], s['last']) for s in J['still']], [(1, 48)]); self.assertIn('drawn anew every 3 frames, on purpose', self.out)

    def test_the_camera_that_moves_is_named(self):
        self.scene(96, starts=(0.0, 2.0)); self.clip([np.broadcast_to(colour(f), (320, 180, 3)) for f in range(1, 97)]); self.assertEqual(self.pack()['camera_moves'], []); self.assertNotIn('camera', self.out)
        p = 'previz/S1/beauty/S1-beauty-1.json'; R = jp.load(os.path.join(self.film, p)); R['shots'] = [{'id': '1', 'move': None, 'handheld': 0.0}, {'id': '2', 'move': {'t0': 2.0}, 'handheld': 0.0}]; self.json(p, R)
        self.assertEqual(self.pack()['camera_moves'], ['2']); self.assertIn('the camera moves in shot 2: a still body is not measured as still there, so for "frozen" go by the picture', self.out)
        R['shots'][0]['handheld'] = 0.4; self.json(p, R); self.assertEqual(self.pack()['camera_moves'], ['1', '2'])

    def test_what_stands_over_a_tile(self):
        t = dict(frame=81, cue='D', word='flour'); self.assertEqual([jp.words_on(dict(kind=k), t, FPS) for k in ('speaks', 'overview')], ['81 · D · flour', '81 · 3.3 s']); self.assertEqual(jp.words_on(dict(kind='speaks'), dict(t, mood='angry'), FPS), '81 · D · flour · angry')
        self.assertEqual(jp.words_on(dict(kind='movement'), dict(frame=81), FPS), '81'); self.assertEqual(jp.words_on(dict(kind='speaks'), dict(t, word='хляб'), FPS), '81 · D')

    def test_how_far_a_head_and_a_hand_go_in_a_still_stretch(self):
        W, H = 360, 640; rng = np.random.default_rng(1); skin = {k: np.kron(rng.integers(60, 200, (30, 30)), np.ones((8, 8))) for k in ('head', 'hand')}; self.scene(60, (W, H), who=('ANNA',))
        F = jp.load(os.path.join(self.film, 'previz/S1/beauty/S1-facts.json')); d = {'head': [0.5, 0.4, 2.0], 'eyes': [0.5, 0.42, 1.9], 'head_px': 0.3 * H, 'in_frame': True, 'hands': {'L': {'at': [0.5, 0.8, 2.0], 'in_frame': True, 'covered': None}, 'R': {'at': [0.1, 0.8, 2.0], 'in_frame': True, 'covered': 'BEN'}}}
        F['shots'][0]['moments'] = [{'t': 1.0, 'figures': {'ANNA': d}}]; self.json('previz/S1/beauty/S1-facts.json', F)
        def clip(head, hand):
            out = []
            for f in range(1, 61):
                a = np.full((H, W), 110.0)
                for k, cy, go in (('head', 230, head(f)), ('hand', 510, hand(f))): a[cy - 120:cy + 120, 60 + go:300 + go] = skin[k]
                out.append(np.repeat(a[..., None], 3, 2))
            self.clip(out); T = jp.read_take(self.film, 'S1', 2); return jp.stays(T, [(5, 50)])[0]
        got = clip(lambda f: 0, lambda f: 0); self.assertEqual((got['still'], got['moved']), ([5, 50], {'ANNA': {'head': 0, 'hands': 0}}))
        got = clip(lambda f: 12 if f >= 30 else 0, lambda f: 0); self.assertEqual((got['still'], got['moved']['ANNA']), ([5, 29], {'head': 12, 'hands': 0}))          # 3 px of 640 stay, 12 don't
        got = clip(lambda f: 2 if f >= 30 else 0, lambda f: 9 if f >= 20 else 0); self.assertEqual((got['still'], got['moved']['ANNA']), ([20, 50], {'head': 2, 'hands': 9}))

    def test_the_still_stretch_shown_and_what_is_left_out(self):
        share = [1.0] * 100; T = dict(fps=FPS, moves=[])
        for a, b in ((30, 45), (77, 100)): share[a:b] = [0.0] * (b - a)
        self.assertEqual(jp.still_stretches([('1', 1, 100)], share), [(30, 45), (77, 100)])
        self.assertEqual([s[1] for s in jp.movement(T, [('1', 1, 100)], [1.0] * 100, share) if 'still' in s[1]], ['the still stretch from frame 30 to 45'])      # not the longer one, all in the last second
        mean = [1.0] * 100; mean[49] = 9.0; mean[69] = 5.0; self.assertEqual(jp.other_changes([('1', 1, 100)], mean, {50}), [70])
        shots = [('1', 1, 40), ('2', 41, 100)]; one = lambda kind, *fs: dict(kind=kind, tiles=[dict(frame=f) for f in fs])
        self.assertEqual(jp.left_out([one('full frame', 1), one('full frame', 40), one('full frame', 41), one('movement', 5, 7)], shots), ['shot 2: its last frame, a movement strip'])

    def test_a_line_drawn_anew_hides_nothing(self):
        """every third frame all lines change (outline.redraw 3), twice: frames 1 to 40, nobody moves; 41 to 80, a slow move with one jump, at 60"""
        shots = [('1', 1, 40), ('2', 41, 80)]; new = [(f - 1) % 3 == 0 for f in range(1, 81)]
        share = [0.3 * n + (0.1 if f > 40 else 0.0) for f, n in enumerate(new, 1)]; mean = [2.0 * n + (0.5 if f > 40 else 0.0) + (1.0 if f == 60 else 0.0) for f, n in enumerate(new, 1)]
        self.assertEqual(jp.still_stretches(shots, share), []); got = [jp.without_redraws(shots, x, 3) for x in (mean, share)]
        self.assertEqual(jp.still_stretches(shots, got[1]), [(1, 40)]); self.assertEqual(max(range(42, 81), key=lambda f: got[0][f - 1]), 60)
        self.assertEqual([jp.without_redraws(shots, x, 0) for x in (mean, share)], [mean, share])
        self.assertEqual(jp.without_redraws([('1', 3, 4)], [0.0, 0.0, 9.0, 5.0], 3), [0.0, 0.0, 9.0, 5.0])      # (two frames, the second a redraw: as it was measured)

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

    def test_the_pack_for_a_second_look(self):
        """other frames of the same moments, in a folder of its own, and not a word of the first look"""
        self.scene(168, starts=(0.0, 4.0), lines=self.LINES[:1]); self.clip([np.broadcast_to(colour(f), (320, 180, 3)) for f in range(1, 169)]); A = self.pack()
        with contextlib.redirect_stderr(io.StringIO()) as e: self.assertEqual(jp.main(['--film', self.film, '--id', 'S1', '--take', '2', '--pack', 'b']), 1)
        self.assertIn('there is none', e.getvalue()); R = dict(answers=[dict(fault='jerky', grade='really bad', frames=[60, 62, 64]), dict(fault='frozen', grade='small', frames=[140])])
        with mock.patch('judge_redo.first_look', lambda *a: R), contextlib.redirect_stdout(io.StringIO()) as o: self.assertEqual(jp.main(['--film', self.film, '--id', 'S1', '--take', '2', '--pack', 'b']), 0)
        self.assertNotIn('/judge/', o.getvalue())
        with open(self.folder.replace('/judge/', '/look/') + '/pack.json', encoding='utf-8') as fh: B = json.load(fh)
        at = lambda J, kind: [[t[0] for t in p['tiles']] for p in J['pictures'] if p['kind'] == kind]; strip = next(fs for fs in at(B, 'movement') if fs[0] < 62 < fs[-1]); self.assertNotIn(62, strip); self.assertTrue({61, 63} <= set(strip))      # the moment, by its other frames
        both = {f for fs in at(A, 'movement') for f in fs} & {f for fs in at(B, 'movement') for f in fs}; self.assertLess(len(both), len({f for fs in at(B, 'movement') for f in fs}) / 3); tiles = [f for fs in at(B, 'movement') for f in fs]; self.assertEqual(len(tiles), len(set(tiles)), 'a frame on two strips')
        self.assertFalse(set(at(A, 'overview')[0]) & set(at(B, 'overview')[0])); ends = {1, 96, 97, 168}; self.assertEqual({f for x in at(A, 'full frame') for f in x} & {f for x in at(B, 'full frame') for f in x}, ends)                              # (the sides of a cut are what they are)
        for word in ('first look', 'second', 'jerky', 'named'): self.assertNotIn(word, o.getvalue().lower().replace('24 a second', ''))
        self.assertEqual((B['tries'], self.pack()['pictures']), (1, A['pictures']))


if __name__ == '__main__': unittest.main()
