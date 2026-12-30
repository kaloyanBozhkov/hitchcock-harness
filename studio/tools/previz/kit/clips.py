"""An own rig's clips (#76, story 76b #93): a character with its own skeleton (model.json rig.kind own, tools/blender/
import_model.py --own) plays its own animation clips through the same helpers as a humanoid; the kit never maps it onto
its bones. figure() asks cast.own_figure() for it: the model's root Empty, armature and meshes under a kit Empty named
the tag (the figure: the kit keys its location and its turn, facing + 90 as a humanoid's), grey in the previz (its
materials overridden by grey('figure'), an eye material keeping grey('eye')) and its own materials in beauty: the same
mesh and the same clips in both, so the previz is the animation that renders.
Playback: each helper adds a play (a verb's clip from t0, to t1 or its own end or the next play) to the figure's list,
and the armature's NLA is laid out again from the list (layout(), plain Python):
  - the base: one track per play, each above the one before, so the newer play always covers the older; a play fades in
    over XFADE (0.25 s, by its keyed influence) over the one before, which goes on under the fade and then ends (a
    loop by its repeat, a one-shot held on its last frame and its influence cut). A gap is filled with idle, before the
    first play too, so the character is never frozen in its rest pose; a one-shot held at the end (hold_last) fills it;
  - over (layer over: a tail's wag): COMBINE strips above every base track, fading in and out over XFADE, so act('wag')
    plays under a walk;
  - every strip plays its action through the armature's slot the import recorded (check/import.json rig.actions[...]
    .slot: OBroot for a glTF, OBSlot for an FBX); a loop plays one cycle (its first frame to cycle_frames on), repeated;
    its rate is its strip's scale.
The clips stay the model's actions, untouched (appended copies): the kit's own keys are on the figure's Empty.
walk() matches the clip to the path: rate = (length / seconds) / (stride * size / cycle_seconds * rate) (stride: the
clip table's, metres per cycle at the model's height; size: the figure's height over the model's; cycle_seconds the
import's, never seconds, which stops a frame short of a cycle that loops after its last frame). Outside 0.6-1.6x a WARN;
past 2.5x refused. A helper whose verb the table lacks, and a humanoid move (kneel, reach, head_turn, hands, grip,
touch), stop the build with one plain line naming the clips, in every mode (--check too).
Points, look and hold (#94, story 76c): points() gives the facts, the cameras, --project and the look an own rig's named
points from its record (look.eyes carried by the look bone, its head, its head's box, the root bone, the feet's tails, the
hold bone's tail; the evaluated meshes' box). look_at() aims the look bone by a Damped Track (the neck taking NECK of the
turn) toward a target riding the figure, corrected from look.eyes until the gaze is within AIM_DEG, within max_yaw and
max_pitch; its influence is the target's keyed "look", so the armature's NLA stays the clips'. hold() rides the hold bone.
The clip check (#95, tools/blender/clip_check.py) measures the clips alone, each action played on the rig with the NLA
off, and all of them before its first look_at(): the look's Damped Tracks ('previz look') do not exist yet.
A stand-in: figure('REX', own=True, size=(length, width, height)) with no model pinned builds a grey box and head from
those bounds; stand, walk (the root glides), turn and look_at work on it, every other helper says it shows when the model
is pinned. A take with a stand-in can't reach Go (M5's precheck).
Plain Python but for the functions that touch the scene (bpy, imported inside them): tools/previz/test_clips.py."""
import math

XFADE = 0.25                        # s: a crossfade between two base plays, an over play's fade in and out
SLOW, FAST, TOO_FAST = 0.6, 1.6, 2.5   # a walk's clip rate: a WARN outside SLOW-FAST, refused past TOO_FAST
SHUFFLE = 0.25                      # turn() without a turn clip: the walk in place at this rate
MIN_IDLE = 0.3                      # idle(amount)'s lowest influence
HUMANOID = ('kneel', 'reach', 'head_turn', 'hands', 'grip', 'touch')   # a humanoid's moves: refused on an own rig
STAND_IN = ('stand', 'walk', 'turn', 'look_at')                       # what a stand-in plays
LOOK_EASE = 0.3                     # s: a look eases in over this (an own rig's out too, after its hold)


class ClipError(Exception):
    """a scene the own rig can't play: one plain line"""


def names(rec):
    """the clip table's verbs, in its order"""
    return ', '.join(rec['clips'])


def no_clip(key, verb, rec):
    return ("%s has no '%s' clip (its clips: %s): add one with model.py clips, or change the scene" % (key, verb, names(rec)))


def humanoid_move(key, move, rec):
    return '%s (own rig) has no %s: its clips are %s. Add a clip, or use act()' % (key, move, names(rec))


def clip(key, rec, facts, verb):
    """verb's clip: {verb, action, a0, a1 (one cycle of a loop, the whole of a one-shot, in the action's frames), fps,
    seconds (a0 to a1), loop, layer, hold, grounded, rate, stride, slot}. rec: the model's rig record; facts: check/
    import.json's rig.actions. ClipError when the table has no such verb"""
    c = rec['clips'].get(verb)
    if c is None: raise ClipError(no_clip(key, verb, rec))
    f = facts.get(c['action'])
    if f is None: raise ClipError("%s: the clip %s's action %s is not in check/import.json: import the model again with --own" % (key, verb, c['action']))
    a0, fps = float(f['frames'][0]), float(f['fps'])
    whole = round(f['seconds'] * fps) if f.get('seconds') else f['frames'][1] - f['frames'][0]   # (frames: a record before #93 truncates them)
    n = (f.get('cycle_frames') or whole) if c['loop'] else whole
    secs = f.get('cycle_seconds') if c['loop'] else None
    return dict(verb=verb, action=c['action'], a0=a0, a1=a0 + n, fps=fps, seconds=float(secs or n / fps), loop=bool(c['loop']),
                layer=c.get('layer', 'base'), hold=bool(c.get('hold_last')), grounded=c.get('grounded', True),
                rate=float(c.get('rate', 1)), stride=c.get('stride'), slot=f.get('slot'))


def walk_rate(length, seconds, cl, size):
    """how many times its natural rate the clip plays for length m in seconds s (size: the figure's height over the model's)"""
    natural = cl['stride'] * size * cl['rate'] / cl['seconds']
    return (length / seconds) / natural


