"""The mouth and the blinks in a beauty run (#22), the third call point of kit/beauty.py.

    apply(B) -> {mode, cues}    every character's face played over the scene; what is returned is the record's lipsync

The mouth. Each character who speaks has a cue file in the generation folder's blender/, <G>-mouth-<CID>.json (tools/blender/
lipsync.py; README, Mouth cues): a letter for every moment. A figure plays the lines it says itself (speaker()). Each frame asks for the letter at its middle; the model's own
face.shapes says what that is on this face, an image of its mouth card (hh_mouth) or a mix of its shape keys. held() then
gives no shape less than the style's face.min_hold_frames, staying as near to the cues as that allows, and shows the X
shape on every frame outside the lines' sound. A character with no line rests on X for the whole scene.
The blinks (hh_blink on the lids, or the model's face.blink_key): blinks() places them EVERY s apart, from a seed made of the
scene and the character, so a take rendered again blinks the same; a scene of LEAST s or more has one at least. They go to a pause when one is near, never on a wide-open
vowel (the loud middle of a stressed word) unless nothing else is free, not over a cut, and not beside another character's.
Every key is CONSTANT, set on the keys: Blender 5 ignores the preference for new keys, and a mouth keyed so slides through
every image between two cues. How the card and the lids are shaded and drawn is kit/style.py's.
Refused, nothing rendered: a line with no dialogue track, or one made for other lines, recordings, times or length, or before a
line was recorded again; a speaker without a cue file, with a broken one, or with one that is not of this track and these
lines; a speaker whose model has no mouth that can be played. A line whose character has no model in the scene is said off
screen, and one line says so.
What a figure feels (feel(), kit/moods.py) lies over both: its mood's mouths, brows and eyes (key_moods()).
apply() works in Blender; the rest is plain Python: tools/previz/test_faces.py."""
import hashlib, json, math, os, random
from . import moods
from .film import Film, person

__all__ = []

BLINK = 0.125            # s the eyes stay shut: 3 frames at 24
EVERY = (3.0, 6.0)       # s from one blink to the next, the least and the most
EDGE = (0.5, 0.25)       # s with no blink at the scene's start (its first frame is the reel's cover) and at its end
LEAST = 3.0              # s: a scene this long has a blink, whatever the spacing drew
APART = 0.25             # s between two characters' blinks, at least, and between a blink and a laugh's shut eyes
WIDE = 'CD'              # the wide-open vowels' cues: where a word is stressed
PARTS = ('brows', 'lids', 'mouth', 'talk')     # a shape-key face's mood: its mixes (key_tracks())
TURN = 2                 # frames on each side of a line's sound its mouth goes from the pause's to the talking one's
OPEN = 'CDH'             # the letters a mood says with its open mouth on a face made before its moods had shapes of their own
STRAIN = {'X': 0.0, 'wide': 4.0, 'speech': 1.0, 'cut': 4.0}     # what a frame of a blink costs there (blinks())
PRESSED = 0.5            # held(): a heard m, b or p is the first a viewer misses, so a frame of it weighs the hold and this much more
FORBIDDEN = 1e6
WEPT = 24                                                       # pictures of tears a second (tears.py's FPS)
LATE = {'tear-l': 0.0, 'tear-r': 0.55}                          # s: the two eyes' drops don't fall together
PLAYED = ('texture', 'shape_keys')                              # the mouths this plays
MODES = ('none', 'open_close', 'shapes', 'visemes')             # record_sent.py's, from the least to the most


def letters(cues, fps):
    """The cue shown on each frame, frame 1 first: the one at the frame's middle"""
    return [c['value'] for c in cues for _ in range(int(round(c['start'] * fps)), int(round(c['end'] * fps)))]


def sounding(spans, fps, frames):
    """Whether each frame's middle is inside one of the spans (s)"""
    on = {f for a, b in spans for f in range(int(round(a * fps)), int(round(b * fps)))}
    return [f in on for f in range(frames)]


