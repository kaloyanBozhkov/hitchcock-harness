"""Offline tests of the camera that follows the speech, kit/speech.py's plain half: when each style moves (on the words, one at a time, with a
rest between), the moves by name, and what a closer view may show: the head whole and in its place, nothing of the other one (hidden, unless it
covered too much of the one shown), the hands whole in or out, never more than the shot itself.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/previz/test_speech.py [-v]
Where heads and hands are comes from a made-up shot here, from the figures in Blender (poses(), tried where there is one)."""
import json, os, re, shutil, subprocess, sys, tempfile, unittest
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import numpy as np
from kit import speech as C, talk as K

BLENDER = next((p for p in (os.environ.get('BLENDER_BIN'), '/Applications/Blender.app/Contents/MacOS/Blender', shutil.which('blender')) if p and os.path.isfile(p)), None)
FPS = 24
ONE = {'ANNA': [w for x, t in (('Who left flour all over my counter? Not again.', (0.4, 3.07)), ("You know what? I don't even want to know who it was.", (3.5, 6.34)),
                               ('Just bring me more butter. And maybe, a very big apology!', (6.7, 10.18))) for w in K.hear(x, t)]}
TWO = {'ANNA': K.hear('Somebody ate all of my bread.', (0.5, 2.9)), 'BEN': K.hear('No. That is snow. It never stops snowing in here.', (4.0, 7.5))}


def shot(n, two=False, hand=None, over=0.0, falls=None, plays=None):
    """poses() of a shot of n frames: one head in the middle, or two side by side; hand: (x0, x1, y0, y1) of ANNA's left hand, else far below;
    over: how far BEN's body, the nearer one, reaches across to her; falls: from this frame on her left hand hangs as a cube body's; plays: (from, to), the frames it plays a movement on"""
    def head(x, w, deep, reach=0.0, low=(2.0, 2.1, 2.0, 2.1)):
        sway = 0.01 * np.sin(np.arange(n) / 9); box = lambda b: np.tile(np.array(b, float), (n, 1)); half = np.full(n, w / 2)
        top, chin, l, r = 0.25 + sway / 2, 0.52 + sway / 2, x - half + sway, x + half + sway; body = np.stack((l + 0.02 - reach, r - 0.02, chin, np.full(n, 1.2)), -1); face = np.stack((l, r, top, chin), -1)
        parts = np.stack((face, body), 1); corners = lambda q: np.array([[(x_, y_) for x_ in b[:2] for y_ in b[2:]] for b in q])
        return dict(parts=parts, head=face[:, None], shape=np.array([C.shape(corners(q)) for q in parts]), deep=np.full(n, deep), top=0.25 + sway / 2, chin=0.52 + sway / 2, left=x - half + sway, right=x + half + sway, eye=np.full(n, 0.42), falls=[np.arange(n) >= (n if falls is None else falls), np.zeros(n, bool)], plays=[(np.arange(n) >= (plays or (n, n))[0]) & (np.arange(n) < (plays or (n, n))[1]), np.zeros(n, bool)], hands=[box(low), box((2.0, 2.1, 2.0, 2.1))])
    return {'ANNA': head(0.25, 0.42, 3.2, low=hand or (2.0, 2.1, 2.0, 2.1)), 'BEN': head(0.76, 0.40, 3.0, over)} if two else {'ANNA': head(0.5, 0.5, 3.0, low=hand or (2.0, 2.1, 2.0, 2.1))}


def run(style, spoken, who, t1, two=False, wanted=(), hand=None, over=0.0):
    """(steps, what is shown, the picture on each frame) of a shot from 0 to t1"""
    steps, shakes, _ = C.named(C.plan(style, 0.0, t1, spoken, who) if style else [], [dict(dict(to=None, shot=None, s=C.MOVES[m['name']]), **m) for m in wanted], 0.0, t1, spoken, who)
    n = int(round(t1 * FPS)); shown, _ = C.views(shot(n, two, hand, over), steps, n, FPS, 1, spoken, who, style); return steps, shown, C.track(shown, n, FPS, 1, style, shakes)