def rate_line(key, gait, r, length, seconds):
    """(None | 'warn' | 'refuse', the line) for a walk's clip rate"""
    said = '%s %ss at %.1fx its %s clip (%.1f m in %.1f s)' % (key, gait, r, gait, length, seconds)
    if r > TOO_FAST:
        return 'refuse', "%s: past %.1fx; %s" % (said, TOO_FAST, "use gait='run' or give it longer" if gait == 'walk' else 'give it longer')
    if r > FAST: return 'warn', '%s: %s' % (said, "use gait='run' or give it longer" if gait == 'walk' else 'give it longer')
    if r < SLOW: return 'warn', '%s: %s' % (said, "use gait='walk' or give it less time" if gait == 'run' else 'give it less time')
    return None, said


def play(cl, t0, t1=None, rate=1.0, influence=1.0, layer=None, loop=None, what=None):
    """a play of clip cl from t0 s: to t1, else a one-shot to its own end and a loop to the next play. rate: times the clip's
    own; loop/layer: the clip's unless given"""
    loop = cl['loop'] if loop is None else bool(loop)
    return dict(verb=cl['verb'], action=cl['action'], a0=cl['a0'], a1=cl['a1'], fps=cl['fps'], loop=loop,
                hold=cl['hold'] and not loop, layer=layer or cl['layer'], rate=cl['rate'] * rate, t0=float(t0),
                t1=None if t1 is None else float(t1), influence=float(influence), what=what)


def length(p):
    """a play's length in s at its rate (one pass)"""
    return (p['a1'] - p['a0']) / p['fps'] / p['rate']


def end(p):
    """when a play ends by itself: t1, else a one-shot's own end; None for a loop that plays on"""
    if p['t1'] is not None: return p['t1']
    return None if p['loop'] else p['t0'] + length(p)


def layout(plays, idle, dur, fps, xfade=XFADE):
    """the NLA strips for a figure's plays (play()'s dicts) over a scene of dur s at fps: [{track, verb, action, layer,
    start, stop (frames), a0, a1, scale, repeat, hold (a one-shot held on its last frame past its end), blend
    ('REPLACE'|'COMBINE'), keys [(frame, influence)] (base) or fade (frames, over)}], the base tracks first, each play's
    own, in order. idle: the idle clip's play() (a gap's filler). A loop with its own t1 that a one-shot cuts (a base
    act() during a walk) goes on after the one-shot, to its t1, in its own phase (its strip starts where it first did,
    faded in where it comes back), so the animal never idles while its root glides; any other play the next one cuts
    is over. Plain Python (test_clips.py)"""
    fr = lambda t: t * fps + 1
    base = [p for p in sorted((p for p in plays if p['layer'] != 'over'), key=lambda p: p['t0'])]
    segs, cursor, cut = [], 0.0, None              # (play, start, stop, its strip's origin); the loop a one-shot cut

    def fill(upto):
        nonlocal cursor
        if cut is not None and cut['t1'] > cursor + 1e-6 and upto > cursor + 1e-6:
            r = min(cut['t1'], upto); segs.append((cut, cursor, r, cut['t0'])); cursor = r
        if upto > cursor + 1e-6: segs.append((dict(idle, t0=cursor, t1=upto), cursor, upto, cursor)); cursor = upto
    for i, p in enumerate(base):
        fill(p['t0'])
        nxt = base[i + 1]['t0'] if i + 1 < len(base) else dur
        e = end(p)
        stop = nxt if e is None or e >= nxt or p['hold'] else e
        segs.append((p, p['t0'], stop, p['t0'])); cursor = max(cursor, stop)
        if p['loop'] or p['hold']:                 # (a one-shot that ends by itself is an interruption: the loop it cut goes on)
            cut = p if p['loop'] and p['t1'] is not None and p['t1'] > stop + 1e-6 else None
    fill(dur)
    segs = [x for x in segs if (x[2] - x[1]) * fps >= 0.5]             # (a play the next one starts with: never seen)
    out = []
    for i, (p, s, e, o) in enumerate(segs):
        last = i == len(segs) - 1
        cover = e if last else min(dur, e + xfade)                      # the next play fades in over this one
        scale = (fps / p['fps']) / p['rate']; n = (p['a1'] - p['a0']) * scale
        span = (cover - o) * fps
        rep = span / n if p['loop'] else min(1.0, span / n)
        held = not p['loop'] and span > n + 1e-6                          # past its end: its last frame, held
        inf = p['influence']
        keys = [(fr(s), 0.0), (fr(s + xfade), inf)] if i and s > 0 else [(fr(s), inf)]
        if held and not last: keys += [(fr(cover), inf), (fr(cover) + 1, 0.0)]
        out.append(dict(track=i, verb=p['verb'], action=p['action'], layer='base', start=fr(o), stop=fr(o) + n * rep,
                        a0=p['a0'], a1=p['a1'], scale=scale, repeat=rep, hold=held, blend='REPLACE', keys=keys))
    for j, p in enumerate(q for q in plays if q['layer'] == 'over'):
        e = end(p); e = dur if e is None else min(dur, e)
        scale = (fps / p['fps']) / p['rate']; n = (p['a1'] - p['a0']) * scale; span = (e - p['t0']) * fps
        rep = span / n if p['loop'] else min(1.0, span / n)
        fade = min(xfade * fps, span / 2)
        out.append(dict(track=len(segs) + j, verb=p['verb'], action=p['action'], layer='over', start=fr(p['t0']),
                        stop=fr(p['t0']) + n * rep, a0=p['a0'], a1=p['a1'], scale=scale, repeat=rep, hold=False,
                        blend='COMBINE', fade=fade, influence=p['influence']))
    return out


def gaps(strips, nf):
    """the frames from 1 to nf + 1 no base strip covers (layout() leaves none)"""
    cov = sorted((s['start'], s['stop'] if not s['hold'] else math.inf) for s in strips if s['layer'] == 'base')
    out, at = [], 1.0
    for a, b in cov:
        if a > at + 1e-6: out.append((at, a))
        at = max(at, b)
    if at < nf + 1 - 1e-6: out.append((at, nf + 1))
    return out


def what(p, rate=None):
    """a play as the take's moves say it: walk (clip Walk, 1.1x)"""
    r = rate if rate is not None else p['rate']
    return '%s (clip %s%s)' % (p['verb'], p['action'], '' if abs(r - 1) < 0.005 else ', %.1fx' % r)


# ---------------------------------------------------------------- in Blender
def _entry(fig):
    from .figures import FIGS, _fig
    return FIGS[_fig(fig)[0].name]


def is_own(fig):
    """whether a figure (its name, root or tuple) is an own rig or a stand-in"""
    from .figures import FIGS, fig_key
    try:
        n = fig_key(fig) if isinstance(fig, str) else (fig[0] if isinstance(fig, tuple) else fig).name
    except (AttributeError, IndexError):
        return False
    return FIGS.get(n, {}).get('kind') == 'own'


def _stop(line):
    import sys
    sys.exit('previz kit: %s' % line)