def held(want, rest, may, hold, weight=None):
    """The shape shown on each frame: want's (one a frame), but every shape held for hold frames or more, and rest on every
    frame where may is False. Of all such plays the one that leaves want on the fewest frames (each counting its weight);
    of equals, the one that changes less. rest: one shape, or a list of one a frame"""
    n = len(want); hold = min(max(1, hold), n); weight = weight or [1.0] * n; rest = rest if isinstance(rest, list) else [rest] * n
    shapes = list(dict.fromkeys(rest + want))
    total = {}                                      # total[s][f]: what showing s on the first f frames costs
    for s in shapes:
        t = total[s] = [0.0]
        for w, m, k, r in zip(want, may, weight, rest):
            t.append(t[-1] + (FORBIDDEN if not m and s != r else 0.0 if s == w else k))
    best, back = [{} for _ in range(n + 1)], [{} for _ in range(n + 1)]     # by the frames shown so far, and the last shape
    for f in range(hold, n + 1):
        for s in shapes:
            ways = [(best[f - 1][s] + total[s][f] - total[s][f - 1], 1, s)] if s in best[f - 1] else []
            if f == hold: ways.append((total[s][f], hold, None))
            elif best[f - hold]:
                p = min(best[f - hold], key=best[f - hold].get)
                ways.append((best[f - hold][p] + total[s][f] - total[s][f - hold], hold, p))
            if ways: best[f][s], *back[f][s] = min(ways, key=lambda w: (round(w[0], 6), w[1]))
    out, f, s = [], n, min(best[n], key=best[n].get)
    while f:
        k, p = back[f][s]; out = [s] * k + out; f, s = f - k, p
    return out


def changes(values):
    """[(frame, value)] where a value starts, frame 1 first"""
    return [(f, v) for f, v in enumerate(values, 1) if f == 1 or v != values[f - 2]]


def strains(said, cuts=()):
    """What a blink's frame costs on each frame: at rest nothing, in speech a little, in a wide-open vowel or at a cut a lot"""
    out = [STRAIN['X'] if c == 'X' else STRAIN['wide' if c in WIDE else 'speech'] for c in said]
    for c in cuts:                                  # (the cut's own frame, its number counted from 1, and the one before)
        for f in (c - 2, c - 1):
            if 0 <= f < len(out): out[f] += STRAIN['cut']
    return out


def blinks(seed, fps, strain, taken=()):
    """The frames the eyes shut on, for BLINK s each. Each blink comes EVERY s after the one before, near a moment drawn from
    the seed, on the frames around it that cost least (strain, strains()); never on taken's frames. A scene of LEAST s or more
    in which none falls has one all the same"""
    R = random.Random(seed); n = len(strain); shut = blink_frames(fps); lo, hi = (e * fps for e in EVERY); out = []
    first, last = int(EDGE[0] * fps) + 1, n - int(EDGE[1] * fps) - shut + 1
    def near(want, a, b):
        """the frame from a to b that costs least, one far from want more; None when taken has them all"""
        free = [f for f in range(max(first, a), min(last, b) + 1) if not any(x in taken for x in range(f, f + shut))]
        return min(free, key=lambda f: (sum(strain[f - 1:f - 1 + shut]) + 3.0 * abs(f - want) / (b - a), f), default=None)
    at = -R.uniform(0, lo)                          # the blink before the scene
    while (want := at + R.uniform(lo, hi)) <= last:
        f = near(want, int(round(at + lo)), int(at + hi)); at = at + hi if f is None else f
        if f is not None: out.append(f)
    if not out and n >= LEAST * fps: out = [f for f in [near(R.uniform(first, last), first, last)] if f is not None]
    return out


def blink_frames(fps): return max(2, int(round(BLINK * fps)))


def mix(shape):
    """A shape-key face's shape as {key: value}: a key's name is that key at 1"""
    return {shape: 1.0} if isinstance(shape, str) else dict(shape)


