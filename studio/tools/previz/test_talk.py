"""Offline tests of the acting while talking, kit/talk.py's plain half: a line's words, pauses and stresses heard from its sound
or read from its text; the gestures (on a stressed word, one or two a line, never the same twice in a row, back to rest in
the pauses, chosen by the words or asked for by the script); one seed, one performance; no part of it twice; no jump; the
hands in reach and out of the body and the head on the mannequin and on the two test bakers' proportions
(fixtures/talking/: a big round head on short arms, a cube one); a cut and a tight shot take the hands away whole; and listening: nods and a lean when the other speaks, none of it
over its own words.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/previz/test_talk.py [-v]
No Blender: the same on the real meshes is tools/blender/talk_check.py's, with close_up()'s framing."""
import json, math, os, sys, unittest
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from kit import body, talk as K

TEXT = (('Who left flour all over my counter? Not again.', (0.6, 3.3)), ('I baked these at four in the morning, and somebody ate every single one.', (3.8, 7.4)),
        ("You know what? I don't even want to know who it was.", (8.4, 11.2)), ('Just bring me more butter.', (12.4, 13.9)))
END = 15.0


def baker(n):
    with open(os.path.join(HERE, 'fixtures', 'talking', n + '.json')) as fh: d = json.load(fh)
    return body.from_record(d['proportions'], d['height'], d['extents'], d['rigid'])


BODIES = {'mannequin': body.MANNEQUIN, 'cute': baker('cute'), 'blocky': baker('blocky')}


def lines(**more): return [dict(text=x, words=K.hear(x, t), **more) for x, t in TEXT]
def score(P=body.MANNEQUIN, seed=1, **k): return K.plan(P, k.pop('lines', None) or lines(), 0.0, END, seed=seed, **k)
def numbers(X): return [X[k] for k in ('lean', 'twist', 'sway', 'shift', 'dip', 'nod', 'turn', 'tilt')] + [v for s in 'LR' for p in X['hands'][s][:2] for v in p] + list(X['hands']['L'][2:] + X['hands']['R'][2:])