def _clip(e, verb):
    try: return clip(e['arm'].name, e['record'], e['facts'], verb)
    except ClipError as x: _stop(x)


def refuse(fig, move):
    """a humanoid move on an own rig: stopped with its line (a stand-in: a WARN, nothing keyed)"""
    e = _entry(fig)
    if e.get('stand_in'): return _stand_in(e, move)
    _stop(humanoid_move(e['arm'].name, move, e['record']))


def _stand_in(e, verb):
    """True when e is a stand-in and verb is not one it plays (the WARN said)"""
    if not e.get('stand_in') or verb in STAND_IN: return False
    print('previz kit: WARN %s is a stand-in: %s shows when its model is pinned' % (e['arm'].name, verb))
    return True


def figure(key, fit, height, own, size):
    """figure()'s own rig: the pinned own model (fit['model'], cast.resolve()'s), else with own=True and size=(length,
    width, height) a stand-in. Returns (root, {})"""
    import bpy
    from . import cast as _cast
    from .figures import FIGS
    from .core import S
    model = fit['model']
    if model is None or (model['data'].get('rig') or {}).get('kind') != 'own':
        if model is not None:
            _stop('%s: figure(own=True), but blender/cast.json pins %s v%d, a %s rig: pin an own rig (import_model.py --own) '
                  'or drop own=True' % (key, model['cid'], model['version'], (model['data'].get('rig') or {}).get('kind')))
        if not size or len(size) != 3 or min(float(v) for v in size) <= 0:
            _stop('%s: figure(own=True) with no model pinned needs size=(length, width, height) in metres (the stand-in\'s bounds)' % key)
        return stand_in(key, [float(v) for v in size])
    h = float(height or fit['height'] or S.film.character(key).get('height') or 1.70)
    try: root, rig, actions, facts = _cast.own_figure(key, model, h)
    except _cast.CastError as x: _stop(x)
    rec = model['data']['rig']
    FIGS[key] = dict(arm=root, T={}, scale=root.scale[0], height=h, props={}, body=None, kind='own', rig=rig, record=rec,
                     facts=facts, actions=actions, size=h / float(model['data']['height']), plays=[], said=[],
                     model='%s v%d' % (model['cid'], model['version']))
    _apply(FIGS[key])
    bpy.context.view_layer.update()
    return root, {}


def stand_in(key, size):
    """a grey box and head from the bounds (length along -Y, the figure's facing; width; height), on a kit Empty named key,
    with two dark eyes so its facing reads; registered as an own figure with no clips"""
    import bpy
    from .core import grey, box, ell
    from .figures import FIGS
    L, W, H = size
    root = bpy.data.objects.new(key, None); bpy.context.collection.objects.link(root); root.empty_display_size = 0.1; root['character'] = key
    m = grey('figure'); hr = (min(0.4 * W, 0.15 * L), 0.15 * L, 0.18 * H); hc = (0.0, -L / 2 + hr[1], H - hr[2])
    bz = H - 1.2 * hr[2]                                     # the body's top, under the head's middle
    body = box(key + '-body', (0, hr[1] / 2, bz / 2), (W, L - hr[1], bz), m); body.parent = root
    head = ell(key + '-head', (0, 0, 0), hr, m); head.location = hc; head.parent = root   # (turns about its own middle)
    for x, s_ in ((1, 'L'), (-1, 'R')):
        ell('%s-eye%s' % (key, s_), (x * hr[0] * 0.45, -hr[1] * 0.9, hr[2] * 0.2), (hr[0] * 0.15,) * 3, grey('eye'), seg_=12).parent = head
    FIGS[key] = dict(arm=root, T={}, scale=1.0, height=H, props={}, body=None, kind='own', stand_in=True, head=head,
                     head_c=list(hc), head_r=hr, box_size=(L, W, H), record=dict(clips={}), plays=[], said=[], size=1.0)
    print('previz kit: %s is a stand-in (no model pinned): a grey box %.2f x %.2f x %.2f m; it can\'t reach a take' % (key, L, W, H))
    return root, {}


def _apply(e):
    """the armature's NLA laid out again from the figure's plays"""
    if e.get('stand_in'): return
    from .core import S
    rig = e['rig']; ad = rig.animation_data or rig.animation_data_create(); ad.action = None; ad.use_nla = True
    for t in list(ad.nla_tracks): ad.nla_tracks.remove(t)
    idle = play(_clip(e, 'idle'), 0.0)
    for s in layout(e['plays'], idle, S.dur, S.fps):
        tr = ad.nla_tracks.new(); tr.name = '%s %d %s' % (s['layer'], s['track'], s['verb'])
        a = e['actions'][s['verb']]
        st = tr.strips.new('%s %s' % (s['verb'], s['action']), int(math.floor(s['start'])), a)
        slot = _slot(a, e['facts'][s['action']].get('slot'))
        if slot is not None and getattr(st, 'action_slot', slot) != slot: st.action_slot = slot
        if s['start'] != st.frame_start: st.frame_start_ui = s['start']        # (moved whole, its length kept)
        st.action_frame_end = max(s['a1'], st.action_frame_start + 1e-3); st.action_frame_start = s['a0']; st.action_frame_end = s['a1']
        st.scale = s['scale']; st.repeat = s['repeat']
        st.blend_type = s['blend']; st.use_auto_blend = False
        st.extrapolation = 'HOLD_FORWARD' if s['hold'] else 'NOTHING'
        if s['layer'] == 'over':
            st.blend_in = st.blend_out = s['fade']; st.influence = s['influence']
            if s['influence'] < 1: st.use_animated_influence = True; _key_influence(st, [(s['start'], s['influence'])])
        else:
            st.blend_in = st.blend_out = 0.0
            st.use_animated_influence = True; _key_influence(st, s['keys'])


def _slot(a, ident):
    """the action's slot by the identifier the import recorded, else its one object slot (None before Blender 4.4)"""
    slots = getattr(a, 'slots', None)
    if slots is None: return None
    return next((x for x in slots if x.identifier == ident), None) or next((x for x in slots if x.target_id_type == 'OBJECT'), None)


def _key_influence(st, keys):
    """the strip's influence keyed at each (frame, value): linear between, constant after a cut"""
    fc = st.fcurves.find('influence')
    if fc is not None:
        while fc.keyframe_points: fc.keyframe_points.remove(fc.keyframe_points[0])
    for f, v in keys:
        st.influence = v; st.keyframe_insert('influence', frame=f)
    fc = st.fcurves.find('influence')
    for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'


def _add(fig, p):
    e = _entry(fig); e['plays'].append(p); _apply(e); return p


