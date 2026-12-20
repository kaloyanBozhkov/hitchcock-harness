"""The caption cards word by word: a two-row line's steps drawn by scripts/caption-cards.py.

    python3 scripts/caption-cards-words-test.py [--save <folder>] [--width 1080]   (PIL and numpy: the studio's venv)

Checks, with PIL and numpy:
  - one card per step, in the list for exactly the step's time (microseconds, from the absolute times);
  - each step only ADDS: no pixel's alpha goes down from one step to the next;
  - the letters of the words already shown are the same in every later step: every pixel that was fully drawn (alpha
    255) keeps its exact colour, and away from the new word's edge (more than the shadow's reach) every pixel is the same;
  - the last step is the whole line exactly as the whole-line card draws it, pixel for pixel (the same layout);
  - before the first word, nothing; the whole-line card (no steps) is drawn as before;
  - fade in: a ramp gives one card a frame at those strengths, then the full card of before; a line cut at 0
    keeps its fade where it was; word by word only the new words are faint; without "fade" the list is as before.
Never touches a film. Writes in a temp folder; --save copies three step pictures into a folder."""
import json, os, shutil, subprocess, sys, tempfile
import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, 'caption-cards.py')
# where the app looks for its subtitle font: the studio folder (HARNESS_FILM_REPO, else <app>/studio)
ROOTS = [os.environ.get('HARNESS_FILM_REPO') or os.path.join(os.path.dirname(HERE), 'studio')]
fails = []


def ok(name, cond, extra=''):
    print(('ok   ' if cond else 'FAIL ') + name + ((' (' + extra + ')') if extra else ''))
    if not cond:
        fails.append(name)


def arg(k, d=None):
    return sys.argv[sys.argv.index(k) + 1] if k in sys.argv else d


def run(job, d):
    jp = os.path.join(d, 'job.json')
    json.dump(job, open(jp, 'w'))
    out = subprocess.check_output([sys.executable, SCRIPT, jp], env=dict(os.environ, PYTHONDONTWRITEBYTECODE='1')).decode().strip()
    return out.split('\n')[-1]


def listing(path):
    items, cur = [], None
    for l in open(path).read().splitlines():
        if l.startswith('file '):
            cur = l[6:-1]
        elif l.startswith('duration '):
            items.append((cur, float(l.split()[1])))
    return items


W = int(arg('--width', '1080'))
H = W * 1920 // 1080
fps = 24
f = lambda n: round(n / fps, 6)
text = ['So you are saying you', 'to row out alone tonight?']
n_words = len(' '.join(text).split())
# steps on frames: word 1 at frame 2 of the line, the rest every 3 frames, two words landing on one frame
frames = [2, 5, 8, 11, 14, 17, 17, 20, 23, 26]
assert len(frames) == n_words
steps, a0 = [], 10.0
for i, fr in enumerate(frames):
    if steps and steps[-1]['fr'] == fr:
        steps[-1]['n'] = i + 1
    else:
        steps.append({'fr': fr, 'n': i + 1})
cue_steps = [{'a': round(a0 + s['fr'] / fps, 6), 'n': s['n']} for s in steps]
b0 = round(a0 + 30 / fps, 6)

