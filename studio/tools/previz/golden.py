"""The golden check: a scene script's previz captured as numbers, so a change to the kit can be shown to leave every existing
figure's previz exactly as it was. Run as the Blender script, the scene named after it:
    .venv/bin/python tools/previz/blender_run.py tools/previz/golden.py -- --film <scratch film> --scene <scene script>.py \\
        --capture <out.json> | --compare <golden.json> [--pose-tol <m>] [--report <out.json>] [the scene's own flags]
From the sandbox, through the Mac's runner: python3 scripts/blender-runner/submit.py blender --script studio/tools/previz/golden.py -- ...
It builds the scene with reuse off (PREVIZ_NO_REUSE=1), writes the film's previz/film.json when it has none (a copy of
the film.json beside the scene, else of examples/minimal/film.json), and takes the scene's run() over: the real run() in --facts mode, then the capture:
  - every key (frame, value, both handles, interpolation) of each figure's armature, pose bones, IK targets and poles; for an
    own rig (#76) its root's keys, its armature's rest bones, its NLA strips (action, frames, scale, repeat, blend,
    extrapolation, influence keys), its meshes' hashes and its look's targets (bone, axis, keys), so a previz capture and a --beauty one compare as the same
    animation (the materials aside);
  - every camera object's and camera datablock's keys, and each shot's pos, yaw, pitch, lens, f-stop, subject and focus object;
  - the PLAN; each figure's rest bones and scale; a SHA-256 of each of its parts (vertices, parent bone, parent inverse);
  - each figure's evaluated bone heads and tails every 6 frames ("pose"; an own rig's look chain, its look bone and neck
    and their children, drifts by about 1e-6 m on every frame with its look's Damped Tracks on it, their influence 0
    or not: a constraint's evaluation, the same in every capture);
  - <G>-facts.json without written, built_from, script and seconds (they name the run, not the scene);
  - every `previz kit:` line the scene printed, WARN lines too (a reach past the arm, a look past the neck: they are the
    scene's previz), its seconds written as N (a run's timing) and the location's shared-file lines left out (whether that
    file was built or opened depends on the runs before, not on the scene).
Floats are written as repr, so equal JSON is equal numbers. --capture writes the file (never under tools/: the runner's
rule; copy it there and commit it). --compare prints GOLDEN SAME, or GOLDEN DIFF <file>: and the first 20 differences, and
exits 1. --report <out.json> (with --compare) also writes every difference, grouped by section (figures, shots, plan, pose,
facts, printed), figure, data path (a bone's or a target's key channel, a pose sample's bone, a fact) and the frames (keys,
pose samples) or seconds (facts moments) they are at, each group with its count, its largest change and a channel's changed
key count (golden -> capture), changes of 1e-6 or less counted as noise apart, and prints a line per group. The pose samples alone may differ by --pose-tol metres (default 0): the spread two captures of the same kit showed.
A capture made on another Blender version is refused."""
import json, hashlib, os, re, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ['PREVIZ_NO_REUSE'] = '1'          # a Blender job gets no environment of its own: set here
import bpy
import kit
from kit import beauty, core, output
from kit.core import S, ARGV, arg, fcurves

MINIMAL = os.path.join(HERE, 'examples', 'minimal', 'film.json')
EVERY = 6                                     # pose samples: every 6th frame
DROP = ('written', 'built_from', 'script', 'seconds')
NOT_SCENE = re.compile(r' shared file ')     # the shared file's state, not the scene's
MISSING = object()                            # a key only one capture has
NOISE = 1e-6                                  # --report: a change this small is float noise


class Tee(object):
    def __init__(self, out): self.out = out; self.buf = []
    def write(self, s): self.buf.append(s); return self.out.write(s)
    def flush(self): self.out.flush()
    def __getattr__(self, k): return getattr(self.out, k)


def kit_lines():
    """the scene's `previz kit:` lines, seconds as N, the shared file's left out"""
    return [re.sub(r'\d+(\.\d+)? s\b', 'N s', l) for l in ''.join(TEE.buf).splitlines()
            if l.startswith('previz kit:') and not NOT_SCENE.search(l)]


def kit_commit():
    """the checkout's commit, read from .git (no git program needed)"""
    repo = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
    g = own = os.path.join(repo, '.git')
    if os.path.isfile(g):   # a git worktree, <main>/.claude/worktrees/<name> (#120): its HEAD is in the main checkout's .git
        g = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(repo))), '.git')
        own = os.path.join(g, 'worktrees', os.path.basename(repo))
    try:
        with open(os.path.join(own, 'HEAD')) as fh: ref = fh.read().strip()
        if not ref.startswith('ref: '): return ref
        p = os.path.join(g, ref[5:])
        if os.path.exists(p):
            with open(p) as fh: return fh.read().strip()
        with open(os.path.join(g, 'packed-refs')) as fh:
            for l in fh:
                if l.strip().endswith(ref[5:]): return l.split()[0]
    except OSError:
        pass
    return None