def _note(e, what_):
    """a note said once per figure per scene"""
    if what_ in e['said']: return
    e['said'].append(what_); print('previz kit: %s (own rig): %s' % (e['arm'].name, what_))


# ---------------------------------------------------------------- the root (SECONDS)
def _root_path(arm, path, t0, t1, floor):
    """the root along path at a constant speed from t0 to t1, facing along it (the humanoid walk's path maths); its length"""
    from .core import F, sec
    from .figures import _path, _facing_f
    at, tan, Lt = _path(path, floor)
    f0, f1 = F(t0), F(t1); prev = _facing_f(arm, f0) + 90.0
    for fr in range(f0, f1 + 1):
        d = Lt * (sec(fr) - t0) / (t1 - t0) if t1 > t0 else Lt
        c = at(d); tv = tan(d); yaw = math.degrees(math.atan2(tv.y, tv.x)) + 90.0; yaw += 360 * round((prev - yaw) / 360); prev = yaw
        arm.location = (c.x, c.y, floor); arm.keyframe_insert('location', frame=fr)
        arm.rotation_euler = (0, 0, math.radians(yaw)); arm.keyframe_insert('rotation_euler', frame=fr)
    return Lt


def _root_turn(arm, t0, t1, facing):
    """the root turned on the spot to a compass facing between t0 and t1, eased (the humanoid turn's)"""
    from .core import F, fcurve
    from .figures import place, facing_rot, _loc_at
    f0, f1 = F(t0), F(t1); fc = fcurve(arm, 'rotation_euler', 2)
    r0 = math.degrees(fc.evaluate(f0)) if fc else math.degrees(arm.rotation_euler[2]); loc = tuple(_loc_at(arm, f0))
    r1 = facing_rot(facing); r1 += 360 * round((r0 - r1) / 360)
    for fr in range(f0, f1 + 1):
        u = (fr - f0) / float(f1 - f0) if f1 > f0 else 1.0
        place(arm, fr, loc, (0, 0, r0 + (r1 - r0) * u * u * (3 - 2 * u)), unwrap=False)


def _place(arm, t, loc, facing, floor=0.0):
    from .core import F
    from .figures import place, facing_rot, _facing_f
    f = F(t)
    place(arm, f, (loc[0], loc[1], loc[2] if len(loc) > 2 else floor), (0, 0, facing_rot(facing if facing is not None else _facing_f(arm, f))))


# ---------------------------------------------------------------- the helpers on an own rig (SECONDS)
def stand(fig, t, loc=None, facing=None, hands='side', spine=0.0, head=(0, 0)):
    e = _entry(fig); arm = e['arm']
    if loc is not None: _place(arm, t, loc, facing)
    if e.get('stand_in'): return
    if hands not in ('side', None) or spine or tuple(head) != (0, 0): _note(e, "stand()'s hands, spine and head are a humanoid's: ignored")
    _add(fig, play(_clip(e, 'idle'), t, what='stands'))


def idle(fig, t0, t1, amount=1.0):
    """idle from t0 to t1 at influence amount (at least MIN_IDLE): below 1 the rest is the rig's rest pose, so it
    reads as a calmer idle only on a rig whose rest pose is a neutral standing one (the import's: the .blend at rest)"""
    e = _entry(fig)
    if _stand_in(e, 'idle'): return
    _add(fig, play(_clip(e, 'idle'), t0, t1, influence=max(MIN_IDLE, min(1.0, float(amount)))))


def walk(fig, path, t0, t1, gait='walk', settle=True, floor=0.0):
    """the root along the path, the gait's clip at the rate the path needs; settle: into idle by t1"""
    e = _entry(fig); arm = e['arm']; key = arm.name
    if t1 <= t0: _stop('%s: walk() from %.2f s to %.2f s: its end must come after its start' % (key, t0, t1))
    if e.get('stand_in'): _root_path(arm, path, t0, t1, floor); return t1
    cl = _clip(e, gait)
    if not cl['stride']: _stop("%s: its %s clip has no stride: give it one with model.py clips --stride %s=<m>" % (key, gait, gait))
    from .figures import _path
    Lt = _path(path, floor)[2]; r = walk_rate(Lt, t1 - t0, cl, e['size'])
    kind, line = rate_line(key, gait, r, Lt, t1 - t0)
    if kind == 'refuse': _stop(line)
    if kind == 'warn': print('previz kit: WARN %s' % line)
    _root_path(arm, path, t0, t1, floor)
    _add(fig, play(cl, t0, t1 - XFADE if settle else t1, rate=r, what=what(dict(cl, rate=r))))
    if settle: _add(fig, play(_clip(e, 'idle'), t1 - XFADE, what='stands'))
    return t1


def turn(fig, t0, t1, facing):
    """the root turned; its turn clip, else its walk in place at a quarter rate (a shuffle), else idle"""
    e = _entry(fig); _root_turn(e['arm'], t0, t1, facing)
    if e.get('stand_in'): return
    cl = e['record']['clips']
    if 'turn' in cl: _add(fig, play(_clip(e, 'turn'), t0, t1, loop=True))
    elif 'walk' in cl: _add(fig, play(_clip(e, 'walk'), t0, t1, rate=SHUFFLE, loop=True, what='turns (clip %s, a shuffle)' % cl['walk']['action']))
    else: _add(fig, play(_clip(e, 'idle'), t0, t1))


def sit(fig, t, seat, facing=None, floor=0.0, humanoid=()):
    """on the floor at seat (x, y[, z[, facing]]); refused on a seat's top: the clip sits on the floor. humanoid: the
    humanoid sit's arguments the scene gave (hands, lean, feet_fwd, width): refused"""
    e = _entry(fig); key = e['arm'].name
    if _stand_in(e, 'sit'): return
    if humanoid: _stop('%s (own rig): sit() plays its sit clip; %s %s a humanoid\'s: drop %s' % (
        key, ', '.join(humanoid), 'is' if len(humanoid) == 1 else 'are', 'it' if len(humanoid) == 1 else 'them'))
    cl = _clip(e, 'sit')
    if len(seat) > 2 and seat[2] > floor + 0.05:
        _stop("%s's sit clip sits on the floor: give sit() a floor point (x, y), not a seat's top (%.2f m)" % (key, seat[2]))
    _place(e['arm'], t, (seat[0], seat[1], floor), facing if facing is not None else (seat[3] if len(seat) > 3 else None))
    _add(fig, play(cl, t))


def lie(fig, t, loc, heading, floor=0.0):
    e = _entry(fig)
    if _stand_in(e, 'lie'): return
    cl = _clip(e, 'lie'); _place(e['arm'], t, (loc[0], loc[1], floor), heading); _add(fig, play(cl, t))


