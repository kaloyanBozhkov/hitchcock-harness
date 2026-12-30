"""Acting while talking, and its shots (#19, story R6): a standing or seated figure plays its lines to the lens, or two play
theirs to each other.

    close_up('BAKER', 'medium close-up', 0.0, 4.0, id='1')     the 9:16 shot (cameras.shot()): the lens, the place, the focus
    two_shot('BAKER', 'GUEST', 4.0, 7.0, id='2')               both in one upright frame
    talk('BAKER', lines); talk('GUEST', lines)                 each its own lines, after the shots; while one speaks the other listens

talk() has three steps, the first two plain Python (tools/previz/test_talk.py runs them outside Blender):
  1. hear(): when each word of a line is spoken and how strongly. A recorded line (audio/lines.json, found as
     tools/blender/dialogue.py finds it) is heard between its speech_start and speech_end: its pauses, its loud syllables. A line without a recording is timed from its text over its t.
  2. plan(): the score. Accents (the stressed words, ACCENT_GAP apart), phrases (the words between two pauses), and one or
     two gestures a line (one more for every LONG seconds past six), each landing on an accent and chosen by the line's words (MEANS), never the same twice in a row, held while
     its phrase lasts and back to rest in the pause. frame(score, t) is the whole pose at t: a sum of eased moves and slow
     drifts whose periods never meet, so nothing in it repeats.
  3. the keys: every frame of the span, on the spine, neck, head, hips and the hands' targets, poles and turns.
The previz and the beauty pass key alike: only the proportions, the extents and the line files are read, never a mesh.

Where a hand goes is given in arms from its shoulder (GESTURES), so it fits short arms; settle() then moves it, its forearm
and its elbow out of the torso and the head (regions(): the extents' sizes), so it fits big heads."""
import json, math, os, random, re, sys, unicodedata
from . import body

# ---------------------------------------------------------------- the numbers
ACCENT_GAP = 0.42             # s between two accents at least
ACCENT_LEAST = 0.45           # a word this strong or more can take an accent
PAUSE = 0.16                  # s of silence that parts two phrases
REST_PAUSE = 0.45             # s of silence the hands go back to rest in
PREP, BACK = 0.48, 0.66       # s a hand takes to its gesture, and back to rest
HOLD = (0.55, 2.0)            # s a gesture is held: at least, at most
LONG = 3.0                    # a line past 6 s gets one more gesture for every LONG s
CHEAT = (26, 30)              # deg: the farthest off the lens a figure looks at the one it talks to, alone in the shot and with others
ASIDE = 14                    # deg: with others in the shot, one with a long head: farther round, its snout would take the width of the picture
GLANCE = (17.0, 6.0)          # deg: how far aside, and up or down, a glance in a pause goes
STEADY = 0.6                  # the head's share of the torso's sway it takes back, so the face stays on the lens
NECK = 0.4                    # the neck's share of the head's turn (look_at's)
MAX_YAW, MAX_PITCH = 60, 35   # deg: the farthest the head turns to a lens
SNUG = 1.25                   # how much of the arm's thickness a hanging arm keeps off the body
SMOOTH, SETTLED = 0.2, 24     # s to each side a hand's way round the body is smoothed over; how many times a second it is asked for
BESIDE = 0.96                 # of how far the one beside it reaches, its hanging hands with it: how near a gesture comes to it (at 0.9 a forearm passed its upper arm by 1 cm)
NEAR_EDGE = 0.02              # of the frame's width: how far short of the other's body the one in front keeps its hand (its cuff and forearm are wider than its hand)
HAIR = 1.0                    # a head is at most this wide for its height; what goes past that where hair hangs below the chin is hair (two long tails: 1.34)
CORNER = 4                    # how square a long head is seen from above (2 an ellipse)
SWING = 39                    # deg: the farthest a resting arm is swung out to lie against a wide body, not in it
WRIST = 30                    # deg: the hand bent back this far before the arm is solved, at a gesture's wrist 1
IN_REACH = 0.92               # a gesture's fingertip within this much of the arm: the elbow keeps a bend
IDLE = 0.3                    # the style's idle_amount when the film has no style (tools/blender/style.py's default)
# (out, forward, up) of the fingertip and of the elbow's pole from the shoulder, in arms; the hand's turn about itself (palm: deg,
# + the palm in and down, - up) and how far its wrist bends back (wrist: 0 the solver's own, 1 the fingers up); what the body does with it: lean (+ forward), turn (toward the hand), tilt, nod (deg)
GESTURES = {
    'open':  dict(tip=(0.26, 0.52, -0.18), pole=(0.8, 0.3, -0.9), palm=-60, wrist=0.6, lean=2.0, turn=2.0, tilt=1.0, nod=0.0),
    'up':    dict(tip=(0.16, 0.50, 0.08), pole=(0.8, 0.1, -1.0), palm=-5, wrist=1.0, lean=0.5, turn=3.5, tilt=2.0, nod=-1.5),
    'point': dict(tip=(0.02, 0.88, -0.10), pole=(0.8, 0.2, -0.9), palm=25, wrist=0.0, lean=3.0, turn=-3.0, tilt=0.0, nod=1.5),
    'chest': dict(tip=None, pole=(0.5, 0.25, -1.0), palm=0, wrist=0.0, lean=-1.0, turn=-1.5, tilt=3.5, nod=1.5),
    'shrug': dict(tip=(0.44, 0.44, 0.02), pole=(1.0, -0.1, -0.7), palm=-50, wrist=0.9, lean=-2.5, turn=0.0, tilt=6.0, nod=-1.0)}
FOLD = dict(tip=(-0.30, 0.60, -0.55), pole=(0.4, 0.3, -1.0), palm=0, wrist=0.0)      # no gesture: a hand resting on its own front, beside another
BOTH = ('open', 'shrug')      # the gestures of two hands (an 'open' is one hand's about one time in three)
# the words that ask for a gesture (English; a line in another language gets the seed's choice)
MEANS = {'chest': 'i me my mine myself heart love feel sorry please promise swear honest honestly',
         'point': 'you your yours yourself this that these those there here look see',
         'shrug': 'who why what how whatever maybe perhaps guess know idea anyway somebody someone nobody',
         'open': 'all every everything everyone everybody we us our whole big so really welcome world nothing',
         'up': 'one first never no not must only wait stop listen hey hello hi again now again always just'}
MEANS = {g: frozenset(w.split()) for g, w in MEANS.items()}
NO = frozenset("no not never nothing nobody don't doesn't didn't won't can't cannot isn't wasn't aren't".split())
WEAK = frozenset(("a an the and or but nor of to in on at by for from with as is are was were be been am do does did have has had i you he she it we "
                  "they me him her us them my your his its our their this that there so if then than over into up out just will would can could "
                  "should i'm it's i've i'll you're we're they're he's she's that's there's").split())
VOWELS = 'aeiouyаеиоуъюяыэёіїєαεηιουω'


def _add(a, b): return tuple(x + y for x, y in zip(a, b))
def _sub(a, b): return tuple(x - y for x, y in zip(a, b))
def _mul(a, k): return tuple(x * k for x in a)
def _dot(a, b): return sum(x * y for x, y in zip(a, b))
def _len(a): return math.sqrt(_dot(a, a))
def _unit(a): n = _len(a); return _mul(a, 1 / n) if n > 1e-9 else (0.0, 0.0, 0.0)
def _mix(a, b, u): return tuple(x + (y - x) * u for x, y in zip(a, b))
def _clip(v, lo, hi): return max(lo, min(hi, v))
def ease(u): u = _clip(u, 0.0, 1.0); return u * u * u * (10 + u * (6 * u - 15))          # a move at rest at both its ends
def hump(t, at, half): u = (t - at) / half; return 0.5 + 0.5 * math.cos(math.pi * u) if abs(u) < 1 else 0.0


# ---------------------------------------------------------------- 1. hearing a line
def tokens(text):
    """a line's words as spoken: [{text, gap: the silence its punctuation asks for (s), end: '' | ',' | '.' | '?' | '!'}],
    [directions] left out, a written (beat) a pause after the word before it"""
    out = []
    for w in re.sub(r'\(beat\)', ' \x00 ', re.sub(r'\[[^\]]*\]', ' ', text or ''), flags=re.I).replace('…', '...').split():
        if w == '\x00':
            if out: out[-1]['gap'] = 0.8
            continue
        tail = re.search(r'[^\w\'’]*$', w).group(); core = w.strip('.,;:!?…"“”()—–-*_')
        end = '?' if '?' in tail else '!' if '!' in tail else '.' if '.' in tail else ',' if re.search('[,;:—–-]', tail) else ''
        if not re.search(r'\w', core):                       # a dash on its own
            if out and not out[-1]['end']: out[-1].update(end=',', gap=0.18)
            continue
        out.append(dict(text=core, end=end, gap={'': 0.0, ',': 0.18}.get(end, 0.38)))
    return out


def syllables(w):
    s = ''.join(c for c in unicodedata.normalize('NFD', w.lower()) if not unicodedata.combining(c))
    if any(c.isdigit() for c in s): return 1.5 * sum(c.isdigit() for c in s)
    n = len(re.findall('[%s]+' % VOWELS, s))
    if n > 1 and s.endswith('e') and s[-2:] not in ('le', 'ee'): n -= 1
    return max(1, n) if n or len(s) < 6 else len(s) / 3.0


def timed(toks, segs):
    """each word's (t0, t1): the words laid over the voiced stretches segs [(t0, t1), ...] by their syllables, each silence
    between two stretches put at the gap between two words that fits best, one with punctuation first"""
    w = [0.35 + syllables(k['text']) for k in toks]; n = len(w); m = min(len(segs), n)
    if len(segs) > m: segs = list(segs[:m - 1]) + [(segs[m - 1][0], segs[-1][1])]
    cum = [0.0]
    for x in w: cum.append(cum[-1] + x)
    rate = sum(b - a for a, b in segs) / cum[-1]
    best = {(0, 0): (0.0, None)}                             # (words said, stretches used) -> (cost, the words said before)
    for k, (a, b) in enumerate(segs):
        for i in range(k + 1, n - (m - k - 1) + 1):
            if k == m - 1 and i < n: continue
            opts = [(best[(j, k)][0] + abs((b - a) - rate * (cum[i] - cum[j])) + (0.0 if i == n or toks[i - 1]['gap'] else 0.3), j)
                    for j in range(k, i) if (j, k) in best]
            if opts: best[(i, k + 1)] = min(opts)
    cuts = [n]
    for k in range(m, 0, -1): cuts.append(best[(cuts[-1], k)][1])
    cuts.reverse(); out = []
    for (a, b), i, j in zip(segs, cuts, cuts[1:]):
        r = (b - a) / (cum[j] - cum[i]); out += [(a + (cum[x] - cum[i]) * r, a + (cum[x + 1] - cum[i]) * r) for x in range(i, j)]
    return out


