"""A movement tried on three bodies before it goes into the library (#175): a cute one, a blocky one and an adult.

    .venv/bin/python tools/blender/movement_check.py <name | path> [--on cute,blocky] [--no-clips]
    .venv/bin/python tools/blender/movement_check.py body <cute | blocky | adult> --film <film> [--tag BAKER]

For each body it builds one scene (fixtures/movement_scene.py: standing, the other side, small and large, over a walk and over a talk), once with the movement
and once without, and runs take_check.py on both: what the body does without it is not the movement's. A small clip of the first way is
rendered (--no-clips: none). It needs Blender, or the Mac's job runner in its place. The answer for each body:
    suits, suits in its short way (the file's `short` moments), or doesn't suit, with what was measured and where
It holds when, on every frame: no hand or forearm goes into the body, a touch gets to its place, no hand lies over the head unless it is put there, no jump, no
twisted arm, no foot that slides or floats. The limits are take_check.py's as they are. Numbers don't say whether it reads as what it is called: look at the clips.
Writes scratch.nosync/movement-check/<name>/check.json, {name, version, sha1, made, bodies: {<body>: {answer, way, why, notes, clip}}}, and <body>.mp4.
Exit 0 it suits every body tried, 1 it doesn't suit one, 2 no such movement or body.

body keeps a film's rigged character as one of the three, in test-bodies.nosync/<body>/ beside this file, a small film of its own (its version's model, rig, face
and extents, and the film's style), so the check has them when the film is gone. The film is only read. They are the tools' own: git ignores them, and the owner's
library has none of them. In a git worktree without a body of its own the check takes the main checkout's.
Tested by tools/blender/test_movement_check.py."""
import argparse, json, os, re, shutil, sys, time

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), 'previz')]
import movement, style as styles
from kit import cast
from kit.film import Film

BODIES = ('cute', 'blocky', 'adult')
SCENE = os.path.join(HERE, 'fixtures', 'movement_scene.py')
OURS = os.path.join(HERE, 'test-bodies.nosync')
OUT = os.path.join(styles.STUDIO, 'scratch.nosync', 'movement-check')
OWN = ('hand_depth', 'hand_rests', 'prop_depth', 'touch_gap', 'arm_twist', 'arm_out', 'foot_slide', 'foot_height', 'jump')      # the numbers that speak of a movement; the others are of a film's shot
SAME = 0.1                               # a value this share past the one without the movement on that frame, or less, is the body's own
SWING = 6                                # frames: while a movement takes a hand or lets it go, a walking arm's own swing may be this much earlier or later; else a frame
SIZE = ('--res', '240', '--samples', '8')
MOST = 1800                              # s for one job


def homes(ours):
    """the folders a body is looked for in, the first that has it: ours, and in a git worktree (<repo>/.claude/worktrees/<name>) the main checkout's"""
    repo, inside, rel = ours.rpartition(os.path.join(os.sep, '.claude', 'worktrees', '')); return [ours] + ([os.path.join(repo, *rel.split(os.sep)[1:])] if inside else [])


def body_at(body): return next((p for d in homes(OURS) for p in [os.path.join(d, body)] if os.path.isdir(p)), None)


def keep(body, film, tag):
    """body: the home written. Returns a line"""
    F = Film(film); pin = cast.pinned(F, tag.upper())
    if not pin: raise movement.NoMovement(f'no {tag.upper()} in {film}/blender/cast.json')
    to = os.path.join(OURS, body); part = to + '.part'; shutil.rmtree(part, ignore_errors=True); model = os.path.dirname(pin['dir']); at = os.path.relpath(model, F.folder)
    shutil.copytree(pin['dir'], os.path.join(part, at, os.path.basename(pin['dir'])), ignore=lambda d, names: [n for n in names if n in ('preview', 'path-b', 'review') or n.endswith('.blend1')])
    source = (pin['data'].get('provenance') or {}).get('file')
    if source: os.makedirs(os.path.join(part, at, 'source')); shutil.copy2(os.path.join(model, 'source', source), os.path.join(part, at, 'source', source))
    os.makedirs(os.path.join(part, 'blender')); os.makedirs(os.path.join(part, 'previz')); shutil.copy2(os.path.join(F.folder, 'blender', 'style.json'), os.path.join(part, 'blender', 'style.json'))
    put = lambda rel, d: movement.write_whole(os.path.join(part, rel), json.dumps(d, indent=1) + '\n')
    put('blender/cast.json', {'cast': {'BODY': {'cid': pin['cid'], 'version': pin['version']}}}); put('previz/film.json', {'title': f'Movement check: {body}', 'ratio': '9:16', 'fps': 24, 'res': 240, 'cast': {}})
    if os.path.isdir(to): shutil.rmtree(to)
    os.replace(part, to); return f'{body}: {pin["data"].get("name") or tag} v{pin["version"]}, {pin["data"]["height"]:g} m, kept in {to}'