def look_at(fig, t, point, hold=None, neck=None, max_yaw=None, max_pitch=None):
    """the eyes turned to a world point at t, eased in over LOOK_EASE, held to hold (then eased out) or to the scene's end;
    a hold at or before t is refused. An own rig: a Damped Track on its look bone (and on its neck, which takes neck of the
    turn, default NECK) toward a target riding the figure, aimed from look.eyes and corrected on the posed rig until the
    gaze is within AIM_DEG (at most 6 passes), and with a hold again every HOLD_STEP frames through it (the clip still
    turns the head under the look), within max_yaw / max_pitch of the clip's gaze at t (a WARN at the first step past
    them; a look clamped at t is not re-aimed); a point past max_yaw / max_pitch (default its record's, from the way its
    clip holds the head) is looked at as far as they go, with #66a's WARN. A look that starts before the one before has
    eased out takes over from it at its start. Without rig.look it is refused. A stand-in: its head turned (within
    max_yaw and max_pitch, default 60 and 35). Returns (yaw, pitch): the turn in degrees from the way it looked without
    the look (its clip's, a stand-in's rest), yaw + to its left, pitch + up"""
    e = _entry(fig)
    if hold is not None and hold <= t: _stop('%s: look_at() at %.2f s with hold=%.2f s: the hold must come after the look' % (e['arm'].name, t, hold))
    if not e.get('stand_in'): return _aim(e, t, point, hold, neck, max_yaw, max_pitch)
    from mathutils import Vector, Matrix
    from .core import F, fcurve
    from .figures import _loc_at
    arm, hd = e['arm'], e['head']; f = F(t)
    fc = fcurve(arm, 'rotation_euler', 2); yaw = fc.evaluate(f) if fc else arm.rotation_euler[2]
    c = _loc_at(arm, f) + Matrix.Rotation(yaw, 3, 'Z') @ Vector(e['head_c'])
    d = Matrix.Rotation(-yaw, 3, 'Z') @ (Vector(point) - c)
    my, mp = 60.0 if max_yaw is None else max_yaw, 35.0 if max_pitch is None else max_pitch
    ty = max(-my, min(my, math.degrees(math.atan2(d.x, -d.y)))); tp = max(-mp, min(mp, -math.degrees(math.atan2(d.z, math.hypot(d.x, d.y)))))
    f0 = max(1, F(t - LOOK_EASE))
    if f0 < f:                                               # eased from where it looked
        hd.rotation_euler = [fcurve(hd, 'rotation_euler', i).evaluate(f0) if fcurve(hd, 'rotation_euler', i) else hd.rotation_euler[i] for i in range(3)]
        _unkey_after(hd, 'rotation_euler', f0, 3); hd.keyframe_insert('rotation_euler', frame=f0)      # (the look before may still be on its way out: taken over here)
    hd.rotation_euler = (math.radians(tp), 0, math.radians(ty))
    for ff in [f] + ([F(hold)] if hold is not None else []): hd.keyframe_insert('rotation_euler', frame=ff)
    if hold is not None: hd.rotation_euler = (0, 0, 0); hd.keyframe_insert('rotation_euler', frame=F(hold + LOOK_EASE))      # (and out again, as an own rig's)
    return ty, -tp


# ---------------------------------------------------------------- an own rig's points and look (#94, story 76c)
NECK = 0.4                          # the neck's share of a look's turn (the mannequin's)
AIM_DEG = 0.5                       # a look's aim is corrected until the gaze is this close
HOLD_STEP = 6                       # frames: a held look's aim is corrected again this often through its hold
AXES = (('TRACK_X', (1, 0, 0)), ('TRACK_Y', (0, 1, 0)), ('TRACK_Z', (0, 0, 1)),
        ('TRACK_NEGATIVE_X', (-1, 0, 0)), ('TRACK_NEGATIVE_Y', (0, -1, 0)), ('TRACK_NEGATIVE_Z', (0, 0, -1)))


def track_axis(v):
    """the Damped Track axis (AXES) nearest a direction in a bone's own frame: the one the look turns, so a head whose bone
    points up (the Fox's) still turns its face. Plain Python (test_clips.py)"""
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return max(AXES, key=lambda a: sum(x * y / n for x, y in zip(a[1], v)))[0]


def yaw_pitch(v):
    """a direction's (yaw, pitch) in deg in a figure's own frame (it faces -Y; yaw + to its left (+X), pitch + up)"""
    return math.degrees(math.atan2(v[0], -v[1])), math.degrees(math.atan2(v[2], math.hypot(v[0], v[1])))


def clamp_look(base, want, max_yaw, max_pitch):
    """(yaw, pitch, clamped) of a look: want's turn from base (the way the clip holds the gaze), both (yaw, pitch) deg,
    within max_yaw and max_pitch, yaw in (-180, 180]; clamped: whether it had to stop short. Plain Python (test_clips.py)"""
    wrap = lambda a: a - 360 * math.ceil((a - 180) / 360)          # into (-180, 180]
    dy = wrap(want[0] - base[0]); dp = want[1] - base[1]
    cy, cp = max(-max_yaw, min(max_yaw, dy)), max(-max_pitch, min(max_pitch, dp))
    return wrap(base[0] + cy), max(-89.0, min(89.0, base[1] + cp)), (cy, cp) != (dy, dp)


def _meshes(e):
    return [o for o in e['arm'].children_recursive if o.type == 'MESH' and o.get('character') == e['arm'].name]


def _model_frame(e):
    """the model's frame (metres at rest: look.eyes', check/import.json's bones') in the world now: the figure's Empty times
    diag(1.70 / model height), as swap_rig() put the root under it"""
    from mathutils import Matrix
    from .body import H
    k = H * e['size'] / e['height']
    return e['arm'].matrix_world @ Matrix.Diagonal((k, k, k, 1.0))


def _rest(e):
    """an own rig's rest facts for its points, once: {bone, neck (look's, or None), eyes (look.eyes in the look bone's own
    frame, armature units), box (lo, hi: the vertices weighted 0.5 or more to the look bone, in its own frame), axis and
    neck_axis (the Damped Track axes nearest the gaze)}"""
    if 'rest' in e: return e['rest']
    from mathutils import Vector
    rig = e['rig']; look = e['record'].get('look') or {}; B = rig.data.bones
    b = B.get(look.get('bone') or ''); n = B.get(look.get('neck') or '')
    out = dict(bone=b.name if b else None, neck=n.name if n else None, eyes=None, box=None, axis=None, neck_axis=None)
    if b is not None:
        Ri = rig.matrix_world.inverted(); Bi = b.matrix_local.inverted()
        if look.get('eyes'): out['eyes'] = Bi @ Ri @ _model_frame(e) @ Vector(look['eyes'])
        pts = []
        for o in _meshes(e):
            g = o.vertex_groups.get(b.name)
            if g is None: continue
            M = Bi @ Ri @ o.matrix_world
            pts += [M @ v.co for v in o.data.vertices if any(x.group == g.index and x.weight >= 0.5 for x in v.groups)]
        if pts: out['box'] = (Vector([min(p[i] for p in pts) for i in range(3)]), Vector([max(p[i] for p in pts) for i in range(3)]))
        if out['eyes'] is not None and out['eyes'].length > 1e-6:
            out['axis'] = track_axis(out['eyes'])
            if n is not None: out['neck_axis'] = track_axis(n.matrix_local.to_3x3().inverted() @ b.matrix_local.to_3x3() @ out['eyes'])
    e['rest'] = out
    return out