def level(samples, rate, hop=0.01, span=(0.0, None)):
    """a sound's loudness (dB under its loudest, one value every hop s, smoothed over 50 ms): what its syllables stand out in.
    span: where its speech is (s): a breath or a knock before or after it is not heard"""
    import numpy as np
    x = np.array(samples, np.float64); x[:int(max(0.0, span[0] - 0.03) * rate)] = 0.0
    if span[1]: x[int((span[1] + 0.05) * rate):] = 0.0
    n = max(1, int(rate * hop)); x = x[:len(x) // n * n].reshape(-1, n)
    p = np.convolve((x * x).mean(1), np.hanning(7)[1:-1] / np.hanning(7).sum(), 'same')
    return 10 * np.log10(np.maximum(p, 1e-12) / max(1e-12, p.max()))


def voiced(db, hop=0.01, floor=-32.0):
    """the stretches of a sound with speech in them [(t0, t1), ...] (s): louder than floor dB, silences under PAUSE bridged"""
    out = []
    for i in (i for i, v in enumerate(db) if v > floor):
        if out and i * hop - out[-1][1] < PAUSE: out[-1][1] = (i + 1) * hop
        else: out.append([i * hop, (i + 1) * hop])
    return [tuple(s) for s in out if s[1] - s[0] > 0.05]


def hear(text, t, sound=None):
    """a line's words on the scene's clock: [{text, end, t0, t1, at: its loudest moment, s: how strongly it is said, 0 to 1}].
    t: the line's (t0, t1). sound: {db: level(), hop, start: where the file's first sample lies on the clock}"""
    toks = tokens(text)
    if not toks: return []
    db = sound and sound['db']; hop = sound['hop'] if sound else 0.01; at0 = sound['start'] if sound else 0.0
    segs = [(at0 + a, at0 + b) for a, b in voiced(db, hop)] if sound else []
    if not segs:                                         # no sound: the punctuation's silences, all of it scaled to t
        w = [0.35 + syllables(k['text']) for k in toks]; gaps = [k['gap'] for k in toks[:-1]] + [0.0]
        r = (t[1] - t[0]) / (0.17 * sum(w) + sum(gaps)); x = t[0]; segs = [[x, x]]
        for w_, g in zip(w, gaps):
            segs[-1][1] = x = x + 0.17 * w_ * r
            if g * r >= PAUSE: x += g * r; segs.append([x, x])
        segs = [[t[0] + (v - t[0]) * (t[1] - t[0]) / (x - t[0]) for v in g] for g in segs]
    times = timed(toks, segs)
    loud = [None] * len(toks); mean = 0.0
    if sound:
        for i, (a, b) in enumerate(times):
            lo = _clip(int((a - at0) / hop), 0, len(db) - 1); hi = _clip(int((b - at0) / hop) + 1, lo + 1, len(db))
            j = max(range(lo, hi), key=lambda x: db[x]); loud[i] = (at0 + j * hop, float(db[j]))
        mean = sum(v for _, v in loud) / len(loud)
    out = []; caps = lambda w: len(w) > 1 and w.isupper()
    shout = sum(caps(k['text']) for k in toks) > len(toks) / 2                         # a line all in capitals stresses none
    for i, (k, (a, b)) in enumerate(zip(toks, times)):
        low = k['text'].lower().replace('’', "'"); weak = low in WEAK
        last = next((j for j in range(i, len(toks)) if toks[j]['end']), len(toks) - 1)
        tail = all(toks[j]['text'].lower() in WEAK for j in range(i + 1, last + 1))   # the phrase's last word with meaning carries it
        s = (0.15 if weak else 0.5) + (0.45 if caps(k['text']) and not shout else 0) + (0.2 if tail and not weak else 0) + (0.1 if toks[last]['end'] == '!' else 0)
        s += 0.08 if low in NO else 0
        if loud[i]: s += 0.25 * _clip((loud[i][1] - mean) / 6, -1, 1)
        out.append(dict(text=k['text'], end=k['end'], t0=a, t1=b, at=loud[i][0] if loud[i] else a + 0.35 * min(b - a, 0.5), s=_clip(s, 0.0, 1.0)))
    return out


def accents(words):
    """the stressed words, strongest first until none is ACCENT_GAP from those taken, in the order they are said"""
    got = []
    for w in sorted((w for w in words if w['s'] >= ACCENT_LEAST), key=lambda w: (-w['s'], w['at'])):
        if all(abs(w['at'] - g['at']) >= ACCENT_GAP for g in got): got.append(w)
    return sorted(got, key=lambda w: w['at'])


def phrases(words):
    """the words in the stretches they are said in: a new one after a silence of PAUSE or more"""
    out = []
    for w in words:
        if out and w['t0'] - out[-1][-1]['t1'] < PAUSE: out[-1].append(w)
        else: out.append([w])
    return out


# ---------------------------------------------------------------- the arm and what it must stay out of (body coords)
def regions(P):
    """(torso, legs, head): each dict(c, half, back, n): a rounded box round c (its half sizes; back: its y half behind c; n: how
    square, 2 an ellipsoid; chest: from this height to the neck's its front gets shallower, to this much of it, and an
    egg's sides narrower, to the shoulders) from the figure's extents, else from its grey parts"""
    B = body.bones(P); E = P.get('extents'); n = 6 if P.get('rigid') else 2.4
    hip, neck = B['hips'][0], B['spine'][1]; cy = (hip[1] + neck[1]) / 2; mid = (hip[2] + neck[2]) / 2
    ey = {k: max(E['spine'][k], E['hips'][k]) for k in ('front', 'back', 'left', 'right')} if E else \
        dict(front=body.BODY['chest'][1], back=body.BODY['chest'][1], left=body.BODY['chest'][0], right=body.BODY['chest'][0])
    wide, deep = max(ey['left'], ey['right']), ey['front']
    if E: wide, deep = max(wide, P['half_width']), max(deep, 0.9 * P['half_depth'])     # (a chibi's belly may be no bone's most)
    torso = dict(chest=(hip[2] + (0.65 if wide < abs(B['uarm.L'][0][0]) else 0.4) * (neck[2] - hip[2]), neck[2], 1.0 if P.get('rigid') else 0.72, min(1.0, abs(B['uarm.L'][0][0]) / wide)), c=(0.0, cy, mid), half=(wide, deep, (neck[2] - hip[2]) / 2 * 1.25), back=ey['back'], n=n)
    x, y, lo, hi = head_box(P)
    head = dict(c=((x[0] + x[1]) / 2, B['head'][0][1], (lo + hi) / 2), half=((x[1] - x[0]) / 2, B['head'][0][1] - y[0], (hi - lo) / 2), back=y[1] - B['head'][0][1], n=n)
    side = P['hip_x'] + E['thigh.L']['left'] if E and E['thigh.L']['vertices'] else max(P['hip_x'] + P['thigh_r'], body.BODY['pelvis'][0] * P['wk'])
    f, b = (E['thigh.L'][k] for k in ('front', 'back')) if E and E['thigh.L']['vertices'] else (P['thigh_r'],) * 2
    legs = dict(c=(0.0, P['hip_y'], P['hip_h'] * 0.6), half=(side, f, P['hip_h'] * 0.6), back=b, n=n)       # the thighs, and a skirt over them
    return torso, legs, head


def head_box(P):
    """the head's box in the rest pose: ((x lo, x hi), (y front, y back), its chin's z, its top's z). Long hair hanging below
    the head's joint is no chin: at most 0.15 of the head counts, and of its sides no more than a head is wide, HAIR of its height"""
    h, t = body.bones(P)['head'][:2]; e = (P.get('extents') or {}).get('head'); L = P['head_len']
    if not e or not e['vertices']:
        r = 0.09 * L / 0.23; return (h[0] - r, h[0] + r), (h[1] - 1.25 * r, h[1] + 1.15 * r), h[2] - 0.02 * L / 0.23, max(P['head_top'], t[2])
    lo, hi = h[2] - min(e['past_head'], 0.15 * L), t[2] + e['past_tail']; most = HAIR / 2 * (hi - lo) if e['past_head'] > 0.15 * L else math.inf
    return (h[0] - min(e['right'], most), h[0] + min(e['left'], most)), (h[1] - e['front'], h[1] + e['back']), lo, hi


def long_head(P):
    """whether the head has a snout or a beak: deeper, nose to nape, than it is high by half (a round one, a cube and a person's: 1.0 to 1.2)"""
    _, y, lo, hi = head_box(P); return y[1] - y[0] > 1.5 * (hi - lo)


def chin(P):
    """how high the chin is (body units): the head's lowest, or under a snout, for a long head's throat goes down behind it"""
    _, _, lo, hi = head_box(P); return lo + 0.3 * (hi - lo) if long_head(P) else lo


def snout(P, a):
    """how far a long head turned a deg off the lens goes from its joint to the side it looks to, and to the other. From above it is a
    box with round corners"""
    x, y = head_box(P)[:2]; my = body.bones(P)['head'][0][1]; h, a, q = (x[1] - x[0]) / 2, math.radians(a), CORNER / (CORNER - 1)
    return tuple(((h * abs(math.cos(a))) ** q + (d * abs(math.sin(a))) ** q) ** (1 / q) for d in (my - y[0], y[1] - my))


def thick(P, bone):
    """a hand's or a forearm's radius: the middle of its two half widths across (body units)"""
    e = (P.get('extents') or {}).get(bone + '.L')
    return (max(e['left'], e['right']) + max(e['front'], e['back'])) / 2 if e and e['vertices'] else {'hand': 0.035}.get(bone, body.BODY['farm'])


def push(R, p, r, flat=False):
    """how far to move p so a ball of radius r round it is out of region R: away from its middle (flat: along the floor only,
    outward beside it, forward before it). (0, 0, 0) when it is out already"""
    d = _sub(p, R['c']); z0, z1, kf, ks = R.get('chest', (0.0, 1.0, 1.0, 1.0)); n = R['n']; u = ease((p[2] - z0) / (z1 - z0))
    h = (R['half'][0] * (1 - (1 - ks) * u) + r, (R['half'][1] * (1 - (1 - kf) * u) if d[1] < 0 else R['back']) + r, R['half'][2] + r)
    v = [abs(x / k) ** n for x, k in zip(d, h)]
    if flat:
        room = 1 - abs(d[2] / h[2]) ** 4
        if room <= 0 or v[0] + v[1] >= room or v[0] + v[1] < 1e-9: return 0.0, 0.0, 0.0
        if v[0] > v[1]: return math.copysign(h[0] * (room - v[1]) ** (1 / n), d[0]) - d[0], 0.0, 0.0     # beside it: outward
        return tuple(x * ((room / (v[0] + v[1])) ** (1 / n) - 1) * k for x, k in zip(d, (0.35, 1.4, 0.0)))  # before it: forward, not out of the frame
    return (0.0, 0.0, 0.0) if sum(v) >= 1 or sum(v) < 1e-9 else _mul(d, sum(v) ** (-1 / n) - 1)


def arm(P, side, tip, pole, wrist=0.0):
    """(elbow, wrist) of the arm as Blender's solver bends it (figures.figure(): one chain of the three bones, the elbow toward
    its pole, the wrist a share of what the elbow does, more with the hand bent back before it is solved, WRIST deg at wrist 1;
    fitted to the solver on the test bodies: within 6 % of the arm)"""
    B = body.bones(P); a, b, c = (_len(_sub(B[k + side][1], B[k + side][0])) for k in ('uarm.', 'farm.', 'hand.'))
    sh = B['uarm.' + side][0]; d = _sub(tip, sh); D = _len(d)
    def bent(e):
        w = max(0.0, (0.54 + 0.30 * wrist) * e - 0.232 + 0.595 * wrist); return (a, 0.0), (a + b * math.cos(e), -b * math.sin(e)), (a + b * math.cos(e) + c * math.cos(e + w), -b * math.sin(e) - c * math.sin(e + w))
    lo, hi = 0.0, 2.6
    for _ in range(24):
        m = (lo + hi) / 2
        if math.hypot(*bent(m)[2]) > D: lo = m
        else: hi = m
    el, wr, tp = bent(lo); q = math.atan2(-tp[1], tp[0]); u = _unit(d); v = _sub(pole, sh); v = _unit(_sub(v, _mul(u, _dot(v, u))))
    at = lambda p: _add(sh, _add(_mul(u, p[0] * math.cos(q) - p[1] * math.sin(q)), _mul(v, p[0] * math.sin(q) + p[1] * math.cos(q))))
    return at(el), at(wr)


def reach(P, side, p, most=IN_REACH):
    """p kept within most of the arm from its shoulder, and off the shoulder itself"""
    sh = body.shoulder(P, side); d = _sub(p, sh); return _add(sh, _mul(_unit(d), _clip(_len(d), 0.3 * P['arm'], most * P['arm'])))


def settle(P, side, tip, pole, wrist=0.0, passes=16, most=IN_REACH, snug=1.0):
    """(tip, pole, off): a hand's target and its elbow's pole moved until the hand, the wrist and the forearm are out of the
    torso, the legs and the head, and away from P's others (x, y, radius: who stands near), inside the arm's reach (most of it; snug: this much of the arm's thickness kept off them); off: how deep the worst of them still is (body units, 0 when it is clear)"""
    torso, legs, head = regions(P); rh, rf = snug * thick(P, 'hand'), snug * thick(P, 'farm'); x = 1 if side == 'L' else -1; off = 0.0
    for _ in range(passes):
        tip = reach(P, side, tip, most); el, wr = arm(P, side, tip, pole, wrist); off = 0.0; move = (0.0, 0.0, 0.0)
        for p, r in ((_mix(wr, tip, 0.75), rh), (_mix(wr, tip, 0.2), rh), (_mix(el, wr, 0.6), rf), (_mix(el, wr, 0.25), 0.6 * rf)):
            for R, flat in ((torso, True), (legs, True), (head, False)):
                m = push(R, p, r, flat)
                if not flat: m = (0.35 * m[0], 1.4 * m[1], 1.4 * m[2])          # down from under a head and forward, not out of the frame
                if _len(m) > _len(move): move = m
            for ox, oy, or_ in P.get('others', ()):               # and off whoever stands beside it: round them, as round a post
                dx, dy = p[0] - ox, p[1] - oy; gap = math.hypot(dx, dy); m = _mul((dx, dy, 0.0), (or_ + r - gap) / max(gap, 1e-6)) if gap < or_ + r else (0.0, 0.0, 0.0)
                if _len(m) > _len(move): move = m
        off = _len(move)
        if off < 1e-4: return tip, pole, 0.0
        tip = _add(tip, _mul(move, 1.1)); pole = _add(pole, (x * 0.3 * off, 0.0, 0.0))
    return tip, pole, off


def aim(P, side, name, vary=(0.0, 0.0, 0.0), inside=None):
    """a gesture's (tip, pole, off) for this figure: GESTURES' place in arms from the shoulder, vary arms added, brought inside
    the shot (inside(p): how far across a hand may be there, from the figure's middle) and
    settled; lowered and brought outward while something is still in the way (a head wider than the shoulders). (None, None,
    0) when the shot cannot hold the hand whole: a hand cut by the frame's edge reads as a mistake"""
    g = FOLD if name == 'fold' else GESTURES[name]; sh = body.shoulder(P, side); x = 1 if side == 'L' else -1; A = P['arm']
    at = lambda o: (sh[0] + x * o[0] * A, sh[1] - o[1] * A, sh[2] + o[2] * A)
    if g['tip'] is None:                                      # the chest: its upper front, short of its middle
        torso = regions(P)[0]; tip = (x * (0.2 * abs(sh[0]) + vary[0] * A), torso['c'][1] - 0.8 * torso['half'][1] - thick(P, 'hand'), sh[2] - 0.2 * (sh[2] - P['hip_h']) + 0.5 * vary[2] * A)
    else: tip = at(_add(g['tip'], vary))
    wrist = 0.0 if P.get('rigid') else g['wrist']; out, fwd, up = g['pole']
    for pull in range(5 if inside else 1):                    # drawn in, the elbow with it, until the shot holds the hand and its wrist
        tp = (x * max(0.3 * abs(sh[0]), min(x * tip[0], inside(tip)) - 0.12 * pull * A), tip[1] - 0.05 * pull * A, tip[2]) if inside else tip
        for i in range(8):
            t_ = _add(tp, (x * 0.08 * i * A, 0.0, 0.0) if g['tip'] is None else (x * 0.04 * i * A, 0.0, -0.08 * i * A))
            if g['tip'] is None and i < 7 and _len(_sub(t_, sh)) > 0.95 * IN_REACH * A: continue          # as far across as the arm goes
            got = settle(P, side, t_, at((out - 0.2 * pull, fwd, up)), wrist)
            if got[2] < 0.004: break
        if not inside or held(P, side, got[0], got[1], wrist, inside): return got
    return None, None, 0.0


def held(P, side, tip, pole, wrist, inside):
    """whether the shot holds the hand whole, its wrist too (inside: aim()'s)"""
    return all(inside(p) >= abs(p[0]) - 0.01 for p in (tip, arm(P, side, tip, pole, wrist)[1]))


def at_rest(P, rest):
    """(home, hang): the resting hands {side: (tip, pole)} as talk() holds them, and whether they hang. Hanging ones get a little
    bend in the arm, and one that hangs in a wide body is swung out about its shoulder until it lies against it, SWING deg at most, so
    it still hangs; hands on a lap or a table stay there. A cube body's hang as stand() puts them, always: its parts stand right only so"""
    A = P['arm']; hang = all(math.hypot(*_sub(rest[s][0], body.shoulder(P, s))[:2]) < 0.5 * A for s in 'LR')
    if not hang or P.get('rigid'): return dict(rest), hang
    out = {}
    for s in 'LR':
        tip, pole = reach(P, s, _add(rest[s][0], (0.0, -0.09 * A, 0.04 * A)), 0.97), rest[s][1]
        at = [(swung(P, s, tip, a), swung(P, s, pole, a)) if a else (tip, pole) for a in range(0, SWING + 1, 3)]
        out[s] = next((q for q in at if within(P, s, *q, SNUG) < 1e-3), at[-1])
    return out, True


def swung(P, side, tip, out, back=0.0):
    """a hanging arm's point (its hand's tip, its elbow's pole) with the arm swung about the shoulder: out to its side and back,
    deg. Both, always: a hand swung without its pole rolls the arm about its own length, and cube parts come apart"""
    sh = body.shoulder(P, side); x, y, z = _sub(tip, sh); k = 1 if side == 'L' else -1; a, b = math.radians(out), math.radians(back)
    x, z = k * (k * x * math.cos(a) - z * math.sin(a)), z * math.cos(a) + k * x * math.sin(a); return _add(sh, (x, y * math.cos(b) - z * math.sin(b), z * math.cos(b) + y * math.sin(b)))


def within(P, side, tip, pole, snug=1.0):
    """how deep the hand, the wrist and the forearm are in the torso or the legs (body units)"""
    torso, legs, _ = regions(P); rh, rf = snug * thick(P, 'hand'), snug * thick(P, 'farm'); el, wr = arm(P, side, tip, pole)
    return max(_len(push(R, p, r_, True)) for p, r_ in ((_mix(wr, tip, 0.75), rh), (_mix(wr, tip, 0.2), rh), (_mix(el, wr, 0.6), rf)) for R in (torso, legs))


def can(P, name):
    """whether this figure's arm makes the gesture: short arms on a thick body do not reach its chest"""
    if name != 'chest': return True
    tip, _, off = aim(P, 'L', name); return off < 0.004 and tip[0] < 0.5 * body.shoulder(P, 'L')[0]


# ---------------------------------------------------------------- 2. the score
def _pick(R, line, w, out):
    """a gesture's name for the accent w of a line: by the words near it (MEANS), none of those left out"""
    ws = line['words']; i = ws.index(w); W = {}
    for g, mean in MEANS.items():
        if g in out: continue
        W[g] = 1.0 + sum(k for k, j in ((4.0, i), (2.0, i - 1), (1.5, i + 1), (1.0, i - 2)) if 0 <= j < len(ws) and ws[j]['text'].lower().replace('’', "'") in mean)
    if next((v['end'] for v in ws[i:] if v['end'] in ('.', '?', '!')), '') == '?' and 'shrug' in W: W['shrug'] += 2.0
    x = R.uniform(0, sum(W.values()))
    for g, v in sorted(W.items()):
        x -= v
        if x <= 0: return g
    return g


def _asked(line):
    """the gestures a line's script asks for: its gestures = {word (or word number, from 1): name}; [(word, name)]"""
    out = []
    for k, g in (line.get('gestures') or {}).items():
        if g not in GESTURES: raise ValueError('no gesture %r (there are %s)' % (g, ', '.join(GESTURES)))
        n = [w for i, w in enumerate(line['words'], 1) if str(k) == str(i) or w['text'].lower() == str(k).lower()]
        if not n: raise ValueError('the line "%s" has no word %r for its gesture' % (line.get('text', ''), k))
        out.append((n[0], g))
    return sorted(out, key=lambda o: o[0]['at'])


def _strokes(line):
    """the accents of a line its one or two gestures land on (more past 6 s): the strongest in each equal part of it"""
    ws = line['words']; A = line['accents']; a, b = ws[0]['t0'], ws[-1]['t1']
    n = 1 + (b - a > 2.2) + max(0, int((b - a - 6.0) / LONG)); out = []
    for k in range(n):
        lo, hi = a + (b - a) * k / n, a + (b - a) * (k + 1) / n
        got = [w for w in A if lo <= w['at'] < hi + 1e-6 and (not out or w['at'] - out[-1]['at'] >= PREP + HOLD[0])]
        if got: out.append(max(got, key=lambda w: w['s']))
    return out or [max(ws, key=lambda w: w['s'])]


def plan(P, lines, t0, t1, energy=1.0, idle=IDLE, seed=1, rest=None, inside=None, cuts=(), heard=(), rests=None):
    """the score of a figure's lines [{text, words: hear()'s[, gestures]}, ...] between t0 and t1: a dict frame() plays.
    rest: {side: (tip, pole)}, the hands before and between the gestures (default the 'side' preset's). inside(side, t, tip): how far from its
    middle a hand may be there to stay in the shot that is on (None: no limit); a gesture the shot cannot hold is the body's
    and the head's alone (its hands {}). cuts: when
    the shot changes: a hand still up that the next shot cannot hold is down when it starts. heard: the others' lines
    [{words}, ...] it listens to: it leans in as each begins and nods as its phrases end. rests: {side: [(from, to, tip, pole)]},
    where a hand rests instead while a shot is on. One seed, one score"""
    R = random.Random('talk %s' % seed); A = P['arm']; dirs = {'L': 1, 'R': -1}
    rest = rest or {s: (body.hand(P, 'side', x, body.HANDS['side'](x)[0]), body.elbow(P, 'side', x, body.HANDS['side'](x)[1])) for s, x in dirs.items()}
    lines = sorted((dict(l, accents=accents(l['words'])) for l in lines if l['words']), key=lambda l: l['words'][0]['t0'])
    words = [w for l in lines for w in l['words']]; ph = phrases(words)
    home, hang = at_rest(P, rest); rests = rests or {}
    def play(name, hand, hit, asks):
        """a gesture's hands at hit, the first the hand's: {side: {tip, pole, palm, wrist, late, room, off}}; {} when the shot cannot hold them"""
        two = name in BOTH and (name != 'open' or asks or R.random() < 0.67); G_ = GESTURES[name]; out = {}
        for i, s in enumerate([hand] + (['LR'[hand == 'L']] if two else [])):
            v = (R.uniform(-0.05, 0.05), R.uniform(-0.06, 0.03), R.uniform(-0.05, 0.05) - 0.05 * i); x = dirs[s]
            tip, pole, off = aim(P, s, name, v, inside and (lambda p: inside(s, hit, p)))
            if tip is None or (off > 0.01 and P.get('others') and not asks): return out if i and name == 'open' else {}      # (nor one that no way round the one beside it keeps off it); one of a shrug's two hands is no shrug; an open hand is one alone too
            room = _clip(min((inside(s, hit, _add(p, (x * 0.3 * A, 0.0, 0.0))) - x * p[0]) / A for p in (tip, arm(P, s, tip, pole, G_['wrist'])[1])), 0.0, 1.0) if inside else 1.0     # arms it may still go outward
            out[s] = dict(tip=tip, pole=pole, palm=G_['palm'] * R.uniform(0.85, 1.1), wrist=0.0 if P.get('rigid') else G_['wrist'],       # (rigid parts come apart at a bent wrist)
                          late=R.uniform(0.04, 0.09) if i else 0.0, room=room, off=off)
        return out
    # the gestures: where they land, what they are, when they end
    G = []; last, hand = None, R.choice('LR'); run_ = 0; cant = tuple(g for g in GESTURES if not can(P, g))
    for l in lines:
        asked = _asked(l)
        for w, name in asked or [(w, None) for w in _strokes(l)]:
            hit = max(w['at'], t0 + PREP * 0.8)
            if G and hit - G[-1]['hit'] < PREP + 0.25: continue               # (two lines close together)
            if R.random() < (0.35 if run_ == 0 else 0.8): hand = 'LR'[hand == 'L']; run_ = 0
            else: run_ += 1
            either = lambda n, h_, a_, first=hand: play(n, first, h_, a_) or play(n, 'LR'[first == 'L'], h_, a_)      # the hand the shot can hold
            asks = bool(name); name = name or _pick(R, l, w, cant + (last,)); hs = either(name, hit, asks); tried = cant + (last, name)
            while not hs and not asks and set(tried) < set(GESTURES):         # the shot cannot hold it: one it can
                other = _pick(R, l, w, tried); tried += (other,); hs = either(other, hit, False); name = other if hs else name
            last = name; hand = next(iter(hs), hand)
            far = max((_len(_sub(h['tip'], _home(home, rests, q, hit)[0])) for q, h in hs.items()), default=0.0)       # a longer way takes longer
            prep = min(PREP * _clip(math.sqrt(far / (0.65 * A)), 0.85, 1.45) * R.uniform(0.9, 1.12), hit - t0)
            big = min(1.0, (0.7 + 0.3 * energy) * R.uniform(0.9, 1.05))
            if inside and not all(held(P, q, _mix(_home(home, rests, q, hit)[0], h['tip'], big), h['pole'], h['wrist'], lambda p: inside(q, hit, p)) for q, h in hs.items()): big = 1.0      # (made smaller, it would leave the frame)
            G.append(dict(name=name, word=w['text'], hit=hit, on=hit - prep, hands=hs, side=hand, big=big))
    for i, g in enumerate(G):
        said = next(p for p in ph if p[-1]['t1'] >= g['hit'] - 1e-6 or p is ph[-1])            # held while its phrase lasts
        gap = next((q[0]['t0'] for q in ph if q[0]['t0'] > said[-1]['t1']), t1) - said[-1]['t1']
        off = _clip(said[-1]['t1'] - (0.05 if gap > REST_PAUSE else -0.1), g['hit'] + HOLD[0], g['hit'] + HOLD[1])
        nxt = G[i + 1]['on'] if i + 1 < len(G) else math.inf
        g['back'] = nxt if off + BACK > nxt else None                                     # straight on into the next gesture
        g['off'] = min(off, nxt); g['down'] = BACK * R.uniform(0.9, 1.2); at = g['hit']; g['again'] = []; k = 0.2 if g['name'] == 'chest' else 0.4 if any(h['room'] < 0.15 for h in g['hands'].values()) else 1.0      # (a hand on the chest stays on it; one near the frame's edge moves less)
        g['cut'] = next((c for c in sorted(cuts) if g['on'] < c < (g['off'] if g['back'] is None else nxt) + BACK and inside
                         and any(inside(s, c, h['tip']) < abs(h['tip'][0]) - 0.02 for s, h in g['hands'].items())), math.inf)
        for w in (w for l in lines for w in l['accents'] if g['hit'] < w['at'] < g['off'] - 0.05):    # held on, it lands anew on the next accents
            if w['at'] - at >= 0.5: at = w['at']; g['again'].append((at, 0.3, *(k * v for v in (R.uniform(-0.2, 0.2), R.uniform(-0.1, 0.16), R.uniform(-0.2, 0.08)))))
    # the posture: a new one for every phrase, the head first, the chest after it, the hips last
    posture = {k: [] for k in ('turn', 'tilt', 'nod', 'lean', 'twist', 'shift')}; sign = R.choice((-1, 1)); hip = R.choice((-1, 1))
    for i, p in enumerate(ph):
        a, b = p[0]['t0'], p[-1]['t1']; sign = -sign if R.random() < 0.75 else sign; q = p[-1]['end'] == '?'
        if i and a - ph[i - 1][-1]['t1'] < 0.25 and b - a < 0.5: continue                 # a word or two: the posture stays
        for k, lead, dur, v in (('turn', 0.16, 0.5, sign * R.uniform(2.5, 6.0)), ('tilt', 0.12, 0.6, -sign * R.uniform(1.5, 6.0)),
                                ('nod', 0.14, 0.5, R.uniform(-2.0, 1.5)), ('lean', 0.06, 0.75, R.uniform(-0.5, 2.5)),
                                ('twist', 0.04, 0.85, sign * R.uniform(1.5, 4.5))):
            posture[k].append((a - lead, dur * R.uniform(0.9, 1.2), v * energy))
        if q: posture['tilt'].append((max(a, b - 0.55), 0.5, -sign * R.uniform(4.0, 6.0) * energy)); posture['nod'].append((max(a, b - 0.5), 0.5, -3.0 * energy))
        if i == 0 or b - a > 1.2 or R.random() < 0.4: hip = -hip; posture['shift'].append((a + 0.05, 1.1 * R.uniform(0.9, 1.3), hip * R.uniform(0.35, 1.0)))
        after = ph[i + 1][0]['t0'] if i + 1 < len(ph) else t1
        if after - b > REST_PAUSE:                                                        # the pause: the head and chest come to rest
            for k in ('turn', 'tilt', 'nod', 'lean', 'twist'): posture[k].append((b + R.uniform(0.0, 0.12), 0.8, posture[k][-1][2] * 0.25))
    # a glance aside in a pause, as a thought comes, and back on the lens by the first stress of what is said next
    glances = []
    for i, p in enumerate(ph):
        a, b = (ph[i - 1][-1]['t1'] if i else t0), p[0]['t0']; back = next((w['at'] for w in p if w['s'] >= ACCENT_LEAST), b + 0.3)
        if a < t0 + 1e-6 or b - a < 0.25 or (glances and b - glances[-1]['on'] < 3.5) or (glances and R.random() < 0.3): continue
        on_ = max(a + 0.02, back - 1.15); x = R.choice((-1, 1)) * R.uniform(0.8, 1.15); down = R.random() < 0.4
        end = max(back - 0.1, on_ + 0.6); cut = next((c for c in sorted(cuts) if on_ < c < end), None)
        if cut and cut - on_ < 0.55: on_ = cut - 0.55; end = max(end, cut)                # the shot ends on it, and the next one opens on the lens
        glances.append(dict(on=on_, back=end, cut=cut or math.inf, turn=GLANCE[0] * x, nod=(GLANCE[1] if down else -GLANCE[1]) * R.uniform(0.7, 1.2)))
    # the beats on the accents, and the breaths before the phrases
    beats = []
    for l in lines:
        for w in l['accents']:
            kind = 'no' if w['text'].lower().replace('’', "'") in NO else 'nod' if R.random() < 0.85 else 'lift'
            beats.append(dict(at=w['at'], s=w['s'] * R.uniform(0.75, 1.15), kind=kind, side=R.choice((-1, 1)) * R.uniform(0.2, 1.0)))
    # listening: in as the other begins, small nods as a phrase ends, back from a no, the head to one side at a question
    quiet = lambda t: t0 < t < t1 and not any(w['t0'] - 0.5 < t < w['t1'] + 0.35 for w in words)
    for l in sorted((l for l in heard if l['words']), key=lambda l: l['words'][0]['t0']):
        ws = l['words']; a, b = ws[0]['t0'] + R.uniform(0.2, 0.45), ws[-1]['t1']; lean = R.uniform(2.0, 4.0) * energy; tilt = R.choice((-1, 1)) * R.uniform(3.0, 6.5) * energy
        if quiet(a): posture['lean'].append((a, 0.9, lean)); posture['tilt'].append((a + 0.1, 0.8, tilt)); posture['nod'].append((a, 0.7, R.uniform(-1.0, 1.0)))
        for w in accents(ws):
            if w['s'] > 0.6 and R.random() < 0.3 and quiet(w['at'] + 0.25): beats.append(dict(at=w['at'] + R.uniform(0.2, 0.35), s=R.uniform(0.3, 0.5), kind='nod', side=R.uniform(-0.6, 0.6)))
            if w['text'].lower().replace('’', "'") in NO and quiet(w['at'] + 0.3): posture['lean'] += [(w['at'] + 0.18, 0.4, lean - 3.5 * energy), (w['at'] + 1.3, 0.9, lean)]
        for i, p in enumerate(phrases(ws)):
            at = p[-1]['t1'] + R.uniform(-0.05, 0.22)
            if p[-1]['end'] == '?' and quiet(at): posture['tilt'].append((at - 0.1, 0.5, -tilt * 1.4)); posture['nod'].append((at, 0.5, -2.5 * energy)); continue
            if not quiet(at) or R.random() > 0.8: continue
            beats.append(dict(at=at, s=R.uniform(0.6, 0.95), kind='nod', side=R.uniform(-0.6, 0.6)))
            if R.random() < 0.45 and quiet(at + 0.36): beats.append(dict(beats[-1], at=at + 0.36, s=0.6 * beats[-1]['s']))
        if quiet(b + 0.6):
            for k in ('lean', 'tilt', 'nod'): posture[k].append((b + 0.45, 1.0, 0.0))
    for k in posture: posture[k].sort(key=lambda m: m[0])
    breaths = [(p[0]['t0'], min(1.0, 0.5 + (p[0]['t0'] - (ph[i - 1][-1]['t1'] if i else t0)) / 1.2)) for i, p in enumerate(ph)
               if not i or p[0]['t0'] - ph[i - 1][-1]['t1'] > 0.25]
    return dict(P=P, t0=t0, t1=t1, cuts=tuple(cuts), moved={}, energy=energy, idle=idle, rest=home, rests=rests, lines=lines, phrases=ph, gestures=G, posture=posture, glances=glances, beats=beats, breaths=breaths,
                drift={k: [(p * R.uniform(0.9, 1.1), R.uniform(0, math.tau)) for p in (2.3, 3.7, 6.1)]
                       for k in ('turn', 'tilt', 'nod', 'lean', 'twist', 'shift', 'sway', 'Lx', 'Ly', 'Lz', 'Rx', 'Ry', 'Rz')},
                breath=R.uniform(0, math.tau), hang=hang, clear={s: hang and within(P, s, *home[s]) < 1e-3 for s in 'LR'})


def _home(home, rests, s, t):
    """where hand s rests at t: (tip, pole)"""
    return next(((p, q) for a, b, p, q in rests.get(s, ()) if a - 1e-6 <= t < b - 1e-6), home[s])
def drift(S_, k, t):
    """a slow wander, -1 to 1: three waves whose periods never meet"""
    return sum(a * math.sin(math.tau * t / p + f) for a, (p, f) in zip((0.3, 0.35, 0.35), S_['drift'][k]))
def _track(moves, t):
    """a channel's value at t: each move (its start, how long, its value) eases on from the one before, over it when they meet"""
    v = was = 0.0
    for a, d, x in moves:
        if t <= a: break
        v += (x - was) * ease((t - a) / d); was = x
    return v
def _beat(t, at):
    """an accent's stroke: a small lift, the hit at the accent, a small rebound"""
    return hump(t, at + 0.01, 0.17) - 0.35 * hump(t, at - 0.19, 0.16) - 0.18 * hump(t, at + 0.24, 0.18)
def _held(g, t, late=0.0):
    """how much of a gesture is on at t, 0 to 1"""
    return ease((t - g['on'] - late) / (g['hit'] - g['on'])) * (1 - ease((t - g['off'] - late) / (g['down'] if g['back'] is None else 0.3)))
def _arc(sh, a, b, u):
    """from a to b on an arc about the shoulder: its direction and its distance eased apart, as an arm swings"""
    p, q = _sub(a, sh), _sub(b, sh); lp, lq = _len(p), _len(q); w = math.acos(_clip(_dot(p, q) / max(1e-9, lp * lq), -1, 1))
    if w < 1e-3: return _mix(a, b, u)
    d = _add(_mul(p, math.sin((1 - u) * w) / math.sin(w) / lp), _mul(q, math.sin(u * w) / math.sin(w) / lq)); return _add(sh, _mul(d, lp + (lq - lp) * u))


def _path(S_, s, t):
    """(tip, pole, palm, wrist, k) of hand s at t, the torso at rest: its way through its gestures, not yet moved out of the
    body; k: how much of that move it is to get"""
    P, A = S_['P'], S_['P']['arm']; sh = body.shoulder(P, s); x = 1 if s == 'L' else -1; tip, pole = _home(S_['rest'], S_['rests'], s, t); palm = 0.0; w = 0.0
    home = (tip, pole, 0.0, 0.0); at = home; on = False
    to = lambda a, b, u, v=None: (_arc(sh, a[0], b[0], u if v is None else v), _mix(a[1], b[1], u), a[2] + (b[2] - a[2]) * u, a[3] + (b[3] - a[3]) * u)
    for g in S_['gestures']:
        h = g['hands'].get(s); late = h['late'] if h else 0.0
        if t <= g['on'] + late - 0.2: break
        if h is None:                                        # the other hand's gesture: this one goes home if it was still up
            if on: u = ease((t - g['on']) / BACK); at = to(at, home, u); w *= 1 - u; on = u < 1
            continue
        if t >= g['cut'] - 1e-6: at, w, on = home, 0.0, False; continue
        d = g['hit'] - g['on']; v = t - g['on'] - late; u = ease(v / d)
        top = (_mix(home[0], h['tip'], g['big']), h['pole'], h['palm'], h['wrist'])
        least = min(x * at[0][0], x * top[0][0])
        at = to(at, top, u, u - 0.05 * hump(v, 0.02, 0.2) + 0.05 * hump(v, d + 0.03, 0.2))    # drawn back first, and a little past at the hit; never in toward the body for it
        at = ((x * max(x * at[0][0], least),) + at[0][1:],) + at[1:]
        w = max(w * (1 - u), u); on = True
        move = [_track([(a[0] - a[1], a[1], a[k]) for a in g['again']], t - late) * A for k in (2, 3, 4)]
        beat = 0.2 * A * S_['energy'] * sum(b['s'] * _beat(t - late, b['at']) for b in S_['beats'] if g['hit'] + 0.3 < b['at'] < g['off'] + 0.05)
        at = (_add(at[0], (x * min(move[0], h['room'] * A), -move[1] - 0.25 * beat, move[2] - beat)),) + at[1:]
        if g['back'] is None and t > g['off'] + late:
            u = ease((t - g['off'] - late) / g['down']); at = to(at, home, u); w *= 1 - u; on = u < 1
    tip, pole, palm, wrist = at; amp = (0.012 + 0.022 * w) * A * (0.5 + S_['idle'])
    sway = [drift(S_, s + k, t) for k in 'xyz']; loose = w if P.get('rigid') else 1.0          # (a cube arm at rest moves with the body alone)
    if S_['hang']: sway[0] += (1 - w) * (x - sway[0]) / 2                  # (a hanging hand sways out from where it lies clear of the body, not in)
    tip = _add(tip, _mul(sway, amp * loose))
    if w < 1 and not P.get('rigid'):                          # at rest the arm still gives a little on the accents
        tip = _add(tip, _mul((0.0, -0.3, -1.0), 0.03 * A * (1 - w) * S_['energy'] * sum(b['s'] * _beat(t - 0.05, b['at']) for b in S_['beats'])))
    k = 1.0 if S_['clear'][s] and not P.get('rigid') and home[0] == S_['rest'][s][0] else ease(w / 0.8)      # clear all the way, its small draw back before a gesture too; where it cannot rest clear, or is tucked aside, only once it is up
    return tip, pole, palm, wrist, k


def _clear(S_, s, i):
    """how far hand s's (tip, pole) are moved out of the body and the one beside it, at the i-th step of SETTLED; kept in the score"""
    if (s, i) not in S_['moved']:
        tip, pole, _, wrist, k = _path(S_, s, i / SETTLED); out = settle(S_['P'], s, tip, pole, wrist, 6, 0.97) if k > 1e-4 else (tip, pole)
        S_['moved'][s, i] = _mul(_sub(out[0], tip), k), _mul(_sub(out[1], pole), k)
    return S_['moved'][s, i]


def steps(t, cuts=()):
    """[(i, share)]: the steps of SETTLED within SMOOTH s of t, in the same shot, whose moves out of the body a hand gets the mean of. settle()
    may go round it one way at one moment and the other way at the next, and the hand would jump"""
    lo = max([c for c in cuts if c <= t + 1e-6], default=-math.inf); hi = min([c for c in cuts if c > t + 1e-6], default=math.inf)
    near = [(i, hump(i / SETTLED, t, SMOOTH)) for i in range(math.ceil((t - SMOOTH) * SETTLED), math.floor((t + SMOOTH) * SETTLED) + 1) if lo - 1e-6 <= i / SETTLED < hi - 1e-6]
    all_ = sum(k for _, k in near); return [(i, k / all_) for i, k in near] if all_ else []


def _hand(S_, s, t):
    """(tip, pole, palm, wrist) of hand s at t, the torso at rest: _path() moved out of the body, smoothly (steps())"""
    tip, pole, palm, wrist, _ = _path(S_, s, t)
    for i, k in steps(t, S_['cuts']): a, b = _clear(S_, s, i); tip, pole = _add(tip, _mul(a, k)), _add(pole, _mul(b, k))
    return reach(S_['P'], s, tip, 0.99 if S_['P'].get('rigid') else 0.97), pole, palm, wrist


def frame(S_, t):
    """the pose at t: lean, twist, sway (the spine, deg: + forward, to its left, to its right), shift and dip (the hips, body
    units), nod, turn, tilt (the head from the way to the lens, deg: + down, to its left, to its right), hands {side: (tip, pole,
    palm, wrist)} with the torso at rest, and w, how much of a gesture is on"""
    e, i = S_['energy'], S_['idle']; c = {k: _track(S_['posture'][k], t) for k in S_['posture']}; d = lambda k: drift(S_, k, t)
    br = math.sin(math.tau * t / 4.3 + S_['breath'] + 0.8 * math.sin(math.tau * t / 11.0))
    inhale = sum(a * (ease((t - x + 0.45) / 0.4) - ease((t - x + 0.02) / 1.4)) for x, a in S_['breaths'])   # in before the words, out over them
    lean = c['lean'] - 1.3 * br * i + d('lean') * i - 2.2 * inhale * (0.4 + i); twist = c['twist'] + d('twist') * 1.6 * i; sway = d('sway') * 1.6 * i
    nod = c['nod'] + d('nod') * 2.2 * i - 1.6 * inhale * e; turn = c['turn'] + d('turn') * 2.6 * i; tilt = c['tilt'] + d('tilt') * 2.0 * i; w = 0.0
    for g in S_['gestures']:
        k = _held(g, t); G = GESTURES[g['name']]; x = 1 if g['side'] == 'L' else -1; w = max(w, k)
        if k: lean += k * G['lean'] * e; twist += k * x * G['turn'] * e; tilt -= k * x * G['tilt'] * e; nod += k * G['nod'] * e; sway -= k * x * 0.25 * G['tilt'] * e
    for b in S_['beats']:
        k = b['s'] * e
        if b['kind'] == 'no':                                 # a small shake that dies out, with half a nod
            v = t - b['at'] + 0.1; turn += k * 5.0 * b['side'] / abs(b['side']) * math.sin(math.tau * v / 0.42) * hump(t, b['at'] + 0.2, 0.42)
            nod += 2.0 * k * _beat(t, b['at'])
        else: nod += k * (9.0 if b['kind'] == 'nod' else -6.0) * _beat(t + 0.02, b['at']); tilt += 2.0 * k * b['side'] * _beat(t, b['at'])
        lean += 1.8 * k * _beat(t - 0.03, b['at']); twist += 1.4 * k * b['side'] * _beat(t - 0.03, b['at'])
    for g in S_['glances']:                                   # quick there, a moment held, quick back; the chest follows a little
        if t >= g['cut'] - 1e-6: continue
        k = ease((t - g['on']) / 0.24) * (1 - ease((t - g['back'] + 0.28) / 0.28)); turn = turn * (1 - k) + k * g['turn']; nod += k * g['nod']; twist += 0.15 * k * g['turn']
    if S_['P'].get('rigid'): tilt *= 0.6                      # a cube tilted far looks fallen, and its corners leave the frame
    shift = 0.024 * (c['shift'] + 0.5 * i * d('shift')) * (1.0 if S_['hang'] else 0.0) * min(1.2, 0.5 + 0.5 * e)
    return dict(lean=lean, twist=twist, sway=sway + 45 * shift, shift=shift, dip=-0.004 - shift * shift, nod=nod, turn=turn, tilt=tilt, w=w,
                hands={s: _hand(S_, s, t) for s in 'LR'})


# ---------------------------------------------------------------- 3. the keys (inside Blender)
SCORES = {}                   # figure -> [the score of each talk()]: whose words camera_style() follows (speech.py)
TALKS = {}                    # figure -> [(t0, t1), ...] talked: close_up() checks the framing of a shot made after, figures.py says which pose is keyed into one
HEARD = 'talk_heard'          # the scene's property with the lines talk() acted and their sounds (kept in a saved build; run() puts it in the take JSON as `heard`)
KEYED = ('hand', 'elbow', 'spine', 'neck', 'head', 'hips')      # what talk() keys on every frame
WARNED = set()                # (figure, frame) figures._talked() has warned of
def _reset(): TALKS.clear(); WARNED.clear(); SCORES.clear()


def _json(path):
    """a json file of the film, None when it is not there; a saved build (reuse.py) is built again once it is"""
    from . import reuse
    reuse.asked(path)
    try:
        with open(path) as fh: return json.load(fh)
    except FileNotFoundError: return None


def _style_idle():
    """the film style's idle_amount (blender/style.json, frozen in the film), else IDLE"""
    from .core import S
    d = _json(os.path.join(S.film_dir, 'blender', 'style.json')) or {}; return float((d.get('animation') or {}).get('idle_amount', IDLE))


def _recorded(lines):
    """{line number: its record in audio/lines.json}, matched as the scene's dialogue track matches them (tools/blender/
    dialogue.py match(): by id, else by who and words, in order, none twice); a line without one is left out"""
    from .core import S
    from . import reuse
    import importlib.util
    records = _json(os.path.join(S.film_dir, 'audio', 'lines.json'))
    if not records: return {}
    spec = importlib.util.spec_from_file_location('previz_dialogue', os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'blender', 'dialogue.py'))
    D = importlib.util.module_from_spec(spec); was = list(sys.path); spec.loader.exec_module(D); sys.path[:] = was
    cast = _json(os.path.join(S.film_dir, 'voices', 'cast.json')) or {}; out = {}; also = D.tags(S.film_dir); [reuse.asked(os.path.join(S.film_dir, *p)) for p in (('blender', 'cast.json'), ('previz', 'film.json'))]
    for i in sorted(range(len(lines)), key=lambda i: (not lines[i].get('id'), lines[i]['t'][0])):
        try: r = D.match(S.gen, [dict(lines[i], who=lines[i]['name'])], records, cast, also)[0][1]
        except D.Refused: continue
        path = D.voices.path_of(S.film_dir, r['file']); reuse.asked(path); out[i] = dict(r, path=path, sha1=D.filehash.sha1(path) if os.path.isfile(path) else None); records = [x for x in records if x is not r]
    return out


