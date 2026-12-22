"""The golden check: a scene script's previz captured as numbers, so a change to the kit can be shown to leave every existing
figure's previz exactly as it was. Run as the Blender script, the scene named after it:
    .venv/bin/python tools/previz/blender_run.py tools/previz/golden.py -- --film <scratch film> --scene <scene script>.py \\
        --capture <out.json> | --compare <golden.json> [--pose-tol <m>] [the scene's own flags]
From the sandbox, through the Mac's runner: python3 scripts/blender-runner/submit.py blender --script studio/tools/previz/golden.py -- ...
It builds the scene with reuse off (PREVIZ_NO_REUSE=1), writes the film's previz/film.json when it has none (a copy of
examples/minimal/film.json), and takes the scene's run() over: the real run() in --facts mode, then the capture:
  - every key (frame, value, both handles, interpolation) of each figure's armature, pose bones, IK targets and poles;
  - every camera object's and camera datablock's keys, and each shot's pos, yaw, pitch, lens, f-stop, subject and focus object;
  - the PLAN; each figure's rest bones and scale; a SHA-256 of each of its parts (vertices, parent bone, parent inverse);
  - each figure's evaluated bone heads and tails every 6 frames ("pose");
  - <G>-facts.json without written, built_from, script and seconds (they name the run, not the scene);
  - every `previz kit:` line the scene printed, its seconds written as N (a run's timing) and the location's shared-file
    lines left out (whether that file was built or opened depends on the runs before, not on the scene). The out-of-reach
    WARN of reach() (#14) is left out too: it is the one line the kit adds, and only for a point past the arm's reach.
Floats are written as repr, so equal JSON is equal numbers. --capture writes the file (never under tools/: the runner's
rule; copy it there and commit it). --compare prints GOLDEN SAME, or GOLDEN DIFF <file>: and the first 20 differences, and
exits 1. The pose samples alone may differ by --pose-tol metres (default 0): the spread two captures of the same kit showed.
A capture made on another Blender version is refused."""
import json, hashlib, os, re, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
os.environ['PREVIZ_NO_REUSE'] = '1'          # a Blender job gets no environment of its own: set here
import bpy
import kit
from kit import core, output
from kit.core import S, ARGV, arg, fcurves

MINIMAL = os.path.join(HERE, 'examples', 'minimal', 'film.json')
EVERY = 6                                     # pose samples: every 6th frame
DROP = ('written', 'built_from', 'script', 'seconds')
NOT_SCENE = re.compile(r' shared file |^previz kit: WARN \S+ reach at ')    # the shared file's state; #14's reach WARN


class Tee(object):
    def __init__(self, out): self.out = out; self.buf = []
    def write(self, s): self.buf.append(s); return self.out.write(s)
    def flush(self): self.out.flush()
    def __getattr__(self, k): return getattr(self.out, k)


def kit_lines():
    """the scene's `previz kit:` lines, seconds as N, the shared file's and #14's reach WARN left out"""
    return [re.sub(r'\d+(\.\d+)? s\b', 'N s', l) for l in ''.join(TEE.buf).splitlines()
            if l.startswith('previz kit:') and not NOT_SCENE.search(l)]


def kit_commit():
    """the checkout's commit, read from .git (no git program needed)"""
    g = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(HERE))), '.git')
    try:
        with open(os.path.join(g, 'HEAD')) as fh: ref = fh.read().strip()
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


def capture():
    from kit.figures import FIGS
    from kit.cameras import SHOTS, PLAN
    figs = {}
    for n in sorted(FIGS):
        arm = FIGS[n]['arm']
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
        pose[str(f)] = {n: {pb.name: [list(FIGS[n]['arm'].matrix_world @ pb.head), list(FIGS[n]['arm'].matrix_world @ pb.tail)]
                            for pb in FIGS[n]['arm'].pose.bones} for n in sorted(FIGS)}
    with open(os.path.join(S.outdir, '%s-facts.json' % S.gen)) as fh: facts = json.load(fh)
    for k_ in DROP: facts.pop(k_, None)
    return dict(meta=dict(blender=bpy.app.version_string, kit_commit=kit_commit(), scene=os.path.relpath(SCENE, HERE), gen=S.gen),
                figures=figs, shots=shots, plan=[list(p) for p in PLAN], pose=pose, facts=facts, printed=kit_lines())


def diff(a, b, path='', out=None, tol=0.0, worst=None):
    """the differences between two captures, as '<path>: <a> != <b>' lines; the pose samples within tol are equal (worst[0]:
    the largest pose difference seen)"""
    out = [] if out is None else out
    if isinstance(a, dict) and isinstance(b, dict):
        for k_ in sorted(set(a) | set(b)):
            if k_ not in a or k_ not in b: out.append('%s.%s: %s' % (path, k_, 'only in the golden' if k_ in a else 'new'))
            else: diff(a[k_], b[k_], '%s.%s' % (path, k_), out, tol, worst)
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)): diff(x, y, '%s[%d]' % (path, i), out, tol, worst)
    elif a != b:
        pose = path.startswith('.pose.') and isinstance(a, float) and isinstance(b, float)
        if pose and worst is not None: worst[0] = max(worst[0], abs(a - b))
        if not (pose and abs(a - b) <= tol): out.append('%s: %r != %r' % (path, a, b))
    return out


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
    if not d: print('GOLDEN SAME %s (captured at %s)' % (arg('--compare'), gold['meta'].get('kit_commit'))); sys.exit(0)
    print('GOLDEN DIFF %s: %d difference(s)' % (arg('--compare'), len(d)))
    for l in d[:20]: print('  ' + l)
    sys.exit(1)


if not arg('--scene') or bool(arg('--capture')) == bool(arg('--compare')):
    sys.exit('golden: --scene <script> and one of --capture <out.json> or --compare <golden.json>')
SCENE = os.path.abspath(arg('--scene'))
fj = os.path.join(os.path.abspath(arg('--film')), 'previz', 'film.json')
if not os.path.exists(fj):
    os.makedirs(os.path.dirname(fj), exist_ok=True)
    with open(MINIMAL) as a, open(fj, 'w') as b: b.write(a.read())
TEE = Tee(sys.stdout); sys.stdout = TEE
REAL_RUN = output.run
kit.run = output.run = take_over
with open(SCENE) as fh: code = compile(fh.read(), SCENE, 'exec')
exec(code, {'__file__': SCENE, '__name__': '__main__'})