def over(*mixes):
    """mixes lying over each other as one: a key's weights added, 1 at most"""
    return {k: min(1.0, sum(m.get(k, 0.0) for m in mixes)) for k in dict.fromkeys(k for m in mixes for k in m)}


def names_of(blink_key):
    """a face's blink_key, one name or a list of them, as a list"""
    return [blink_key] if isinstance(blink_key, str) else list(blink_key)


# ---------------------------------------------------------------- the cue files
def _read(path, sound, again):
    """A tool's JSON file; None when there is none; Refused when it cannot be read or sound() finds it is not what it should be"""
    from .beauty import Refused
    if not os.path.isfile(path): return None
    try:
        with open(path, encoding='utf-8') as fh: data = json.load(fh)
        if sound(data): return data
    except (OSError, ValueError, KeyError, TypeError, IndexError): pass
    raise Refused('%s cannot be read as it should: %s' % (os.path.basename(path), again))


def _track(T):
    """whether a dialogue track has all that is read here"""
    return all(l['who'].upper() and l['id'] and l['character'] and l['sha1'] and l['file'] and len(l['t']) == 2 for l in T['lines']) and bool(T['wav'] and T['fps'] and T['frames'])


def _cue_file(C):
    """whether a cue file has all that is read here, a letter for every frame among it"""
    return (all(l['id'] and l['sha1'] and l['method'] and l['sound'][0] <= l['sound'][1] for l in C['lines']) and C['mode'] in MODES and bool(C['character'] and C['wav_sha1'])
            and len(letters(C['cues'], C['fps'])) == C['frames'] and {c['value'] for c in C['cues']} <= set('ABCDEFGHX'))


def _sha1(path):
    try:
        with open(path, 'rb') as fh: return hashlib.sha1(fh.read()).hexdigest()
    except OSError: return None


def speaker(line, models, film):
    """The tag of the figure in the scene who says a line of the dialogue track: the one its who names (kit/film.py Film.fits()), its
    character deciding between two, else the first with its character's model; None for one off screen. (Two tags may have one model,
    each with lines of its own)"""
    of = [t for t, m in models.items() if m['cid'] == line['character']]; named = [t for t in film.fits(line['who']) or person.whose(line['who'], dict.fromkeys(models)) if t in models]
    return next((t for t in named if t in of), None) or (named[0] if len(named) == 1 else of[0] if of else None)


def spoken(B, film):
    """({tag: its cue file's data, with only the lines that tag says}, {the names that speak off screen}); Refused. film: its folder"""
    from .beauty import Refused
    if not B.lines: return {}, set()
    d = os.path.join(B.folder, 'blender'); lipsync = 'run tools/blender/lipsync.py --id %s' % B.gen
    again = 'run tools/blender/dialogue.py --id %s, then lipsync.py' % B.gen; T = _read(os.path.join(d, '%s-dialogue.json' % B.gen), _track, again)
    if T is None: raise Refused('the scene has %d line%s and no dialogue track: %s' % (len(B.lines), 's' * (len(B.lines) != 1), again))
    as_said = lambda L: [(l['who'], l.get('text', ''), [round(float(t), 3) for t in l['t']]) for l in L]
    if as_said(T['lines']) != as_said(B.lines) or (T['fps'], T['frames']) != (B.fps, B.frames) or any(
            l.get('id') not in (None, '', t['id']) for l, t in zip(B.lines, T['lines'])):
        raise Refused('the dialogue track was made for other lines, times or length than the scene has now: %s' % again)
    for l in T['lines']:
        if _sha1(os.path.join(film, l['file'])) != l['sha1']: raise Refused('%s (%s) is not the recording the dialogue track was made from: %s' % (l['id'], l['file'], again))
    wav = _sha1(os.path.join(d, T['wav']))
    if wav is None: raise Refused('the dialogue track %s is missing: %s' % (T['wav'], again))
    F_ = Film(film); by = {l['id']: speaker(l, B.models, F_) for l in T['lines']}; out = {}
    for l in T['lines']:
        tag, cid = by[l['id']], l['character']
        if tag is None or tag in out: continue
        m = B.models[tag]; mouth = (m['data'].get('face') or {}).get('mouth'); name = '%s-mouth-%s.json' % (B.gen, cid)
        if mouth == 'bone': raise Refused('%s speaks, and the mouth of its model %s v%d is a jaw bone, which is not played yet' % (tag, m['cid'], m['version']))
        if mouth not in PLAYED: raise Refused('%s speaks, and its model %s v%d has no mouth: give it one (tools/blender/face.py)' % (tag, m['cid'], m['version']))
        C = _read(os.path.join(d, name), _cue_file, lipsync + ' again')
        if C is None: raise Refused('%s speaks and has no mouth cues (%s): %s' % (tag, name, lipsync))
        of = lambda L: sorted((x['id'], x['sha1']) for x in L)
        if (C['wav_sha1'], C['fps'], C['frames'], of(C['lines'])) != (wav, B.fps, B.frames, of(x for x in T['lines'] if x['character'] == cid)):
            raise Refused('%s\'s mouth cues (%s) are not this dialogue track\'s: %s again' % (tag, name, lipsync))
        out[tag] = dict(C, lines=[x for x in C['lines'] if by[x['id']] == tag])
    return out, {l['who'] for l in T['lines'] if by[l['id']] is None}