def judged(A, bare, cases, fades=()):
    """[(the case, in words)]: what the numbers A of the scene hold against a movement: every frame past a limit, but one on which the same part of the body is as far
    past it in the scene without the movement (bare), a frame before or after at most, or SWING frames in fades,
    [(first, last)]: where the movement takes the hand or lets it go. cases: [(name, its first frame)]"""
    case = lambda f: next(n for n, a in reversed(cases) if f >= a); own = {}; found = {}
    for n, words, f, v in past(bare, True): own[kind(n['name']), words, f] = max(own.get((kind(n['name']), words, f), 0), v)
    for n, words, f, v in past(A):
        far = SWING if any(a <= f <= b for a, b in fades) else 1; before = max(own.get((kind(n['name']), words, g), 0) for g in range(f - far, f + far + 1))
        if v > before * (1 + SAME) + 1e-9: found.setdefault((case(f), n['name'], words), []).append((v, f, n))
    out = [(c, f'{name} {v:g} {n["unit"]} at frame {f} (limit {n["limit"]:g})' + (f': {words}' if words else '')) for (c, name, words), each in found.items() for v, f, n in [max(each, key=lambda e: e[0])]]
    for n in A['numbers']:                                    # (a take is a fault from half a second on; a movement of the library never)
        if n['name'] == 'face_covered' and n['value'] > n['limit']: out.append((case(n['frame']), f'face_covered {n["value"]:g} {n["unit"]} at frame {n["frame"]} (limit {n["limit"]:g}): {n["note"]}'))
    return out


def past(N, near=False):
    """each frame a number is past its limit on: (the number, which part in words or '', the frame, the value). near: with those that hold but aren't sure, a hand that
    rests 3 cm in the body: as a movement ends there it is still moving, and the limit is another"""
    for n in N['numbers']:
        if n['name'] not in OWN or n['ok'] and not near: continue
        spans = n['frames']; each = [(w, f, v) for w, vs in n['apart'].items() for f, v in vs if near or any(a <= f <= b for a, b in spans)] if n.get('apart') else [('', a + i, v) for (a, _), vs in zip(spans, n['values']) for i, v in enumerate(vs)]
        for w, f, v in each: yield n, w, f, v


def kind(name): return 'hand' if name in ('hand_depth', 'hand_rests') else name      # (a hand that lies still in the body and then moves is the same fault)


def fades(data, T):
    """[(first, last)]: the frames on which a play of the take record T eases in or out"""
    f = lambda t: round(t * T['fps']) + 1; each = [(p['t'], [data.get(k, movement.SCHEMA[k].default) / p['speed'] for k in ('in', 'out')]) for p in T['movements']]
    return [s for (a, b), (i, o) in each for s in ((f(a), f(a + i)), (f(b - o), f(b)))]


def answer(A, bare, cases, said, record, fades=()):
    """{answer, way, why: [...], notes: [...]} for one body. said: the lines of the build; record: the take record's movements"""
    warn = [re.sub(r'^previz kit: (WARN )?', '', l) for l in said if re.search(r'WARN .*(does not suit|too quick|its (left|right) hand )|slowed to', l)]
    why = [f'{c}: {w}' for c, w in judged(A, bare, cases, fades)] + [w for w in warn if 'slowed to' not in w]; way = 'short' if any(p.get('short') for p in record) else 'as written'
    return dict(answer="doesn't suit" if why else 'suits in its short way' if way == 'short' else 'suits', way=way, why=why, notes=[w for w in warn if 'slowed to' in w])