def points(fig, t=None):
    """an own rig's (or a stand-in's) named points in the world at t (None: the frame the scene is on): eyes (look.eyes
    carried by the look bone; without them the top front of its box), head (the look bone's head), top and chin (the
    highest and lowest of its head's box, the vertices weighted to the look bone carried by it; else the body's top and the
    head less half the bone), hips (the root bone's head), body (the box's centre), box (its 8 corners, the evaluated
    meshes' box in the figure's frame), length (along its facing), feet ({bone: tail}), hold (the hold bone's tail, or
    None) and face (the gaze: head to eyes, a unit vector)"""
    from mathutils import Vector
    from .core import S, F
    e = _entry(fig)
    if t is not None: S.sc.frame_set(F(t))
    E = e['arm'].matrix_world
    if e.get('stand_in'): return _stand_in_points(e, E)
    import bpy
    dg = bpy.context.evaluated_depsgraph_get(); Ei = E.inverted()
    cs = [Ei @ ev.matrix_world @ Vector(c) for o in _meshes(e) for ev in (o.evaluated_get(dg),) for c in ev.bound_box]
    lo = Vector([min(c[i] for c in cs) for i in range(3)]); hi = Vector([max(c[i] for c in cs) for i in range(3)])
    out = _box_points(E, lo, hi)
    rig = e['rig']; R = rig.matrix_world; pb = rig.pose.bones; rec = e['record']; r = _rest(e)
    if r['bone'] is not None:
        hb = pb[r['bone']]; M = R @ hb.matrix; out['head'] = R @ hb.head
        if r['eyes'] is not None: out['eyes'] = M @ r['eyes']
        if r['box'] is not None:
            (a, b) = r['box']; zs = [(M @ Vector((x, y, z))).z for x in (a.x, b.x) for y in (a.y, b.y) for z in (a.z, b.z)]
            h = out['head']; out['top'] = Vector((h.x, h.y, max(zs))); out['chin'] = Vector((h.x, h.y, min(zs)))
        else:
            out['top'] = Vector((out['head'].x, out['head'].y, max(c.z for c in out['box'])))
            out['chin'] = out['head'] - Vector((0, 0, 0.5 * (R.to_3x3() @ Vector((0, hb.bone.length, 0))).length))
    has = lambda b: bool(b) and pb.get(b) is not None
    out['hips'] = R @ pb[rec['root']].head if has(rec.get('root')) else out['body']
    out['feet'] = {f_: R @ pb[f_].tail for f_ in rec.get('feet') or () if has(f_)}
    out['hold'] = R @ pb[rec['hold']].tail if has(rec.get('hold')) else None
    out['face'] = (out['eyes'] - out['head']).normalized()
    return out


def _box_points(E, lo, hi):
    """the points a box (lo, hi in the figure's frame, its front -Y) gives: body, box, length and, for a figure without
    a look, its eyes, head, top and chin at the top front"""
    from mathutils import Vector
    c = (lo + hi) / 2; L = hi.y - lo.y; Hh = hi.z - lo.z
    P = lambda x, y, z: E @ Vector((x, y, z))
    return dict(body=P(*c), box=[P(x, y, z) for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z)],
                length=L * E.to_3x3().col[1].length, eyes=P(c.x, lo.y, hi.z - 0.125 * Hh), head=P(c.x, lo.y + 0.1 * L, hi.z - 0.125 * Hh),
                top=P(c.x, lo.y + 0.1 * L, hi.z), chin=P(c.x, lo.y + 0.1 * L, hi.z - 0.25 * Hh))


def _stand_in_points(e, E):
    from mathutils import Vector
    L, W, H = e['box_size']; hd = e['head']; hr = e['head_r']
    out = _box_points(E, Vector((-W / 2, -L / 2, 0)), Vector((W / 2, L / 2, H)))
    out['eyes'] = hd.matrix_world @ Vector((0, -hr[1] * 0.9, hr[2] * 0.2)); out['head'] = hd.matrix_world.translation.copy()
    out['top'] = hd.matrix_world @ Vector((0, 0, hr[2])); out['chin'] = hd.matrix_world @ Vector((0, 0, -hr[2]))
    out.update(hips=out['body'], feet={}, hold=None, face=(out['eyes'] - out['head']).normalized())
    return out


def focus_target(fig):
    """an Empty at an own rig's eyes riding its look bone (else at the top front of its box, riding the figure): a camera
    focuses on it"""
    import bpy
    from mathutils import Vector
    e = _entry(fig); arm = e['arm']; nm = arm.name + '-focus'
    o = bpy.data.objects.get(nm)
    if o is not None: return o
    o = bpy.data.objects.new(nm, None); bpy.context.collection.objects.link(o); o.empty_display_size = 0.02
    r = _rest(e) if not e.get('stand_in') else dict(bone=None, eyes=None)
    if r['bone'] is not None and r['eyes'] is not None:
        rig = e['rig']; o.parent = rig; o.parent_type = 'BONE'; o.parent_bone = r['bone']
        o.location = r['eyes'] - Vector((0, rig.data.bones[r['bone']].length, 0))       # (a bone's child sits at its tail)
    else:
        o.parent = arm; o.location = arm.matrix_world.inverted() @ points(fig)['eyes']
    return o