class When(unittest.TestCase):
    def test_a_cut_closer_lands_on_its_word_and_out_on_a_new_sentence(self):
        for style in ('lively', 'punchy'):
            steps = C.plan(style, 0.0, 10.4, ONE, ['ANNA']); starts = [w['t0'] for w in ONE['ANNA']]; new = [w['t0'] for w, s in C.thoughts(ONE['ANNA']) if s]
            self.assertGreaterEqual(len(steps), 4, style); self.assertTrue(all(any(abs(m['t'] - t) < 1e-6 for t in starts) for m in steps))
            self.assertTrue(all(any(abs(m['t'] - t) < 1e-6 for t in new) for m in steps if m['to'] is None), style)

    def test_one_at_a_time_with_a_rest_between(self):
        for style in C.STYLES:
            for spoken, who, t1 in ((ONE, ['ANNA'], 10.4), (TWO, ['ANNA', 'BEN'], 8.0)):
                steps = C.plan(style, 0.0, t1, spoken, who); rest = 0.8 if len(who) > 1 else C.REST[style]
                self.assertTrue(all(b['t'] - a['t'] - a['s'] >= rest - 1e-6 for a, b in zip(steps, steps[1:])), (style, steps))

    def test_calm_is_one_slow_move_and_punchy_moves_most(self):
        self.assertEqual([(m['t'], m['s'], m['how']) for m in C.plan('calm', 0.0, 10.4, ONE, ['ANNA'])], [(0.0, 10.4, 'glide')])
        self.assertGreater(max(m['closer'] for m in C.plan('punchy', 0.0, 10.4, ONE, ['ANNA'])), max(m['closer'] for m in C.plan('lively', 0.0, 10.4, ONE, ['ANNA'])) + 0.1)

    def test_of_two_it_goes_to_the_one_who_speaks(self):
        for style in ('lively', 'punchy'):
            for m in C.plan(style, 0.0, 8.0, TWO, ['ANNA', 'BEN']):
                self.assertEqual(m['how'], 'cut', 'a move from two to one drags the other head through the edge')
                if m['to'] and m['on'] != 'the answer': self.assertTrue(any(w['t0'] - 0.01 <= m['t'] <= w['t1'] for w in TWO[m['to']]), (style, m))
        self.assertIn(None, [m['to'] for m in C.plan('lively', 0.0, 9.0, TWO, ['ANNA', 'BEN'])], 'and back to both')

    def test_from_one_speaker_straight_to_the_next(self):
        """a pause of half a second between two who speak shows neither of them from afar for a blink; a long one shows both"""
        for style in ('lively', 'punchy'):
            for pause in (0.3, 0.5, 1.0, 2.6):
                spoken = {'ANNA': K.hear('Somebody ate all of my bread.', (0.8, 3.2)), 'BEN': K.hear('That is terrible. Who would do that?', (3.2 + pause, 6.2 + pause))}; steps = C.plan(style, 0.0, 10.0, spoken, ['ANNA', 'BEN'])
                for a, b in zip(steps, steps[1:]): self.assertTrue(a['to'] or b['t'] - a['t'] >= C.SHORT - 1e-6, (style, pause, steps))
                self.assertEqual([m['to'] for m in steps][:2], ['ANNA', 'BEN'] if pause < 1.2 or style == 'punchy' else ['ANNA', None], (style, pause)); self.assertGreaterEqual(steps[1]['t'], 3.2, 'not before she is done')

    def test_calm_of_two_does_not_cut(self):
        self.assertEqual([(m['how'], m['to'], m['s']) for m in C.plan('calm', 0.0, 8.0, TWO, ['ANNA', 'BEN'])], [('glide', ('ANNA', 'BEN'), 8.0)])

    def test_silence_moves_nothing(self):
        for style in ('lively', 'punchy'): self.assertEqual(C.plan(style, 0.0, 5.0, {}, ['ANNA']), [])

    def test_moves_by_name(self):
        steps, shakes, _ = C.named(C.plan('lively', 0.0, 10.4, ONE, ['ANNA']), [dict(name='zoom', t=5.0, to=None, s=1.2), dict(name='shake', t=2.0, to=None, s=0.0)], 0.0, 10.4, ONE, ['ANNA'])
        self.assertEqual(shakes, [2.0]); mine = next(m for m in steps if m['s'] == 1.2); self.assertEqual((mine['t'], mine['to'], mine['how']), (5.0, 'ANNA', 'glide'))
        self.assertFalse([m for m in steps if m is not mine and 4.4 < m['t'] < 6.8], 'the style makes room for it')
        pan, _, _ = C.named([], [dict(name='pan', t=4.0, to='BEN', s=0.8)], 0.0, 8.0, TWO, ['ANNA', 'BEN']); self.assertEqual([(m['to'], m['how']) for m in pan], [('ANNA', 'cut'), ('BEN', 'glide')])
        out, _, _ = C.named([], [dict(name='pull back', t=0.5, to=None, s=2.0)], 0.0, 8.0, TWO, ['ANNA', 'BEN']); self.assertEqual([(m['t'], m['to'], m['s']) for m in out], [(0.0, 'ANNA', 0.0), (0.5, None, 2.0)])


    def test_one_move_goes_on_from_another_and_none_is_lost_without_a_word(self):
        ask = lambda *m: C.named([], [dict(dict(to=None, s=C.MOVES[x[0]]), name=x[0], t=x[1]) for x in m], 0.0, 10.4, ONE, ['ANNA']); steps, _, out = ask(('zoom', 2.0), ('pull back', 5.0))
        self.assertEqual([(m['t'], m['to'], m['how']) for m in steps], [(2.0, 'ANNA', 'glide'), (5.0, None, 'glide')]); self.assertEqual(out, [])
        steps, _, out = ask(('zoom', 2.0), ('zoom', 2.4)); self.assertEqual([m['t'] for m in steps], [2.0]); self.assertEqual([m['t'] for m, _ in out], [2.4]); self.assertEqual(len(ask(('quick zoom', 10.3))[2]), 1)