class Hearing(unittest.TestCase):
    def test_words_ends_and_pauses(self):
        T = K.tokens('[sighs] Well... (beat) no, I mean — YES!')
        self.assertEqual([(t['text'], t['end']) for t in T], [('Well', '.'), ('no', ','), ('I', ''), ('mean', ','), ('YES', '!')])
        self.assertEqual(T[0]['gap'], 0.8)

    def test_text_alone_fills_the_line_and_pauses_at_its_marks(self):
        for x, (a, b) in TEXT:
            W = K.hear(x, (a, b))
            self.assertAlmostEqual(W[0]['t0'], a, 6); self.assertAlmostEqual(W[-1]['t1'], b, 6)
            self.assertTrue(all(w['t1'] > w['t0'] and w['t0'] - 1e-6 <= w['at'] <= w['t1'] + 1e-6 for w in W))
            self.assertTrue(all(v['t0'] >= w['t1'] - 1e-6 for w, v in zip(W, W[1:])))
        P = K.phrases(K.hear(*TEXT[0])); self.assertEqual([p[-1]['text'] for p in P], ['counter', 'again'])

    def test_sound_puts_the_pause_and_the_stress_where_they_are_heard(self):
        rate = 8000; loud = {(0.1, 1.5): 0.2, (0.6, 0.7): 0.9, (2.2, 2.9): 0.3}          # two stretches, one loud syllable in the first
        x = [0.0] * int(3.2 * rate)
        for (a, b), v in loud.items():
            for i in range(int(a * rate), int(b * rate)): x[i] = v * math.sin(i * 0.7)
        db = K.level(x, rate); self.assertEqual([tuple(round(v, 1) for v in s) for s in K.voiced(db)], [(0.1, 1.5), (2.2, 2.9)])
        W = K.hear('We never had any flour. Not again.', (10.1, 12.9), dict(db=db, hop=0.01, start=10.0))
        self.assertEqual([w['text'] for w in W if w['end']], ['flour', 'again'])
        self.assertAlmostEqual(W[4]['t1'], 11.5, 1); self.assertAlmostEqual(W[5]['t0'], 12.2, 1)
        top = max(W, key=lambda w: w['s']); self.assertTrue(10.55 <= top['at'] <= 10.75, top)

    def test_a_breath_before_the_speech_is_not_heard(self):
        rate = 8000; x = [0.0] * (3 * rate)
        for a, b, v in ((0.2, 0.6, 0.9), (1.1, 1.6, 0.3), (1.9, 2.4, 0.3)):             # a loud breath, then two words
            for i in range(int(a * rate), int(b * rate)): x[i] = v * math.sin(i * 0.7)
        first = lambda **k: K.hear('Not again', (5.0, 6.3), dict(db=K.level(x, rate, **k), hop=0.01, start=3.9))[0]['t0']
        self.assertAlmostEqual(first(), 4.1, 1); self.assertAlmostEqual(first(span=(1.1, 2.4)), 5.0, 1)

    def test_stress(self):
        W = {w['text']: w['s'] for w in K.hear('I said NOT the butter', (0, 2))}
        self.assertEqual(max(W, key=W.get), 'NOT'); self.assertGreater(W['butter'], W['said']); self.assertLess(W['the'], K.ACCENT_LEAST)
        for x, t in TEXT:
            at = [w['at'] for w in K.accents(K.hear(x, t))]; self.assertTrue(at); self.assertTrue(all(b - a >= K.ACCENT_GAP for a, b in zip(at, at[1:])))

    def test_another_alphabet(self):
        W = K.hear('Кой остави брашно навсякъде? Не пак.', (0, 3)); self.assertEqual(len(W), 6); self.assertEqual(K.syllables('навсякъде'), 4); self.assertTrue(K.accents(W))