def _sound(line, rec):
    """a recorded line's sound for hear(); None for a file that is no 16-bit wav, or an empty one. The record keeps where its
    speech lies on the clock, as the dialogue track says it: take.py compares the two"""
    import numpy as np, wave
    from .core import S
    s0 = float(rec.get('speech_start') or 0.0); s1 = float(rec.get('speech_end') or rec.get('seconds') or 0.0); dur = S.nf / S.fps; o = line['t'][0] - s0
    rec.update(offset=round(o, 3), speech=[round(_clip(v, 0.0, dur), 3) for v in (o + s0, o + s1)])
    try:
        with open(rec['path'], 'rb') as fh, wave.open(fh) as w:
            if w.getsampwidth() != 2: raise wave.Error('not 16-bit')
            rate, ch = w.getframerate(), w.getnchannels(); x = np.frombuffer(w.readframes(w.getnframes()), '<i2').reshape(-1, ch).mean(1)
            if len(x) < 0.05 * rate: raise wave.Error('no sound in it')
    except (OSError, EOFError, wave.Error) as e:
        print('previz kit: WARN %s cannot be heard (%s): the line is timed from its text' % (rec['file'], e)); return None
    return dict(db=level(x, rate, span=(s0, s1 or None)), hop=0.01, start=o)