def _keys(idb):
    out = {}
    for fc in fcurves(idb):
        out['%s[%d]' % (fc.data_path, fc.array_index)] = dict(
            mute=fc.mute, modifiers=[m.type for m in fc.modifiers],
            keys=[[kp.co.x, kp.co.y, kp.handle_left.x, kp.handle_left.y, kp.handle_right.x, kp.handle_right.y,
                   kp.interpolation, kp.handle_left_type, kp.handle_right_type] for kp in fc.keyframe_points])
    return out


def _sha(o):
    h = hashlib.sha256()
    co = [0.0] * (len(o.data.vertices) * 3); o.data.vertices.foreach_get('co', co)
    h.update(struct.pack('<%df' % len(co), *co))
    h.update(repr((o.parent_bone, [list(r) for r in o.matrix_parent_inverse], [list(r) for r in o.matrix_basis])).encode())
    return h.hexdigest()


def _posed(n):
    """the armature a figure's pose is read from: its own (a humanoid's), an own rig's (#76), a stand-in's root (no pose)"""
    from kit.figures import FIGS
    return FIGS[n].get('rig') or FIGS[n]['arm']


def _own(e):
    """an own rig's capture: the root's keys, the rig's rest bones, its NLA strips, its meshes, its look's targets (#76)"""
    root, rig = e['arm'], e.get('rig')
    out = dict(scale=list(root.scale), height=e['height'], keys=_keys(root), stand_in=bool(e.get('stand_in')),
               parts={o.name: _sha(o) for o in root.children_recursive if o.type == 'MESH'})
    if e.get('look'):
        from kit.clips import look_track
        out['look'] = {tg.name: dict(bone=bn, axis=look_track(rig, bn).track_axis, keys=_keys(tg)) for bn, tg in e['look']}
    if rig is None: return out
    strips = []
    for tr in rig.animation_data.nla_tracks:
        for st in tr.strips:
            fc = st.fcurves.find('influence')
            strips.append(dict(track=tr.name, action=st.action.name, slot=getattr(st.action_slot, 'identifier', None) if hasattr(st, 'action_slot') else None,
                               frames=[st.frame_start, st.frame_end], range=[st.action_frame_start, st.action_frame_end], scale=st.scale,
                               repeat=st.repeat, blend=st.blend_type, extrapolation=st.extrapolation, blend_in=st.blend_in, blend_out=st.blend_out,
                               influence=[list(kp.co) for kp in fc.keyframe_points] if fc else st.influence))
    out.update(rest={b.name: [list(b.head_local), list(b.tail_local)] for b in rig.data.bones}, strips=strips)
    return out


def capture():
    from kit.figures import FIGS
    from kit.cameras import SHOTS, PLAN
    figs = {}
    for n in sorted(FIGS):
        arm = FIGS[n]['arm']
        if FIGS[n].get('kind') == 'own': figs[n] = _own(FIGS[n]); continue
        figs[n] = dict(scale=list(arm.scale), height=FIGS[n]['height'],
                       rest={b.name: [list(b.head_local), list(b.tail_local)] for b in arm.data.bones},
                       keys=_keys(arm),
                       empties={o.name: dict(loc=list(o.location), bone=o.parent_bone, keys=_keys(o)) for o in arm.children if o.type == 'EMPTY'},
                       parts={o.name: _sha(o) for o in arm.children if o.type == 'MESH'})
    shots = []
    for s_ in SHOTS:
        c = s_['obj']
        shots.append(dict(id=s_['id'], pos=list(s_['pos']), yaw=s_.get('yaw'), pitch=s_.get('pitch'), lens=s_.get('lens'),
                          fstop=c.data.dof.aperture_fstop, subject=s_.get('subject'),
                          focus=c.data.dof.focus_object.name if c.data.dof.focus_object else None,
                          keys=_keys(c), data_keys=_keys(c.data)))
    pose = {}
    for f in range(1, S.nf + 1, EVERY):
        S.sc.frame_set(f)
        pose[str(f)] = {n: {pb.name: [list(_posed(n).matrix_world @ pb.head), list(_posed(n).matrix_world @ pb.tail)]
                            for pb in (_posed(n).pose.bones if _posed(n).pose else ())} for n in sorted(FIGS)}
    with open(os.path.join(beauty.out_dir(), '%s-facts.json' % S.gen)) as fh: facts = json.load(fh)
    for k_ in DROP: facts.pop(k_, None)
    return dict(meta=dict(blender=bpy.app.version_string, kit_commit=kit_commit(), scene=os.path.relpath(SCENE, HERE), gen=S.gen),
                figures=figs, shots=shots, plan=[list(p) for p in PLAN], pose=pose, facts=facts, printed=kit_lines())