class Asked(unittest.TestCase):
    def test_a_move_that_is_made_is_not_missed_when_the_cameras_are_asked_for_again(self):
        """run() makes the cameras twice; a move with no shot of its kind is named, once"""
        import contextlib, io, types
        shots = [dict(id='1', t0=0.0, t1=4.0, close_up=['ANNA'], obj=None), dict(id='2', t0=4.0, t1=8.0, obj=None)]; keep = sys.modules.get('kit.cameras'), C._follow; C._reset(); out = io.StringIO()
        sys.modules['kit.cameras'] = types.SimpleNamespace(SHOTS=shots); C._follow = lambda s, *_: s.update(follow=True)
        try:
            C.WANTED += [dict(name=n, t=t, to=None, shot=None, s=C.MOVES[n]) for n, t in (('zoom', 1.0), ('shake', 5.0))]       # camera_move()'s
            with contextlib.redirect_stdout(out):
                for _ in range(3): C.follow()
        finally: C._reset(); sys.modules.pop('kit.cameras'); C._follow = keep[1]; keep[0] and sys.modules.update({'kit.cameras': keep[0]})
        self.assertNotIn('zoom', out.getvalue()); self.assertEqual(out.getvalue().count("camera_move('shake') at 5.00s: no close_up()"), 1)

    def test_a_move_is_made_when_a_style_finds_nobody_who_speaks(self):
        """the style has nothing to go by, the move asked for by name has; and the shot's own slow push is off only where the camera moves"""
        import contextlib, io, types
        shots = [dict(id=str(i + 1), t0=4.0 * i, t1=4.0 * i + 4.0, close_up=['ANNA'], obj=None, move=dict(pos=(0, 0, 0))) for i in range(2)]; keep = {k: sys.modules.get(k) for k in ('kit.cameras', 'kit.core')}, C.poses; C._reset(); out = io.StringIO()
        sys.modules.update({'kit.cameras': types.SimpleNamespace(SHOTS=shots), 'kit.core': types.SimpleNamespace(S=types.SimpleNamespace(fps=FPS), F=lambda t: int(round(t * FPS)) + 1, sec=lambda f: (f - 1) / FPS)}); C.poses = lambda s, who: shot(4 * FPS)
        try:
            C.ASKED.append(('lively', ())); C.WANTED.append(dict(name='zoom', t=1.0, to=None, shot=None, s=1.2))
            with contextlib.redirect_stdout(out):
                for _ in range(3): C.follow()
        finally:
            C._reset(); C.poses = keep[1]
            for k, m in keep[0].items(): sys.modules.pop(k); m and sys.modules.update({k: m})
        self.assertEqual([m['first'] for m in shots[0]['follow']['moves']], [FPS + 1]); self.assertGreater(shots[0]['follow']['rects'][-1][2], 1.05); self.assertIsNone(shots[0]['move'])
        self.assertNotIn('follow', shots[1]); self.assertIsNotNone(shots[1]['move']); self.assertEqual(out.getvalue().count('nobody who talk()s'), 2, 'each shot says so once'); self.assertIn("only its camera_move()s are made", out.getvalue())