def _lines(lines):
    """talk()'s lines as run() reads them (output._norm_lines()), or a stop that says what is wrong with one"""
    from .output import _norm_lines
    try: got = _norm_lines(lines)
    except (ValueError, KeyError, TypeError, IndexError) as e: sys.exit('previz kit: talk(): a line needs who, text and t=[first word, last word] (%s: %s)' % (type(e).__name__, e))
    for l in got:
        if l['t'][1] <= l['t'][0]: sys.exit('previz kit: talk(): %s\'s line "%s" ends at %.2f s, not after its start at %.2f s' % (l['who'], l.get('text', ''), l['t'][1], l['t'][0]))
    return got


def talk(fig, lines, t0=0.0, t1=None, energy=1.0, idle=None, seed=1, look=None, to=None):
    """the figure says its lines to the lens between t0 and t1 (default the whole scene): run()'s own list
    [{who, text, t: [first word, last word]}, ...]. Call it after the figure's pose (stand, sit: its hands there are the rest
    the gestures come from and go back to) and after its shots. When others standing in the scene say some of the lines too,
    they talk to each other: call it for each, once all stand. A figure looks at whoever speaks (to: at this one; 'LENS': at
    the lens all the same), never more than CHEAT off the lens, so the face stays readable, and while another speaks it
    listens: leans in, nods as the phrases end, looks; one with no line only listens. Alone, the face is on the lens of
    whichever shot is on, a cut included; look: a world point instead. After a move (t0 > 0) it takes over from the pose there
    in half a second. Between t0 and t1 the upper body is its own: a pose keyed in there before is replaced, one keyed after shows
    for a frame, and both print a WARN. energy: 0.5 calm, 1, 1.5 excited. idle: the breathing and sway (default the style's idle_amount). A line may say its own gestures: gestures={'flour': 'point'} (a word of it, or
    its number: a name of GESTURES). Another seed is another performance. An own rig (an animal) plays
    its talk clip under each line, when it has one. Returns the score (an own rig: None)"""
    from .core import S, F, sec, fcurve, fcurves
    from . import movements
    from .figures import FIGS, _fig, _body, _loc_at, _clips, _world_at, eyes_world, fig_name, speaker
    from .cameras import SHOTS, cam_state, project
    from mathutils import Vector, Matrix, Euler, Quaternion
    lines = _lines(lines); arm, T = _fig(fig); key = arm.name; t1 = S.dur if t1 is None else float(t1); f0, f1 = F(t0), F(t1)
    tag = speaker
    all_ = [dict(l, name=l['who']) for l in lines if t0 <= float(l['t'][0]) < t1]; mine = [dict(l, who=key) for l in all_ if tag(l) == key]
    if to is None: others = list(dict.fromkeys(tag(l) for l in all_ if tag(l) != key and tag(l) in FIGS))
    elif str(to).upper() == 'LENS': others = []
    else:
        try: others = [fig_name(to)]
        except KeyError: others = [None]
        if others[0] in (None, key): sys.exit('previz kit: talk(): %s cannot talk to %s: to= is one of %s' % (key, 'itself' if others[0] else to, ', '.join([n for n in FIGS if n != key] + ["'LENS'"])))
    heard = [dict(l, who=tag(l)) for l in all_ if tag(l) in others]
    if not mine and not heard: sys.exit('previz kit: talk(): %s says and hears no line between %.2f and %.2f s' % (key, t0, t1))
    if _clips.is_own(fig):
        for l in mine: _clips.act(fig, l['t'][0], 'talk', l['t'][1], loop=True)                   # its own talk clip, or act()'s line that it has none
        return None
    late = movements.during(key, t0, t1)
    if late: sys.exit('previz kit: talk(): %s plays %s from %.2f s, before this talk from %.2f to %.2f s was written, which would lose it: swap them, talk() first and play() after it' % (key, late['name'], late['t0'], t0, t1))
    P = _body(arm); P = dict(P, others=beside(arm, t0))
    said = mine + heard; recs = _recorded(said); by_ear = 0
    heard_ = json.loads(S.sc.get(HEARD) or '[]') if TALKS else []
    for i, l in enumerate(said):
        rec = recs.get(i); snd = _sound(l, rec) if rec else None; by_ear += snd is not None and l['who'] == key; l['words'] = hear(l.get('text'), l['t'], snd)
        had = dict(who=l['name'], text=l.get('text', ''), t=l['t'], **({k: rec[k] for k in ('id', 'sha1', 'offset', 'speech')} if rec else dict(sha1=None)))
        if had not in heard_: heard_.append(had)
    S.sc[HEARD] = json.dumps(heard_)
    idle = _style_idle() if idle is None else float(idle)
    rest = {s: (tuple(_loc_at(T['hand.' + s], f0)), tuple(_loc_at(T['elbow.' + s], f0))) for s in 'LR'}
    on = lambda t: next((s for s in SHOTS if F(s['t0']) <= F(t) < F(s['t1']) and key in s['in_frame']), None)      # by frames, as the cut is made: a cut between two
    cut = lambda t: sec(F(t))
    def border(s_):
        """in a shot of two: (which side of the picture this figure has, 1 the left; where the other's body begins, halfway where
        one is before the other; and for the one behind, the hand that hangs before it: its edge and its top)"""
        two = s_.get('close_up') or (); n = next((n for n in two if n != key), None)
        if n is None or key not in two: return None
        at = lambda m, p: project(s_, s_['t1'], _world_at(_fig(m)[0], f0) @ Vector(p))
        def edges(m):
            R = regions(_body(_fig(m)[0]))[0]; xs = [at(m, (R['c'][0] + R['half'][0] * math.cos(a), R['c'][1] + R['half'][1] * math.sin(a), R['c'][2]))[0] for a in (i * math.tau / 16 for i in range(16))]
            return min(xs), max(xs)
        me, other = edges(key), edges(n); x = 1 if sum(me) < sum(other) else -1; edge = max(other[0], (me[1] + other[0]) / 2) if x > 0 else min(other[1], (me[0] + other[1]) / 2)
        if s_.get('front') != n: edge -= x * NEAR_EDGE; return x, edge, edge, 1.0
        Q = _body(_fig(n)[0]); E = _fig(n)[1]; h = at_rest(Q, {s: (tuple(_loc_at(E['hand.' + s], f0)), tuple(_loc_at(E['elbow.' + s], f0))) for s in 'LR'})[0]; r_ = thick(Q, 'hand')
        near_ = [at(n, (v[0][0] + k * r_, v[0][1], v[0][2] + 2 * r_)) for v in h.values() for k in (-1, 1)]; hand = (min if x > 0 else max)(near_, key=lambda p: p[0])
        return x, edge, min(edge, hand[0]) if x > 0 else max(edge, hand[0]), hand[1]
    borders = {}
    def inside(side, t, tip):
        """how far across the hand may be for the shot that is on at t to hold it whole, to its end, and in a shot of two
        on its own side of the picture (a hand before the other's body reads as laid on it), its sway counted; below 0: nowhere there"""
        s_ = on(t); x = 1 if side == 'L' else -1; M = _world_at(arm, F(t)); room = abs(tip[0]); rad = 0.85 * thick(P, 'hand') + 0.005 if P.get('rigid') else thick(P, 'hand') + 0.02      # (a cube's radius takes in its corners)
        if s_ is not None and s_['id'] not in borders: borders[s_['id']] = border(s_)
        own = s_ is not None and borders[s_['id']]
        while s_ is not None and room >= 0:
            at = [project(s_, w, M @ Vector((x * (room + dx * rad), tip[1], tip[2] - rad))) for w in (t, s_['t1']) for dx in (-1, 1)]
            if all(v[2] > 0 and 0.02 < v[0] < 0.98 and v[1] < 0.98 and (not own or own[0] * (own[2 if v[1] > own[3] else 1] - v[0]) > 0) for v in at): break
            room -= 0.01
        return room
    shots = [s for s in SHOTS if key in s['in_frame'] and s['t0'] < t1 and s['t1'] > t0]; home, hang = at_rest(P, rest)
    def rests():
        """where the hands rest in each close-up instead, when a hand hanging as it does would be cut by the frame's edge, or
        lie before the one beside it: {side: [(from, to, tip, pole)]}, and those no place was found for"""
        out, left = {}, []
        for q in (q for q in shots if key in q.get('close_up', ())):
            for s in 'LR':
                over = q.get('front') == key and toward(s) and inside(s, q['t0'], home[s][0]) < abs(home[s][0][0])
                got = _tuck(q, _world_at(arm, F(q['t0'])), dict(P, others=[]) if q.get('alone') else P, s, home[s], hang, over, lambda p: inside(s, q['t0'], p))
                if got is None: left.append((q['id'], s))
                elif got != home[s]: out.setdefault(s, []).append((cut(q['t0']), cut(q['t1']), *got))
        return out, left
    toward = lambda s: any(o[0] * home[s][0][0] > 0 for o in P['others'])
    def score():
        borders.clear(); got, left = rests()
        try: S_ = plan(P, mine, t0, t1, energy, idle, '%s %s' % (key, seed), rest, inside, [cut(s['t0']) for s in shots if s['t0'] > t0], heard, got)
        except ValueError as e: sys.exit('previz kit: talk(): %s: %s' % (key, e))
        S_['cut_off'] = left; return S_
    # whom it looks at: whoever speaks, and while it speaks itself the one who spoke last (or will); where their eyes stand at rest
    eyes_of = {}
    for n in others:
        if _clips.is_own(n): eyes_of[n] = eyes_world(n, t0); continue
        a_ = _fig(n)[0]; Q = _body(a_); eyes_of[n] = _world_at(a_, f0) @ (Vector(body.bones(Q)['head'][0]) + Vector((0, -Q['eyes'][1], Q['eyes'][0])))
    turns = [(l['t'][0], l['who']) for l in sorted(heard, key=lambda l: l['t'][0])] or [(t0, n) for n in others[:1]]
    turns = turns[:1] + [(t, n) for (t, n), (_, was_) in zip(turns[1:], turns) if n != was_]
    pb = arm.pose.bones; B = {b: arm.data.bones[b].matrix_local.to_3x3() for b in ('hips', 'spine', 'neck', 'head')}; at_spine = arm.data.bones['spine'].head_local.copy()
    curve = lambda b, i: fcurve(arm, 'pose.bones["%s"].rotation_euler' % b, i)
    base = [math.degrees(curve('spine', i).evaluate(f0)) if curve('spine', i) else 0.0 for i in range(3)]
    turned = lambda b: Euler([curve(b, i).evaluate(f0) if curve(b, i) else 0.0 for i in range(3)])
    first = {b: turned(b) for b in ('spine', 'neck', 'head')}; join = 0.5 if t0 > 0 else 0.0              # after a move, the talk takes over from its pose
    whole = bool(P.get('rigid')); at_hips = arm.data.bones['hips'].head_local.copy()                      # rigid parts lean whole, about the hips: a waist bent 3 degrees opens a crack across them
    paths = ['pose.bones["%s"].rotation_euler' % b for b in ('spine', 'neck', 'head', 'hand.L', 'hand.R') + (('hips',) if whole else ())] + ['pose.bones["%s"].location' % b for b in ('hips',) + (('head',) if whole else ())]
    posed = set()
    for o, want in [(arm, paths)] + [(T[k + s], ['location']) for k in ('hand.', 'elbow.') for s in 'LR']:       # this span is talk()'s
        for fc in fcurves(o):
            if fc.data_path in want:
                posed |= {int(round(kp.co.x)) for kp in fc.keyframe_points if f0 + 0.5 < kp.co.x <= f1}
                for kp in reversed([kp for kp in fc.keyframe_points if f0 <= kp.co.x <= f1]): fc.keyframe_points.remove(kp, fast=True)
                fc.update()
    if posed:
        say = ', '.join('%.2f' % sec(f) for f in sorted(posed)) if len(posed) < 7 else '%.2f to %.2f (%d frames)' % (sec(min(posed)), sec(max(posed)), len(posed))
        print('previz kit: WARN %s\'s talk() from %.2f to %.2f s replaces the pose keyed at %s s: talk before it and after it instead, in two calls' % (key, t0, t1, say))
    r = math.radians; I = Quaternion(); ex, ey, ez = Vector((1, 0, 0)), Vector((0, -1, 0)), Vector((0, 0, 1)); was = {'neck': Euler(), 'head': Euler()}; hand = {'L': Euler(), 'R': Euler()}
    eyes = Vector(P['bones']['head'][0] if not P['mannequin'] else body.BONES['head'][0]) + Vector((0, -P['eyes'][1], P['eyes'][0]))
    def key_all(S_):
        """every frame of the span keyed; how far past its neck's turn it looks (deg)"""
        far = 0.0; hand['L'], hand['R'], was['neck'], was['head'] = Euler(), Euler(), Euler(), Euler()
        for f in range(f0, f1 + 1):
            t = sec(f); X = frame(S_, t)
            lean, hips = [X['lean'], X['twist'], X['sway']], Vector((X['shift'], 0, X['dip'])); E = Euler([r(b + (0.0 if whole else v)) for b, v in zip(base, lean)]); H_ = Euler([r(v) if whole else 0.0 for v in lean])
            Ds, Dh = (B[b] @ e.to_matrix() @ B[b].inverted() for b, e in (('spine', E), ('hips', H_))); D = Dh @ Ds
            pb['spine'].rotation_euler = E; pb['hips'].location = B['hips'].inverted() @ hips
            carry = lambda p: at_hips + hips + Dh @ (at_spine + Ds @ (Vector(p) - at_spine) - at_hips)
            s_ = on(t) or next((s for s in reversed(SHOTS) if F(s['t1']) <= f and key in s['in_frame']), None)
            toward = lambda p: (lambda v: (math.degrees(math.atan2(v.x, -v.y)), -math.degrees(math.atan2(v.z, math.hypot(v.x, v.y)))))(_world_at(arm, f).inverted() @ Vector(p) - carry(eyes))
            lens = toward(cam_state(s_, t)[0]) if s_ is not None else None
            if look is not None: yaw, pitch = toward(look)
            elif turns:
                yaw, pitch = toward(eyes_of[turns[0][1]])
                for at_, n in turns[1:]: yaw, pitch = _mix((yaw, pitch), toward(eyes_of[n]), ease((t - at_ - 0.1) / 0.45))
                if lens: both = sum(n in FIGS for n in s_['in_frame']) > 1; c = ASIDE if both and long_head(P) else CHEAT[both]; yaw, pitch = lens[0] + _clip(yaw - lens[0], -c, c), lens[1] + _clip(pitch - lens[1], -c / 3, c / 3)
            else: yaw, pitch = lens or (0.0, 0.0)                                                                # no shot: straight ahead
            far = max(far, abs(yaw) - MAX_YAW, abs(pitch) - MAX_PITCH)
            yaw, pitch = _clip(yaw, -MAX_YAW, MAX_YAW), _clip(pitch, -MAX_PITCH, MAX_PITCH); q = D.to_quaternion()
            want = q.slerp(I, STEADY) @ Quaternion(ez, r(yaw + X['turn'])) @ Quaternion(ex, r(pitch + X['nod'])) @ Quaternion(ey, r(X['tilt']))
            rel = q.inverted() @ want; n = I if whole else I.slerp(rel, NECK)
            for b, m in (('neck', n), ('head', n.inverted() @ rel)):
                was[b] = (B[b].inverted() @ m.to_matrix() @ B[b]).to_euler('XYZ', was[b]); pb[b].rotation_euler = was[b]
            sunk = Vector((0, 0, sinks(P, rel))) if whole else None
            for s in 'LR':
                tip, pole, palm, wrist = X['hands'][s]; c = 1.0 if S_['hang'] else ease(X['w'])       # hands on the lap stay there while the chest sways
                T['hand.' + s].location = Vector(tip).lerp(carry(tip), c); T['elbow.' + s].location = Vector(pole).lerp(carry(pole), c)
                hand[s] = (Matrix.Rotation(r(-WRIST * wrist), 3, 'X') @ Matrix.Rotation(r(palm if s == 'L' else -palm), 3, 'Y')).to_euler('XYZ', hand[s]); pb['hand.' + s].rotation_euler = hand[s]
                T['hand.' + s].keyframe_insert('location', frame=f); T['elbow.' + s].keyframe_insert('location', frame=f); pb['hand.' + s].keyframe_insert('rotation_euler', frame=f)
            if t1 < S.dur - 1e-6 and t > t1 - 0.5:                # more to come: the hips over the feet again, the hands turned as they were
                u = ease((t1 - t) / 0.5); sunk = sunk and sunk * u; pb['hips'].location *= u; H_ = Euler([v * u for v in H_])
                for s in 'LR': pb['hand.' + s].rotation_euler = Euler([v * u for v in pb['hand.' + s].rotation_euler]); pb['hand.' + s].keyframe_insert('rotation_euler', frame=f)
            if t < t0 + join:
                u = ease((t - t0) / join); sunk = sunk and sunk * u; pb['hips'].location *= u; H_ = Euler([v * u for v in H_])
                for b, e in first.items(): pb[b].rotation_euler = Euler([a + (v - a) * u for a, v in zip(e, pb[b].rotation_euler)])
                for s in 'LR':
                    for k, v in zip(('hand.', 'elbow.'), rest[s]): T[k + s].location = Vector(v).lerp(T[k + s].location, u); T[k + s].keyframe_insert('location', frame=f)
            for b in ('spine', 'neck', 'head'): pb[b].keyframe_insert('rotation_euler', frame=f)
            pb['hips'].keyframe_insert('location', frame=f)
            if whole: pb['hips'].rotation_euler = H_; pb['hips'].keyframe_insert('rotation_euler', frame=f); pb['head'].location = B['head'].inverted() @ sunk; pb['head'].keyframe_insert('location', frame=f)
        return far
    for again in range(9):                                    # a head that breaks the framing rule on its way: that shot follows it, or steps back, until it does not
        S_ = score(); far = key_all(S_); out = [(s_, w) for s_ in SHOTS if key in s_.get('close_up', ()) for w in [framing(s_, key, 2, False)] if _broken(s_, w)]
        if not out or again == 8 or not any([_back(s_, 1.02) if len(s_['close_up']) > 1 else _hold(s_, w, 1.0 if again < 2 else 1.02) for s_, w in out]): break
    if far > 0: print('previz kit: WARN %s looks %.0f deg past its neck\'s turn: turn its body toward the camera or the one it talks to' % (key, far))
    TALKS.setdefault(key, []).append((t0, t1)); SCORES.setdefault(key, []).append(S_)
    print('previz kit: %s talks %.2f-%.2f s: %d line%s (%d heard, %d timed from the text), %d accents%s; %s' % (key, t0, t1, len(mine), 's' * (len(mine) != 1), by_ear, len(mine) - by_ear,
          sum(len(l['accents']) for l in S_['lines']), ', listens to %s' % ', '.join(sorted({l['who'] for l in heard})) if heard else '', ', '.join('%s%s on "%s" %.2f' % (g['name'], '' if g['hands'] else ' (its hands out of the shot)', g['word'], g['hit']) for g in S_['gestures']) + '; %d glances aside' % len(S_['glances'])))
    for g in S_['gestures']:
        if not can(P, g['name']): print('previz kit: WARN %s\'s arms are too short for %s at %.2fs: the hand stops before it (another gesture reads better)' % (key, g['name'], g['hit']))
        for s, h in g['hands'].items():
            if h['off'] > 0.02: print('previz kit: WARN %s\'s %s at %.2fs has its %s hand %.2f m too close to its body or the other\'s' % (key, g['name'], g['hit'], 'left' if s == 'L' else 'right', h['off'] * arm.scale[0]))
    for sid, s in S_['cut_off']: print('previz kit: WARN shot %s cuts %s\'s resting %s hand: no place in or out of its frame was found (another size or side=, or hands= that hold it higher)' % (sid, key, 'left' if s == 'L' else 'right'))
    for s in SHOTS:
        if key in s.get('close_up', ()): framing(s, key, 2)
    return S_