def play(face, cues, fps, frames, hold, feels=None):
    """(the letter each frame asks for, the shape it shows: an image's name or a mix) for a face and its cue file's data (None:
    it does not speak). feels: the mood that has the mouth on each frame (moods.shows()), None for none: its mouth where the face
    is at rest, and as it talks its own shapes. (A shape-key face's moods lie over its letters: key_tracks())"""
    lines = cues['lines'] if cues else []; may = sounding([l['sound'] for l in lines], fps, frames)
    heard = sounding([l['sound'] for l in lines if l['method'] != 'loudness'], fps, frames)           # (a loudness A is any quiet moment)
    said = [c if m else 'X' for c, m in zip(letters(cues['cues'], fps), may)] if cues else ['X'] * frames
    key = lambda v: json.dumps(v, sort_keys=True)                                     # a mix is no dict's key: its words are
    def shape(c, mood):
        m = (face.get('moods') or {}).get(mood)
        if not m: return key(face['shapes'][c])
        return key(m['mouth'] if c == 'X' else m['shapes'][c] if 'shapes' in m else m['open'] if c in OPEN else face['shapes'][c])
    feels = feels if feels and face['mouth'] == 'texture' else [None] * frames
    return said, [json.loads(k) for k in held([shape(*w) for w in zip(said, feels)], [shape('X', m) for m in feels], may, hold, [hold + PRESSED if h and c == 'A' else 1.0 for c, h in zip(said, heard)])]


def key_tracks(face, shown, felt, cues=None, fps=24, closed=None):
    """{shape key: its value on each frame} of a shape-key face: the letters shown (play()'s) and what it feels (moods.frames_of()'s)
    over them, each mood's mixes as strong as the mood is: its brows, its lids but in a blink (closed), and its mouth in the pauses,
    which goes over into the smaller one that lies under the letters (talk) TURN frames around a line's sound"""
    n = len(shown); closed = closed or [0] * n; feels = face.get('moods') or {}; loud = sounding([l['sound'] for l in cues['lines']], fps, n) if cues else [False] * n
    near = [loud[max(0, f - TURN):f + TURN + 1] for f in range(n)]; talks = [sum(w) / len(w) for w in near]
    part = lambda m, k, w: {key: v * w for key, v in feels[m][k].items()}
    frames = [over(mix(s), *(x for m, w in ws.items() if m in feels for x in (part(m, 'brows', w), part(m, 'lids', 0 if shut else w), part(m, 'mouth', w * (1 - t)), part(m, 'talk', w * t))),
                   dict.fromkeys(names_of(face.get('blink_key') or []) if shut else (), 1.0)) for s, ws, shut, t in zip(shown, felt, closed, talks)]
    names = {k for s in face['shapes'].values() for k in mix(s)} | set(names_of(face.get('blink_key') or [])) | {k for m in {m for w in felt for m in w} & set(feels) for p in PARTS for k in feels[m][p]}
    return {k: [round(f.get(k, 0.0), 3) for f in frames] for k in sorted(names)}


