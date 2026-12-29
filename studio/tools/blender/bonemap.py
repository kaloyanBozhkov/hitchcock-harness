"""The bone maps (bonemaps/<id>.json): a humanoid rig family's bones onto the kit's 16 (kit/body.py BONES). Path D
(#34, rig.py --path D) merges each kit bone's source groups into its weights; path C (#13, rig.py --path C) finds the
family of a rig a model kept (import_model.py --keep-rig) and drives it from the kit. Standard library only.
    load_map(id) -> map                    bonemaps/<id>.json, checked (MapError: one line naming each problem)
    maps() -> [id]                         every map there is
    aliases(m, names, table=None)          {the map's bone name: the rig's}: by name, after the map's strip, or through
                                           a VRM file's humanoid table (vrm_names) for a map with "humanoid": "vrm"
    groups(m, names, table=None)           ({kit bone: [the rig's bones riding it]}, the rig's bones the map leaves out);
                                           MapError, naming the kit bones left unmapped, for a rig of another family
    detect(names, given=None, table=None)  (map, groups, left out, aliases): the one map whose bones are all in the rig
                                           (or given's); MapError, naming the closest family, when none fits (#76's hint)
    drive(m) -> {kit bone: source bone}    the bone that takes each kit bone's turn (the map's drive, else its first)
    rides(groups, parents, twin)           {each rig bone: the kit bone it rides (its group's, else its nearest
                                           mapped parent's), None for none}: the weights' kit bones
    counterpart(m)                         the map's counterpart rule (Rigify's ORG- to DEF-), a function, or None
    helpers(groups, parents, deform, constraints, twin)   {a bone left out: the kit bone it joins}: a .vrm's aim bones
                                           (vrm_constraints) and the bones that ride a kit bone only by their
                                           counterpart (Rigify's fingers and face)
    loose(groups, parents, drive)          {kit bone: its bones its own bones do not carry}: path C turns each with its
                                           kit bone and places each from the kit (the hips' top; a Rigify DEF bone hung
                                           from an ORG one; a helper)
    clashes(m, names)                      the rig's names the map's strip makes one (a WARN)
    sides(joints) -> str | None            why a rig's left and right are not the kit's (+x the left), or None
    vrm_names(path) -> {human bone: node}  a .vrm's own humanoid table (VRM 0.x or 1.0), None without one
    vrm_constraints(path)                  a .vrm's own node constraints (VRM 1.0's aim, roll and rotation), {} without
    misposed(heads, bones, height) -> str | None   why a rig posed at its rest correction is not in the kit's rest pose
    kit_joints, extent, symmetrise, upright, joints_off, hang_legs   the joints the proportions are made from
A map: id, family, bones (each kit bone's source bones: every one must be in the rig, the family check), fingers
(a source bone whose name starts with one of these, and is not in bones, rides that kit bone), joints (where each kit
bone's head is, a source joint, and at a chain's end its tail: a joint, or extent: from the first joint towards the
second, out to the farthest of the bone's own vertices), and optionally counterpart ([regex, replacement]: a bone
that rides none of the map's bones rides the one its counterpart's name finds, Rigify's ["^ORG-", "DEF-"]), strip (a
regex removed from the rig's names first: Mixamo's "^mixamorig[0-9]*[:_]"), drive ({kit bone: one of its bones}, path C) and humanoid ("vrm": the names are
VRM humanoid bone names, read through the file's table). Maps are humanoid and complete: all 16 kit bones.
Tested by tools/blender/test_bonemap.py (and test_rig_meshy.py, path D's)."""
import json, math, os, re, struct, sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'previz'))
from kit import body                                            # plain Python outside Blender

MAPS = os.path.join(HERE, 'bonemaps')
MIRROR = 0.01                                       # mapped joints this far from mirrored (m) are symmetrised (body.check)
MIRROR_MAX = 0.03                                   # path C: a pair this far from mirrored (a share of the height) is a joint mapped wrong
CHAIN = {'hips': 'spine', 'spine': 'neck', 'neck': 'head', 'uarm': 'farm', 'farm': 'hand', 'thigh': 'shin', 'shin': 'foot'}
HUMANOID = ('vrm',)
HINT = 'add a bone map (bonemaps/<id>.json), or keep it as its own rig: import the file again with --own (#76: animals, creatures, own clips)'