def shown(q, M, P, side, tip, pole, room=0.03):
    """how the shot q has a resting hand, from its start to its end: 1 whole in the frame, 0 whole out of it, None cut by its
    edge. M: the figure's place in the world; room: how far the hand may sway (body units)"""
    from .core import S
    from .cameras import project
    from mathutils import Vector
    up = Vector((0, 0, (0.85 * thick(P, 'hand') if P.get('rigid') else thick(P, 'hand') + room) * M.to_scale().x)); wr = arm(P, side, tip, pole)[1]; got = set()
    for t in (q['t0'], q['t1']):
        ps = [(project(q, t, p), project(q, t, p + up)) for p in (M @ Vector(wr), M @ Vector(tip))]
        ys = [a[1] + k * abs(a[1] - b[1]) for a, b in ps for k in (-1, 1)]; xs = [a[0] + k * abs(a[1] - b[1]) * S.aspect[1] / S.aspect[0] for a, b in ps for k in (-1, 1)]
        whole = min(xs) >= 0 and max(xs) <= 1 and min(ys) >= 0 and max(ys) <= 1; gone = min(xs) >= 1 or max(xs) <= 0 or min(ys) >= 1 or max(ys) <= 0
        got.add(1 if whole else 0 if gone else None)
    return got.pop() if len(got) == 1 else None


