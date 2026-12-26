"""The pictures the judge of a finished Blender take looks at (the app's recipe recipes/qc-critic.md, "A Blender take"):

    python tools/blender/judge_pack.py --film <film> --id <G> --take <N>
    python tools/blender/judge_pack.py --film <film> --id <G> --take <N> --pack b      for a second look, by another judge: other frames of the same moments
    python tools/blender/judge_pack.py --film <film> --id <G> --take <N> --frames 81,82 [--crop face:ANNA | --crop x,y,w,h]

The first makes the pack in <film>/scratch.nosync/judge/<G>-take<N>/ and prints its list, a line a picture:
    overview-<k>.jpg          the whole take, two frames a second, 16 to a sheet: where to look, never what to grade
    full-<frame>.jpg          the first and the last frame of each shot, 720 x 1280, the two sides of every cut; the middles too up to 12
    move-<k>.jpg              8 frames, every second one: at each shot's largest change, across a still stretch, at the moves the
                              scene's record names, then at the next largest changes, as many as there are tokens for
    mouth-<TAG>-<k>.jpg       every frame of the lines TAG speaks, 24 to a sheet, each with its cue's letter and its word
    listens-<TAG>-<k>.jpg     TAG's mouth in every fourth frame in which it has no line: a mouth that moves there is a fault
The list also names, by their frames, the still stretches, the next largest changes that are on no tile, and frames that differ from
both their neighbours.
    pack.json                 every tile's frame, second, shot, line, cue and word; what was missing; the picture tokens
    numbers.txt               what take_check.py measured on the take's own scene file, a line a number: read after the pictures
The second adds up to 4 frames to a pack, whole or cropped (x, y, w, h as parts of the picture, 0 to 1).

Frames are counted from 1, as Blender does: frame f is on screen from (f - 1) / fps s. Every tile is taken by counting the
decoded frames from the clip's start, never by seeking. The shots are the scene's own (the render's record), not guessed from
the picture. Where a head is comes from the render's <G>-facts.json, which measures it at each shot's start, middle and end and
at the previz panels: a mouth's tile takes in all of those with room to spare, so it is wide.
Works with less: with no cue file, no transcript, no record or no facts it makes what it can and says what is missing. It only
reads the take's folder. A look may cost 100,000 picture tokens (LIMIT); over that the listening
mouths and the strips get fewer (SAVINGS), and what is then still left out is named.
Exit codes: 0 written, 1 refused, 2 no film, no such scene id or no such take. Pillow, numpy, ffmpeg and ffprobe on the PATH.
Tested by tools/blender/test_judge_pack.py."""
import argparse, itertools, json, math, os, re, subprocess, sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE] + [os.path.join(os.path.dirname(HERE), d) for d in ('lib', 'previz')]
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import filehash, filmpath, scene_id, take_check
from dialogue import Refused
from judge_report import fault_list, folder_for
from kit import moods
from kit.film import Film
from take import clip_of, journal_of, load, stem, takes, write

LIMIT = 100000           # picture tokens in one look
EXTRA = 4                # frames the judge may ask for on top
LONGEST = 2000           # px: a longer side is made smaller when a picture is read
GAP, BAND = 4, 18        # px between two tiles; the strip over a tile that says its frame, so no word lies on the picture
FULL, MOVES = 12, 10     # full frames up to which the middles of the shots are shown too; the most movement strips, unless there are more shots
GAPS = 3                 # strips on top for a take with its own numbers, on the longest stretches no strip shows: a torn body or a covered face has no number
OTHERS = 5               # largest changes named that are on no tile
STRIP, STEP = 8, 2       # a movement strip's tiles, and the frames from one to the next
STILL = 12               # frames: a shorter stretch without a change is no still one
CELL, CHANGED, FEW = 10, 1.0, 0.03     # still: under FEW of the picture's cells (CELL px of a 160 px picture) change by more than CHANGED of 255 from
                         # one frame to the next. A mouth that moves alone is under it, a breath or a sway is not (measured on 12 clips)
STAYS = 0.005            # of the picture's height: a head or a hand that moves less stays where it is (a starting value: it rests on one frozen clip)
ASKS = ('hand_depth', 'hand_rests', 'prop_depth', 'face_covered', 'arm_twist', 'arm_out', 'foot_slide', 'foot_height', 'jump', 'talks_still')      # the numbers past whose limit a movement strip shows the worst frame
EARLY = 2                # frames of a mouth before its line and after it: whether it opens late or stays open
MOUTH = (240, 148)       # px of a mouth's tile
ROOM = 0.06              # of the head's height (its hat too): the room over and under every place the facts give for a face; at its sides twice that
# what a pack that is over LIMIT gives up, in this order
SHOWN = 2 / 3            # of its size: a full frame; one of the EXTRA is whole
SAVINGS = ({'listens': 8}, {'moves': 6, 'strip': 0.75})      # then movement strips, the smallest change first


def tokens(w, h):
    """what a picture costs a Claude model: a token for each 28 px square, begun ones too"""
    return math.ceil(w / 28) * math.ceil(h / 28)


def smaller(w, h, longest):
    k = min(1, longest / max(w, h)); return max(1, round(w * k)), max(1, round(h * k))


# ---- the take, as its files say it

def frames_of(clip, size=None, pix='gray'):
    """the clip's frames, one after the other from the first, as arrays; size: (w, h), small, and grey unless pix is rgb24"""
    w, h = size or probe(clip)[:2]
    p = subprocess.Popen(['ffmpeg', '-v', 'error', '-i', clip, '-an', '-vf', f'scale={w}:{h}:flags=area,format={pix}' if size else 'format=rgb24', '-fps_mode', 'passthrough',
                          '-f', 'rawvideo', '-'], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE)
    shape = (h, w) if size and pix == 'gray' else (h, w, 3); n = int(np.prod(shape))
    with p.stdout:
        while len(b := p.stdout.read(n)) == n: yield np.frombuffer(b, np.uint8).reshape(shape)
    if p.wait(): raise Refused(1, f'ffmpeg could not read {clip}')


def probe(clip):
    r = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height,r_frame_rate', '-of', 'json', clip], capture_output=True, text=True)
    s = (json.loads(r.stdout or '{}').get('streams') or [None])[0]
    if not s: raise Refused(1, f'{clip} is no clip with a picture')
    a, b = s['r_frame_rate'].split('/'); return s['width'], s['height'], float(a) / float(b)


def plain(tag): return ' '.join(str(tag or '').replace('_', ' ').upper().split())