class MapError(Exception):
    """A skeleton the bone map cannot take, or a map that is not one: one plain line"""


# ---------------------------------------------------------------- the maps
def maps(folder=MAPS):
    """Every map's id, in order"""
    return sorted(f[:-5] for f in os.listdir(folder) if f.endswith('.json'))


def load_map(name='meshy', folder=MAPS):
    """bonemaps/<name>.json, checked: every kit bone has its source bones and its head's joint; strip a regex; drive one
    of its kit bone's bones, no bone driven for two kit bones; MapError otherwise"""
    try:
        with open(os.path.join(folder, f'{name}.json'), encoding='utf-8') as fh:
            m = json.load(fh)
    except (OSError, ValueError) as e:
        raise MapError(f'no bone map {name} ({e})')
    kit = body.BONES
    bones = m.get('bones', {})
    named = {b for bs in bones.values() for b in bs}
    probs = [f'{k} has no source bones' for k in kit if not bones.get(k)]
    probs += [f'{k}: not a kit bone' for k in sorted(set(bones) - set(kit))]
    probs += [f'{k} has no head joint' for k in kit if not (m.get('joints', {}).get(k) or {}).get('head')]
    for k, j in m.get('joints', {}).items():
        tail = j.get('tail')
        ends = [j.get('head')] + (tail['extent'] if isinstance(tail, dict) else [tail] if tail else [])
        probs += [f'{k}: joint {e} is not a mapped bone' for e in ends if e not in named]
    probs += [f'drive {k}: {b} is not one of its bones' for k, b in (m.get('drive') or {}).items() if b not in bones.get(k, ())]
    dv = m.get('drive') or {}                       # drive()'s bones (a broken drive named above): one rig bone a kit bone
    driven = [dv[k] if dv.get(k) in (bs or ()) else (bs or [None])[0] for k, bs in bones.items()]
    probs += [f'drive: {b} takes the turn of {", ".join(k for k, d in zip(bones, driven) if d == b)}'
              for b in sorted({d for d in driven if d is not None and driven.count(d) > 1})]
    try:
        re.compile(m.get('strip') or '')
    except re.error as e:
        probs.append(f'strip: not a regex ({e})')
    c = m.get('counterpart')
    if c is not None:
        if not (isinstance(c, list) and len(c) == 2 and all(isinstance(x, str) for x in c)):
            probs.append('counterpart: not [regex, replacement]')
        else:
            try:
                re.compile(c[0])
            except re.error as e:
                probs.append(f'counterpart: not a regex ({e})')
    if m.get('humanoid') not in (None,) + HUMANOID:
        probs.append(f'humanoid: {m["humanoid"]!r} is not one of {", ".join(HUMANOID)}')
    if probs:
        raise MapError(f'bonemaps/{name}.json: ' + '; '.join(probs))
    return m


def aliases(m, names, table=None):
    """{the map's bone name: the rig's} for the rig's bones the map can name: through the VRM table for a humanoid
    "vrm" map (none without a table), else by name after the map's strip (clashes(): of two that strip the same, the one named so exactly, else the first).
    A face map's too (face.py): {its key: the mesh's}"""
    names = list(names)
    if m.get('humanoid') == 'vrm':
        return {h: n for h, n in (table or {}).items() if n in names}
    return {a: ns[0] for a, ns in _stripped(m, names).items()}


def _stripped(m, names):
    """{the map's name: [the names its strip makes that]}, the one named so exactly first, then in order"""
    seen = {}
    for n in names:
        seen.setdefault(re.sub(m['strip'], '', n) if m.get('strip') else n, []).append(n)
    return {a: sorted(ns, key=lambda n: n != a) for a, ns in seen.items()}


