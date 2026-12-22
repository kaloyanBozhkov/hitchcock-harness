"""A standing figure's mesh, measured: which way is up, which way it faces, its joints in the T-pose, its arm line and its
head. numpy only (no bpy): tools/blender/import_model.py hands it the mesh inside Blender, test_meshfit.py box figures
built with numpy. Blender's axes: Z up; a figure faces -Y with its left at +X.

    surface(verts, tris, n=200000, seed=0) -> points   points spread evenly over the surface (by area), so a box's flat
                                                       sides count as a dense sphere does; the measures below take them
    up_axis(p) -> (deg about X, evidence)   0 unless Z is the smallest extent: the model lies (a Y-up file), turned +90 or
                                            -90 about X so that the end where the legs split goes down
    facing(p) -> (deg about Z | None, evidence)   for an upright figure: the turn that makes the toes point -Y; sideways
                                            (X the smallest extent) +-90, else 0 or 180; None when the toes say nothing
                                            (offset under 1 % of the height): facing unsure
    landmarks(p) -> L                       rig_fit.landmarks' joints of a T-pose figure facing -Y, feet on z 0, x centred
                                            (the thick-arm shoulder kept), with the head base by the area profile
    head_base(p, L) -> (z | None, how)      the neck notch, or the step at the bottom of a head box; None: neither
    bands(p, L) -> L                        L with thigh_r, half_width and half_depth (figure_check's bands, lifted here)
    tpose_angle(p, L) -> degrees            the arm line's angle below horizontal; 90 when the arms are not out at all
    head_to_height(L) -> ratio              the head (head base to top) over the height
    parts(n, edges) -> int                  the connected pieces of a mesh of n vertices
Tested by tools/blender/test_meshfit.py and the app's scripts/blender-meshfit-test.ts."""
import math

import numpy as np

UNSURE = 0.01               # facing: a toe offset under this much of the height says nothing
NECK = 0.03                 # the neck joint this much of the height below the head base (the spike's head - neck)
STEP = 1.3                  # the head base: a cross-section area this many times another, above or below it
TOP = 0.9                   # the head base is searched between the shoulder line and this much of the height: a head
                            # shorter than 10 % of the height (a realistic adult's is about 13 %) is past it, and the
                            # spike's neck + 0.03 H is the fallback
TPOSE = 25                  # arms further below horizontal than this: not a T-pose (the rig paths need one)
HANGING = 1.4               # tpose_angle: the widest slice under this many times the median slice's width: arms not out


def rot_x(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[1, 0, 0], [0, c, -s], [0, s, c]])


def rot_z(deg):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])


def surface(verts, tris, n=200000, seed=0):
    """n points on the triangles (verts (k, 3), tris (m, 3) indices), each triangle getting its share by area; the same
    points for the same mesh and seed"""
    v, t = np.asarray(verts, float), np.asarray(tris, int).reshape(-1, 3)
    a, b, c = v[t[:, 0]], v[t[:, 1]], v[t[:, 2]]
    area = 0.5 * np.linalg.norm(np.cross(b - a, c - a), axis=1)
    rng = np.random.default_rng(seed)
    i = rng.choice(len(t), n, p=area / area.sum())
    s, r = np.sqrt(rng.random(n))[:, None], rng.random(n)[:, None]
    return (1 - s) * a[i] + s * (1 - r) * b[i] + s * r * c[i]


def extents(p):
    return np.ptp(p, axis=0)


def _rnd(x, k=4):
    return round(float(x), k)


def _centre_fill(p, h, w, end):
    """The share of the points of the band 2-12 % of the length in from one end of axis h that lie within 3 % of the
    length of the middle of axis w: legs split leave it empty, a head or a body fills it"""
    lo, hi = p[:, h].min(), p[:, h].max()
    n = hi - lo
    d = (p[:, h] - lo) if end == 'lo' else (hi - p[:, h])
    band = p[(d > 0.02 * n) & (d < 0.12 * n)]
    if not len(band):
        return 1.0
    mid = (p[:, w].min() + p[:, w].max()) / 2
    return float(np.mean(np.abs(band[:, w] - mid) < 0.03 * n))


def _widest(p, h, w):
    """Where along axis h the figure is widest along w (the arm line of a T-pose), as a share of the length from lo"""
    lo, hi = p[:, h].min(), p[:, h].max()
    edges = np.linspace(lo, hi, 41)
    k = np.clip(np.digitize(p[:, h], edges) - 1, 0, 39)
    widths = [np.ptp(p[k == j, w]) if np.any(k == j) else 0 for j in range(40)]
    return (int(np.argmax(widths)) + 0.5) / 40