class What(unittest.TestCase):
    def check(self, rects, P, who, others, shown):
        for f, (x, y, z) in enumerate(rects):
            self.assertGreaterEqual(z, 1.0); self.assertTrue(0.5 / z - 1e-9 <= x <= 1 - 0.5 / z + 1e-9 and 0.5 / z - 1e-9 <= y <= 1 - 0.5 / z + 1e-9, 'never more than the shot itself')
        for v, b in zip(shown, [v['at'] for v in shown[1:]] + [len(rects)]):
            for f in range(v['at'] + v['long'], b):
                x, y, z = rects[f]
                for n in v['on']: q = P[n]; self.assertGreaterEqual((q['left'][f] - x) * z + 0.5, -0.006, (f, n)); self.assertLessEqual((q['right'][f] - x) * z + 0.5, 1.006); self.assertGreaterEqual((q['top'][f] - y) * z + 0.5, 0.075); self.assertLessEqual((q['chin'][f] - y) * z + 0.5, 0.655)
                for n in set(P) - set(v['on']) - set(v['gone']): self.assertTrue(C.past(P[n]['parts'][f:f + 1], rects[f]), (f, n, 'no part of the other one'))

    def test_every_frame_keeps_the_rules(self):
        for style in C.STYLES:
            for spoken, who, t1, two in ((ONE, ['ANNA'], 10.4, False), (TWO, ['ANNA', 'BEN'], 8.0, True)):
                _, shown, rects = run(style, spoken, who, t1, two); self.assertTrue(shown, style); self.assertGreater(max(r[2] for r in rects), 1.03 if two and style == 'calm' else 1.09); self.check(rects, shot(len(rects), two), who, (), shown)

    def test_the_other_one_is_hidden_in_a_view_of_one_and_back_after_it(self):
        for style in ('lively', 'punchy'):
            _, shown, rects = run(style, TWO, ['ANNA', 'BEN'], 8.0, True); gone = C.away(shown, len(rects)); self.assertTrue(gone, style)
            for v in shown: self.assertEqual(sorted(v['on'] + v['gone']), ['ANNA', 'BEN'], (style, 'nobody is half in a picture'))
            self.assertEqual(gone, [(x, v['at'], b) for v, b in zip(shown, [v['at'] for v in shown[1:]] + [len(rects)]) for x in ('ANNA', 'BEN') if x not in v['on']], 'on its frames and no other')
            for x, a, b in gone: self.assertTrue(all(rects[f][2] > 1.5 for f in range(a, b))); self.assertTrue(b == len(rects) or rects[b][2] == 1.0 or any(v['at'] == b for v in shown))

    def test_one_who_stood_well_before_the_other_does_not_vanish(self):
        for over, hides in ((0.05, True), (0.46, False), (0.54, False)):
            _, shown, rects = run('lively', TWO, ['ANNA', 'BEN'], 8.0, True, over=over); P = shot(len(rects), True, over=over); hers = [v for v in shown if v['on'] == ['ANNA']]; self.check(rects, P, ['ANNA', 'BEN'], (), shown)
            wide = C.under(P, 'ANNA', 'BEN', hers[0]['at'] if hers else 40, (0.33, 0.45, 1.6)); self.assertEqual(wide <= C.COVERED, hides, wide)
            if hides: self.assertEqual(hers[0]['gone'], ['BEN'])
            for v, b in zip(shown, [v['at'] for v in shown[1:]] + [len(rects)]):
                for o in v['gone']: self.assertLessEqual(max(C.under(P, v['on'][0], o, f, rects[f]) for f in (v['at'], b - 1)), C.COVERED + 0.02)
        self.assertEqual(C.under(P, 'BEN', 'ANNA', 40, (0.6, 0.45, 1.6)), 0.0, 'the one behind covers nothing')

    def test_a_move_from_one_to_the_other_hides_nobody(self):
        for name in ('pan', 'pull back', 'zoom'):
            _, shown, _ = run(None, TWO, ['ANNA', 'BEN'], 8.0, True, wanted=[dict(name=name, t=4.5)]); self.assertTrue(shown); self.assertFalse(any(v['gone'] for v in shown), name)

    def test_a_picture_that_breaks_the_heads_rule_is_none(self):
        P = shot(48); H = P['ANNA']; ok = lambda x, y, z: C.holds(P, 'ANNA', (), 0, 48, (x, y, z)) is not None; z = 1.3; top, chin, left, right = H['top'].min(), H['chin'].max(), H['left'].min(), H['right'].max()
        self.assertTrue(ok(0.5, 0.46, z)); self.assertTrue(ok(0.5, top + 0.412 / z, z)); self.assertFalse(ok(0.5, top + 0.418 / z, z), 'the top'); self.assertTrue(ok(0.5, chin - 0.143 / z, z)); self.assertFalse(ok(0.5, chin - 0.147 / z + 0.0, z), 'the chin')
        self.assertTrue(ok(left + 0.485 / 1.7, 0.46, 1.7)); self.assertFalse(ok(left + 0.495 / 1.7, 0.46, 1.7), 'the left side'); self.assertFalse(ok(right - 0.495 / 1.7, 0.46, 1.7), 'the right side')

    def test_a_cut_is_on_the_frame_its_word_starts_on(self):
        for style in ('lively', 'punchy'):
            _, shown, rects = run(style, ONE, ['ANNA'], 10.4); on = {round(w['t0'] * FPS) for w in ONE['ANNA']}
            for v in shown: self.assertIn(v['at'], on); self.assertGreater(abs(rects[v['at']][2] - rects[v['at'] - 1][2]), 0.02 if not v['long'] else 0.0)

    def test_calm_on_both_keeps_both_whole(self):
        P = shot(8 * FPS, True)
        for n, k in (('ANNA', 0.06), ('BEN', -0.06)): P[n]['left'] = P[n]['left'] + k; P[n]['right'] = P[n]['right'] + k           # (room at the sides)
        shown, _ = C.views(P, C.plan('calm', 0.0, 8.0, TWO, ['ANNA', 'BEN']), 8 * FPS, FPS, 1, TWO, ['ANNA', 'BEN'], 'calm'); rects = C.track(shown, 8 * FPS, FPS, 1, 'calm'); self.assertEqual([v['on'] for v in shown], [['ANNA', 'BEN']]); self.assertGreater(rects[-1][2], 1.02)
        for q in P.values(): self.assertTrue(all((a - r_[0]) * r_[2] + 0.5 >= 0 and (b - r_[0]) * r_[2] + 0.5 <= 1 for a, b, r_ in zip(q['left'], q['right'], rects)))

    def test_a_hand_is_whole_in_or_out(self):
        for hand in ((0.02, 0.14, 0.66, 0.76), (0.80, 0.94, 0.70, 0.80), (0.05, 0.2, 0.88, 0.99)):
            _, shown, rects = run('lively', ONE, ['ANNA'], 10.4, hand=hand); box = np.tile(np.array(hand, float), (1, 1))
            cut = [f for f, r in enumerate(rects) if r[2] > 1.001 and 0.15 < C.share(box, *r)[0] < 0.85]; self.assertEqual(cut, [], hand)

    def test_a_hand_that_never_fits_leaves_the_view_out_but_not_a_move_asked_for(self):
        wide = (0.0, 1.0, 0.0, 1.0); _, shown, _ = run('lively', ONE, ['ANNA'], 10.4, hand=wide); self.assertEqual(shown, [])
        _, shown, _ = run(None, ONE, ['ANNA'], 10.4, hand=wide, wanted=[dict(name='quick zoom', t=2.0)]); self.assertEqual(len(shown), 1)

    def test_moves_begin_and_end_softly(self):
        _, shown, rects = run(None, ONE, ['ANNA'], 10.4, wanted=[dict(name='zoom', t=2.0), dict(name='pull back', t=6.0)]); z = np.log([r[2] for r in rects]); jump = np.abs(np.diff(z, 2)); cuts = {v['at'] for v in shown if not v['long']}
        self.assertLess(max(j for i, j in enumerate(jump) if not cuts & {i + 1, i + 2}), 0.004); self.assertGreater(z.max(), 0.15)

    def test_a_view_of_one_of_two_settles_and_a_shake_dies(self):
        _, shown, rects = run('lively', TWO, ['ANNA', 'BEN'], 8.0, True); a = shown[0]['at']; self.assertLess(rects[a][2], shown[0]['r'][2]); self.assertAlmostEqual(rects[a + FPS][2], shown[0]['r'][2], 3)
        _, _, rects = run(None, ONE, ['ANNA'], 10.4, wanted=[dict(name='shake', t=3.0)]); off = [abs(r[0] - 0.5) for r in rects]; self.assertGreater(max(off[72:77]), 3 * max(off[79:85]), 'it dies out'); self.assertGreater(max(off[72:80]), 0.001); self.assertLess(max(off[:72] + off[85:]), 1e-9)

    def test_a_hanging_hand_may_be_cut_but_not_one_that_gestures(self):
        hand = (0.0, 1.0, 0.3, 1.0); see = lambda falls, a, b: C.fit(shot(96, hand=hand, falls=falls), 'ANNA', (), a, b, 1.3)
        self.assertIsNone(see(None, 0, 96)); self.assertIsNotNone(see(0, 0, 96)); self.assertIsNone(see(48, 0, 96)); self.assertIsNotNone(see(48, 48, 96))

    def test_the_camera_does_not_stay_on_the_other_one_when_a_view_is_refused(self):
        """ANNA waves far out: no closer view holds her hand. Then both are seen, not BEN all the while"""
        cut = lambda t, to: dict(t=t, how='cut', s=0.0, to=to, closer=None, on=None); see = lambda **k: C.views(shot(8 * FPS, True, **k), [cut(1.0, 'BEN'), cut(4.0, 'ANNA')], 8 * FPS, FPS, 1, TWO, ['ANNA', 'BEN'], 'lively')[0]
        self.assertEqual([v['on'] for v in see()][:2], [['BEN'], ['ANNA']]); shown = see(hand=(0.88, 0.98, 0.3, 0.4), plays=(4 * FPS, 7 * FPS)); self.assertEqual([(v['at'], v['on']) for v in shown], [(FPS, ['BEN']), (4 * FPS, ['ANNA', 'BEN'])]); self.assertEqual(shown[1]['r'], C.FULL)

    def test_until_a_late_view_comes_both_are_seen(self):
        """ANNA begins to talk while she waves: the view of her comes on a later word, and until then BEN is not shown alone"""
        cut = lambda t, to: dict(t=t, how='cut', s=0.0, to=to, closer=None, on=None); words = lambda *ts: [dict(t0=t, t1=t + 0.2) for t in ts]
        see = lambda second: [(v['at'], v['on']) for v in C.views(shot(8 * FPS, True, hand=(0.88, 0.98, 0.3, 0.4), plays=(4 * FPS, round((second - 0.1) * FPS))), [cut(1.0, 'BEN'), cut(4.0, 'ANNA')], 8 * FPS, FPS, 1, {'ANNA': words(4.0, second, 6.5), 'BEN': words(1.0)}, ['ANNA', 'BEN'], 'lively')[0]]
        self.assertEqual(see(5.0)[:3], [(FPS, ['BEN']), (4 * FPS, ['ANNA', 'BEN']), (5 * FPS, ['ANNA'])])

    def test_what_a_hand_does(self):
        """a hand in a movement does not hang, nor does one in a gesture; the other one does"""
        got = C.doing([dict(hands={'L': 1}, on=2.0, off=3.0, down=0.5)], [dict(hands=['R'], frames=(25, 48))], range(1, 121), lambda f: (f - 1) / FPS); at = lambda k, i: [f + 1 for f in np.nonzero(got[k][i])[0]]
        self.assertEqual(at('plays', 0), []); self.assertEqual(at('plays', 1), list(range(25, 49))); self.assertEqual(at('falls', 1), [*range(1, 25), *range(49, 121)]); self.assertEqual(at('falls', 0), [*range(1, 49), *range(86, 121)])

    def test_a_hand_in_a_movement_stays_in_the_picture(self):
        hand = (0.02, 0.12, 0.3, 0.4); z = 1.3; P = shot(96, hand=hand); self.assertLess(C.share(np.array([hand]), 0.5, 0.46, z)[0], 0.12)
        self.assertIsNotNone(C.holds(P, 'ANNA', (), 0, 96, (0.5, 0.46, z)), 'a hand may be out of a closer view'); self.assertIsNone(C.holds(shot(96, hand=hand, plays=(20, 60)), 'ANNA', (), 0, 96, (0.5, 0.46, z)), 'but not while it waves')
        self.assertIsNotNone(C.holds(shot(96, hand=hand, plays=(20, 60)), 'ANNA', (), 60, 96, (0.5, 0.46, z)), 'after it, it may'); out = (-0.2, -0.05, 0.3, 0.4); self.assertIsNotNone(C.holds(shot(96, hand=out, plays=(20, 60)), 'ANNA', (), 0, 96, (0.5, 0.46, z)), 'nor is the view to blame when the shot does not show it')

    def test_a_view_that_would_cut_a_hand_as_it_settles_stands_still(self):
        n = 8 * FPS
        for hand in [(x, x + 0.08, y, y + 0.06) for x in (0.02, 0.05, 0.08) for y in (0.6, 0.7, 0.76)]:
            _, shown, rects = run('lively', TWO, ['ANNA', 'BEN'], 8.0, True, hand=hand); box = np.array([hand], float)
            for v, b in zip(shown, [v['at'] for v in shown[1:]] + [n]):
                if v['on'] == ['ANNA']: cut = [f for f in range(v['at'], b) if 0.12 < C.share(box, *rects[f])[0] < 0.88 and abs(C.share(box, *rects[f])[0] - C.share(box, *C.FULL)[0]) > 0.05]; self.assertLessEqual(len(cut), C.CUT * (b - v['at']) + 1, (hand, v))

    def test_the_judge_is_told_who_is_in_it_on_every_frame(self):
        _, shown, rects = run('punchy', TWO, ['ANNA', 'BEN'], 8.0, True); on = C.stretches(shown, len(rects), 1, ['ANNA', 'BEN'])
        self.assertEqual([f for v in on for f in range(v['first'], v['last'] + 1)], list(range(1, len(rects) + 1))); self.assertEqual(on[0]['on'], ['ANNA', 'BEN']); self.assertTrue(any(len(v['on']) == 1 for v in on))

    def test_the_same_scene_gives_the_same_camera(self):
        for style in C.STYLES: self.assertEqual(run(style, TWO, ['ANNA', 'BEN'], 8.0, True)[2], run(style, TWO, ['ANNA', 'BEN'], 8.0, True)[2])