def clashes(m, names):
    """{alias: [the rig's names]} for two or more of the rig's names that the map's strip makes the same (aliases()
    takes the first of each list: a WARN)"""
    return {} if m.get('humanoid') == 'vrm' or not m.get('strip') else {a: ns for a, ns in _stripped(m, names).items() if len(ns) > 1}


def unmapped(m, alias):
    """(the kit bones with a source bone the rig lacks, those source bones)"""
    kit = [k for k, bs in m['bones'].items() if any(b not in alias for b in bs)]
    return kit, sorted({b for k in kit for b in m['bones'][k] if b not in alias})


def groups(m, names, table=None):
    """{kit bone: [the rig's bones riding it]} for a rig whose bones are names, and the names the map leaves out.
    MapError, naming the kit bones left unmapped, when one of the map's bones is not in the rig (another family, or
    part of one)"""
    names = list(names)
    alias = aliases(m, names, table)
    kit, missing = unmapped(m, alias)
    if kit:
        raise MapError(f'the rig is not {m["id"]}\'s family ({m.get("family", "")}): kit bones '
                       f'{", ".join(kit)} unmapped (no {", ".join(missing)})')
    named = {alias[b] for bs in m['bones'].values() for b in bs}
    out = {k: [alias[b] for b in bs] for k, bs in m['bones'].items()}
    by = {n: a for a, n in alias.items()}
    rest = []
    for b in names:
        if b in named:
            continue
        k = next((k for k, p in (m.get('fingers') or {}).items() if by.get(b, b).startswith(p)), None)
        if k:
            out[k].append(b)
        else:
            rest.append(b)
    return out, rest


def detect(names, given=None, table=None, folder=MAPS):
    """(the map, its groups, the rig's bones it leaves out, its aliases): given's map, else the one of every map whose
    bones are all in the rig. MapError when the rig fits none (the closest family named, with its unmapped kit bones,
    and HINT), or more than one (a fault in the maps)"""
    names = list(names)
    fits, near = [], []
    for name in [given] if given else maps(folder):
        m = load_map(name, folder)
        try:
            fits.append((name, (m, *groups(m, names, table), aliases(m, names, table))))
        except MapError:
            near.append((len(unmapped(m, aliases(m, names, table))[0]), name, m))
    if len(fits) > 1:
        raise MapError(f'the rig fits the bone maps {", ".join(f[0] for f in fits)}: a rig is one family, so one of the '
                       'maps is wrong (give --map <id> to choose)')
    if fits:
        return fits[0][1]
    if not near:
        raise MapError(f'there are no bone maps in {os.path.relpath(folder, HERE)}/')
    _, name, m = min(near, key=lambda t: t[:2])
    kit, missing = unmapped(m, aliases(m, names, table))
    if given:
        raise MapError(f'the rig is not {name}\'s family ({m.get("family", "")}): kit bones {", ".join(kit)} unmapped '
                       f'(no {", ".join(missing)}); {HINT}')
    raise MapError(f'the rig is no family the kit knows (closest: {name}: kit bones {", ".join(kit)} unmapped '
                   f'(no {", ".join(missing)})); {HINT}')


def drive(m):
    """{kit bone: the map's bone that takes its turn}: the map's drive, else the first of its bones"""
    return {k: (m.get('drive') or {}).get(k) or bs[0] for k, bs in m['bones'].items()}


def rides(gmap, parents, twin=None):
    """{each of the rig's bones (parents: {bone: its parent or None}): the kit bone it rides}: its own group's in gmap
    ({kit bone: [the rig's bones]}, groups()'), else its nearest parent's that is in one; None when no parent up to the
    top is (a bone of a control rig, or one hung from it). twin(name) -> name: a bone's counterpart (counterpart()),
    taken for it on the way up when it is in a group itself (Rigify's ORG-hand.L stands for DEF-hand.L)"""
    col = {b: k for k, bs in gmap.items() for b in bs}
    out = {}
    for b in parents:
        a = b
        while a is not None and a not in col and (twin is None or twin(a) not in col):
            a = parents.get(a)
        out[b] = None if a is None else col.get(a) or col.get(twin(a))
    return out