# ---------------------------------------------------------------- the scene
def wear(face, meshes, mood=None, open_=False, shut=False):
    """a face set as it stands, for a still: in a mood (one of its face.moods; None: at rest), its mouth open or not, its eyes shut
    or not. meshes: its hh_face ones, others are passed over. One that cries has tears. At rest nothing of a mood is seen, but for the drawn brows in a blink that would
    hide the painted ones (under_lids()). A shape-key face: its keys, on whichever of the meshes has them"""
    for o in meshes:
        if o.get('hh_face') in LATE: o['hh_tear'] = o['hh_still'] if mood and face['moods'][mood].get('tears') else 0; o.update_tag(); o.data.shape_keys.update_tag()
    if face.get('mouth') == 'shape_keys':
        at = key_tracks(dict(face, moods={mood: dict(face['moods'][mood], mouth=face['moods'][mood]['talk' if open_ else 'mouth'])} if mood else {}), [face['shapes']['D' if open_ else 'X']], [{mood: 1.0} if mood else {}], closed=[int(shut)])
        for ks in [o.data.shape_keys for o in meshes if o.data.shape_keys]:
            for kb in ks.key_blocks:
                if kb.name in at or kb.name in {k for m in (face.get('moods') or {}).values() for p in PARTS for k in m[p]}: kb.value = at.get(kb.name, [0.0])[0]
            ks.update_tag()
        for o in meshes: o.update_tag()
        return
    part = {o['hh_face']: o for o in meshes if o.get('hh_face')}; m = (face.get('moods') or {})[mood] if mood else None
    if 'mouth' in part: part['mouth']['hh_mouth'] = list(part['mouth']['hh_images']).index(m['open' if open_ else 'mouth']) if m else 0
    laughs = bool(m) and m['eyes'] == 'up' and 'smile' in part; own = not m and shut and under_lids(part)
    for kind, on in (('lids', shut and not laughs), ('smile', laughs), ('cover', bool(m) or own)):
        if kind in part: part[kind]['hh_blink'] = int(on)
    if 'brows' in part:
        for kb in part['brows'].data.shape_keys.key_blocks[1:]: kb.value = float(kb.name == ('own' if own else mood))
    for o in part.values():
        o.update_tag()
        if o.data.shape_keys: o.data.shape_keys.update_tag()


def weeps(on, fps, steps, late=0.0):
    """the picture of its tears an eye shows on each frame while on: it cries (tools/blender/tears.py: 0 none; then steps' lengths, WEPT a
    second: the water gathers, the first drop runs, drop after drop, the last of it goes). late: s this eye is behind, half of the crying at the most. Who cries on
    the first frame has done so for a while. When the crying ends the drop under way runs down; crying again before it dried goes on"""
    well, first, run, dry = steps; flows = well + first; out = [0] * len(on)
    spans = [[f, next((g for g in range(f, len(on)) if not on[g]), len(on))] for f in range(len(on)) if on[f] and (f == 0 or not on[f - 1])]
    while spans:
        a, b = spans.pop(0); wait = min(late, (b - a) / fps / 2); far = lambda f, a=a, wait=wait: (f - a) * WEPT / fps - wait * WEPT + (0 if a else flows + run)            # in pictures
        down = lambda: flows + run * max(0, math.ceil((far(b) - flows) / run)) if far(b) > 0 else 0
        while spans and far(spans[0][0]) < down() + dry: b = spans.pop(0)[1]
        for f in range(a, len(on)):
            k = math.floor(far(f) + 1e-6)
            if k < 0: continue
            if f >= b and k >= down() + dry or f >= b and not down(): break
            out[f] = 1 + (k if k < flows else flows + (k - flows) % run if f < b or k < down() else flows + run + k - down())
    return out