class Score(unittest.TestCase):
    def test_one_seed_one_performance(self):
        a, b, c = score(), score(), score(seed=2); T = [i * 0.13 for i in range(110)]
        self.assertEqual([numbers(K.frame(a, t)) for t in T], [numbers(K.frame(b, t)) for t in T])
        self.assertNotEqual([numbers(K.frame(a, t)) for t in T], [numbers(K.frame(c, t)) for t in T])

    def test_gestures_land_on_stresses_and_never_twice_in_a_row(self):
        for seed in range(30):
            S = score(seed=seed); G = S['gestures']; at = [w['at'] for l in S['lines'] for w in l['accents']]
            self.assertTrue(all(g['name'] != h['name'] for g, h in zip(G, G[1:])), [g['name'] for g in G])
            for g in G: self.assertTrue(any(abs(g['hit'] - a) < 1e-6 for a in at)); self.assertLess(g['on'], g['hit']); self.assertGreaterEqual(g['off'], g['hit'])
            for l in S['lines']:
                n = sum(l['words'][0]['t0'] <= g['hit'] <= l['words'][-1]['t1'] for g in G); self.assertTrue(1 <= n <= 2, (seed, l['text'], n))

    def test_words_choose_the_gesture(self):
        def share(text, name): return sum(g['name'] == name for s in range(200) for g in score(seed=s, lines=[dict(text=text, words=K.hear(text, (1, 2.5)))])['gestures']) / 200
        self.assertGreater(share('I love my MINE', 'chest'), 0.4); self.assertGreater(share('Look at YOU', 'point'), 0.4); self.assertLess(share('Look at YOU', 'chest'), 0.2)

    def test_the_script_asks(self):
        L = lines(); L[0]['gestures'] = {'counter': 'point'}; L[3]['gestures'] = {5: 'open'}; S = score(lines=L)
        self.assertEqual([(g['name'], g['word']) for g in S['gestures'] if g['hit'] < 3.4 or g['hit'] > 12], [('point', 'counter'), ('open', 'butter')])
        for bad in ({'counter': 'wave'}, {'spoon': 'point'}):
            L[0]['gestures'] = bad
            with self.assertRaises(ValueError): score(lines=L)

    def test_rest_in_the_pauses(self):
        for seed in range(8):
            S = score(seed=seed); self.assertLess(K.frame(S, 0.05)['w'], 0.01); self.assertLess(K.frame(S, 11.95)['w'], 0.05)

    def test_nods_on_the_stresses(self):
        S = score()
        for b in S['beats']:
            if b['kind'] == 'nod' and b['s'] > 0.5 and not any(abs(g['back'] - b['at']) < 0.6 or abs(g['on'] - b['at']) < 0.6 for g in S['glances']):
                self.assertGreater(K.frame(S, b['at'])['nod'], K.frame(S, b['at'] - 0.2)['nod'] + 1.0, b)

    def test_no_loop(self):
        S = score(); X = [numbers(K.frame(S, i / 8)) for i in range(int(END * 8))]; n = len(X[0])
        lo, hi = [min(x[k] for x in X) for k in range(n)], [max(x[k] for x in X) for k in range(n)]
        Y = [[(x[k] - lo[k]) / (hi[k] - lo[k] + 1e-9) for k in range(n)] for x in X]
        for i in range(len(Y) - 8):                                       # no second of it like another
            for j in range(i + 8, len(Y) - 8):
                self.assertGreater(sum(abs(a - b) for m in range(8) for a, b in zip(Y[i + m], Y[j + m])) / (8 * n), 0.02, (i / 8, j / 8))

    def test_still_with_no_idle_and_calmer_with_less_energy(self):
        move = lambda S: sum(abs(a - b) for i in range(200) for a, b in zip(numbers(K.frame(S, i / 24))[:8], numbers(K.frame(S, (i + 1) / 24))[:8]))
        self.assertLess(move(score(energy=0.5)), 0.75 * move(score(energy=1.0)))
        S = score(idle=0.0); self.assertLess(max(abs(v) for v in numbers(K.frame(S, 0.05))[:8] if v != -0.004), 0.05)


class Listening(unittest.TestCase):
    heard = lambda s, *L: [dict(words=K.hear(x, t)) for x, t in L]

    def test_a_listener_nods_in_the_others_pauses_and_rests_its_hands(self):
        for seed in range(12):
            S = K.plan(body.MANNEQUIN, [], 0.0, END, seed=seed, heard=self.heard(*TEXT)); self.assertFalse(S['gestures'] or S['phrases'])
            self.assertTrue(S['beats']); self.assertTrue(all(b['kind'] == 'nod' for b in S['beats']))
            self.assertLess(max(K.frame(S, i / 6)['w'] for i in range(80)), 1e-6)
            self.assertGreater(max(K.frame(S, i / 6)['lean'] for i in range(6, 20)), K.frame(S, 0.1)['lean'] + 0.8, 'it leans in')

    def test_it_does_not_react_while_it_speaks(self):
        mine = [dict(text=TEXT[0][0], words=K.hear(*TEXT[0]))]
        for seed in range(12):
            alone, both = (K.plan(body.MANNEQUIN, mine, 0.0, END, seed=seed, heard=h) for h in ((), self.heard((TEXT[1][0], (0.8, 3.2)), TEXT[2])))
            n = len(alone['beats']); self.assertEqual(alone['beats'], both['beats'][:n]); self.assertEqual(alone['gestures'], both['gestures'])
            self.assertTrue(all(b['at'] > TEXT[0][1][1] + 0.3 for b in both['beats'][n:]))

    def test_hands_go_round_who_stands_beside_it(self):
        P = dict(body.MANNEQUIN, others=[(0.35, -0.5, 0.25)])
        for g in K.GESTURES:
            tip, _, off = K.aim(P, 'L', g); self.assertLess(off, 0.004, g); self.assertGreaterEqual(math.hypot(tip[0] - 0.35, tip[1] + 0.5), 0.25, g)