def counterpart(m):
    """The map's counterpart rule as a function (name -> name), or None: counterpart [regex, replacement] (Rigify's
    ["^ORG-", "DEF-"]: a DEF bone hung from an ORG bone rides the kit bone that ORG bone's DEF twin rides)"""
    c = m.get('counterpart')
    return (lambda n: re.sub(c[0], c[1], n, count=1)) if c else None


def helpers(gmap, parents, deform, constraints=None, twin=None):
    """{a deform bone the map leaves out: the kit bone it joins}, so it turns with that bone:
      - an aim bone (constraints: {bone: {kind, source, weight, axis}}, vrm_constraints(): a .vrm's own; Blender's glTF
        importer drops them) joins the kit bone of its source's parent (VRoid's J_Aim_L_UpperLeg aims at the lower leg:
        the thigh's), when it rides another one;
      - a bone that rides no kit bone but by its counterpart (twin: counterpart()) joins that one (a Rigify finger or
        face DEF bone hung from an ORG bone).
    A roll or rotation bone (VRoid's J_Roll_: a share of its source's twist or bend) keeps riding its parent"""
    kit, near = rides(gmap, parents), rides(gmap, parents, twin) if twin else {}
    mapped, out = {b for bs in gmap.values() for b in bs}, {}
    for b in parents:
        if b in mapped or b not in deform:
            continue
        c = (constraints or {}).get(b) or {}
        k = kit.get(parents.get(c.get('source'))) if c.get('kind') == 'aim' else None
        if k and k != kit.get(b):
            out[b] = k
        elif kit.get(b) is None and near.get(b):
            out[b] = near[b]
    return out


TRAILS = {'ear': 'ear', 'ears': 'ear', 'tail': 'tail', 'tails': 'tail'}      # the word in a bone's name that makes it part of an ear or a tail: that chain's kind
NO_TRAIL = set('ring rings pendant pendants stud studs bud buds phone phones muff muffs flap flaps hair pony twin pig braid coat shirt dress skirt cape cloak jacket cloth ribbon bow belt kite'.split())    # with one of these it is hair, clothes or jewellery


def words(name):
    """A bone's name in words, small: mixamorig:LeftEar1, LEFT_EAR, LEFTEAR and TailB3 have ear or tail in them; Rear, Gear and Ponytail do not"""
    return [w for part in re.findall(r'[A-Z]+(?![a-z])|[A-Z]?[a-z]+', name.rsplit(':', 1)[-1]) for w in re.sub(r'^(left|right)(?=(ears?|tails?)$)', r'\1 ', part.lower()).split()]


def trails(extra, parents, skinned, given=None):
    """The ears and tails among the bones the kit does not drive (extra) that carry skin (skinned: a control bone moves nothing of its own), found by their
    names: {name: {kind, bones: from the root to the tip}}. A chain goes on through the bones that hang on it, whatever they are called, the longest way where
    it forks (the rest rides along). parents: {bone: its parent}. Its name is its kind, with .L or .R when its bones say left or right, and a number when that is taken.
    given (rig.py --trail) has the last word: "<name>=<bone>,<bone>" for a chain whose bones are called something else, its name beginning with ear, tail
    or hair (hair is never found by itself: a rig may have hundreds of its bones); "<name>=" for one that is none; "none" for none at all. MapError for a bone that isn't there, or that doesn't hang on the one before it"""
    free = [b for b in parents if b in set(extra) and b in skinned]
    kind = lambda b: next((TRAILS[w] for w in words(b) if w in TRAILS), None) if b in free and not NO_TRAIL & set(words(b)) else None
    def line(b):
        return [b] + max((line(c) for c in free if parents[c] == b), key=len, default=[])
    out = {}
    for b in free if 'none' not in (given or ()) else ():
        k = kind(b)
        if k and not (parents[b] and kind(parents[b]) == k):
            w = words(b); side = '.L' if 'left' in w or w[-1] == 'l' else '.R' if 'right' in w or w[-1] == 'r' else ''; name, n = k + side, 2
            while name in out:
                name, n = f'{k}{side}{n}', n + 1
            out[name] = {'kind': k, 'bones': line(b)}
    for g in given or ():
        name, eq, bones = g.partition('=')
        k, bones = next((k for k in ('ear', 'tail', 'hair') if name.startswith(k)), None), [b for b in bones.split(',') if b]
        if g == 'none':
            continue
        if not eq or not k:
            raise MapError(f'--trail {g}: "<name>=<bone>,<bone>...", the name one like ear.L, ear.R, tail or hair.L; "<name>=" drops one, "none" all')
        if not bones and name not in out:
            raise MapError(f'--trail {g}: there is no such ear or tail to drop (found: {", ".join(out) or "none"})')
        out.pop(name, None)
        for a, b in zip([None] + bones, bones):
            if b not in extra:
                raise MapError(f'--trail {name}: ' + (f'the kit drives {b} itself' if b in parents else f'the rig has no bone {b}'))
            if a and parents[b] != a:
                raise MapError(f'--trail {name}: {b} does not hang on {a}')
        if bones:
            out = {n: t for n, t in out.items() if not set(t['bones']) & set(bones)}
            out[name] = {'kind': k, 'bones': bones}
    return out