def up_axis(p):
    """The turn about X (degrees) that stands the figure up, and why. Z not the smallest extent: 0 (it stands). Else it
    lies along Y (a Y-up file): the end where the legs split (its middle empty near that end) goes down, +90 when that is
    -Y; when neither end shows a split, the end away from the arm line (the widest place) does"""
    ext = extents(p)
    ev = {'extents': [_rnd(x) for x in ext]}
    if ext[2] > min(ext[0], ext[1]):
        return 0, {**ev, 'by': 'Z is not the smallest extent: standing'}
    fill = {e: _centre_fill(p, 1, 0, e) for e in ('lo', 'hi')}
    ev['centre_fill'] = {k: _rnd(v, 3) for k, v in fill.items()}
    if min(fill.values()) < 0.02 and max(fill.values()) > 0.05:
        legs = 'lo' if fill['lo'] < fill['hi'] else 'hi'
        ev['by'] = 'lying (Z the smallest extent): the legs split at the %sY end' % ('-' if legs == 'lo' else '+')
    else:
        arm = _widest(p, 1, 0)
        legs = 'hi' if arm < 0.5 else 'lo'
        ev.update(arm_line=_rnd(arm, 3), by='lying (Z the smallest extent): no leg split; the arm line is nearer the %sY end' % ('-' if legs == 'hi' else '+'))
    return (90 if legs == 'lo' else -90), ev


def toes(p, axis):
    """How far the feet reach past the legs towards +axis, less how far towards -axis (the heels): positive when the
    toes point +axis; 0 when the figure shows no ankle. Slices 1 % of the height thick, up to 30 % of it, each with its
    extent along axis: the feet are the slices from the floor up to the ankle, the first slice 10 % narrower than the
    widest below it; the legs the slices from there up while each stays within 10 % of the narrowest of them. A foot as
    deep as its leg (a chibi's round foot) shows no ankle"""
    z0, H = p[:, 2].min(), np.ptp(p[:, 2])
    z = p[:, 2] - z0
    rows = []
    for a in np.arange(0, 0.3, 0.01):
        q = p[(z >= a * H) & (z < (a + 0.01) * H), axis]
        if len(q) < 20:
            break
        lo, hi = np.percentile(q, (1, 99))
        rows.append((lo, hi, hi - lo))
    k = next((j for j in range(1, len(rows)) if rows[j][2] < 0.9 * max(r[2] for r in rows[:j])), None)
    if k is None:
        return 0.0
    legs = []
    for r in rows[k:]:
        if legs and r[2] > 1.1 * min(x[2] for x in legs):
            break
        legs.append(r)
    if len(legs) < 2:
        return 0.0
    f_lo, f_hi = min(r[0] for r in rows[:k]), max(r[1] for r in rows[:k])
    a_lo, a_hi = float(np.median([r[0] for r in legs])), float(np.median([r[1] for r in legs]))
    return float((f_hi - a_hi) - (a_lo - f_lo))


def facing(p):
    """The turn about Z (degrees) that makes an upright figure face -Y, and why; None when the toes say nothing. The
    smaller of the X and Y extents is the depth: X sideways (+-90), Y front or back (0, 180)"""
    ext = extents(p)
    axis = 0 if ext[0] < ext[1] else 1
    t = toes(p, axis)
    ev = {'extents': [_rnd(x) for x in ext], 'depth_axis': 'XY'[axis], 'toe_offset': _rnd(t), 'toe_share': _rnd(t / ext[2], 3)}
    if abs(t) < UNSURE * ext[2]:
        return None, {**ev, 'by': 'facing unsure: the toe offset is under %d %% of the height' % round(UNSURE * 100)}
    sign = '+' if t > 0 else '-'
    turn = (-90 if t > 0 else 90) if axis == 0 else (180 if t > 0 else 0)
    return turn, {**ev, 'by': 'the toes point %s%s' % (sign, 'XY'[axis])}


def _slices(z, lo, hi, dz):
    """Slice edges from hi down to lo, dz apart: [(top, bottom)]"""
    k = max(1, int(round((hi - lo) / dz)))
    tops = hi - dz * np.arange(k)
    return [(t, t - dz) for t in tops]


def _area(q):
    if len(q) < 20:
        return None
    x0, x1 = np.percentile(q[:, 0], (1, 99))
    y0, y1 = np.percentile(q[:, 1], (1, 99))
    return float((x1 - x0) * (y1 - y0))