class Body(unittest.TestCase):
    def test_every_gesture_in_reach_and_clear(self):
        for n, P in BODIES.items():
            for g in K.GESTURES:
                if not K.can(P, g): continue
                for s in 'LR':
                    tip, pole, off = K.aim(P, s, g); sh = body.shoulder(P, s)
                    self.assertLess(off, 0.004, (n, g)); self.assertLess(math.dist(tip, sh), 0.925 * P['arm'], (n, g, 'the elbow keeps a bend'))
                    if g != 'chest': self.assertLess(math.dist(K.aim(P, s, g, (0.0, 0.7, 0.0))[0], sh), 0.925 * P['arm'], (n, g, 'asked past its reach'))
        self.assertTrue(K.can(BODIES['mannequin'], 'chest')); self.assertFalse(K.can(BODIES['blocky'], 'chest'))

    def test_a_hand_put_into_the_head_or_a_leg_is_moved_out_of_it(self):
        for n, P in BODIES.items():
            (_, x1), (y0, _), lo, hi = K.head_box(P); sh = body.shoulder(P, 'L'); near = (0.0, y0 + 0.06, lo + 0.3 * (hi - lo))
            got = K.settle(P, 'L', near, (sh[0] + 0.5, sh[1], sh[2] - 0.5), most=1.5)[0]; mid = body.bones(P)['head'][0][1]
            self.assertGreater((got[0] / x1) ** 2 + ((got[1] - mid) / (y0 - mid)) ** 2 + ((got[2] - (lo + hi) / 2) / ((hi - lo) / 2)) ** 2, 1.0, (n, 'head', got))       # (out of the ball in the head's box)
            leg = (P['hip_x'], P['hip_y'] - 0.02, P['hip_h'] * 0.75); got = K.settle(P, 'L', leg, (sh[0] + 0.5, sh[1] + 0.3, sh[2] - 0.5), most=1.5)[0]
            e = (P.get('extents') or {}).get('thigh.L'); wide, front = (e['left'], e['front']) if e else (P['thigh_r'],) * 2
            self.assertTrue(got[0] > P['hip_x'] + wide or got[1] < P['hip_y'] - front, (n, 'leg', got))

    def test_an_arm_at_rest_still_hangs(self):
        """in a body wider than its arms hang (a raw model's egg), the arm lies against it: it does not stick out like a T"""
        for n, P in BODIES.items():
            for wide in (0.0, 0.1, 0.2):
                Q = P if not wide else dict(P, half_width=P['half_width'] + wide, extents={k: dict(e, left=e['left'] + wide * (k in ('spine', 'hips')), right=e['right'] + wide * (k in ('spine', 'hips'))) for k, e in P['extents'].items()} if P.get('extents') else None)
                rest = {s: (body.hand(Q, 'side', x, body.HANDS['side'](x)[0]), body.elbow(Q, 'side', x, body.HANDS['side'](x)[1])) for s, x in (('L', 1), ('R', -1))}
                for s, (tip, pole) in K.at_rest(Q, rest)[0].items():
                    turn = lambda p, q, o=body.shoulder(Q, s): math.degrees(math.acos(sum((u - w) * (v - w) for u, v, w in zip(p, q, o)) / math.dist(p, o) / math.dist(q, o)))
                    self.assertAlmostEqual(turn(tip, pole), turn(*rest[s]), delta=15, msg='the elbow\'s pole swings with the hand, or the arm rolls %s' % ((n, wide),))
                    sh = body.shoulder(Q, s); a, b = ([v - u for u, v in zip(sh, p)] for p in (rest[s][0], tip)); cos = sum(u * v for u, v in zip(a, b)) / math.hypot(*a) / math.hypot(*b)
                    self.assertLess(math.degrees(math.acos(min(1.0, cos))), 45, (n, wide)); self.assertLess(tip[2], sh[2] - 0.6 * math.dist(tip, sh), (n, wide))

    def test_the_framing_rule_measures_a_head_all_round(self):
        """turned, tilted or both, no part of the head is farther to a side or higher than the points it is measured by"""
        for n, P in BODIES.items():
            x, y, lo, hi = K.head_box(P); mx, my = (x[0] + x[1]) / 2, body.bones(P)['head'][0][1]; at = K._head_points(P); cube = P.get('rigid'); self.assertEqual(bool(cube), n == 'blocky')
            real = [(a, b, c) for a in x for b in y for c in (lo, hi)] if cube else [(mx + (x[1] - mx) * math.cos(a), my + (y[1] - my if math.sin(a) > 0 else my - y[0]) * math.sin(a), lo + (hi - lo) * h) for a in (i * math.tau / 40 for i in range(40)) for h in (0.3, 0.5, 0.7)]
            for yaw in (-40, 0, 25, 40):
                for tilt in (-10, 0, 10):
                    c, s, ct, st = (f(math.radians(v)) for v in (yaw, tilt) for f in (math.cos, math.sin)); across = lambda p: ((p[0] - mx) * c - (p[1] - my) * s) * ct + (p[2] - lo) * st
                    for sign in (-1, 1): self.assertGreaterEqual(max(sign * across(p) for w, p in at if w == 'side'), max(sign * across(p) for p in real) - 0.02 * (x[1] - x[0]), (n, yaw, tilt, sign))

    def test_a_long_head_is_measured_nose_to_nape(self):
        """one with a snout: wider the farther round it looks, and no part of it is past what it is measured by; no other head is one"""
        P = BODIES['cute']; E = P['extents']; x, y, lo, hi = K.head_box(P); long = dict(P, extents=dict(E, head=dict(E['head'], front=1.5 * (hi - lo), back=0.8 * (hi - lo))))
        self.assertEqual({n: K.long_head(p) for n, p in dict(BODIES, long=long).items()}, {'mannequin': False, 'cute': False, 'blocky': False, 'long': True})
        x, y, lo, hi = K.head_box(long); mx, my = (x[0] + x[1]) / 2, body.bones(P)['head'][0][1]; h = (x[1] - x[0]) / 2; at = K._head_points(long)
        self.assertAlmostEqual(K.snout(long, 0)[0], h); self.assertGreater(K.snout(long, 40)[0], K.snout(long, 20)[0]); self.assertGreater(K.snout(long, 30)[0], K.snout(long, 30)[1])
        for a in (0, 20, 40):
            c, s = math.cos(math.radians(a)), math.sin(math.radians(a)); corner = 0.8 * h * c + 0.8 * (my - y[0]) * s; reach = max((p[0] - mx) * c - (p[1] - my) * s for w, p in at if w == 'side')
            self.assertGreater(reach, corner, a); self.assertLessEqual(reach, K.snout(long, a)[0] + 1e-6, a); self.assertGreater(reach, 0.97 * K.snout(long, a)[0], a)
        self.assertEqual([K._across([dict(long=v) for v in q]) for q in ((False, False), (True, False), (False, True))], [0.98] * 3, 'beside a long head an ordinary one keeps its place'); self.assertGreater(K.chin(long), lo); self.assertEqual(K.chin(P), K.head_box(P)[2]); self.assertGreater(K._head_half(long), h)

    def test_hair_that_hangs_beside_is_no_head(self):
        P = BODIES['cute']; E = P['extents']; tails = dict(P, extents=dict(E, head=dict(E['head'], left=2 * E['head']['left'], right=2 * E['head']['right'])))
        self.assertAlmostEqual(K.head_box(tails)[0][1] - K.head_box(tails)[0][0], 2 * (K.head_box(P)[0][1] - K.head_box(P)[0][0]))      # a wide head is one, with nothing below its chin
        tails['extents']['head']['past_head'] = P['head_len']; x, _, lo, hi = K.head_box(tails); self.assertAlmostEqual(x[1] - x[0], K.HAIR * (hi - lo))

    def test_the_whole_way_is_clear_and_smooth(self):
        for n, P in BODIES.items():
            torso, _, head = K.regions(P); r = 0.6 * K.thick(P, 'hand')
            for seed in range(4):
                S = score(P, seed); X = [K.frame(S, i / 24) for i in range(int(END * 24))]
                for s in 'LR':
                    p = [x['hands'][s][0] for x in X]
                    self.assertLess(max(math.dist(a, [2 * v - u for u, v in zip(c, b)]) for c, b, a in zip(p, p[1:], p[2:])), 0.1 * P['arm'], (n, seed))
                    for i, x in enumerate(X):
                        el, wr = K.arm(P, s, *x['hands'][s][:2], x['hands'][s][3])
                        for q in (p[i], wr):
                            self.assertEqual(K.push(head, q, r), (0.0, 0.0, 0.0), (n, seed, i / 24))
                            if x['w'] > 0.5 or q == p[i]: self.assertLess(math.hypot(*K.push(torso, q, r, True)[:2]), 0.03, (n, seed, i / 24))

    def test_no_hand_jumps_round_the_one_beside_it(self):
        """the way out of the body and of the one beside it can change sides from a moment to the next: the hand goes over in a few frames"""
        for n, P in BODIES.items():
            Q = dict(P, others=[(-0.52, -0.62, 0.46)]); tight = lambda side, t, tip: 0.36
            for seed in range(10):
                S = score(Q, seed, inside=tight if seed % 2 else None); p = {s: [K.frame(S, i / 24)['hands'][s][0] for i in range(int(END * 24))] for s in 'LR'}
                self.assertLess(max(math.dist(a, [2 * v - u for u, v in zip(c, b)]) for q in p.values() for c, b, a in zip(q, q[1:], q[2:])), 0.055, (n, seed))

    def test_never_picks_what_short_arms_do_not_make(self):
        self.assertFalse([g for s in range(20) for g in score(BODIES['blocky'], s)['gestures'] if g['name'] == 'chest'])

    def test_a_shot_that_cannot_hold_the_hands(self):
        up = 0
        for seed in range(12):                                            # the cut falls while a gesture is held: its hand is down when the next shot starts
            first = next(g for g in score(seed=seed, inside=lambda side, t, tip: abs(tip[0]))['gestures'] if g['hands']); cut = first['hit'] + 0.3
            S = score(seed=seed, inside=lambda side, t, tip: -1.0 if t >= cut else abs(tip[0]), cuts=[cut]); G = S['gestures']
            self.assertTrue(all(not g['hands'] for g in G if g['hit'] >= cut)); self.assertTrue(any(g['hands'] for g in G if g['hit'] < cut))
            for s in first['hands']:
                before, after = (math.dist(K.frame(S, t)['hands'][s][0], S['rest'][s][0]) for t in (cut - 1 / 24, cut)); up += before > 0.12; self.assertLess(after, 0.05, (seed, s))
        self.assertGreater(up, 8, 'the hands were up right before the cut')

    def test_a_hand_rests_elsewhere_while_a_shot_is_on(self):
        P = body.MANNEQUIN; rest = {s: (body.hand(P, 'side', x, body.HANDS['side'](x)[0]), body.elbow(P, 'side', x, body.HANDS['side'](x)[1])) for s, x in (('L', 1), ('R', -1))}
        there = K.swung(P, 'L', K.at_rest(P, rest)[0]['L'][0], 0, 30); S = K.plan(P, [], 0.0, 9.0, rests={'L': [(3.0, 6.0, there, rest['L'][1])]}, heard=[dict(words=K.hear(*TEXT[0]))])
        for t in (2.95, 3.0, 5.95, 6.0): self.assertEqual(math.dist(K.frame(S, t)['hands']['L'][0], there) < 0.05, 3.0 <= t < 6.0, t)


if __name__ == '__main__':
    unittest.main()