def _look_rig(e):
    """the look's target Empties (<TAG>-look for the look bone, <TAG>-look.neck), riding the figure, and the Damped Tracks
    ('previz look') toward them on the look bone and its neck, their influence driven by the target's "look" (0..1,
    keyed): [(bone, target)], made once (a saved build's are found again by name). The constraints are found by name
    (look_track()): the figure's record holds only names and Blender data, so a saved build keeps it"""
    import bpy
    if 'look' in e: return e['look']
    r = _rest(e); rig = e['rig']; arm = e['arm']; out = []
    for bn, axis, sfx in ((r['neck'], r['neck_axis'], '.neck'), (r['bone'], r['axis'], '')):
        if bn is None or axis is None: continue
        nm = '%s-look%s' % (arm.name, sfx); tg = bpy.data.objects.get(nm)
        if tg is None:
            tg = bpy.data.objects.new(nm, None); bpy.context.collection.objects.link(tg)
            tg.empty_display_size = 0.03; tg.parent = arm; tg.hide_render = True
        if look_track(rig, bn) is None:
            c = rig.pose.bones[bn].constraints.new('DAMPED_TRACK'); c.target = tg; c.track_axis = axis
            c.name = LOOK_TRACK                   # (not 'kit <bone>': path C's, which bake_all() bakes)
        out.append((bn, tg))
    lead = out[-1][1]
    if 'look' not in lead: lead['look'] = 0.0
    for bn, tg in out:
        c = look_track(rig, bn)
        if any(d.data_path == c.path_from_id('influence') for d in (rig.animation_data.drivers if rig.animation_data else ())): continue
        d = c.driver_add('influence').driver; d.type = 'AVERAGE'
        v = d.variables.new(); v.type = 'SINGLE_PROP'; v.targets[0].id_type = 'OBJECT'; v.targets[0].id = lead; v.targets[0].data_path = '["look"]'
    e['look'] = out
    return out


LOOK_TRACK = 'previz look'          # the look's Damped Track on a bone


def look_track(rig, bone):
    """the look's Damped Track on the bone, or None"""
    return rig.pose.bones[bone].constraints.get(LOOK_TRACK)


def _unkey_after(o, path, f, n=1):
    """o's keys on path (n channels) after FRAME f removed: a look that starts before the one before has eased out"""
    from .core import fcurve
    for i in range(n):
        fc = fcurve(o, path, i)
        if fc is None: continue
        for kp in reversed(list(fc.keyframe_points)):
            if kp.co[0] > f + 1e-6: fc.keyframe_points.remove(kp)
        fc.update()


def looks(fig):
    """whether look_at() can turn it: a stand-in's head, or an own rig whose record has a look bone and eyes"""
    e = _entry(fig); return bool(e.get('stand_in')) or None not in (_rest(e)['bone'], _rest(e)['eyes'], _rest(e)['axis'])


def _gaze(e):
    """(look bone's head, eyes, gaze) in the world, the scene's frame as it is"""
    r = _rest(e); R = e['rig'].matrix_world; pb = e['rig'].pose.bones[r['bone']]
    h = R @ pb.head; ey = R @ pb.matrix @ r['eyes']
    return h, ey, ey - h


def _aim(e, t, point, hold, neck=None, max_yaw=None, max_pitch=None):
    import bpy
    from mathutils import Vector, Quaternion
    from .core import S, F, sec, fcurve
    key = e['arm'].name; look = e['record'].get('look') or {}; r = _rest(e)
    if r['bone'] is None or r['eyes'] is None or r['axis'] is None:
        _stop("%s (own rig) has no look bone and eyes: look_at() turns rig.look's bone to aim rig.look's eyes; add them to "
              "model.json by hand (tools/blender/README.md, Own rigs)" % key)
    share = NECK if neck is None else float(neck)
    if share and r['neck'] is None and neck is not None: _note(e, 'look_at(neck=%g): it has no look.neck in model.json; its head takes the whole turn' % share)
    my = look.get('max_yaw', 60) if max_yaw is None else max_yaw; mp = look.get('max_pitch', 35) if max_pitch is None else max_pitch
    looks = _look_rig(e); rig = e['rig']; lead = looks[-1][1]; arm = e['arm']; P = Vector(point)
    track = {bn: look_track(rig, bn) for bn, tg in looks}
    f = F(t); f0 = max(1, F(t - LOOK_EASE)); upd = lambda: (S.sc.frame_set(f), bpy.context.view_layer.update())
    fc = fcurve(lead, '["look"]')
    if f0 < f:                                                  # eased in from where it looked (or from no look)
        was = fc.evaluate(f0) if fc else 0.0
        at = {bn: [fcurve(tg, 'location', i).evaluate(f0) for i in range(3)] for bn, tg in looks if fcurve(tg, 'location')}
        _unkey_after(lead, '["look"]', f0)                      # (the look before, still on or easing out: taken over here)
        for bn, tg in looks:
            if bn in at: _unkey_after(tg, 'location', f0, 3); tg.location = at[bn]; tg.keyframe_insert('location', frame=f0)
        lead['look'] = was; lead.keyframe_insert('["look"]', frame=f0)
    lead['look'] = 1.0; lead.keyframe_insert('["look"]', frame=f)
    for c in track.values(): c.mute = True
    upd(); ey0, g0 = _gaze(e)[1:]
    pbs = {bn: rig.pose.bones[bn] for bn in track}
    R = rig.matrix_world; axes = {bn: (R.to_3x3() @ pbs[bn].matrix.to_3x3() @ Vector(dict(AXES)[c.track_axis])).normalized() for bn, c in track.items()}
    pivots = {bn: R @ pbs[bn].head for bn in track}
    for c in track.values(): c.mute = False
    Er = arm.matrix_world.to_3x3().normalized(); Eri = Er.inverted()
    want = P - ey0; base = yaw_pitch(Eri @ g0); yaw, pitch, clamped = clamp_look(base, yaw_pitch(Eri @ want), my, mp)
    y_, p_ = math.radians(yaw), math.radians(pitch)
    aim = ey0 + Er @ Vector((math.sin(y_) * math.cos(p_), -math.cos(y_) * math.cos(p_), math.sin(p_))) * max(0.3, want.length) if clamped else P
    turn = g0.rotation_difference(aim - ey0)
    Ei = lambda: arm.matrix_world.inverted()
    def put(tg, w): tg.location = Ei() @ w; tg.keyframe_insert('location', frame=f)
    for bn, tg in looks:                                       # the neck its share of the way, the head the rest
        q = Quaternion().slerp(turn, share) if bn == r['neck'] and len(looks) > 1 else turn
        dist = max(0.3, (aim - pivots[bn]).length)
        if bn == r['bone'] and len(looks) > 1: upd(); pivots[bn] = _gaze(e)[0]
        put(tg, pivots[bn] + (q @ axes[bn]) * dist)
    for i in range(6):                                         # corrected on the posed rig
        upd(); h, ey, g = _gaze(e); off = math.degrees(g.angle(aim - ey, 0.0))
        if off < AIM_DEG: break
        q = g.rotation_difference(aim - ey); w = arm.matrix_world @ lead.location
        put(lead, h + q @ (w - h))
    upd(); h, ey, g = _gaze(e); off = math.degrees(g.angle(P - ey, 0.0))
    if off >= AIM_DEG:
        print('previz kit: WARN %s look at %.2fs is %.1f deg %s' % (key, t, off, 'past its neck\'s turn' if clamped else 'off after 6 passes'))
    if hold is not None:
        for bn, tg in looks: tg.keyframe_insert('location', frame=F(hold))
        fh = F(hold); said = False                             # kept on its point through the hold: the clip's own turns
        for fr in ([] if clamped else list(range(f + HOLD_STEP, fh, HOLD_STEP)) + [fh]):   # of the head would carry it off;
            for i in range(3):                                 # within max_yaw / max_pitch of the clip's gaze at t (base)
                S.sc.frame_set(fr); bpy.context.view_layer.update(); h, ey, g = _gaze(e)
                Er = arm.matrix_world.to_3x3().normalized(); d = aim - ey
                y2, p2, c2 = clamp_look(base, yaw_pitch(Er.inverted() @ d), my, mp)
                if c2:
                    y_, p_ = math.radians(y2), math.radians(p2); d = Er @ Vector((math.sin(y_) * math.cos(p_), -math.cos(y_) * math.cos(p_), math.sin(p_))) * d.length
                    if not said:
                        said = True; off = math.degrees(g.angle(aim - ey, 0.0))
                        print('previz kit: WARN %s look at %.2fs is %.1f deg past its neck\'s turn at %.2fs (its hold)' % (key, t, off, sec(fr)))
                if math.degrees(g.angle(d, 0.0)) < AIM_DEG: break
                q = g.rotation_difference(d); w = arm.matrix_world @ lead.location
                lead.location = Ei() @ (h + q @ (w - h)); lead.keyframe_insert('location', frame=fr)
        lead.keyframe_insert('["look"]', frame=fh); lead['look'] = 0.0; lead.keyframe_insert('["look"]', frame=F(hold + LOOK_EASE))
    return round((yaw - base[0] + 180) % 360 - 180, 2), round(pitch - base[1], 2)