def read_take(film, gid, n):
    """what the pictures are made from: the clip, its shots, who speaks when, each mouth's cues, where the heads are; and what is missing"""
    try: F = filmpath.film_dir(film, who='judge_pack.py')
    except SystemExit as e: raise Refused(2, re.sub(r'^judge_pack\.py: ', '', str(e.code)))
    G = scene_id.scene_id_key(gid)
    if not G: raise Refused(2, f'{gid!r} is not a scene id (S3, S3b, S3.1)')
    gd = Film(F).generation_dir(G); folder = takes(gd).get(n)
    clip = folder and clip_of(folder)
    if not clip or not os.path.isfile(clip): raise Refused(2, f'{G} has no take {n} with a clip')
    w, h, fps = probe(clip); missing = []
    J = load(journal_of(folder)) or {}
    plan = load(os.path.join(F, J['beauty'][:-4] + '.json')) if J.get('beauty') else None
    sha1 = filehash.sha1(clip); beside = lambda x: (lambda d: d if d and d.get('clip_sha1') == sha1 else None)(load(os.path.join(folder, f'{stem(folder)}-{x}.json')))
    counted, heads = beside('numbers'), (beside('heads') or {}).get('heads')
    if not counted: missing.append('the take\'s own numbers (tools/blender/take_check.py): whether a hand is in a body or in front of it, and whether a foot stands, was not measured')
    # the head places: every frame's from the take's own scene file; else the beauty run's, else the previz's, when they were measured on the scene this take shows
    same = lambda d: {os.path.basename(k): v for k, v in (d.get('built_from') or {}).items()}
    found = [d for d in (load(os.path.join(F, 'previz', G, *p, f'{G}-facts.json')) for p in (['beauty'], [])) if d]
    facts = next((d for d in found if plan and same(d) == same(plan)), found[0] if found else None)
    if heads: pass
    elif not facts: missing.append('the scene\'s facts (where the heads are): no mouth strips, and no measure of a still stretch')
    elif plan and same(facts) != same(plan): missing.append('this take\'s own facts: the scene was built again since, so a mouth may lie outside its tile')
    cuts = load(os.path.join(folder, 'cuts.json'))
    if plan: starts = [(str(s['label']), s['t0']) for s in plan['shot_plan']]
    elif facts: starts = [(str(s['id']), s['t0']) for s in facts['shots']]
    else: starts = [(str(i + 1), t) for i, t in enumerate([0] + list((cuts or {}).get('cuts') or []))]
    if not plan: missing.append('the render\'s own record: the shots are ' + ('the scene\'s as it is now, which may have changed since' if facts else 'cuts.json\'s' if cuts else 'not known, and the take is looked at as one'))
    track = load(os.path.join(gd, 'blender', f'{G}-dialogue.json')); wav = os.path.join(gd, 'blender', f'{G}-dialogue.wav'); other = False
    if track is None: missing.append('the dialogue track\'s record (who speaks when): no mouth strips')
    elif J.get('wav_sha1') and not os.path.exists(wav): missing.append('the dialogue track\'s sound: whether its record is still this take\'s can\'t be told')
    elif J.get('wav_sha1') and filehash.sha1(wav) != J['wav_sha1']:
        other = True; missing.append('the sound this take was made with: the scene\'s dialogue was made again since, so lines and words may be off, and nobody is shown listening')
    lines = (track or {}).get('lines') or []; mouths = {}; lacks = {'who speaks when'} if track is None or other else set()
    lip = ((plan or {}).get('beauty') or {}).get('lipsync'); summed = J.get('cues_sha1')
    for c in sorted({l['character'] for l in lines}):
        p = os.path.join(gd, 'blender', f'{G}-mouth-{c}.json'); at = os.path.relpath(p, F); mouths[c] = load(p)
        # letters of another run would call a right mouth wrong
        why = 'there are none' if not mouths[c] else 'this take was rendered without mouth cues' if lip and at not in (lip.get('cues') or []) \
            else 'they were made again since this take' if other or (summed is not None and summed.get(at) != filehash.sha1(p)) else None
        if why: mouths[c] = None; lacks.add('mouth cues'); missing.append(f'{c}\'s mouth cues: {why}, so its tiles have no letters')
    if summed is None and any(mouths.values()): missing.append('which mouth cues this take was made with (it wasn\'t noted): the letters may be a later run\'s')
    heard = load(os.path.join(folder, 'stt.json'))
    if lines and heard is None:
        lacks.add('transcript'); missing.append('the transcript (Whisper): the words are spread over their lines, so they may be a few frames off')
    cast = ((plan or {}).get('beauty') or {}).get('cast') or {}; tag_of = {c['cid']: t for t, c in cast.items()}; film = Film(F)
    def tag(l):
        named = film.fits(l['who'], l['character']); shown = [t for t in named if t in cast]
        return next((t for t in shown if cast[t]['cid'] == l['character']), None) or tag_of.get(l['character']) or (shown or named or [l['who']])[0]
    return dict(record=(plan or {}).get('shots'), F=F, G=G, take=n, clip=clip, name=stem(folder), size=(w, h), fps=fps, starts=starts, lines=lines, mouths=mouths, heard=heard,
                listens=track is not None and not other, facts=facts, camera=[str(s['id']) for s in (plan or facts or {}).get('shots') or [] if isinstance(s, dict) and (s.get('move') or s.get('handheld'))], who={l['character']: tag(l) for l in lines}, moves=(plan or {}).get('moves') or [], lacks=lacks if facts or heads else lacks | {'mouth strips'}, counted=counted, heads=heads, clip_sha1=sha1,
                redraw=((((plan or {}).get('beauty') or {}).get('look') or {}).get('drawn') or {}).get('redraw') or 0, planned=(plan or {}).get('frames'), missing=missing, feels=(plan or {}).get('feels') or [])