def _at(path, k_, v):
    """where a capture's item is: ('frame', n) for a key or a pose sample, ('t', s) for a facts moment, else None"""
    if path == ('pose',): return ('frame', int(k_))
    if path[-1:] == ('keys',) and isinstance(v, list) and v and isinstance(v[0], (int, float)): return ('frame', v[0])
    if path[-1:] == ('moments',) and isinstance(v, dict) and 't' in v: return ('t', v['t'])
    return None


def diff(a, b, path=(), out=None, tol=0.0, worst=None, at=None):
    """the differences between two captures, each (path, golden, capture, at): path the keys and indices down to it (a key
    only one has: MISSING on the other side), at where it is (_at); the pose samples within tol are equal (worst[0]: the
    largest pose difference seen)"""
    out = [] if out is None else out
    if isinstance(a, dict) and isinstance(b, dict):
        for k_ in sorted(set(a) | set(b)):
            if k_ not in a or k_ not in b: out.append((path + (k_,), a.get(k_, MISSING), b.get(k_, MISSING), at))
            else: diff(a[k_], b[k_], path + (k_,), out, tol, worst, _at(path, k_, a[k_]) or at)
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)): diff(x, y, path + (i,), out, tol, worst, _at(path, i, x) or at)
    elif a != b:
        pose = path[:1] == ('pose',) and isinstance(a, float) and isinstance(b, float)
        if pose and worst is not None: worst[0] = max(worst[0], abs(a - b))
        if not (pose and abs(a - b) <= tol): out.append((path, a, b, at))
    return out


def line(d):
    """a difference as '<path>: <golden> != <capture>'"""
    path, a, b, _ = d
    p = ''.join('[%d]' % k_ if isinstance(k_, int) else '.%s' % k_ for k_ in path)
    if a is MISSING or b is MISSING: return '%s: %s' % (p, 'only in the golden' if b is MISSING else 'new')
    return '%s: %r != %r' % (p, a, b)


def group_of(path):
    """(section, figure, data path) of a difference: the figure a key, pose sample or fact is of (None for the rest), the
    data path its names (a key channel, a target, a bone, a fact), the indices of keys, samples and moments left out"""
    sec = path[0]
    fig = path[2] if sec == 'pose' and len(path) > 2 else path[1] if sec == 'figures' and len(path) > 1 else next(
        (path[i + 1] for i, k_ in enumerate(path[:-1]) if k_ in ('figures', 'people') and i > 0), None)
    names = [('[%d]' % k_ if path[i - 1] == 'shots' else None) if isinstance(k_, int) else k_ for i, k_ in enumerate(path) if i > 0]
    data = ' '.join(n for n in names if n and n not in ('keys', 'figures', fig) and not (sec == 'pose' and n == path[1]))
    return sec, fig, data or sec


def change(a, b):
    """how much a number changed (None when it is not a number)"""
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
    return abs(a - b) if num(a) and num(b) else None