def head_base(p, L):
    """The head base by the cross-section area (x extent by y extent of each slice, the arms left out) from the top down:
    the top of the narrowest run of slices between the shoulder line and TOP of the height, when the head above it is
    clearly bigger (STEP times): a run that widens again below is the neck notch, else the step at the bottom of a head
    box. A head box narrower than the body under it: the biggest step of the area there (STEP times). (None, why) when
    the profile shows neither"""
    H, sx, hx = L['H'], L['shoulder_x'], L['hand_x']
    ax, z = np.abs(p[:, 0]), p[:, 2]
    outer = z[ax > (sx + hx) / 2]
    if len(outer):
        a_lo, a_hi = np.percentile(outer, (2, 98))
        a_hi += 0.25 * (hx - sx) * math.tan(math.radians(25)) if hx > sx else 0
        p = p[~((ax > sx) & (z >= a_lo) & (z <= a_hi))]
    dz = 0.005 * H
    prof = [(t, b, _area(p[(p[:, 2] < t) & (p[:, 2] >= b)])) for t, b in _slices(p[:, 2], L['arm_z'], H, dz)]
    prof = [(t, b, a) for t, b, a in prof if a is not None]
    win = [i for i, (t, b, a) in enumerate(prof) if b >= L['arm_z'] and t <= TOP * H]
    if not win:
        return None, 'no slices between the shoulder line and %d %% of the height' % round(TOP * 100)
    ok = lambda z_: L['arm_z'] + 0.01 * H < z_ < 0.95 * H
    i = min(win, key=lambda j: prof[j][2])
    a_min = prof[i][2]
    top = i
    while top - 1 in win and prof[top - 1][2] <= 1.1 * a_min:
        top -= 1
    head = max((a for _, _, a in prof[:top]), default=0)
    if head >= STEP * a_min and ok(prof[top][0]):
        below = [prof[j][2] for j in win if j > i]
        return float(prof[top][0]), 'neck notch' if below and max(below) > 1.1 * a_min else 'head box step'
    # a head box narrower than the body under it: the biggest step between the 3 slices above and the 3 below
    mean = lambda js: float(np.mean([prof[j][2] for j in js]))
    steps = [(max(mean(range(j - 3, j)) / mean(range(j, j + 3)), mean(range(j, j + 3)) / mean(range(j - 3, j))), j)
             for j in win if j >= 3 and j + 3 <= len(prof)]
    ratio, j = max(steps, default=(0, None))
    if ratio >= STEP and ok(prof[j][0]):
        return float(prof[j][0]), 'head box step'
    return None, 'no neck notch and no head box step'


def landmarks(p):
    """Joint places on a T-pose figure facing -Y, its left at +X, feet on z 0, x centred (import_model.py makes it so):
    rig_fit.landmarks' (the spike's), with the head base found by head_base(). head_by says how: 'neck notch', 'head box
    step', or 'fallback' (the spike's neck + 0.03 H)"""
    p = np.asarray(p, float)
    H = float(p[:, 2].max())
    ax = np.abs(p[:, 0])
    half = float(ax.max())
    arms = p[ax > 0.75 * half]
    arm_z, arm_y = float(np.median(arms[:, 2])), float(np.median(arms[:, 1]))
    band = p[(p[:, 2] > arm_z - 0.12 * H) & (p[:, 2] < arm_z - 0.04 * H)]
    sh = float(np.percentile(np.abs(band[:, 0]), 95)) if len(band) else 0.35 * half
    if sh > 0.5 * half:      # thick arms (chibi): the band is arm, not torso; take the widest x that reaches down the body
        body = p[(p[:, 2] > H * 0.1) & (p[:, 2] < arm_z)]
        low_z = (arm_z + 0.15 * H) / 2
        edges = np.linspace(0, half, 80)
        for a, b in zip(edges[:-1], edges[1:]):
            s = body[(np.abs(body[:, 0]) >= a) & (np.abs(body[:, 0]) < b)]
            if len(s) and s[:, 2].min() > low_z:
                sh = float(a)
                break
    back = p[(ax < 0.03 * H) & (p[:, 1] > np.median(p[:, 1]))]
    crotch = float(back[:, 2].min()) if len(back) else 0.45 * H
    crotch = min(max(crotch, 0.12 * H), arm_z - 0.15 * H)
    legs = p[p[:, 2] < 0.25 * crotch]
    shins = p[(p[:, 2] > 0.04 * H) & (p[:, 2] < max(0.25 * crotch, 0.1 * H))]     # above the feet: the ankle line
    leg_x = float(np.median(np.abs(legs[:, 0]))) if len(legs) else 0.1 * H
    leg_y = float(np.median(shins[:, 1])) if len(shins) else 0.0
    toe_y = float(legs[:, 1].min()) if len(legs) else leg_y - 0.08 * H
    hip = crotch + 0.03 * H
    L = {'H': H, 'arm_z': arm_z, 'arm_y': arm_y, 'shoulder_x': sh, 'hand_x': half, 'crotch': crotch, 'hip': hip,
         'ankle': 0.06 * H, 'knee': (hip + 0.06 * H) / 2, 'leg_x': leg_x, 'leg_y': leg_y, 'toe_y': toe_y}
    base, how = head_base(p, L)
    if base is None:
        neck, base, how = arm_z + 0.04 * H, arm_z + 0.07 * H, 'fallback'
    else:
        neck = max(arm_z, base - NECK * H)
    L.update(neck=neck, head=base, head_by=how)
    L.update(head_to_height=round(head_to_height(L), 3), leg_to_height=round(hip / H, 3))
    return L