def held(trails, given):
    """The ears and tails (bonemap.trails()) with how each is held: --rest's, "<name>=<turn>:<lift>,..." in degrees to the character's left and up, one
    pair a bone from the root on; MapError for one that is not there or has another number of bones"""
    out = {k: dict(t) for k, t in trails.items()}
    for g in given or ():
        name, _, pairs = g.partition('=')
        try:
            rest = [[float(x) for x in p.split(':')] for p in pairs.split(',')]
        except ValueError:
            rest = []
        if name not in out:
            raise MapError(f'--rest {name}: the rig has no such ear or tail (it has: {", ".join(out) or "none"})')
        if len(rest) != len(out[name]['bones']) or any(len(p) != 2 or not all(-180 <= x <= 180 for x in p) for p in rest):
            raise MapError(f'--rest {name}: a turn:lift in degrees for each of its {len(out[name]["bones"])} bones, as {name}={",".join(["10:0"] * len(out[name]["bones"]))}')
        out[name]['rest'] = rest
    return out


def loose(gmap, parents, drive):
    """{kit bone: its bones its own bones do not carry}: the driven bone (drive: kit bone to it) when no bone of the map is
    above it (the hips' top; a Rigify DEF bone hung from an ORG one, whose constraints the bind removes); another of its
    bones when the nearest bone of the map above it is none, or another kit bone's (a helper: it would turn with that
    one). The rest correction turns each with its kit bone and the bind places each from the kit (kit/cast.py retarget)"""
    col = {b: k for k, bs in gmap.items() for b in bs}

    def above(b):
        p = parents.get(b)
        while p is not None and p not in col:
            p = parents.get(p)
        return p
    return {k: [b for b in bs if above(b) is None or (b != drive[k] and col[above(b)] != k)] for k, bs in gmap.items()}


def gltf_json(path):
    """A glTF binary's (a .vrm's) JSON chunk; MapError when it is not one"""
    try:
        with open(path, 'rb') as fh:
            magic, _, _ = struct.unpack('<4sII', fh.read(12))
            size, kind = struct.unpack('<I4s', fh.read(8))
            doc = json.loads(fh.read(size)) if magic == b'glTF' and kind == b'JSON' else None
    except (OSError, ValueError, struct.error) as e:
        raise MapError(f'{os.path.basename(path)}: not a glTF binary ({e})')
    if doc is None:
        raise MapError(f'{os.path.basename(path)}: not a glTF binary (no JSON chunk first)')
    return doc


def _node_name(doc):
    nodes = doc.get('nodes') or []
    return lambda i: nodes[i].get('name') if isinstance(i, int) and 0 <= i < len(nodes) else None