def _tuck(q, M, P, side, home, hang, over, inside):
    """where a hand rests in the shot q: home when that is whole in the frame or whole out of it; else its arm swung out
    (45 degrees from straight down at most), back or forward as little as makes it so; else on its own front. over: at home it would
    lie before the figure beside it. None when nothing does. In a shot nearer than a medium (NEARER)
    it hangs as it falls, and a cube body's always, cut by the edge or not: its whole
    arm would go with it, straight, and stand out from the shoulder like a scarecrow's"""
    if P.get('rigid') or q.get('close_size') in NEARER and not over: return home
    at_home = shown(q, M, P, side, *home); aside = any(o[0] * home[0][0] > 0 for o in P.get('others', ()))
    fold = lambda: None if inside is None else (lambda g: g if g[0] and shown(q, M, P, side, *g) is not None else None)(aim(P, side, 'fold', inside=inside)[:2])
    if len(q.get('close_up', ())) > 1 and hang and not aside and not at_home and (got := fold()): return got      # (of two in a shot, an arm that the frame's side cuts off lies on its own front instead)
    if not over and at_home is not None: return home
    if not hang: return None
    if over and (got := fold()): return got
    for a, b in sorted(((a, b) for a in range(0, 1 if aside else 43, 3) for b in range(-33, 43, 3)), key=lambda v: v[0] + 0.8 * abs(v[1])):
        got = swung(P, side, home[0], a, b), swung(P, side, home[1], a, b); d = _sub(got[0], body.shoulder(P, side))
        if (a or b) and abs(d[0]) <= max(-d[2], 0.0) + 1e-6 and shown(q, M, P, side, *got) is not None and within(P, side, *got, 0.6) < 0.01: return got
    return fold()