def act(fig, t0, verb, t1=None, loop=None, layer=None):
    """any clip by its verb from t0: a one-shot its own length unless t1 is given, a loop to t1 or to the next play"""
    e = _entry(fig)
    if _stand_in(e, 'act(%r)' % verb): return
    cl = _clip(e, verb)
    _add(fig, play(cl, t0, t1, loop=loop, layer=layer))


def moves():
    """every own rig's plays as the take's moves ({who, what, t, clip, auto: True}): a play to its own end, else to the
    next base play or the scene's end. auto: the kit's, not the scene's; a caption leaves it out while the scene has a
    move of its own for that figure (unrepeated()), and precheck's on-screen and panel checks never count it"""
    from .figures import FIGS
    from .core import S
    out = []
    for n, e in FIGS.items():
        if e.get('kind') != 'own' or e.get('stand_in'): continue
        starts = sorted(p['t0'] for p in e['plays'] if p['layer'] != 'over')
        for p in e['plays']:
            t1 = end(p)
            if t1 is None: t1 = next((t for t in starts if t > p['t0'] + 1e-6), S.dur)
            out.append(dict(who=n, what=p['what'] or what(p), t=[round(p['t0'], 3), round(t1, 3)], clip=p['action'], auto=True))
    return out


def unrepeated(active):
    """the moves a caption says, of those under way (active): an auto move (moves()') left out while the scene has a move
    of its own for that figure, so "Dog walks down the yard" is not followed by "Dog walk (clip Walk, 1.0x)". Plain
    Python (test_clips.py)"""
    own = {m.get('who') for m in active if not m.get('auto')}
    return [m for m in active if not (m.get('auto') and m.get('who') in own)]


def own_note(fig, what_):
    """stop on a helper that keys a humanoid's bones, for an own rig: "DOG (own rig): pose_bone() keys a kit bone; ..."""
    if is_own(fig): _stop('%s (own rig): %s' % (_entry(fig)['arm'].name, what_))


def own_bone(fig, bone, what_):
    """an own rig's armature, for a helper that rides one of its bones (attach); stopped with a line for a stand-in or a
    bone it has not"""
    e = _entry(fig); key = e['arm'].name
    if e.get('stand_in'): _stop('%s is a stand-in: it has no bones (%s): pin its model' % (key, what_))
    if e['rig'].pose.bones.get(bone) is None: _stop('%s (own rig) has no bone %s (%s; its bones: check/import.json rig.bones)' % (key, bone, what_))
    return e['rig']


def hold_bone(fig):
    """(the hold bone, its length) of an own rig: model.json's rig.hold; hold() is refused without one"""
    e = _entry(fig); key = e['arm'].name; b = e['record'].get('hold')
    if not b: _stop("%s (own rig) has no hold bone: hold() needs model.json's rig.hold (a mouth, a claw), added by hand" % key)
    return b, own_bone(fig, b, 'its rig.hold').data.bones[b].length


def record():
    """the take's own rigs: {tag: {model, plays: [{verb, clip, t, rate, layer, what}], strips, keys}}: what each played,
    and digests of its NLA strips and of the root's keys (the same in the previz and the beauty pass)"""
    import hashlib
    from .figures import FIGS
    from .core import fcurves
    out = {}
    for n, e in FIGS.items():
        if e.get('kind') != 'own': continue
        if e.get('stand_in'): out[n] = dict(stand_in=True); continue
        h = hashlib.sha1()
        for tr in e['rig'].animation_data.nla_tracks:
            for st in tr.strips:
                h.update(('%s %s %.4f %.4f %.4f %.4f %.5f %.5f %s %s;' % (tr.name, st.action.name.split('.', 1)[-1], st.frame_start, st.frame_end,
                          st.action_frame_start, st.action_frame_end, st.scale, st.repeat, st.blend_type, st.extrapolation)).encode())
                fc = st.fcurves.find('influence')
                for kp in (fc.keyframe_points if fc else ()): h.update(('%.4f %.4f;' % tuple(kp.co)).encode())
        k = hashlib.sha1()
        for fc in sorted(fcurves(e['arm']), key=lambda fc: (fc.data_path, fc.array_index)):
            for kp in fc.keyframe_points: k.update(('%s%d %.5f %.5f;' % (fc.data_path, fc.array_index, kp.co[0], kp.co[1])).encode())
        out[n] = dict(model=e['model'], plays=[dict(verb=p['verb'], clip=p['action'], t=[p['t0'], p['t1']], rate=round(p['rate'], 4),
                                                    layer=p['layer'], what=p['what'] or what(p)) for p in e['plays']],
                      strips=h.hexdigest()[:12], keys=k.hexdigest()[:12])
    return out