def report(d, out):
    """every difference grouped (group_of) with its count, where (the frames or seconds), the largest change, a changed key
    count (golden -> capture) and every line, written to out; a line per group printed. A change of NOISE or less is counted
    (noise) but left out of where and the largest"""
    groups = {}
    for x in d:
        g = groups.setdefault(group_of(x[0]), dict(count=0, noise=0, at=[], largest=None, diffs=[]))
        g['count'] += 1; g['diffs'].append(line(x))
        c = change(x[1], x[2])
        if c is not None and c <= NOISE: g['noise'] += 1; continue          # float noise: counted, not where nor largest
        keys = x[0][-1:] == ('keys',) and isinstance(x[1], list) and isinstance(x[2], list)
        if keys: g.setdefault('key_counts', []).append('%d -> %d' % (len(x[1]), len(x[2])))   # a channel's key count changed
        g['at'] += [x[3]] if x[3] else [('frame', k_[0]) for v in x[1:3] for k_ in v if isinstance(k_, list) and k_] if keys else []
        if x[0] == ('printed',) and isinstance(x[1], list) and isinstance(x[2], list):   # the lines one has and the other not
            g['only_in_golden'] = [l for l in x[1] if l not in x[2]]; g['new'] = [l for l in x[2] if l not in x[1]]
        if c is not None and (g['largest'] is None or c > g['largest']): g['largest'] = c
    rows = []
    for (sec, fig, data), g in sorted(groups.items(), key=lambda kv: tuple('' if v is None else str(v) for v in kv[0])):
        units = sorted({u for u, _ in g['at']}); vals = [v for _, v in g['at']]
        rows.append(dict(section=sec, figure=fig, data=data, count=g['count'], largest=g['largest'],
                         at=dict(unit='/'.join(units), first=min(vals), last=max(vals)) if vals else None,
                         noise=g['noise'], **{k_: g[k_] for k_ in ('key_counts', 'only_in_golden', 'new') if k_ in g}, diffs=g['diffs']))
    sections = {}
    for r in rows:
        s_ = sections.setdefault(r['section'], dict(count=0, groups=0, largest=None))
        s_['count'] += r['count']; s_['groups'] += 1
        if r['largest'] is not None and (s_['largest'] is None or r['largest'] > s_['largest']): s_['largest'] = r['largest']
    p = os.path.abspath(out); os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, 'w') as fh: json.dump(dict(golden=arg('--compare'), count=len(d), sections=sections, groups=rows), fh, indent=1); fh.write('\n')
    for r in rows:
        print('golden report: %-8s %-8s %-60s %5d  largest %-10s %s%s' % (r['section'], r['figure'] or '-', r['data'][:60], r['count'],
              '%.4g' % r['largest'] if r['largest'] is not None else '-', '%s %g-%g' % (r['at']['unit'], r['at']['first'], r['at']['last']) if r['at'] else '',
              ' keys %s' % ', '.join(r['key_counts']) if r.get('key_counts') else ''))
    print('GOLDEN REPORT %s (%d difference(s) in %d group(s))' % (p, len(d), len(rows)))


def take_over(**kw):
    if '--facts' not in ARGV: ARGV.append('--facts')
    try:
        REAL_RUN(**kw)
    except SystemExit as e:
        if e.code not in (0, None): raise
    cap = capture()
    if arg('--capture'):
        p = os.path.abspath(arg('--capture')); os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w') as fh: json.dump(cap, fh, indent=1, sort_keys=True); fh.write('\n')
        print('GOLDEN CAPTURED %s (%d figures, %d shots, %d pose samples)' % (p, len(cap['figures']), len(cap['shots']), len(cap['pose'])))
        sys.exit(0)
    with open(arg('--compare')) as fh: gold = json.load(fh)
    if gold['meta']['blender'] != cap['meta']['blender']:
        sys.exit('golden: %s was captured on Blender %s, this is %s: capture again on this version' % (arg('--compare'), gold['meta']['blender'], cap['meta']['blender']))
    worst = [0.0]
    d = diff({k_: v for k_, v in gold.items() if k_ != 'meta'}, {k_: v for k_, v in cap.items() if k_ != 'meta'},
             tol=float(arg('--pose-tol', 0)), worst=worst)
    print('golden: largest pose difference %.3g m' % worst[0])
    if arg('--report'): report(d, arg('--report'))
    if not d: print('GOLDEN SAME %s (captured at %s)' % (arg('--compare'), gold['meta'].get('kit_commit'))); sys.exit(0)
    print('GOLDEN DIFF %s: %d difference(s)' % (arg('--compare'), len(d)))
    for x in d[:20]: print('  ' + line(x))
    sys.exit(1)


if not arg('--scene') or bool(arg('--capture')) == bool(arg('--compare')):
    sys.exit('golden: --scene <script> and one of --capture <out.json> or --compare <golden.json>')
if arg('--report') and not arg('--compare'):
    sys.exit('golden: --report <out.json> goes with --compare')
SCENE = os.path.abspath(arg('--scene'))
fj = os.path.join(os.path.abspath(arg('--film')), 'previz', 'film.json')
if not os.path.exists(fj):                    # the scene's own film.json beside it (examples/own-rig/), else the minimal example's
    os.makedirs(os.path.dirname(fj), exist_ok=True); own = os.path.join(os.path.dirname(SCENE), 'film.json')
    with open(own if os.path.isfile(own) else MINIMAL) as a, open(fj, 'w') as b: b.write(a.read())
TEE = Tee(sys.stdout); sys.stdout = TEE
REAL_RUN = output.run
kit.run = output.run = take_over
with open(SCENE) as fh: code = compile(fh.read(), SCENE, 'exec')
exec(code, {'__file__': SCENE, '__name__': '__main__'})