def key_values(idb, set_, path, values, owner=None):
    """idb's path keyed at each value in values (one a frame) where it changes, every value held to the next; set_(v) sets it.
    owner: the ID the keys are on, when idb is a part of one (a shape key's). A key stands half a frame before its frame, out of
    the shutter: with motion blur a lid that shuts on the frame itself would streak out of the head (it opens to inside it)"""
    from .core import set_interp
    for f, v in changes(values):
        set_(v); idb.keyframe_insert(path, frame=max(1, f - 0.5))
    set_interp(owner or idb, 'CONSTANT')


def key_mouth(meshes, shown):
    """the images shown, on the mouth card"""
    for o in meshes:
        if o.get('hh_face') == 'mouth':
            images = list(o['hh_images']); key_values(o, lambda v, o=o: o.__setitem__('hh_mouth', v), '["hh_mouth"]', [images.index(s) for s in shown])


def key_shape(meshes, name, values):
    """a shape key, on every mesh that has it"""
    for o in meshes:
        ks = o.data.shape_keys; kb = ks.key_blocks.get(name) if ks else None
        if kb is not None: key_values(kb, lambda v, kb=kb: setattr(kb, 'value', v), 'value', values, owner=ks)


def key_blinks(meshes, shut):
    """the eyes shut (1) or open (0) on each frame: the lids"""
    for o in meshes:
        if o.get('hh_face') == 'lids': key_values(o, lambda v, o=o: o.__setitem__('hh_blink', v), '["hh_blink"]', shut)


def under_lids(part):
    """whether the closed lids come over the painted brows, as on a pixel face, whose brow stands on its eye: the drawn ones are shown
    in a blink then, or the brows would go for its three frames. part: {hh_face: mesh}"""
    if not {'brows', 'cover', 'lids'} <= set(part): return False
    high = lambda kind, key: [v.co[2] for v in part[kind].data.shape_keys.key_blocks[key].data]
    brow = high('brows', 'own'); return max(high('lids', 'closed')) > (min(brow) + max(brow)) / 2


def key_moods(meshes, felt, up, shut, starts=(1,), step=0):
    """what a mood puts on a face besides its mouth, on every frame of felt (moods.frames_of()): the brows part of the way to each
    mood's, the cover over the painted ones, the laughing eyes (up: 1 on each frame they are on). step: the brows move in steps of this
    much (pixel art's), 0 for smooth. starts: each shot's first frame. In a shot in which something is felt the drawn brows
    stay on from cut to cut, at rest where the old ones were: a moulded brow would pop into a drawn one in the middle of it. shut: 1 on
    each frame of a blink: they show in it too where the lids hide the painted ones"""
    part = {o['hh_face']: o for o in meshes if o.get('hh_face')}; hide = under_lids(part)
    felt = [{m: round(v / step) * step if step else round(v, 3) for m, v in w.items()} for w in felt]
    shot = [sum(f >= s for s in starts) for f in range(1, len(felt) + 1)]; feels = {n for n, w in zip(shot, felt) if any(w.values())}
    drawn = [int(n in feels or bool(hide and s)) for n, s in zip(shot, shut)]
    if not any(drawn): return
    if 'brows' in part:
        ks = part['brows'].data.shape_keys
        for kb in ks.key_blocks[1:]:
            at = [d * (w.get(kb.name, 0.0) if kb.name != 'own' else max(0.0, 1 - sum(w.values()))) for w, d in zip(felt, drawn)]
            key_values(kb, lambda v, kb=kb: setattr(kb, 'value', v), 'value', at, owner=ks)
    for kind, on in (('cover', drawn), ('smile', up)):
        if kind in part: key_values(part[kind], lambda v, o=part[kind]: o.__setitem__('hh_blink', v), '["hh_blink"]', on)