def bands(p, L):
    """L with the band widths from_landmarks takes: thigh_r, the back of the thigh behind the hip joint (max y - leg_y of
    the points between knee and crotch within the leg's x: seated, it is what rests on the cushion), and the torso's half
    width and half depth, halfway up it"""
    v = np.asarray(p, float)
    H_ = L['H']
    ax = np.abs(v[:, 0])
    thigh = v[(v[:, 2] > L['knee']) & (v[:, 2] < L['crotch']) & (np.abs(ax - L['leg_x']) < 0.5 * L['leg_x'])]
    mid = (np.abs(v[:, 2] - (L['hip'] + L['arm_z']) / 2) < 0.02 * H_) & (ax < L['shoulder_x'])
    out = dict(L)
    if len(thigh):
        out['thigh_r'] = float(thigh[:, 1].max()) - L['leg_y']
    if mid.any():
        out.update(half_width=float(ax[mid].max()), half_depth=float(np.ptp(v[mid][:, 1])) / 2)
    return out


def tpose_angle(p, L):
    """The arm line's angle below horizontal, in degrees, as the spike's glb_facts.pose measured it: a line through the
    mean height of six slices by distance of the arm points, so a mitten or a sleeve does not tilt it. The arm points are
    those from 60 % to 85 % of the half span (short of the hand's end, whose cut tilts a slice), above 15 % of the height
    and below the head base (a chibi's head reaches past 60 %). 90 when the arms are not out: the widest slice of the
    body under HANGING times the median slice's width (hanging arms fill every slice)"""
    v = np.asarray(p, float)
    H, half = L['H'], L['hand_x']
    ax, z = np.abs(v[:, 0]), v[:, 2]
    widths = [np.percentile(ax[(z >= a) & (z < a + 0.02 * H)], 99) for a in np.arange(0.1, 0.9, 0.02) * H
              if np.count_nonzero((z >= a) & (z < a + 0.02 * H)) >= 20]
    if not widths or max(widths) < HANGING * float(np.median(widths)):
        return 90.0
    arms = (ax > 0.6 * half) & (ax < 0.85 * half) & (z > 0.15 * H) & (z < L['head'])
    if np.count_nonzero(arms) < 50:
        return 90.0
    ad, az = ax[arms], z[arms]
    edges = np.linspace(ad.min(), ad.max(), 7)
    keep = [((ad >= a) & (ad <= b)) for a, b in zip(edges, edges[1:])]
    mids = [(a + b) / 2 for (a, b), k in zip(zip(edges, edges[1:]), keep) if k.any()]
    zs = [az[k].mean() for k in keep if k.any()]
    slope = np.polyfit(mids, zs, 1)[0]
    return round(math.degrees(math.atan(-slope)), 1)


def head_to_height(L):
    return (L['H'] - L['head']) / L['H']


def parts(n, edges):
    """The connected pieces of a mesh of n vertices joined by edges [(a, b)]; a vertex on no edge is a piece of its own"""
    lab = np.arange(n)
    e = np.asarray(edges, int).reshape(-1, 2)
    while len(e):
        m = np.minimum(lab[e[:, 0]], lab[e[:, 1]])
        new = lab.copy()
        np.minimum.at(new, e[:, 0], m)
        np.minimum.at(new, e[:, 1], m)
        new = new[new]
        if np.array_equal(new, lab):
            break
        lab = new
    return int(len(np.unique(lab)))