def check(ref, bodies, clips=True):
    """the movement on each body: the record check.json gets"""
    import take
    found = (ref, None) if os.path.isfile(ref) else movement.find(ref)
    if not found: raise movement.NoMovement(f'no movement {ref!r} (there are: {movement.known()})')
    data, wrong = movement.read(found[0])
    if wrong: raise movement.NoMovement('\n'.join(wrong))
    gone = [b for b in bodies if not body_at(b)]
    if gone: raise movement.NoMovement(f'no {" and no ".join(gone)} test body yet. Make {"it" if len(gone) == 1 else "each"} from a film that has such a rigged character: .venv/bin/python tools/blender/movement_check.py body {gone[0]} --film <film> --tag <its tag>')
    name = data['name']; out = os.path.join(OUT, name); shutil.rmtree(out, ignore_errors=True); os.makedirs(out); A = dict(name=name, version=data['version'], sha1=movement.digest(data), made=time.strftime('%Y-%m-%d'), bodies={})
    def job(script, *flags):
        code, lines = take.run([sys.executable, *take.blender_job(script, MOST), '--', *flags], quiet=True, limit=MOST + take.QUEUE)
        if code: raise movement.NoMovement('\n'.join([l for l in lines if re.search(r'Error|previz kit: play|submit: ', l)][-3:] or lines[-3:]))
        return lines
    for b in bodies:
        began = time.time(); film = os.path.join(out, b)
        try:
            shutil.copytree(body_at(b), film); to = movement.film_file(film, name); os.makedirs(os.path.dirname(to)); movement.write_whole(to, json.dumps(data)); got = {}
            for k, more in (('with', ()), ('without', ('--bare',))):
                blend = os.path.join(film, 'previz', 'S1', k + '.blend'); lines = job(SCENE, '--film', film, '--move', name, '--beauty', 'draft', '--save', blend, *more); clip = blend[:-6] + '.mp4'
                with open(clip, 'w') as fh: fh.write('no clip')       # (take_check.py asks for one; it only reads its light, which says nothing here)
                job(take.NUMBERS, '--film', film, '--id', 'S1', '--blend', blend, '--clip', clip, '--out', blend[:-6] + '-numbers.json'); got[k] = (take.load(blend[:-6] + '-numbers.json'), lines, take.load(blend[:-6] + '.json'))
            cases = [(m.group(2), int(m.group(1))) for l in got['with'][1] for m in [re.match(r'MOVEMENT CASE (\d+) (.+)', l)] if m]
            r = A['bodies'][b] = answer(got['with'][0], got['without'][0], cases, got['with'][1], got['with'][2]['movements'], fades(data, got['with'][2]))
            if clips:
                lines = job(SCENE, '--film', film, '--move', name, '--beauty', 'draft', '--clip', *SIZE); mp4 = next(l.split(' ', 1)[1] for l in lines if l.startswith('WROTE ')); shutil.copy2(mp4, os.path.join(out, b + '.mp4')); r['clip'] = b + '.mp4'
        finally: shutil.rmtree(film, True)       # (a stopped run leaves no body behind)
        r['seconds'] = round(time.time() - began)
        print(f'{b}: {r["answer"]} ({len(cases)} ways, {r["seconds"]} s)' + ''.join('\n    ' + w for w in r['why'] + r['notes']), flush=True)
    movement.write_whole(os.path.join(out, 'check.json'), json.dumps(A, indent=1, ensure_ascii=False) + '\n'); print(f'written: {movement.rel(os.path.join(out, "check.json"), styles.STUDIO)}'); return A


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter, epilog=__doc__.split('\n\n', 1)[1])
    if sys.argv[1:2] == ['body']:
        ap.add_argument('body', choices=['body']); ap.add_argument('which', choices=BODIES); ap.add_argument('--film', required=True); ap.add_argument('--tag', default='BAKER'); A = ap.parse_args()
        do = lambda: print(keep(A.which, A.film, A.tag)) or 0
    else:
        ap.add_argument('movement', help='a movement\'s name, or the path of its file'); ap.add_argument('--on', default=','.join(BODIES)); ap.add_argument('--no-clips', action='store_true'); A = ap.parse_args(); on = A.on.split(',')
        if set(on) - set(BODIES): ap.error(f'--on takes {", ".join(BODIES)}')
        do = lambda: int(any(b['why'] for b in check(A.movement, on, not A.no_clips)['bodies'].values()))
    try: sys.exit(do())
    except (movement.NoMovement, cast.CastError) as e: print(e, file=sys.stderr); sys.exit(2)


if __name__ == '__main__': main()