def _back(shot, k):
    """a close-up's camera k times as far from what it looks at (its frame's middle stays); False once the camera is made, or
    for a move that is not close_up()'s or two_shot()'s own"""
    m = shot['move']
    if shot['obj'] is not None or (m and set(m) - {'pos'}): return False
    for d in (shot, m) if m else (shot,): d['pos'] = shot['pt'] + (d['pos'] - shot['pt']) * k
    return True


def _hold(shot, w, least):
    """a close-up's camera moved to where the head goes in it (w, framing()'s: the farthest it comes to each edge): in the middle from
    side to side, between TOP and CHIN, and as much farther away as it needs for that, `least` times at least (another picture
    can bring another gesture, and with it the head elsewhere). False as _back()"""
    from .core import S, compass, heading
    from .cameras import vfov
    from mathutils import Vector
    room = 0.004; top = shot.get('top', TOP); k = max(least, (w['right'] - w['left']) / (1 - 2 * room), (w['chin'] - w['top']) / (CHIN - top - 2 * room))
    if not _back(shot, k): return False
    away = shot['pt'] - shot['pos']; high = 2 * away.length * math.tan(math.radians(vfov(shot['diag']) / 2)); y = lambda v: 0.5 + (v - 0.5) / k      # (where it is once the camera is back)
    d = heading(compass(away) - 90) * ((w['left'] + w['right'] - 1) / 2 / k * high * S.aspect[0] / S.aspect[1]) - Vector((0, 0, (max(0.0, y(w['chin']) - CHIN + room) - max(0.0, top + room - y(w['top']))) * high))
    for q in (shot, shot['move']) if shot['move'] else (shot,): q['pos'] = q['pos'] + d
    shot['pt'] = shot['pt'] + d; return True


# ---------------------------------------------------------------- the close-up
CLOSE = {'close-up': 34, 'medium close-up': 38, 'medium': 44}      # the sizes and their lens (deg, the diagonal's)
HEAD, WIDE = 0.45, 0.84       # the head's most of the frame's height (chin to top) and of its width
FACE = (0.54, 0.97)           # and in a close-up: it is the face, as large as the framing rule lets it be (0.57 high, between TOP and CHIN, less what it moves)
TOP, CHIN = 0.08, 0.65        # the framing rule: the head's top below, the chin above (from the frame's top); the subtitles go under it
NEARER = 'close-up', 'medium close-up'      # their arms hang as they fall, a resting hand cut by the frame or not
def _head_points(P):
    """points round the head (body coords, rest), for where it lands in a frame: [(what, point)]"""
    x, y, lo, hi = head_box(P); mx, my = (x[0] + x[1]) / 2, body.bones(P)['head'][0][1]; box = P.get('rigid')
    out = [('chin', (mx, y[0] + (0.0 if box else 0.3 * (my - y[0])), lo))]
    if box: return out + [('top', (a, b, hi)) for a in x for b in y] + [('side', (a, b, c)) for a in x for b in y for c in (lo, hi)]        # (its back corners swing out as it turns)
    long = long_head(P); bow = lambda v: math.copysign(abs(v) ** (2 / CORNER), v) if long else v
    turn = lambda a, u=1.0: (mx + (x[1] - mx) * u * bow(math.cos(math.radians(a))), my + (y[1] - my if a < 180 else my - y[0]) * u * bow(math.sin(math.radians(a))))
    if long: out = [('chin', (mx, y[0] + 0.35 * (my - y[0]), chin(P)))] + [('top', (*turn(a, 0.9), hi)) for a in range(180, 361, 30)]        # (the snout's own top comes up as it lifts)
    for u in (0.0, 0.35, 0.6): out += [('top', (*turn(a, u), lo + (hi - lo) * (0.5 + 0.5 * math.sqrt(1 - u * u)))) for a in range(0, 360, 45)]
    return out + [('side', (*turn(a), lo + (hi - lo) * h)) for a in range(0, 360, 30) for h in (0.25, 0.5, 0.75)]        # all round: ears low, a hat or hair high, turned or tilted


def framing(shot, fig=None, every=3, say=True):
    """the framing rule on a close-up, every few frames of it: the head's top below TOP, the chin above CHIN (what subtitles
    need), its sides in frame, for one figure of it (default its first). A WARN with the worst of what breaks. Returns {top, chin, left, right}: the closest each comes"""
    from .core import F, sec
    from .figures import _fig, _body, _rig
    from .cameras import project, _shot
    from mathutils import Vector
    s_ = _shot(shot); arm = _fig(fig or s_['close_up'][0])[0]; P = _body(arm); pts = _head_points(P); inv = arm.data.bones['head'].matrix_local.inverted(); worst = {}
    for f in range(F(s_['t0']), F(s_['t1']), every):
        e = _rig(arm, f); M = e.matrix_world @ e.pose.bones['head'].matrix @ inv
        for what, p in pts:
            x, y, z = project(s_, sec(f), M @ Vector(p))
            for k, v, sign in (('top', y, 1),) if what == 'top' else (('chin', y, -1),) if what == 'chin' else (('left', x, 1), ('right', x, -1)):
                if k not in worst or v * sign < worst[k][0] * sign: worst[k] = (v, sec(f))
    worst = {k: (round(v[0], 4), v[1]) for k, v in worst.items()}
    for k, words in _broken(s_, worst) if say else (): print('previz kit: WARN shot %s at %.2fs: %s' % (s_['id'], worst[k][1], words % (100 * worst[k][0])))
    return {k: v[0] for k, v in worst.items()}


def _broken(s_, worst):
    """the parts of the framing rule that worst (framing()'s) breaks in the shot s_: [(its key, the words)]"""
    edge = 0.05 if len(s_['close_up']) > 1 else 0.0           # (two in a frame: the back of a head may touch its side)
    v = {k: x[0] if isinstance(x, tuple) else x for k, x in worst.items()}
    return [(k, say) for k, lim, sign, say in (('top', s_.get('top', TOP), 1, 'the head\'s top is %%.2f %%%% down the frame (at least %.0f)' % (100 * s_.get('top', TOP))), ('chin', CHIN, -1, 'the chin is %.2f %% down the frame (at most 65: the subtitles)'),
            ('left', -edge, 1, 'the head leaves the frame (%.2f %% across)'), ('right', 1.0 + edge, -1, 'the head leaves the frame (%.2f %% across)')) if (v[k] - lim) * sign < 0]


def close_up(fig, size='medium close-up', t0=0.0, t1=None, id=None, side=0.0, push=0.06, lens=None, up=0.0, alone=True, **more):
    """a shot() of one figure talking to the lens, whatever its height and however big its head: the head clear of the frame's
    top and of the subtitles (the framing rule), and in a medium its resting hands whole in the frame or whole out of it; nearer, and a cube body's always, they
    hang as they fall, cut by the frame or not. size:
    'close-up', the face, as large as the framing rule lets it be (about half of the frame's height, a hat counted in: it is kept
    whole, for nothing tells it from the head); 'medium close-up', the chest; 'medium', the hips, or lower to hold
    hands that hang there; nearer or farther than that where it would cut a resting hand or show the feet (a WARN says what a
    big head on a short body does not let it do; talk() then tucks the hands out of the frame). side: the camera this many degrees to the figure's left (- to its right); up: this many above its
    eyes. push: a slow push in, this share of the distance (0 for none). lens: deg (default the size's). alone:
    the others who stand in the scene are left out of this shot (hidden while it is on: they stand close for the shot of both),
    and the camera keeps to the side where it goes on looking the way it did there. The face is in focus, and hands before it too. With a big head a size's name goes by the face: it may show the body to the thighs (body.shot_size()). in_frame and everything else as shot()'s. Returns the shot's id"""
    from .core import S, F, ring, compass, heading
    from .figures import FIGS, _fig, _body, _rig, _clips, _loc_at, _world_at, facing_now
    from .nametag import room_for
    from .cameras import shot, SHOTS, vfov, project
    from mathutils import Vector
    if _clips.is_own(fig): return _clips.refuse(fig, 'close_up')
    if size not in CLOSE: sys.exit('previz kit: close_up() has no size %r (%s)' % (size, ', '.join(CLOSE)))
    arm, T = _fig(fig); P = _body(arm); k = arm.scale[0]; t1 = S.dur if t1 is None else t1; diag = lens or CLOSE[size]
    x, y, lo, hi = head_box(P); e = _rig(arm, F(t0)); M = e.matrix_world @ e.pose.bones['head'].matrix @ arm.data.bones['head'].matrix_local.inverted()
    tall, wide = hi - lo, x[1] - x[0]; ratio = S.aspect[0] / S.aspect[1]; hip = P['hip_h']; top = 0.12
    rest_ = [(n, _stands(n, t0)) for n in FIGS if n != arm.name] if alone else []
    if P.get('rigid'): tall, wide = tall + 0.12 * wide, wide + 0.32 * tall + (0.12 * (y[1] - y[0]) if rest_ else 0.0)   # a cube's corners swing out as it tilts, and as it looks at another
    if long_head(P): wide = sum(snout(P, CHEAT[0] if rest_ else TURNED))                  # nose to nape, as it looks aside
    # (body units) high: the frame's height at the head, when the shot ends; it shows the body down to hi - (1 - top) * high
    down = lambda z: (hi - z) / (1 - top); h_, w_ = FACE if size == 'close-up' else (HEAD, WIDE); tight = want = max(tall / h_, wide / (w_ * ratio))
    home, hang = at_rest(P, {s: (tuple(_loc_at(T['hand.' + s], F(t0))), tuple(_loc_at(T['elbow.' + s], F(t0)))) for s in 'LR'}); r_ = 1.15 * thick(P, 'hand')
    low, high_ = min(v[0][2] for v in home.values()) - r_, max(v[0][2] for v in home.values()) + r_ + _len(_sub(*body.bones(P)['hand.L'][:2]))
    tag = 0.0 if size == 'close-up' else room_for(arm.name)              # (its name tag's room over the head; a close-up is the face alone)
    chest = down(hip + 0.35 * (P['shoulder_h'] - hip))
    if size != 'close-up': want = max(1.05 * tight, chest if size == 'medium close-up' else min(chest, down(high_)))
    if size == 'medium':
        want = max(1.15 * want, down(hip))
        if down(high_) < want / (1 - push): want = max(want, down(low), 2 * (max([abs(v[0][0]) for v in home.values()] + [P['shoulder_x'] + 0.1 * P['arm']]) + r_ + 0.02) / 0.95 / ratio)
    eye = P['bones']['head'][0][2] if not P['mannequin'] else body.BONES['head'][0][2]; eye += P['eyes'][0]
    c = M @ Vector(((x[0] + x[1]) / 2, body.bones(P)['head'][0][1], eye)); ang = facing_now(arm, t0) + side
    if rest_:                                                 # the one it faces off the lens as far as it looks there, on the side it stood in the shot of both
        turn = lambda a: (a + 180) % 360 - 180; q = min((q for _, (q, _) in rest_), key=lambda q: (q - c).length); b = compass(q - c); n = min(rest_, key=lambda x: (x[1][0] - c).length)[0]
        front = compass(heading(facing_now(arm, t0)) + heading(facing_now(n, t0))); x_ = 1 if turn(b - front) > 0 else -1
        if turn(b - ang) * x_ < CHEAT[0]: ang = b - x_ * CHEAT[0]
        for n, _ in rest_: _out(n, t0, t1)
    dist = lambda high: high * k / (2 * math.tan(math.radians(vfov(diag) / 2))); at = lambda d: ring(c, ang, d * math.cos(math.radians(up)), d * math.sin(math.radians(up)))
    own = more.pop('move', None); W = _world_at(arm, F(t0)); feet = [e.matrix_world @ e.pose.bones['foot.' + s].head + Vector((0, 0, 1.6 * P['ankle_h'] * k)) for s in 'LR']
    def framed(high, more_top):
        """a camera for this height, the head this much lower than it usually sits: its record, and whether it shows a foot"""
        top_ = min(0.17, 0.12 + 0.2 * max(0.0, HEAD - tall / high), max(TOP + 0.005, CHIN - 0.04 - tall / high)); top_ = max(top_, tag and tag + 0.01) + more_top; by = top_ + (hi - eye) / high                    # where the eyes land, from the frame's top
        q = dict(close_size=size, t0=float(t0), t1=float(t1), diag=float(diag), pos=at(dist(high) / (1 - push)), pt=c, fx=0.0, fy=1 - 2 * by, focus=c, move=own or (dict(pos=at(dist(high))) if push else None))
        return dict(high=high, q=q, chin=top_ + tall / high, feet=any(project(q, t, p)[1] < 1.01 for t in (t0, t1) for p in feet), cost=abs(math.log(high / want)) + 2 * more_top)
    tries = [f for high in [want] + [tight * 1.03 ** i for i in range(40)] for j in range(8) for f in [framed(high, 0.02 * j)] if j == 0 or f['chin'] <= CHIN - 0.03]
    clear = [f for f in tries if not f['feet']]; got = None; alone_ = dict(P, others=[] if alone else [(q_.x, q_.y, BESIDE * r / k) for n in FIGS if n != arm.name for w, r in [_stands(n, t0)] for q_ in [W.inverted() @ w] if q_.xy.length < 2.5])
    for f in sorted(clear or tries, key=lambda f: f['cost']):       # the one nearest to the size that has each hand whole in or out, as it hangs or with its arm tucked a little (past 30 degrees it looks held out)
        if got and f['cost'] >= got['cost']: break
        hands_ = [_tuck(f['q'], W, alone_, s, home[s], hang, False, None) for s in 'LR']; seen = [h and shown(f['q'], W, P, s, *h) for s, h in zip('LR', hands_)]
        f.update(hands=seen, cost=f['cost'] + sum(1.0 if h is None else 0.6 * math.dist(h[0], home[s][0]) / P['arm'] + 0.5 * (abs(h[0][0]) - P['shoulder_x'] > 0.58 * (P['shoulder_h'] - h[0][2]) and h != home[s]) for s, h in zip('LR', hands_)) + (0.3 if size == 'medium' and hang and not all(seen) else 0.0) + 0.1 * (seen[0] != seen[1]) + (0.1 * seen.count(None) if P.get('rigid') else 0.0))      # (a cube body's hang where they hang: a little nearer or farther when that alone spares a hand)
        if got is None or f['cost'] < got['cost']: got = f
    name = id if id is not None else str(len(SHOTS) + 1)
    if not clear: print('previz kit: WARN shot %s shows %s\'s feet: its head is too big for its body to leave them out of any close-up' % (name, arm.name))
    elif size == 'medium' and hang and not all(got['hands']) and not P.get('rigid'): print('previz kit: WARN shot %s: a medium of %s without its feet does not hold both its resting hands: talk() tucks %s out of the frame' % (name, arm.name, 'one' if any(got['hands']) else 'them'))
    q = got['q']; D = dist(got['high'])
    stop = more.pop('fstop', None) or _stop(diag, D, D - 0.9 * P['arm'] * k)                              # sharp from the hands before the face to its ears
    sid = shot(name, t0, t1, diag, q['pos'], c, in_frame=more.pop('in_frame', [arm.name]), fy=q['fy'], focus=arm.name, fstop=stop, move=q['move'], **more)
    SHOTS[-1]['close_up'] = [arm.name]; SHOTS[-1]['close_size'] = size; SHOTS[-1]['top'] = max(TOP, tag); SHOTS[-1]['alone'] = alone; SHOTS[-1]['feet'] = not clear; _late(sid)
    return sid