@unittest.skipUnless(BLENDER, 'no Blender here')
class InBlender(unittest.TestCase):
    def test_a_movement_is_seen_there(self):
        """poses() knows the wave a figure play()s, by its hand and its frames"""
        with tempfile.TemporaryDirectory() as film:
            os.makedirs(os.path.join(film, 'previz', 'movements')); shutil.copyfile(os.path.join(HERE, '..', '..', 'movements', 'wave', 'wave.json'), os.path.join(film, 'previz', 'movements', 'wave.json'))
            with open(os.path.join(film, 'previz', 'film.json'), 'w') as fh: json.dump(dict(title='T', prefix='T', ratio='9:16', fps=FPS, cast=dict(ANNA=dict(height=1.7))), fh)
            script = os.path.join(film, 'S1.py')
            with open(script, 'w') as fh: fh.write("""import os, sys; sys.path.insert(0, os.environ['KIT']); from kit import *
setup('S1', 4.0); a = figure('ANNA'); stand(a, 0.0, loc=(0, 0), facing=270); close_up(a, 'medium', 0.0, 4.0, id='1'); play(a, 0.5, 'wave', side='R')
from kit.speech import poses; from kit.cameras import SHOTS; P = poses(SHOTS[0], ['ANNA'])['ANNA']; print('SEEN', [int(x.sum()) for x in P['plays'] + P['falls']], len(P['top']), sys.modules['kit.movements'].PLAYED['ANNA'][0]['frames'])""")
            r = subprocess.run([BLENDER, '-b', '--python-exit-code', '1', '--disable-autoexec', '-P', script, '--', '--film', film], env=dict(os.environ, KIT=HERE, PREVIZ_SLOT='1', PYTHONDONTWRITEBYTECODE='1'), stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=300)
        line = next((x for x in r.stdout.split('\n') if x.startswith('SEEN')), None); self.assertIsNotNone(line, (r.stdout + r.stderr)[-2000:]); L, R, fL, fR, n, a, b = map(int, re.findall(r'\d+', line)); self.assertEqual((L, R, fL, fR), (0, b - a + 1, n, n - (b - a + 1)))


if __name__ == '__main__':
    unittest.main()