def changes(clip, size):
    """for each frame: the mean change of the whole picture from the one before (0 to 255), the share of its cells that changed, and how
    much it stands out from both its neighbours, which are alike (a blink of light; under 0 in any steady movement)"""
    w, h = (max(CELL, round(160 * s / max(size) / CELL) * CELL) for s in size); last = before = None; mean, share, blink = [], [], []
    for f in frames_of(clip, (w, h)):
        f = f.astype(np.int16); d = np.abs(f - last) if last is not None else np.zeros((h, w), np.int16)
        if before is not None: blink[-1] = min(mean[-1], float(d.mean())) - float(np.abs(f - before).mean())
        mean.append(float(d.mean())); share.append(float((d.reshape(h // CELL, CELL, w // CELL, CELL).mean((1, 3)) > CHANGED).mean())); blink.append(0.0)
        last, before = f, last
    return mean, share, blink


def without_redraws(shots, each, redraw):
    """changes()' mean or share with a hand-drawn line's own part taken out (the style's outline.redraw: every that many frames all lines are drawn
    anew, on purpose): on those frames, what even the quietest of them in the shot has over its quietest other frame. So the largest change is
    a movement's again, and a body that stands still under a moving line stands still"""
    out = list(each)
    for _, a, b in shots if redraw else ():
        new = {f for f in range(a + 1, b + 1) if (f - 1) % redraw == 0}; rest = [each[f - 1] for f in range(a + 1, b + 1) if f not in new]
        if not new or not rest and redraw > 1: continue          # (a shot too short to tell the two apart stays as it was measured)
        extra = max(0.0, min(each[f - 1] for f in new) - min(rest, default=0.0))
        for f in new: out[f - 1] = each[f - 1] - extra
    return out


def track(first, frames, box):
    """[(dx, dy)] for each of the frames: how far what the first one shows in the box (x0, y0, x1, y1) has moved, in px, looked for up to
    a twentieth of the picture away (the smallest squared difference, by Fourier transform)"""
    H, W = first.shape; x0, y0, x1, y1 = (int(round(v)) for v in box); r = max(4, H // 20); out = []
    a = first[y0:y1, x0:x1].astype(np.float64); X0, Y0, X1, Y1 = max(0, x0 - r), max(0, y0 - r), min(W, x1 + r), min(H, y1 + r)
    size = (Y1 - Y0, X1 - X0); mask = np.fft.rfft2(np.ones_like(a), size).conj(); A = np.fft.rfft2(a, size).conj(); rows, cols = size[0] - a.shape[0] + 1, size[1] - a.shape[1] + 1
    for f in frames:
        b = f[Y0:Y1, X0:X1].astype(np.float64)
        d = (np.fft.irfft2(np.fft.rfft2(b * b) * mask, size) - 2 * np.fft.irfft2(np.fft.rfft2(b) * A, size))[:rows, :cols]
        y, x = np.unravel_index(int(d.argmin()), d.shape); out.append((int(x) + X0 - x0, int(y) + Y0 - y0))
    return np.array(out)


def spread(at):
    """how far apart the outermost of the places lie"""
    return float(np.hypot(*(at.max(0) - at.min(0))))


def heads_and_hands(T, a, b):
    """{(plain tag, 'head' | 'hands'): [boxes, parts of the picture's height]} of whom the facts see in frames a to b, at the moment
    nearest to them. A head's box is what lies over its eyes: neither a mouth nor an eyelid is in it"""
    out = {}; W, H = T['size']; tall = (T['facts'] or {}).get('res', [0, 1])[1]; at = lambda m: m['t'] * T['fps'] + 1; mid = (a + b) / 2
    ms = [m for s in (T['facts'] or {}).get('shots') or [] for m in s['moments'] if s['t0'] * T['fps'] + 0.5 <= mid <= s['t1'] * T['fps'] + 1]
    if not ms: return out
    m = min(ms, key=lambda m: abs(at(m) - mid))
    for name, d in m['figures'].items():
        if name.startswith('_') or not d.get('in_frame') or d['head'][2] <= 0: continue
        hp = d['head_px'] / tall; asp = W / H; (hx, hy), (_, ey) = d['head'][:2], d['eyes'][:2]
        out[plain(name), 'head'] = [(hx * asp - 0.25 * hp, min(hy, ey) - 0.35 * hp, hx * asp + 0.25 * hp, ey - 0.1 * hp)]
        hands = [(x * asp - 0.1 * hp, y - 0.1 * hp, x * asp + 0.1 * hp, y + 0.1 * hp) for h in (d.get('hands') or {}).values() if h.get('in_frame') and not h.get('covered') for x, y in [h['at'][:2]]]
        if hands: out[plain(name), 'hands'] = hands
    return out


def stays(T, stretches):
    """for each still stretch: {frames, moved: {who: {head, hands}} in px of the clip, at most, still: the first and last frame of its longest
    part in which no head and no hand moves by more than STAYS}. None where the facts name nobody"""
    W, H = T['size']; k = min(1, 960 / H); size = round(W * k), round(H * k); out = []
    looks = [(s, {who: [box for box in boxes if box[2] > 0 and box[3] > 0] for who, boxes in heads_and_hands(T, *s).items()}) for s in stretches]
    if not any(b for _, b in looks): return [None] * len(stretches)
    wanted = {f for (a, b), boxes in looks if boxes for f in range(a, b + 1)}; seen = {f: x for f, x in enumerate(frames_of(T['clip'], size), 1) if f in wanted}
    for (a, b), boxes in looks:
        ways = {}
        for who, bs in boxes.items():
            for x0, y0, x1, y1 in bs:
                box = tuple(min(max(0, v * size[1]), m) for v, m in ((x0, size[0]), (y0, size[1]), (x1, size[0]), (y1, size[1])))
                if box[2] - box[0] >= 8 and box[3] - box[1] >= 8: ways.setdefault(who, []).append(track(seen[a], [seen[f] for f in range(a, b + 1)], box))
        if not ways: out.append(None); continue
        every = [w for ws in ways.values() for w in ws]; best = (0, a, a); i = 0
        for j in range(b - a + 1):
            while any(spread(w[i:j + 1]) > STAYS * size[1] for w in every): i += 1
            best = max(best, (j - i + 1, -(a + i), a + j))
        moved = {}
        for (who, part), ws in ways.items(): moved.setdefault(who, {})[part] = round(max(spread(w) for w in ws) / k)
        out.append(dict(moved=moved, still=[-best[1], best[2]]))
    return out


# ---- which frames go on which picture (frames from 1)

def shots_of(T, n):
    """[(label, first frame, last frame)]: a shot that starts at second t starts on the frame shown then. A shot whose camera cuts inside it is one row a view:
    1a, 1b. No strip lies across such a cut, and both its sides are shown, as at any other"""
    first = [min(n, round(t * T['fps']) + 1) for _, t in T['starts']]
    rows, T['of'], _ = take_check.views([(l, a, b - 1) for (l, _), a, b in zip(T['starts'], first, first[1:] + [n + 1]) if b > a], T.get('record')); return rows


def own(T, label):
    """the shot a view belongs to: 1b is one of shot 1's"""
    return T['of'].get(label, label)


def full_frames(shots, other=False):
    """each shot's first and last (the two sides of every cut), and the middles while there are FULL at most (other: a third of the way in)"""
    ends = {f for _, a, b in shots for f in (a, b)}; middles = {a + (b - a) // (3 if other else 2) for _, a, b in shots}
    return sorted(ends | middles if len(ends | middles) <= FULL else ends)


def strip_at(f, a, b):
    """a strip's frames with f in it, inside the shot a to b"""
    lo = max(a, min(f - 3 * STEP, b - (STRIP - 1) * STEP))
    if (f - lo) % STEP: lo += 1 if lo == a else -1
    return list(range(lo, min(b, lo + (STRIP - 1) * STEP) + 1, STEP))


def still_stretches(shots, share):
    """[(first, last)] of the runs of STILL frames or more, each in one shot, that hardly differ from one another"""
    out = []
    for _, a, b in shots:
        since = a
        for f in range(a + 1, b + 2):
            if f <= b and share[f - 1] < FEW: continue
            if f - since >= STILL: out.append((since, f - 1))
            since = f
    return out


def movement(T, shots, mean, share, most=MOVES, more=0, still=None, gaps=0, must=None):
    """[(frames, why, how much changes there)] of the movement strips: one a shot at least, and more on top while there are frames on none. must: frames that have
    to lie in a strip, between two of its tiles: a first look named them, and this one isn't told.
    The others then stand a frame on, so that they show what the first look's didn't"""
    out = []; n = shots[-1][2]; most = max(most, len(shots)); fps = T['fps']
    want = min(most, max(len(shots), round(6 * n / fps / 15)))
    shot = lambda f: next(s for s in shots if s[1] <= f <= s[2])
    seen = lambda f: next((s for s in out if s[0][0] <= f <= s[0][-1]), None)
    # (a shot's first frame differs from the one before by the cut)
    peak = lambda fs: max((f for f in fs if f != shot(f)[1]), key=lambda f: mean[f - 1], default=None)
    def add(f, why):
        there = f and seen(f)
        if there: there[1] += '; ' * bool(there[1]) + why
        elif f and len(out) < most: out.append([strip_at(f, *shot(f)[1:]), why, mean[f - 1]])
    for f in must or ():
        if not seen(f): a, b = shot(f)[1:]; fs = strip_at(f, a, b); on = 1 if fs[-1] < b else -1 if fs[0] > a else 0; out.append([[g + on * (f in fs) for g in fs], '', math.inf])
    for l, a, b in shots:
        f = peak(range(a, b + 1)); add(f or a, f'the largest change in shot {l}' + (f', at frame {f}' if f else ''))
    # the longest still stretch, one that is more than the take's last second before any other
    still = max(still_stretches(shots, share) if still is None else still, key=lambda s: (s[0] <= n - round(fps), s[1] - s[0]), default=None)
    if still and len(out) < most:
        a, b = still
        out.append([sorted({round(a + (b - a) * k / (STRIP - 1)) for k in range(STRIP)}), f'the still stretch from frame {a} to {b}', math.inf])
    for x in (T.get('counted') or {}).get('numbers') or []:
        if not x['ok'] and x['name'] in ASKS: add(x['frame'], f'a number asks about frame {x["frame"]}')
    for m in T['moves']:
        a, b = (min(n, max(1, round(t * fps) + 1)) for t in m['t'])
        add(peak(range(a, b + 1)), f'{m.get("who", "")} {m.get("what", "")}'.strip())
    gap = lambda f: (max([shot(f)[1]] + [s[0][-1] + 1 for s in out if s[0][-1] < f]), min([shot(f)[2]] + [s[0][0] - 1 for s in out if s[0][0] > f]))
    for _ in range(max(0, want - len(out)) + more):          # the largest change on no strip, and as many frames round it as are on none
        free = {f: gap(f) for f in range(1, n + 1) if not seen(f)}
        f = peak([f for f, (a, b) in free.items() if b - a >= 2 * STEP - 1])          # (one or two frames between two strips are no strip)
        if not f: break
        a, b = free[f]
        out.append([strip_at(f, a, b), f'the next largest change, at frame {f}', mean[f - 1]])
    for _ in range(gaps):                                    # the middle of the longest stretch on no strip
        free = {gap(f) for f in range(1, n + 1) if not seen(f)}; a, b = max(free, key=lambda g: (g[1] - g[0], -g[0]), default=(0, 0))
        if b - a < 2 * STEP - 1: break
        out.append([strip_at((a + b) // 2, a, b), 'a stretch between the others', 0.0])
    kept = [s for s in out if s[2] == math.inf]; taken = {f for s in kept for f in s[0]}
    for s in out if must is not None else ():
        if any(s is k for k in kept): taken |= set(s[0]); continue
        for on in (1, -1):
            fs = [f + on for f in s[0]]
            if shot(s[0][0])[1] <= fs[0] and fs[-1] <= shot(s[0][0])[2] and not taken & set(fs): s[0] = fs; break
        taken |= set(s[0])
    for s in out: s[1] = s[1] or 'a stretch between the others'
    return sorted(out, key=lambda s: s[0])


def other_changes(shots, mean, shown):
    """the OTHERS largest changes on no tile (shown: the frames on one), each larger than the one before it and after it"""
    usual = sorted(mean)[len(mean) // 2]; at = lambda f: mean[f - 1]
    top = [f for _, a, b in shots for f in range(a + 1, b + 1) if f not in shown and at(f) > usual
           and all(at(f) >= at(g) for g in (f - 1, f + 1) if a < g <= b)]
    return sorted(sorted(top, key=lambda f: -at(f))[:OTHERS])


def blinks(shots, blink):
    """the OTHERS frames that stand out most from both their neighbours, where that is a change the eye can see"""
    top = [f for _, a, b in shots for f in range(a + 1, b) if blink[f - 1] > CHANGED]
    return sorted(sorted(top, key=lambda f: -blink[f - 1])[:OTHERS])


def left_out(pictures, shots):
    """what the brief promises of every shot and this pack has no room for"""
    has = lambda kind: {t['frame'] for p in pictures if p['kind'] == kind for t in p['tiles']}; full, moves = has('full frame'), has('movement'); out = []
    for l, a, b in shots:
        gone = [w for w, there in (('its first frame', a in full), ('its last frame', b in full), ('a movement strip', any(a <= f <= b for f in moves))) if not there]
        if gone: out.append(f'shot {l}: {", ".join(gone)}')
    return out


def head_boxes(T, shots):
    """{(shot, plain tag): the box (x0, y0, x1, y1) in px that holds the mouth in every moment the facts measured in that shot, with
    room round it}. A mouth lies between the eyes and the chin, under the eyes also when the head turns"""
    W, H = T['size']; out = {}; tag = {}
    for s in (T['facts'] or {}).get('shots') or []:
        for m in s['moments']:
            for name, d in m['figures'].items():
                if name.startswith('_') or not d.get('in_frame') or d['head'][2] <= 0: continue
                hp = d['head_px'] / T['facts']['res'][1] * H; r = ROOM * hp
                (hx, hy), (ex, ey) = ((d[k][0] * W, d[k][1] * H) for k in ('head', 'eyes'))
                box = (ex - 0.25 * hp - 2 * r, ey - r, ex + 0.25 * hp + 2 * r, max(hy, ey) + 0.42 * hp + r)
                k = str(s['id']), plain(name); o = out.get(k); tag[k[1]] = name
                out[k] = box if o is None else tuple(f(a, b) for f, a, b in zip((min, min, max, max), o, box))
    return {k: (*(max(0, v) for v in b[:2]), min(W, b[2]), min(H, b[3])) for k, b in out.items() if k[0] in {own(T, l) for l, *_ in shots}}, tag


def face_boxes(T, shots):
    """({(frame, plain tag): the box of the mouth}, {plain tag: its tag}): from where the head is on that very frame when the take's scene file was
    measured, so that a head that moves fast stays in its tile; else one box a shot, head_boxes()'"""
    if not T.get('heads'): at, tag = head_boxes(T, shots); return {(f, who): at[own(T, l), who] for l, a, b in shots for who in tag if (own(T, l), who) in at for f in range(a, b + 1)}, tag
    W, H = T['size']; out = {}
    for tag, frames in T['heads'].items():
        for f, (ex, ey, _, hy, tall, *_) in frames.items():
            hp = tall * H; r = ROOM * hp; ex, ey, hy = ex * W, ey * H, hy * H
            box = (max(0, ex - 0.25 * hp - 2 * r), max(0, ey - r), min(W, ex + 0.25 * hp + 2 * r), min(H, max(hy, ey) + 0.42 * hp + r))
            if box[2] - box[0] >= 8 and box[3] - box[1] >= 8: out[int(f), plain(tag)] = box
    return out, {plain(t): t for t in T['heads']}


def cue_at(cues, t): return next((c['value'] for c in cues if c['start'] <= t < c['end']), None)


def spoken_frames(T, n):
    """{character: {frame: (line id, cue, word)}}: every frame of each line, and EARLY before and after. A word is Whisper's when there
    is a transcript, else the line's words spread over the frames in which the mouth is not at rest, by their letters"""
    out = {}; fps = T['fps']; mid = lambda f: (f - 0.5) / fps
    for l in T['lines']:
        M = T['mouths'].get(l['character']) or {}; cues = M.get('cues') or []; mine = out.setdefault(l['character'], {})
        t0, t1 = next((x['sound'] for x in M.get('lines') or [] if x['id'] == l['id'] and x.get('sound')), l['speech'])
        t0, t1 = min(t0, l['speech'][0]), max(t1, l['speech'][1])       # (cues that came out late would hide the words the mouth misses)
        a, b = math.floor(t0 * fps + 1e-6) + 1, math.ceil(t1 * fps - 1e-6); word = {}
        if T['heard'] is not None:
            for x in T['heard']:
                if x.get('type', 'word') == 'word': word.update({f: x['text'] for f in range(a, b + 1) if x['start'] <= mid(f) < x['end']})
        else:
            ws = l['spoken'].split(); at = np.cumsum([len(w) + 1 for w in ws]); on = [f for f in range(a, b + 1) if cue_at(cues, mid(f)) != 'X']
            for i, f in enumerate(on): word[f] = ws[int(np.searchsorted(at, (i + 0.5) / len(on) * at[-1]))]
        for f in range(max(1, a - EARLY), min(n, b + EARLY) + 1):
            if f in mine and not a <= f <= b: continue       # (the next line's own frames win over this one's edges)
            mine[f] = (l['id'], cue_at(cues, mid(f)), word.get(f))
    return out


def plan(T, n, mean, share, save=(), more=0, gaps=0):
    """every picture of the pack: {file, kind, size, cell, tiles: [{frame, shot, ...}], ...}; save: the SAVINGS made; more, gaps: movement strips on top"""
    S = {k: v for s in save for k, v in s.items()}
    W, H = T['size']; shots = shots_of(T, n); shot = lambda f: next(l for l, a, b in shots if a <= f <= b); tall = W < H; out = []
    def sheets(name, kind, tiles, cols, rows, box, aspect, **more):
        cw = int(min((box[0] - GAP * (cols - 1)) / cols, ((box[1] - GAP * (rows - 1)) / rows - BAND) * aspect)); ch = int(cw / aspect)
        for i in range(0, len(tiles), cols * rows):
            part = tiles[i:i + cols * rows]; c, r = min(cols, len(part)), math.ceil(len(part) / cols)
            out.append(dict(file=name if '%d' not in name else name % (i // (cols * rows) + 1), kind=kind, cell=(cw, ch), cols=c,
                            size=(c * cw + (c - 1) * GAP, r * (ch + BAND) + (r - 1) * GAP), tiles=part, **more))
    tile = lambda f, **more: dict(frame=f, shot=shot(f), **more); b_ = T.get('pack') == 'b'; half = max(1, round(T['fps'] / 2))
    sheets('overview-%d.jpg', 'overview', [tile(f) for f in range(1 + b_ * (half // 2), n + 1, half)], *((8, 2) if tall else (4, 4)), (LONGEST, LONGEST), W / H)
    for f in full_frames(shots, b_):
        size = smaller(*smaller(W, H, LONGEST), SHOWN * max(smaller(W, H, LONGEST)))
        out.append(dict(file=f'full-{f:04d}.jpg', kind='full frame', size=size, tiles=[tile(f)]))
    for i, (fs, why, much) in enumerate(movement(T, shots, mean, share, S.get('moves', MOVES), more, stills(T), gaps, T.get('must'))):
        sheets(f'move-{i + 1}.jpg', 'movement', [tile(f) for f in fs], *((4, 2) if tall else (2, 4)), (round(1452 * S.get('strip', 1)), LONGEST), W / H, why=why, much=much)
    boxes, tags = face_boxes(T, shots); off = []
    said = {plain(T['who'][c]): fs for c, fs in spoken_frames(T, n).items()} if boxes else {}
    felt = {plain(c['who']): [moods.shows(w) for w in moods.frames_of(T['feels'], c['who'], T['fps'], n)] for c in T['feels']}      # as the render worked it out
    mouth = lambda who, fs: [tile(f, box=boxes[f, who], mood=felt[who][f - 1] if who in felt else None, **dict(zip(('line', 'cue', 'word'), said.get(who, {}).get(f) or ()))) for f in fs if (f, who) in boxes]
    for who, fs in sorted(said.items()):
        sheets(f'mouth-{tags.get(who, who).replace(" ", "_")}-%d.jpg', 'speaks', mouth(who, sorted(fs)), 8, 3, (1948, LONGEST), MOUTH[0] / MOUTH[1], who=who)
        gone = [f for f in sorted(fs) if (f, who) not in boxes]
        if gone: off.append(f'{who} speaks out of the picture in {len(gone)} frames from {gone[0]} to {gone[-1]}')
    for who in sorted({w for _, w in boxes}) if T['listens'] else ():        # (not known who has a line: a speaker would be shown as one who listens)
        sheets(f'listens-{tags[who]}-%d.jpg', 'listens', mouth(who, [f for f in range(1 + 2 * b_, n + 1, S.get('listens', 4)) if f not in said.get(who, {})]), 8, 3, (1948, LONGEST), MOUTH[0] / MOUTH[1], who=who)
    for p in out: p['tokens'] = tokens(*p['size'])
    return out, shots, off


# ---- the pictures

FONT = {}
def label(d, x, y, text, width):
    f = FONT.setdefault(13, ImageFont.load_default(13))
    while text and d.textlength(text, font=f) > width - 6: text = text[:-1]
    d.text((x + 3, y + 1), text, fill=(0, 0, 0), font=f)


def words_on(p, t, fps):
    """what stands over a tile: its frame, with the second on the overview, the cue, the word and what the figure feels on a mouth's"""
    if p['kind'] == 'overview': return f'{t["frame"]} · {(t["frame"] - 1) / fps:.1f} s'
    word = t.get('word') or ''
    return ' · '.join(x for x in (str(t['frame']), t.get('cue'), word if all(ord(c) < 0x250 or c in '’“”…' for c in word) else '', t.get('mood')) if x)    # (the font has Latin letters alone)


def cut_out(im, box, cell):
    """the box of a picture, fitted in a cell; wider or taller first, where the picture has it, so that it fills the cell"""
    W, H = im.size; x0, y0, x1, y1 = box; w, h = x1 - x0, y1 - y0; k = cell[0] / cell[1]
    w, h = min(W, max(w, h * k)), min(H, max(h, w / k))
    x, y = min(max(0, (x0 + x1 - w) / 2), W - w), min(max(0, (y0 + y1 - h) / 2), H - h)
    s = min(cell[0] / w, cell[1] / h); size = max(1, round(w * s)), max(1, round(h * s))
    part = im.resize(size, Image.LANCZOS, box=(x, y, x + w, y + h)); out = Image.new('RGB', cell, (0, 0, 0))
    out.paste(part, ((cell[0] - size[0]) // 2, (cell[1] - size[1]) // 2)); return out


def draw(T, pictures, folder):
    """every picture, in one pass over the clip"""
    at = {}
    for p in pictures:
        for i, t in enumerate(p['tiles']): at.setdefault(t['frame'], []).append((p, i, t))
    sheet = {}; left = {p['file']: len(p['tiles']) for p in pictures}
    for f, a in enumerate(frames_of(T['clip']), 1):
        im = Image.fromarray(a) if f in at else None
        for p, i, t in at.get(f, ()):
            if 'cell' not in p: s = im if p['size'] == im.size else im.resize(p['size'], Image.LANCZOS)
            else:
                s = sheet.setdefault(p['file'], None) or Image.new('RGB', p['size'], (255, 255, 255)); sheet[p['file']] = s
                cw, ch = p['cell']; x, y = i % p['cols'] * (cw + GAP), i // p['cols'] * (ch + BAND + GAP)
                s.paste(cut_out(im, t.get('box') or (0, 0, *im.size), p['cell']), (x, y + BAND)); label(ImageDraw.Draw(s), x, y, words_on(p, t, T['fps']), cw)
            left[p['file']] -= 1
            if not left[p['file']]: save(s, folder, p['file']); sheet.pop(p['file'], None)


def save(im, folder, name):
    im.save(os.path.join(folder, name + '.part'), 'JPEG', quality=92, subsampling=0); os.replace(os.path.join(folder, name + '.part'), os.path.join(folder, name))


def folder_of(T): return folder_for(T['F'], T['name'], T.get('pack') == 'b')


def named(T, n):
    """for a pack b: the middle of what the first look named in each shot, for each of its really bad faults. Refused without such a look"""
    from judge_redo import first_look
    R = first_look(T['F'], T['G'], T['take'])
    if not R: raise Refused(1, f'{T["name"]}: pack b is for a second look at a take that one look found really bad, and there is none')
    out = set()
    for a in R['answers']:
        if a['grade'] != 'really bad': continue
        for _, x, y in shots_of(T, n):
            fs = sorted(f for f in a['frames'] if x <= f <= y)
            if fs: out.add(fs[len(fs) // 2])
    return sorted(out)


def fit(T, n, mean, share):
    """(pictures, shots, off, their tokens, the SAVINGS made): the pack as it fits under LIMIT. What is to spare goes into more movement strips: GAPS of
    them for a take with its own numbers (every frame was measured, and a strip shows each that is past its limit), and else until every frame lies
    in one, or between two. When all the savings are not enough, movement strips go, the smallest change first; the two sides of every
    cut stay"""
    for k in range(len(SAVINGS) + 1):
        pictures, shots, off = plan(T, n, mean, share, SAVINGS[:k]); cost = sum(p['tokens'] for p in pictures)
        if cost <= LIMIT: break
    for more in itertools.count(1) if not k and not T.get('counted') else ():
        fuller = plan(T, n, mean, share, (), more)[0]; dearer = sum(p['tokens'] for p in fuller)
        if dearer > LIMIT or len(fuller) == len(pictures): break
        pictures, cost = fuller, dearer
    for gaps in range(GAPS, 0, -1) if not k and T.get('counted') else ():
        fuller = plan(T, n, mean, share, (), 0, gaps)[0]; dearer = sum(p['tokens'] for p in fuller)
        if dearer <= LIMIT: pictures, cost = fuller, dearer; break
    while cost > LIMIT and (strips := [p for p in pictures if p['kind'] == 'movement']):
        gone = min(strips, key=lambda p: p['much']); pictures.remove(gone); cost -= gone['tokens']
    if cost > LIMIT: raise Refused(1, f'{T["name"]} takes {cost:,} picture tokens at its smallest, and a look has {LIMIT:,}: the take is too long for one look')
    return pictures, shots, off, cost, SAVINGS[:k]


def pack(T):
    """the pack made, and pack.json's words"""
    mean, share, blink = changes(T['clip'], T['size']); n = len(mean); missing = list(T['missing'])
    if T['planned'] and T['planned'] != n: missing.append(f'frames: the clip has {n}, its render had {T["planned"]}')
    if T.get('pack') == 'b': T['must'] = named(T, n)
    mean, share = (without_redraws(shots_of(T, n), x, T['redraw']) for x in (mean, share))
    pictures, shots, off, cost, savings = fit(T, n, mean, share)
    counted = stills(T); still = still_stretches(shots, share) if counted is None else counted; moved = (stays(T, still) if counted is None else [as_moved(T, s) for s in T['counted']['still']]) if still else []
    folder = folder_of(T); os.makedirs(folder, exist_ok=True); was = load(os.path.join(folder, 'pack.json')) or {}; sha1 = T['clip_sha1']
    for p in was.get('pictures') or []:      # an older pack's; anything else there stays
        if os.path.isfile(os.path.join(folder, os.path.basename(p['file']))): os.remove(os.path.join(folder, os.path.basename(p['file'])))
    draw(T, pictures, folder)
    row = lambda t: [t['frame'], round((t['frame'] - 1) / T['fps'], 3), t['shot']] + ([t.get('line'), t.get('cue'), t.get('word'), t.get('mood')] if 'box' in t else [])
    saved = {'listens': 'the listening mouths every eighth frame', 'moves': 'fewer movement strips', 'strip': 'movement strips smaller'}
    record = T.get('record') if isinstance(T.get('record'), list) else []; following = [W for s in record for W in [take_check.follow_of(s)] if W]; missing += take_check.unread(record)
    J = dict(about='The pictures of one look at a finished Blender take (tools/blender/judge_pack.py). Frames are counted from 1.', generation=T['G'], take=T['take'],
             clip=os.path.relpath(T['clip'], T['F']), clip_sha1=sha1, tries=1 + (was.get('tries', 1) if (was.get('clip_sha1'), was.get('faults')) == (sha1, T['faults']) else 0), fps=T['fps'], frames=n, size=list(T['size']),
             shots=[dict(shot=l, first=a, last=b) for l, a, b in shots], tokens=cost, saved=[saved[x] for s in savings for x in s], missing=missing, off_screen=off,
             left_out=left_out(pictures, shots), lacks=sorted(T['lacks']), faults=T['faults'], camera_moves=[l for l, *_ in shots if own(T, l) in T['camera']] if counted is None else [], talks_still=[[a, b, plain(x['who'])] for x in (T['counted'] or {}).get('numbers') or [] if x['name'] == 'talks_still' for a, b in x['frames']], holds=holds(T['counted']), past=sorted({x['fault'] for x in (T['counted'] or {}).get('numbers') or [] if not x['ok'] and x['fault']}), still=[dict(first=a, last=b, **(m or {})) for (a, b), m in zip(still, moved)], other_changes=other_changes(shots, mean, {t['frame'] for p in pictures if p['kind'] in ('full frame', 'movement') for t in p['tiles']}), blinks=blinks(shots, blink),
             people=sorted({plain(t) for t in T.get('heads') or {}} | {plain(T['who'][l['character']]) for l in T['lines']} | set(face_boxes(T, shots)[1])),
             inside=[f for W in following for f in W['cuts']], camera_does=[dict(first=m['first'], last=m['last'], what=m['what']) for W in following for m in W['moves']],
             lines=[dict(id=l['id'], who=plain(T['who'][l['character']]), words=l['spoken'], first=math.floor(l['speech'][0] * T['fps'] + 1e-6) + 1, last=math.ceil(l['speech'][1] * T['fps'] - 1e-6)) for l in T['lines']],
             redraw=T['redraw'], tile=['frame', 'second', 'shot', 'line', 'cue', 'word', 'mood'], extra=[],
             pictures=[dict(file=p['file'], kind=p['kind'], **{x: p[x] for x in ('who', 'why') if x in p}, size=list(p['size']), tokens=p['tokens'], tiles=[row(t) for t in p['tiles']]) for p in pictures])
    p = os.path.join(folder, 'numbers.txt')
    if T['counted']: write(p, '\n'.join([take_check.said(x) for x in T['counted']['numbers']] + [f'not measured: {x}' for x in T['counted']['not_measured']]) + '\n')
    elif os.path.exists(p): os.remove(p)
    J['numbers'] = 'numbers.txt' if T['counted'] else None; keep(folder, J); return J


def stills(T):
    """[(first, last)] of the stretches in which nobody moves by the take's scene file, the camera's own movement taken out; None when it wasn't measured"""
    return [(s['first'], s['last']) for s in T['counted']['still']] if (T.get('counted') or {}).get('still') is not None else None


def as_moved(T, s):
    """such a stretch as stays() gives one that was measured in the picture"""
    k = T['size'][1] / T['counted']['still_px']; return dict(moved={plain(who): {part: round(px * k) for part, px in m.items()} for who, m in s['moved'].items()}, still=[s['first'], s['last']])


def holds(counted):
    """the faults of depth and contact that the numbers rule out (a flat picture can't show them, judge_report.py): everything the entry speaks of was
    measured, nothing is past a limit (for a hand at rest: past the stricter one of a hand that moves, its sure), and nothing was deep in a body where the scene file says that the picture can't show it"""
    if not counted or any('its body is too open' in x or 'not measured' in x or 'no body' in x or 'scene file is' in x for x in counted['not_measured']): return []
    of = lambda k: [x['ok'] and x['value'] <= x.get('sure', x['value']) for x in counted['numbers'] if x['fault'] == k]; who = lambda name: {x['who'] for x in counted['numbers'] if x['name'] == name}
    return [k for k in ('hand-through-body', 'feet-slide-or-float') if of(k) and all(of(k)) and k not in (counted.get('unseen') or []) and (k != 'feet-slide-or-float' or who('foot_slide') == who('foot_height'))]


def keep(folder, J):
    """pack.json, a line for each picture: hundreds of tiles are to look something up in, not to read whole"""
    lines = lambda k: '[' + ','.join('\n  ' + json.dumps(p, ensure_ascii=False) for p in J[k]) + ']'
    head = ''.join(f' {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)},\n' for k, v in J.items() if k not in ('extra', 'pictures'))
    write(os.path.join(folder, 'pack.json'), '{\n' + head + f' "extra": {lines("extra")},\n "pictures": {lines("pictures")}\n}}\n')


def said(J, folder):
    """the pack in words, a line a picture: what the judge is given"""
    out = [f'{J["generation"]} take {J["take"]}: {J["frames"]} frames at {J["fps"]:g} a second, {folder}',
           'shots: ' + ', '.join(f'{s["shot"]} (frames {s["first"]} to {s["last"]})' for s in J['shots'])]
    if J['inside']: out.append(f'the camera cuts inside a shot, on purpose, at frame{"s" * (len(J["inside"]) > 1)} {", ".join(map(str, J["inside"]))}: 1a and 1b are two views of shot 1')
    out += [f'frames {m["first"]} to {m["last"]}, on purpose: {m["what"]}' for m in J['camera_does']]
    if J.get('redraw'): out.append(f'the lines round the characters are drawn by hand and drawn anew every {J["redraw"]} frames, on purpose: that they tremble a little is no fault')
    out += [f'line {l["id"]} · {l["who"]}, frames {l["first"]} to {l["last"]}: "{l["words"]}"' for l in J['lines']]
    if len(J['people']) > 1: out.append(f'who: {", ".join(J["people"])}')
    for p in J['pictures']:
        fs = [t[0] for t in p['tiles']]; step = {b - a for a, b in zip(fs, fs[1:])}
        what = f'frame {fs[0]}' if len(fs) == 1 else f'frames {fs[0]} to {fs[-1]}' + (f', every {min(step)}' if len(step) == 1 and min(step) > 1 else '')
        out.append(f'  {p["file"]} · {what} · ' + (p.get('why') or {'full frame': f'shot {p["tiles"][0][2]}, smaller than rendered', 'speaks': f'{p.get("who")} speaks', 'listens': f'{p.get("who")} has no line'}.get(p['kind'], 'the whole take')))
    for s in J['still']:
        words = f'{"nobody moves (a mouth may)" if J["numbers"] else "hardly any change (a mouth may move)"}: frames {s["first"]} to {s["last"]}, {(s["last"] - s["first"] + 1) / J["fps"]:.1f} s'
        if s.get('moved'):
            a, b = s['still']; most = ', '.join(f'{who}\'s {part} {px} px' for who, m in s['moved'].items() for part, px in m.items())
            words += f'; no head or hand moves more than {round(STAYS * J["size"][1])} px in frames {a} to {b} ({b - a + 1} frames); at most in all of them: {most}'
        else: words += '; how far heads and hands move was not measured (the facts name nobody there)'
        out.append(words)
    out += [f'{who} speaks and does not move: frames {a} to {b}, {(b - a + 1) / J["fps"]:.1f} s' for a, b, who in J['talks_still']]
    if J['camera_moves']: out.append(f'the camera moves in shot{"s" * (len(J["camera_moves"]) > 1)} {", ".join(J["camera_moves"])}: a still body is not measured as still there, so for "frozen" go by the picture')
    if J['other_changes']: out.append('next largest changes, on no full frame or movement strip: frames ' + ', '.join(map(str, J['other_changes'])))
    if J['blinks']: out.append('unlike the frame before and the frame after (a blink of light?): frames ' + ', '.join(map(str, J['blinks'])))
    out += [f'not in the picture: {x}' for x in J['off_screen']] + [f'missing: {x}' for x in J['missing']] + [f'left out, no room: {x}' for x in J['left_out']] + [f'saved: {x}' for x in J['saved']]
    if J['numbers']: out.append(f'{J["numbers"]}: the numbers, for after the pictures')
    return out + [f'{len(J["pictures"])} pictures, {J["tokens"]:,} picture tokens of {LIMIT:,}']


def extra(T, frames, crop):
    """more frames for a pack that is there, whole or cropped: at most EXTRA in all"""
    folder = folder_of(T); J = load(os.path.join(folder, 'pack.json'))
    if not J: raise Refused(1, f'{T["name"]} has no pack yet: run this without --frames first')
    shots_of(T, J['frames'])                                 # (whose view is whose shot)
    if len(J['extra']) + len(frames) > EXTRA: raise Refused(1, f'{len(J["extra"])} of {EXTRA} extra pictures are made: a look gets no more')
    bad = [f for f in frames if not 1 <= f <= J['frames']]
    if bad: raise Refused(1, f'no frame {bad[0]}: the take has {J["frames"]}, counted from 1')
    W, H = T['size']; shots = [(s['shot'], s['first'], s['last']) for s in J['shots']]; name = ''; box = lambda f: (0, 0, W, H)
    if crop and crop.startswith('face:'):
        who = plain(crop[5:]); boxes, tags = face_boxes(T, shots); name = '-face-' + tags.get(who, who).replace(' ', '_')
        lost = next((f for f in frames if (f, who) not in boxes), None)
        if lost: raise Refused(1, f'{crop[5:]} is not in frame {lost} by the scene\'s facts ({", ".join(sorted(tags.values())) or "which name nobody"}): crop with x,y,w,h')
        def box(f):
            x0, y0, x1, y1 = boxes[f, who]; return x0, max(0, y0 - (y1 - y0) / 2), x1, y1
    elif crop:
        try: x, y, w, h = (float(v) for v in crop.split(','))
        except ValueError: raise Refused(1, '--crop is face:<TAG> or x,y,w,h, parts of the picture from 0 to 1')
        if not (0 <= x < 1 and 0 <= y < 1 and 0 < w <= 1 - x + 1e-6 and 0 < h <= 1 - y + 1e-6): raise Refused(1, f'--crop {crop} lies outside the picture (0 to 1)')
        name = '-crop-' + '-'.join(f'{100 * v:.0f}' for v in (x, y, w, h)); box = lambda f: (x * W, y * H, (x + w) * W, (y + h) * H)
    for f, a in enumerate(frames_of(T['clip']), 1):
        if f not in frames: continue
        im = Image.fromarray(a).crop([round(v) for v in box(f)]); im = im.resize(smaller(*im.size, LONGEST), Image.LANCZOS); file = f'extra-{f:04d}{name}.jpg'
        save(im, folder, file); J['extra'].append(dict(file=file, frame=f, size=list(im.size), tokens=tokens(*im.size))); print(f'  {file} · frame {f} · {im.size[0]} x {im.size[1]}, {tokens(*im.size):,} tokens')
    keep(folder, J)


def main(argv=None):
    ap = argparse.ArgumentParser(prog='judge_pack.py', description='The pictures the judge of a finished Blender take looks at.')
    ap.add_argument('--film'); ap.add_argument('--id', required=True); ap.add_argument('--take', type=int, required=True)
    ap.add_argument('--frames', help=f'more frames for a pack that is there, by number from 1 (81,82), {EXTRA} at most in all')
    ap.add_argument('--pack', choices=('a', 'b'), default='a', help='b: for a second look by another judge')
    ap.add_argument('--crop', help='with --frames: face:<TAG>, or x,y,w,h as parts of the picture')
    a = ap.parse_args(argv)
    try:
        if a.crop and not a.frames: raise Refused(1, '--crop goes with --frames')
        T = dict(read_take(a.film, a.id, a.take), pack=a.pack)
        if a.frames:
            if not re.fullmatch(r'\d+(,\d+)*', a.frames): raise Refused(1, f'--frames takes numbers: 81,82, not {a.frames}')
            extra(T, sorted({int(x) for x in a.frames.split(',')}), a.crop)
        else:
            T['faults'] = fault_list()[1]                    # (a list that isn't whole is said before anybody looks)
            print('\n'.join(said(pack(T), folder_of(T))))
    except Refused as e:
        print(f'judge_pack.py: {e}', file=sys.stderr); return e.code
    return 0


if __name__ == '__main__': sys.exit(main())