def apply(B):
    """the beauty run's third call point (kit/beauty.py says what B is): the mouth and the blinks of every model in the scene"""
    from .core import F, S
    from .cameras import PLAN
    cues, off = spoken(B, S.film_dir); st = B.style['face']; cuts = [F(p[2]) for p in PLAN[1:]]; taken, modes = set(), ['none']; calls = moods.record(S.sc, B.models).get(moods.FEELS, [])
    if off: print('previz kit: %s speak%s off screen: no model of theirs in the scene, so no mouth moves' % (', '.join(sorted(off)), 's' * (len(off) == 1)))
    for tag, m in B.models.items():
        face = moods.whole(m['data'].get('face') or {}); C = cues.get(tag); n = shut = 0; said = ['X'] * B.frames
        felt = moods.frames_of(calls, tag, B.fps, B.frames)
        up = [int(((face.get('moods') or {}).get(moods.shows(w)) or {}).get('eyes') == 'up') for w in felt]; closed = [0] * B.frames; gap = int(round(APART * B.fps))
        if face.get('mouth') in PLAYED:
            said, shown = play(face, C, B.fps, B.frames, st['min_hold_frames'], [moods.shows(w) for w in felt]); n = len(changes(shown)) - 1
            if C: modes.append(C['mode'])
        held = moods.shut_frames(json.loads(S.sc.get(moods.SHUT) or '[]'), tag, B.fps, B.frames) if face.get('blink') not in (None, 'none') else closed          # (close_eyes())
        if st['blink'] and face.get('blink') not in (None, 'none'):
            at = blinks('%s %s' % (B.gen, tag), B.fps, strains(said, cuts), taken | {g for f, u in enumerate(map(max, up, held), 1) if u for g in range(f - gap, f + gap + 1)}); shut = blink_frames(B.fps)
            closed = [int(any(b <= f < b + shut for b in at)) for f in range(1, B.frames + 1)]
            taken |= {f for b in at for f in range(b - gap, b + shut + gap)}; shut = len(at)
        closed = [int(a or b) for a, b in zip(closed, held)]
        if face.get('mouth') == 'shape_keys':
            for name, values in key_tracks(face, shown, felt, C, B.fps, closed).items(): key_shape(m['meshes'], name, values)
        elif face.get('mouth') == 'texture': key_mouth(m['meshes'], shown)
        if face.get('blink') == 'texture' and (st['blink'] or any(closed)): key_blinks(m['meshes'], closed)
        elif face.get('blink') == 'shape_keys' and face.get('mouth') != 'shape_keys' and (st['blink'] or any(closed)):       # (with a shape-key mouth they are key_tracks()')
            for name in names_of(face['blink_key']): key_shape(m['meshes'], name, [float(v) for v in closed])
        if face.get('moods') and face['mouth'] == 'texture': key_moods(m['meshes'], felt, up, closed, [1, *cuts], 0.5 if B.style['materials']['texture_filter'] == 'Closest' else 0)
        cries = [bool((face.get('moods') or {}).get(moods.shows(w) or '', {}).get('tears')) for w in felt]
        for o in m['meshes'] if any(cries) else ():
            if o.get('hh_face') in LATE: key_values(o, lambda v, o=o: o.__setitem__('hh_tear', v), '["hh_tear"]', weeps(cries, B.fps, list(o['hh_steps']), LATE[o['hh_face']]))
        most = list(dict.fromkeys(x for x in map(moods.shows, felt) if x))
        print('previz kit: %s: the mouth changes %d times (%s), %d blink%s%s' % (tag, n, C['mode'] if C else 'at rest: no line', shut, 's' * (shut != 1), ', it feels ' + ', '.join(most) if most else ''))
    paths = [os.path.relpath(os.path.join(B.folder, 'blender', '%s-mouth-%s.json' % (B.gen, c)), S.film_dir) for c in sorted({C['character'] for C in cues.values()})]
    return dict(mode=max(modes, key=MODES.index), cues=paths)