def stand_together(a, b, t=0.0, loc=(0.0, 0.0), facing=270, turn=18, front=None, hands='side'):
    """two figures standing close for an upright two_shot(): a on the left of the picture, b on the right, each turned `turn`
    degrees to the other from `facing` (the camera's way), their heads side by side with a gap, and one a step before the other, as an
    upright frame needs (front: which; default the one whose arms hang closer to its body, so they do not lie across the other)"""
    from .core import heading
    from .figures import _fig, _body, _clips, FIGS, stand
    from mathutils import Vector
    for f in (a, b):
        if _clips.is_own(f): return _clips.refuse(f, 'stand_together')
        stand(f, t, loc=loc, facing=facing, hands=hands)
    who = [_fig(f)[0].name for f in (a, b)]; over = lambda n: _stands(n, t)[1] / FIGS[n]['arm'].scale[0] - regions(_body(n))[0]['half'][0]
    near = min(who, key=over) if front is None else _fig(front)[0].name
    heads = [_head_half(_body(n)) * FIGS[n]['arm'].scale[0] for n in who]
    apart = 0.96 * sum(_stands(n, t)[1] for n in who); far = next(n for n in who if n != near); half = lambda n: regions(_body(n))[0]['half'][0] * FIGS[n]['arm'].scale[0]
    wide = max(sum(heads) + 0.16 * min(heads), 0.6 * apart, _stands(near, t)[1] + half(far) + 0.03 * FIGS[near]['arm'].scale[0])     # the heads apart, and the front one's arm short of the other's body
    apart = max(apart, wide); deep = math.sqrt(max(0.0, apart ** 2 - wide ** 2)); wide += 0.02 * min(FIGS[n]['arm'].scale[0] for n in who)      # (and room for both to sway)
    for n, x in zip(who, (-1, 1)):
        at = Vector((*loc[:2], 0.0)) + heading(facing + 90) * (x * wide / 2) + heading(facing) * (deep / 2 if n == near else -deep / 2)
        stand(n, t, loc=(at.x, at.y, loc[2] if len(loc) > 2 else 0.0), facing=facing - x * turn, hands=hands)


TURNED = 22                   # deg: how far a long head is turned in a shot of two at the most: ASIDE, and what its posture adds
def _head_half(P):
    """half a head's width as an upright frame of two sees it, half turned (a cube shows its side too; of a long head the half toward the other)"""
    if long_head(P): return snout(P, TURNED)[0]
    x, y = head_box(P)[:2]; half = (x[1] - x[0]) / 2; a = math.radians(CHEAT[1]); return half * math.cos(a) + (y[1] - y[0]) / 2 * math.sin(a) if P.get('rigid') else half


LOW = 0.5                     # of the smaller one's height: how far under their eyes a two_shot()'s lens stands
HIGH_UP = 0.13                # where the higher head's top stands in a two_shot(), when the bodies reach down far enough: more of them, less air above
SHARE = 0.14                  # a head under this much of the frame's height is too small to read on a phone
def _across(H):
    """how much of the frame's width the two heads take: all but a hair, and two long ones a hair more (measured nose to nape, they are never at their widest at once)"""
    return 1.03 if all(h['long'] for h in H) else 0.98


def two_shot(a, b, t0=0.0, t1=None, id=None, side=0.0, push=0.03, lens=40, up=0.0, **more):
    """a shot() of two figures who talk to each other, as near as the upright frame lets both faces in: their heads fill its
    width, they stand as high in it as their legs reach (it ends on both's shins, just above the shoes), and the framing rule holds for both. stand_together() puts them
    close enough for it; two who stand farther apart come out smaller. When their heights are so unlike that a head would be
    under SHARE of the frame, a WARN says the pair does not fit: give each a close_up(). side: this many degrees round them
    from their front. The rest as close_up()'s"""
    from .core import S, F, ring, compass, heading
    from .figures import _fig, _body, _clips, facing_now, _world_at
    from .nametag import room_for
    from .cameras import shot, SHOTS, vfov
    from mathutils import Vector
    for f in (a, b):
        if _clips.is_own(f): return _clips.refuse(f, 'two_shot')
    t1 = S.dur if t1 is None else t1; who = [_fig(f)[0] for f in (a, b)]; ratio = S.aspect[0] / S.aspect[1]
    ang = compass(sum((heading(facing_now(f, t0)) for f in who), Vector())) + side; ahead, right = heading(ang), heading(ang + 90); tan = math.tan(math.radians(vfov(lens) / 2)); H = []
    for f in who:                                             # each head: its middle, how far it goes to a side, its top, chin and eyes, where the picture may end
        P = _body(f); k = f.scale[0]; M = _world_at(f, F(t0)); x, y, lo, hi = head_box(P); z = M.translation.z; half = _head_half(P); out_ = snout(P, TURNED)[1] if long_head(P) else half
        H.append(dict(at=M @ Vector(((x[0] + x[1]) / 2, body.bones(P)['head'][0][1], 0)), half=half * k, out=out_ * k, long=long_head(P), top=z + hi * k, chin=z + chin(P) * k, eye=z + (body.bones(P)['head'][0][2] + P['eyes'][0]) * k,
                      shoe=z + 1.1 * P['ankle_h'] * k))
    mid = sum((h['at'] for h in H), Vector()) / 2; left = min(H, key=lambda h: h['at'].dot(right)); eye = sum(h['eye'] for h in H) / 2 - LOW * min(h['top'] - who[0].location.z for h in H); D = 3.0      # (the lens under their eyes: the feet of the one behind stay lower)
    for _ in range(6):                                        # as wide as the heads, the one behind smaller by its distance
        z = [D / (D - (h['at'] - mid).dot(ahead)) for h in H]; xs = [((h['at'] - mid).dot(right) * q + e * h['half' if (e > 0) == (h is left) else 'out'] * q) for h, q in zip(H, z) for e in (-1, 1)]
        tops, chins = [(h['top'] - eye) * q for h, q in zip(H, z)], [(h['chin'] - eye) * q for h, q in zip(H, z)]
        high = max((max(xs) - min(xs)) / (_across(H) * ratio), (max(tops) - min(chins)) / 0.48); D = high / (2 * tan)
    low = max(eye + (h['shoe'] - eye) * q for h, q in zip(H, z))      # the picture ends on both's shins, just above the shoes: cut through them it reads as a mistake, and feet seen whole before a picture float
    up_ = max(HIGH_UP, room_for(*(f.name for f in who)) + 0.01)      # (with room for their name tags)
    most, down_ = (0.5, 0.63) if any(h['long'] for h in H) else (0.36, 0.62)        # (long heads make the picture wide, and so high: they stand lower in it, or their feet would show)
    top = _clip(1 - (max(tops) + eye - low) * (1 - push) / high, up_, max(up_, min(most, down_ - (max(tops) - min(chins)) / high))); by = top + max(tops) / high      # (as wide as it is when the push starts)
    small = min(math.sqrt((t_ - c_) * max(t_ - c_, h['long'] and (h['half'] + h['out']) * q)) / high for t_, c_, h, q in zip(tops, chins, H, z))      # (a long head is low and wide: as large as a square one of its area)
    c = Vector((*(mid + right * ((max(xs) + min(xs)) / 2)).xy, eye)); name = id if id is not None else str(len(SHOTS) + 1)
    if small < SHARE:
        print('previz kit: WARN shot %s: %s and %s do not fit one upright frame: the smaller head is %.1f %% of its height (at least %.0f). Give each a close_up()%s' % (
            name, who[0].name, who[1].name, math.floor(1000 * small) / 10, 100 * SHARE, '' if max(h['eye'] for h in H) - min(h['eye'] for h in H) > 0.35 else ', or stand them closer (stand_together())'))
    at = lambda d: ring(c, ang, d * math.cos(math.radians(up)), d * math.sin(math.radians(up))); near = max((h['at'] - mid).dot(ahead) + h['half'] for h in H)
    sid = shot(name, t0, t1, lens, at(D / (1 - push)), c, in_frame=more.pop('in_frame', [f.name for f in who]), fy=1 - 2 * by, focus=more.pop('focus', tuple(c)),
               fstop=more.pop('fstop', None) or _stop(lens, D, D - near), move=more.pop('move', None) or (dict(pos=at(D)) if push else None), **more)
    SHOTS[-1]['close_up'] = [f.name for f in who]; SHOTS[-1]['front'] = max(zip(((h['at'] - mid).dot(ahead) for h in H), (f.name for f in who)))[1]; _late(sid)
    return sid


def _out(n, t0, t1):
    """figure n and what it holds hidden from t0 to t1 (its meshes only: its rig goes on moving), whatever the script shows in
    between; at t1 as the script has it then"""
    from .core import F, fcurve
    from .figures import FIGS
    import bpy
    held = [o for o in bpy.data.objects if o.get('fig') == n]
    for o in [o for r_ in [FIGS[n]['arm']] + held for o in [r_] + list(r_.children_recursive)]:
        if o.type not in ('MESH', 'CURVE') or o.get('beauty_hidden'): continue
        fc = fcurve(o, 'hide_render'); after = bool(fc.evaluate(F(t1))) if fc else o.hide_render; keyed = fc is not None and any(int(round(kp.co.x)) == F(t1) for kp in fc.keyframe_points)
        for kp in reversed([kp for kp in fc.keyframe_points if F(t0) <= round(kp.co.x) < F(t1)] if fc else []): fc.keyframe_points.remove(kp)
        if fc is None and F(t0) > 1: o.keyframe_insert('hide_render', frame=1)
        for f, v in ((F(t0), True),) + (() if keyed else ((F(t1), after),)): o.hide_render = v; o.keyframe_insert('hide_render', frame=f)
        for kp in fcurve(o, 'hide_render').keyframe_points: kp.interpolation = 'CONSTANT'
        o.hide_render = after


def _stands(n, t):
    """(where figure n's middle is, how far its arms reach to each side at rest) at t, in the world"""
    from .core import F
    from .figures import FIGS, _fig, _body, _clips, _world_at, _loc_at
    from mathutils import Vector
    if _clips.is_own(n): q = _clips.points(n, t); return Vector(q['body']), 0.5 * q['length']
    arm, T = _fig(n); P = _body(arm); f = F(t); M = _world_at(arm, f); x = head_box(P)[0]
    rest = at_rest(P, {s: (tuple(_loc_at(T['hand.' + s], f)), tuple(_loc_at(T['elbow.' + s], f))) for s in 'LR'})[0]
    return M.translation.copy(), arm.scale[0] * max([abs(v[0][0]) + thick(P, 'hand') for v in rest.values()] + [P['shoulder_x'] + thick(P, 'farm'), -x[0], x[1]])


def sinks(P, rel):
    """how far (body units, 0 or less) a cube head turned by rel on its body goes down: a box tilted on a box opens at the edge that rises, so it
    sinks as far, into the one below"""
    from mathutils import Vector
    return sunk(P, lambda c: rel @ Vector(c))


def sunk(P, turned):
    """sinks() in plain Python: turned(c) gives a point of the head, from its joint, as it is turned"""
    x_, y_, low = head_box(P)[:3]; joint = P['bones']['head'][0]; return -1.1 * max(0.0, max(turned(c)[2] - c[2] for c in (_sub((x, y, low), joint) for x in x_ for y in y_)))


def beside(arm, t):
    """[(x, y, radius)]: who stands near the figure at t, in its body coords (their middle and their arms, less their hands' width)"""
    from .core import F
    from .figures import FIGS, _world_at
    inv = _world_at(arm, F(t)).inverted(); near = [(inv @ q, r_ / arm.scale[0]) for q, r_ in (_stands(n, t) for n in FIGS if n != arm.name)]
    return [(q.x, q.y, BESIDE * r_) for q, r_ in near if q.xy.length < 2.5]


def _stop(diag, D, near):
    """the aperture that keeps what is near m from the lens as sharp as a viewer needs, the face D m away in focus"""
    from .cameras import lens_mm
    f = lens_mm(diag); return round(max(2.8, f * f / (D * 1000) * (D - near) / near / (0.006 * 24)), 1)


def _late(sid):
    """a WARN for a shot made after its figures' talk(): their faces are not on its lens"""
    from .cameras import _shot
    s = _shot(sid)
    for n in s['close_up']:
        if any(a < s['t1'] and b > s['t0'] for a, b in TALKS.get(n, [])):
            print('previz kit: WARN shot %s is made after %s\'s talk(): its face is not on this lens (make the shots first)' % (sid, n)); framing(sid, n)