def vrm_names(path):
    """{VRM humanoid bone name: its node's name} from a .vrm (a glTF binary) file's JSON chunk: VRM 0.x's
    extensions.VRM.humanoid.humanBones [{bone, node}], or VRM 1.0's extensions.VRMC_vrm.humanoid.humanBones {name:
    {node}}; None when the file has neither. The node's name is the bone's in Blender. MapError when it is not a glTF
    binary"""
    doc = gltf_json(path)
    ext, name = doc.get('extensions') or {}, _node_name(doc)
    if isinstance((ext.get('VRMC_vrm') or {}).get('humanoid', {}).get('humanBones'), dict):
        got = {h: name(b.get('node')) for h, b in ext['VRMC_vrm']['humanoid']['humanBones'].items()}
    elif isinstance((ext.get('VRM') or {}).get('humanoid', {}).get('humanBones'), list):
        got = {b.get('bone'): name(b.get('node')) for b in ext['VRM']['humanoid']['humanBones']}
    else:
        return None
    return {h: n for h, n in got.items() if h and n}


def vrm_constraints(path):
    """{node name: {kind (aim, roll or rotation), source (a node name), weight, axis}} from a .vrm's VRM 1.0 node
    constraints (each node's extensions.VRMC_node_constraint.constraint); {} without any (VRM 0.x has none)"""
    doc = gltf_json(path)
    name, out = _node_name(doc), {}
    for n in doc.get('nodes') or []:
        for kind, c in (((n.get('extensions') or {}).get('VRMC_node_constraint') or {}).get('constraint') or {}).items():
            if n.get('name') and name(c.get('source')):
                out[n['name']] = {'kind': kind, 'source': name(c['source']), 'weight': c.get('weight', 1.0),
                                  'axis': c.get('aimAxis') or c.get('rollAxis')}
    return out


# ---------------------------------------------------------------- the joints
def _sub(a, b): return [x - y for x, y in zip(a, b)]


def extent(head, a, b, points):
    """From head along a to b, out to the farthest of points (head itself when there are none past it)"""
    d = _sub(b, a)
    k = math.sqrt(sum(x * x for x in d)) or 1.0
    u = [x / k for x in d]
    far = max((sum(x * y for x, y in zip(_sub(p, head), u)) for p in points), default=0.0)
    return [h + max(far, 0.0) * x for h, x in zip(head, u)]


def kit_joints(m, heads, points_of):
    """{kit bone: (head, tail)} from the rig's joint heads {name: [x, y, z]} by the map's joints: each head a named
    joint; a tail its chain's next kit bone's head (CHAIN), else the map's tail (a joint, or its extent over
    points_of(kit bone), that bone's own vertices)"""
    head = {k: list(heads[j['head']]) for k, j in m['joints'].items()}
    out = {}
    for k, j in m['joints'].items():
        part, _, side = k.partition('.')
        nxt = CHAIN.get(part)
        tail = j.get('tail')
        if nxt:
            t = head[nxt + ('.' + side if side else '')]
        elif isinstance(tail, dict):
            a, b = tail['extent']
            t = extent(head[k], heads[a], heads[b], points_of(k))
        else:
            t = list(heads[tail])
        out[k] = (head[k], t)
    return out


def symmetrise(bones, within=MIRROR):
    """The bones with each .L and .R pair mirrored about x = 0 (their mean) when they are more than within apart, as
    body.check needs; and {pair: how far apart they were (m)} for those"""
    out, moved = dict(bones), {}
    for n in [n for n in bones if n.endswith('.L')]:
        r = n[:-1] + 'R'
        far = max(max(abs(bones[n][i][0] + bones[r][i][0]), abs(bones[n][i][1] - bones[r][i][1]),
                      abs(bones[n][i][2] - bones[r][i][2])) for i in (0, 1))
        if far > within:
            mean = [[(abs(bones[n][i][0]) + abs(bones[r][i][0])) / 2] + [(bones[n][i][c] + bones[r][i][c]) / 2 for c in (1, 2)]
                    for i in (0, 1)]
            out[n] = tuple(list(p) for p in mean)
            out[r] = tuple([-p[0], p[1], p[2]] for p in mean)
            moved[f'{n} {r}'] = round(far, 4)
    return out, moved