tmp = tempfile.mkdtemp(prefix='hh-word-cards-')
try:
    dw = os.path.join(tmp, 'words')
    lp = run({'width': W, 'height': H, 'duration': 20, 'out_dir': dw, 'font_roots': ROOTS, 'cues': [{'a': a0, 'b': b0, 'lines': text, 'steps': cue_steps}]}, tmp)
    items = listing(lp)
    cards = [p for p, _ in items if '/c000-' in p]
    ok('one card per step (%d steps, two words on one frame merged)' % len(steps), len(cards) == len(steps) == len(frames) - 1)
    # times: blank to the line, blank to its first word, then each step to the next, the last to the line's end
    t, spans = 0, []
    for p, d in items:
        spans.append((p, round(t, 6), round(t + d, 6)))
        t += d
    first = [s for s in spans if '/c000-00' in s[0]][0]
    ok('the first word from its frame (%.6f)' % first[1], abs(first[1] - cue_steps[0]['a']) < 1e-6)
    ok('nothing before the first word', any(s[0].endswith('blank.png') and abs(s[1] - a0) < 1e-6 and abs(s[2] - cue_steps[0]['a']) < 1e-6 for s in spans))
    last = [s for s in spans if '/c000-' in s[0]][-1]
    ok('the last step to the line\'s end', abs(last[2] - b0) < 1e-6)
    ok('each step exactly to the next step', all(abs([s for s in spans if s[0] == c][0][2] - cue_steps[k + 1]['a']) < 1e-6 for k, c in enumerate(cards[:-1])))
    ok('no time adds up: the list ends where the job says', abs(sum(d for _, d in items) - 20) < 1e-5, '%.6f' % sum(d for _, d in items))

    ims = [np.asarray(Image.open(c).convert('RGBA')).astype(np.int16) for c in cards]
    adds = all((ims[k + 1][..., 3] >= ims[k][..., 3]).all() for k in range(len(ims) - 1))
    ok('each step only adds (no alpha goes down)', adds)
    solid_same, far_same, worst = True, True, 0
    for k in range(len(ims) - 1):
        A, B = ims[k], ims[k + 1]
        solid = A[..., 3] == 255
        if not (A[solid] == B[solid]).all():
            solid_same = False
        # the new pixels' reach: where B differs from A, grown by the shadow's reach; outside it all is the same
        diff = (A != B).any(axis=2)
        ys, xs = np.nonzero(diff)
        if len(xs):
            new = (B[..., 3] > 0) & (A[..., 3] == 0)
            ny, nx = np.nonzero(new)
            reach = max(4, round(18 * W / 1080))
            box = np.zeros(diff.shape, bool)
            box[max(0, ny.min() - reach):ny.max() + reach + 1, max(0, nx.min() - reach):nx.max() + reach + 1] = True
            out_of = diff & ~box
            if out_of.any():
                far_same = False
            worst = max(worst, int(np.abs(A - B)[A[..., 3] > 0].max()) if (A[..., 3] > 0).any() else 0)
    ok('the letters already shown keep every fully drawn pixel exactly', solid_same)
    ok('away from the new word\'s edge every pixel stays the same', far_same)

    # the whole-line card of the same line (no steps): the same place for every word
    dl = os.path.join(tmp, 'line')
    lp2 = run({'width': W, 'height': H, 'duration': 20, 'out_dir': dl, 'font_roots': ROOTS, 'cues': [{'a': a0, 'b': b0, 'lines': text}]}, tmp)
    whole = [p for p, _ in listing(lp2) if '/c000' in p]
    ok('a line without steps is one card, as before', len(whole) == 1 and whole[0].endswith('c000.png'))
    L = np.asarray(Image.open(whole[0]).convert('RGBA')).astype(np.int16)
    F = ims[-1]
    d = np.abs(L - F).max(axis=2)
    n_diff = int((d > 0).sum())
    n_big = int((d > 48).sum())
    ink = L[..., 3] > 0
    ok('the last step is the whole line, pixel for pixel (pixels differing: %d of %d drawn; most: %d levels)' % (n_diff, int(ink.sum()), int(d.max())), n_diff == 0)
    # the words' places: the drawn columns of each row match the whole line's within a pixel
    def cols(im):
        a = im[..., 3] > 128
        ys = np.nonzero(a.any(axis=1))[0]
        xs = np.nonzero(a.any(axis=0))[0]
        return ys.min(), ys.max(), xs.min(), xs.max()
    cl, cf = cols(L), cols(F)
    ok('the drawn block is in the same place (whole line %s, last step %s)' % (cl, cf), all(abs(int(x) - int(y)) <= 1 for x, y in zip(cl, cf)))
    first_word = ims[0][..., 3] == 255
    ok('the first word is in the same place in every step', all((im[first_word] == ims[0][first_word]).all() for im in ims))

    # ---- fade in: a ramp of strengths, one card a frame, then the full card as before
    ramp = [0.25, 0.5, 0.75]
    jl = {'width': W, 'height': H, 'duration': 20, 'font_roots': ROOTS}
    # with "fps" but no "fade" on any cue: the very list and cards of before
    lp_plain = run(dict(jl, out_dir=os.path.join(tmp, 'p2'), fps=24, cues=[{'a': a0, 'b': b0, 'lines': text}]), tmp)
    ok('no fade: the same list as before', [(os.path.basename(p), d) for p, d in listing(lp_plain)] == [(os.path.basename(p), d) for p, d in listing(lp2)])
    lp3 = run(dict(jl, out_dir=os.path.join(tmp, 'fl'), fps=24, cues=[{'a': a0, 'b': b0, 'lines': text, 'fade': ramp}]), tmp)
    it3 = listing(lp3)
    fcards = [(p, d) for p, d in it3 if '/c000-f' in p]
    ok('a whole line fading: one card a frame for the ramp (%d)' % len(fcards), len(fcards) == 3 and all(abs(d - 1 / fps) < 2e-6 for _, d in fcards))
    full = [(p, d) for p, d in it3 if p.endswith('/c000.png')]
    ok('then the full card to the line\'s end', len(full) == 1 and abs(full[0][1] - (30 - 3) / fps) < 2e-6)
    ok('the line still starts and ends where it did', abs(sum(d for p, d in it3 if '/c000' in p) - 30 / fps) < 3e-6)
    Lf = np.asarray(Image.open(full[0][0]).convert('RGBA')).astype(np.float64)
    ok('the full card is the card of before, pixel for pixel', (Lf == L).all())
    for (p, _), s in zip(fcards, ramp):
        P = np.asarray(Image.open(p).convert('RGBA')).astype(np.float64)
        ok('the frame at %.2f: alpha is the card\'s at that strength, colour the same' % s,
           np.abs(P[..., 3] - np.round(Lf[..., 3] * s)).max() <= 1 and (np.abs(P[..., :3] - Lf[..., :3])[(Lf[..., 3] >= 64)]).max() <= 2)
    # a piece of the phone's stream that starts inside the line, 2 frames after it: the fade goes on where it was
    lp4 = run(dict(jl, out_dir=os.path.join(tmp, 'fw'), fps=24, cues=[{'a': -2 / fps, 'b': 28 / fps, 'lines': text, 'fade': ramp}]), tmp)
    it4 = listing(lp4)
    ok('a line cut at 0 two frames into its fade: only the 0.75 frame, then full', [os.path.basename(p) for p, _ in it4][:2] == ['c000-f2.png', 'c000.png'] and abs(it4[0][1] - 1 / fps) < 2e-6, str([(os.path.basename(p), d) for p, d in it4[:3]]))
    # word by word fading: each step's new words faint over the step before; what was shown stays as it was. The ramp
    # of a step shorter than the fade is shortened to it, as the harness gives it (wordSubs.ts fadeRamp): 3 frames apart
    # [1/3, 2/3], the last step (4 frames to the line's end) [0.25, 0.5, 0.75]
    lens = [(steps[k + 1]['fr'] if k + 1 < len(steps) else 30) - st['fr'] for k, st in enumerate(steps)]
    fsteps = [dict(st, fade=[round((j + 1) / min(4, ln), 6) for j in range(min(4, ln) - 1)]) for st, ln in zip(cue_steps, lens)]
    lp5 = run(dict(jl, out_dir=os.path.join(tmp, 'fwd'), fps=24, cues=[{'a': a0, 'b': b0, 'lines': text, 'steps': fsteps}]), tmp)
    it5 = listing(lp5)
    st1 = [p for p, _ in it5 if '/c000-01-f' in p]
    ok('word by word: a step 3 frames long gets a ramp of 2 frames, full on its last (step 2: %d cards)' % len(st1), len(st1) == 2)
    full_steps = [p for p, _ in it5 if '/c000-' in p and '-f' not in os.path.basename(p)]
    ok('the full step cards are the ones of before', len(full_steps) == len(ims) and all((np.asarray(Image.open(p).convert('RGBA')).astype(np.int16) == ims[k]).all() for k, p in enumerate(full_steps)))
    A0, A1 = ims[0], ims[1]
    solid0 = A0[..., 3] == 255
    P1 = np.asarray(Image.open(st1[0]).convert('RGBA')).astype(np.int16)
    ok('a third of the way into word 2: the first word exactly as it was', (P1[solid0] == A0[solid0]).all())
    new = (A1[..., 3] == 255) & (A0[..., 3] == 0)
    ok('a third of the way into word 2: its letters at a third', np.abs(P1[new][:, 3] - 85).max() <= 1, str(np.unique(P1[new][:, 3])[:5]))
    ok('no fade on the steps: the list without fade is the list of before', [(os.path.basename(p), d) for p, d in listing(run(dict(jl, out_dir=os.path.join(tmp, 'w2'), fps=24, cues=[{'a': a0, 'b': b0, 'lines': text, 'steps': cue_steps}]), tmp))] == [(os.path.basename(p), d) for p, d in items])

    save = arg('--save')
    if save:
        os.makedirs(save, exist_ok=True)
        picks = [0, len(cards) // 2, len(cards) - 1]
        for k in picks:
            # on a dark frame so the card can be seen
            bg = Image.new('RGBA', (W, H), (40, 44, 52, 255))
            im = Image.alpha_composite(bg, Image.open(cards[k]).convert('RGBA')).convert('RGB')
            y = int(H * 0.79) - int(round(46 * W / 1080) * 1.22) * 3
            im = im.crop((0, max(0, y - 40), W, min(H, int(H * 0.79) + 60)))
            nm = os.path.join(save, 'step-%02d-of-%02d-%d-words.png' % (k + 1, len(cards), steps[k]['n']))
            im.save(nm)
            print('saved ' + nm)
    # the same on other lines, whose rows round differently when centred: the last step is the whole line exactly
    for other in (['Are you saying you mean', 'to row out alone tonight?'], ['Do you say you want', 'the lamp lit at noon?'], ['Well, I never said that,', 'did I, Maren?']):
        do = os.path.join(tmp, 'other-%d' % len(other[0]))
        nw = len(' '.join(other).split())
        lw = run({'width': W, 'height': H, 'duration': 20, 'out_dir': do + '-w', 'font_roots': ROOTS, 'cues': [{'a': a0, 'b': b0, 'lines': other, 'steps': [{'a': round(a0 + (2 + 2 * i) / fps, 6), 'n': i + 1} for i in range(nw)]}]}, tmp)
        ll = run({'width': W, 'height': H, 'duration': 20, 'out_dir': do + '-l', 'font_roots': ROOTS, 'cues': [{'a': a0, 'b': b0, 'lines': other}]}, tmp)
        lastw = [p for p, _ in listing(lw) if '/c000-' in p][-1]
        wl = [p for p, _ in listing(ll) if '/c000' in p][0]
        dd = np.abs(np.asarray(Image.open(lastw).convert('RGBA')).astype(np.int16) - np.asarray(Image.open(wl).convert('RGBA')).astype(np.int16))
        ok('"%s / %s": the last step is the whole line, pixel for pixel' % tuple(other), int((dd.max(axis=2) > 0).sum()) == 0, '%d pixels differ' % int((dd.max(axis=2) > 0).sum()))
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print('%s: %d failed' % ('FAIL' if fails else 'ok', len(fails)))
sys.exit(1 if fails else 0)