def upright(bones, height):
    """The bones with the head's tail straight above its head, at the model's height (the record's head_top, as
    body.from_rest_bones takes it): the kit's rest head is upright (body.check: the eyes are measured up it) and reaches
    the top; Meshy's head_end leans and stops short"""
    h = bones['head'][0]
    return dict(bones, head=(h, [h[0], h[1], height]))


def joints_off(bones, ref):
    """{kit bone: how far its head is from ref's (m)}"""
    return {k: round(math.dist(bones[k][0], ref[k][0]), 4) for k in ref if k in bones}


def misposed(heads, bones, height):
    """Why a rig posed at its rest correction (heads: {kit bone: where its joint stands}, m) is not in the kit's rest pose
    (bones: the record's {kit bone: (head, tail)}), one phrase, or None: each head within the most the record's mirroring
    can move it (symmetrise() takes a pair's mean: half of MIRROR_MAX of the height on each axis, a pair further apart
    being refused at the rig) and 1 mm. What a rig left in its own rest, a T, fails by its arms"""
    most = math.sqrt(3) * MIRROR_MAX / 2 * height + 0.001
    far = {k: d for k, d in joints_off({k: (h,) for k, h in heads.items()}, bones).items() if d > most}
    if not far:
        return None
    k = max(far, key=far.get)
    return f'{len(far)} of its joints are off the kit\'s rest pose, the most {k} by {far[k]:.3f} m (limit {most:.3f})'


def sides(joints):
    """Why the rig's .L and .R are not the kit's sides, one line, or None: each .L upper arm, hand and thigh head on +x of
    the hips' head and each .R on -x (a rig facing +Y has them the other way, and abs() in symmetrise would hide it)"""
    x0 = joints['hips'][0][0]
    wrong = [b + s for b in ('uarm.', 'hand.', 'thigh.') for s, k in body.SIDES if (joints[b + s][0][0] - x0) * k <= 0]
    if not wrong:
        return None
    if len(wrong) == 6:
        return 'the rig\'s left is on -x: it faces +Y; re-import with --turn 180'
    return (f'the rig\'s left and right are mixed ({", ".join(wrong)} on the wrong side of the hips): a bone map\'s .L and '
            '.R are swapped, or the rig is; check bonemaps/<id>.json')


def _turn(p, o, axis, c, s):
    """p turned about the axis (a unit vector) through o, by the angle whose cosine and sine are c and s (Rodrigues)"""
    v = _sub(p, o)
    k = axis
    cross = [k[1] * v[2] - k[2] * v[1], k[2] * v[0] - k[0] * v[2], k[0] * v[1] - k[1] * v[0]]
    dot = sum(a * b for a, b in zip(k, v))
    return [o[i] + v[i] * c + cross[i] * s + k[i] * dot * (1 - c) for i in range(3)]


def hang_legs(bones):
    """bones {kit bone: (head, tail)} with each leg (thigh, shin and foot together) turned about its hip joint until the
    ankle is straight below it, as the kit's rest leg stands (body.from_landmarks: hip and ankle on one vertical line);
    the shape of the leg kept. Path C's rest pose, with body.hang_arms"""
    out = dict(bones)
    for s, _ in body.SIDES:
        hip, ankle = list(bones['thigh.' + s][0]), list(bones['shin.' + s][1])
        d = _sub(ankle, hip)
        n = math.sqrt(sum(x * x for x in d)) or 1.0
        u = [x / n for x in d]
        axis = [-u[1], u[0], 0.0]                    # u x (0, 0, -1): the turn that takes u straight down
        sin = math.hypot(*axis[:2])
        if sin < 1e-9:
            continue
        axis = [a / sin for a in axis]
        for b in ('thigh.', 'shin.', 'foot.'):
            out[b + s] = tuple(_turn(list(p), hip, axis, -u[2], sin) for p in bones[b + s])
    return out
