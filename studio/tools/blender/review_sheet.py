"""A library model version's review sheet (#37): what the owner looks at before saying yes or giving notes. It collects
what the Blender tools wrote for the version, renders its turntable (an mp4) and the four stills, and writes
v<n>/review/ with its stats and its index, which the app's Workshop reads. A Blender script, run through the slot wrapper
in its beauty lane; from the sandbox through the Mac's runner:
    python3 scripts/blender-runner/submit.py blender --script studio/tools/blender/review_sheet.py -- \\
        <id | models/<id> folder> --beauty draft
Run it after model.py publish and before model.py hand-in: the sheet is of the open version, and is locked with it. Outside
the wrapper, or without --beauty draft, it is refused; so is a version that is handed in, one whose model.json fails
the check, and one holding a symbolic link, as hand-in refuses them. hand-in in turn wants the sheet, of the version as it is: the
index holds the sums of the .blend and model.json it was made from. Run again it replaces that version's review/ whole and
touches nothing else; it is built beside the versions and moved into place, so a failed run leaves the old one.

It writes, in v<n>/review/:
    turntable.mp4        the model turned once in TURN_S seconds, SIDE px square, FPS a second: its .blend as it stands, its
                         face on, mouth and eyes at rest, its own materials under import_model.py's neutral light (#17
                         brings the style's look). It loops: the last frame is one step before the first
    front.png three-quarter.png side.png back.png   four of its frames
    rig-sheet.png        figure_check.py's; for an own rig clip_check.py's clip-sheet.png and clip-<verb>.mp4s
    mouth-sheet.png, face-front.png    face.py's
    mood-<mood>.png      what it can feel (#158), one picture each, at rest first: silent over talking, in its style's look, which
                         tools/previz/look_check.py renders in a film made for it
    stats.json           the numbers (stats())
    index.json           what there is, in order, for the page (index())
The keys of both, and what a missing part says: tools/blender/README.md, The review sheet.
The talking test waits for lip-sync (#21, #22): talk() is its place, and its item is in every index already.
Prints a line for each part, one for each gate that did not pass clean, and REVIEW <id> v<n> ok; or REVIEW refused: <why> (exit 1), or no such model or version (exit 2).
What the index and the stats say is plain Python, tested by tools/blender/test_review_sheet.py."""
import argparse, json, math, os, re, shutil, struct, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
sys.path[:0] = [HERE, os.path.join(TOOLS, 'previz')]
try:
    import bpy
except ImportError:
    bpy = None                                  # outside Blender: the rules only (test_review_sheet.py)
import cast_model, meshfit, model as models
from generate import fal
if bpy is not None:
    import numpy as np
    import face as faces, import_model as imports
    from kit import cast as kcast

SCHEMA = 1                                      # index.json's and stats.json's: raised when a key they have changes or goes
INDEX, STATS = 'index.json', 'stats.json'
SIDE, FPS, TURN_S = 480, 24, 6                  # the turntable: px, frames a second, seconds a turn
FRAMES = FPS * TURN_S
STILLS = (('front', 0), ('three-quarter', 45), ('side', 90), ('back', 180))   # degrees, as import_model.py's turntable
MOODS = {'rest': 'at rest', 'happy': 'happy', 'sad': 'sad', 'angry': 'angry', 'laugh': 'laughing', 'cry': 'crying'}      # the pictures' labels
TALK_LATER = 'the talking test comes with lip-sync'
PATHS = {'rigid_parts': 'A', 'auto_weights': 'B', 'external': 'C'}            # path D: auto_weights with a bone map


# ---------------------------------------------------------------- what the sheet holds (plain Python)
def talk(rec):
    """(the talking test's files, why there is none): one line in the model's own voice, its mouth moving, review/talk.mp4.
    It waits for #21 and #22, and then needs the model's default voice (story 8e)"""
    if rec.get('kind') == 'prop':
        return [], 'a prop does not speak'
    if (rec.get('face') or {}).get('mouth') == 'none':
        return [], 'no mouth: it does not speak'
    return [], TALK_LATER


def rig_files(rec, folder):
    """(the rig's files as [(in the version, label)], what is missing of them)"""
    rig = rec.get('rig')
    if rec.get('kind') == 'prop':
        return [], 'a prop has no rig'
    if rig is None and (rec.get('checks') or {}).get('weights') == 'fail':       # a path B or D rig is not kept
        return [], f'the rig failed its checks: {", ".join((read(folder, "rig.json") or {}).get("failed") or []) or "see check/rig.json"}'
    if rig is None:
        return [], 'not rigged yet'
    if rig['kind'] != 'own':
        return _there(folder, [('check/rig-sheet.png', 'poses')], 'rigged, not checked yet (figure_check.py --model makes the sheet)')
    clips = list(rig['clips'])
    wanted = [('check/clip-sheet.png', f'clips, top to bottom: {", ".join(clips)}')] + [(f'check/clip-{v}.mp4', v) for v in clips]
    have, why = _there(folder, wanted, 'rigged, not checked yet (clip_check.py makes the sheet)')
    lost = [os.path.basename(f) for f, _ in wanted if f not in dict(have)]
    return have, f'not there: {", ".join(lost)} (clip_check.py makes them)' if have and lost else why


def face_files(rec, folder, name, label):
    """(one of face.py's pictures, why there is none)"""
    face = rec.get('face')
    if rec.get('kind') == 'prop':
        return [], 'a prop has no face'
    if face is None:
        return [], 'no face yet'
    if face['mouth'] == 'none':
        return [], 'no mouth: it does not speak'
    if name == 'face-front.png' and face['mouth'] == 'shape_keys':
        return [], 'a face of shape keys has no face map: see the mouth shapes'
    return _there(folder, [(f'check/{name}', label)], 'no picture of it yet (face.py makes it)')


def feels(rec):
    """(what its face can show, rest first, why it can show nothing)"""
    face = rec.get('face')
    if rec.get('kind') == 'prop':
        return [], 'a prop has no face'
    if face is None:
        return [], 'no face yet'
    if face['mouth'] == 'none':
        return [], 'no mouth: it does not speak'
    can = [m for m in MOODS if m in (face.get('moods') or {})]
    return (['rest'] + can, None) if can else ([], 'its face shows no feelings (face.py gives it them, or says why not)')


def mood_files(part):
    """the pictures feelings() put in part, as an item's files"""
    return [entry(part, f'mood-{m}.png', label) for m, label in MOODS.items() if os.path.isfile(os.path.join(part, f'mood-{m}.png'))]


def _there(folder, wanted, why):
    have = [(f, label) for f, label in wanted if os.path.isfile(os.path.join(folder, f))]
    return have, None if have else why


def parts(rec, folder):
    """The sheet's collected items after the turntable and the stills, always these and in this order, as (key, title,
    [(file in the version, label)], what is missing of it or None)"""
    return [('rig', 'Rig', *rig_files(rec, folder)),
            ('mouth', 'Mouth shapes', *face_files(rec, folder, 'mouth-sheet.png', 'mouth shapes')),
            ('face', 'Face', *face_files(rec, folder, 'face-front.png', 'face map')),
            ('talk', 'Talking test', *talk(rec))]


def png_size(path):
    """{w, h} of a PNG, from its header"""
    with open(path, 'rb') as fh:
        head = fh.read(24)
    if head[:8] != b'\x89PNG\r\n\x1a\n':
        raise models.ModelError(f'{os.path.basename(path)} is not a PNG')
    return dict(zip('wh', struct.unpack('>II', head[16:24])))


def mp4_size(path):
    """{w, h, fps, frames, seconds} of a video, every frame of it decoded and counted (ffprobe)"""
    r = subprocess.run(['ffprobe', '-v', 'error', '-count_frames', '-select_streams', 'v:0', '-show_entries',
                        'stream=width,height,r_frame_rate,nb_read_frames', '-of', 'json', path], capture_output=True, text=True)
    try:
        s = json.loads(r.stdout)['streams'][0]
        a, b = s['r_frame_rate'].split('/')
        fps, frames = float(a) / float(b), int(s['nb_read_frames'])
    except (ValueError, KeyError, IndexError, ZeroDivisionError):
        raise models.ModelError(f'{os.path.basename(path)} does not play: {(r.stderr or r.stdout).strip()[:200]}') from None
    return {'w': s['width'], 'h': s['height'], 'fps': round(fps, 3), 'frames': frames, 'seconds': round(frames / fps, 2)}


def entry(folder, name, label, **more):
    """One file of an item: its name in review/, image or video, its label and its size"""
    path, video = os.path.join(folder, name), name.endswith('.mp4')
    return {'file': name, 'kind': 'video' if video else 'image', 'label': label, **(mp4_size if video else png_size)(path), **more}


def index(rec, folder, part, made_from, results, no_moods=None):
    """index.json: the version's collected files copied into part (which has the turntable and the stills already), and
    every item in its place, with its files and, in missing, what it has not got. made_from: the sums of the files the
    sheet is of (model.py's, which hand-in compares); results: each gate's; no_moods: why there is
    no picture of what it feels, or not of all"""
    turn = entry(part, 'turntable.mp4', 'turntable', poster='front.png')
    if turn['frames'] != FRAMES:
        raise models.ModelError(f'refused: turntable.mp4 plays {turn["frames"]} frames, not {FRAMES}')
    items = [{'key': 'turntable', 'title': 'Turntable', 'files': [turn]},
             {'key': 'stills', 'title': 'Four sides', 'files': [entry(part, f'{name}.png', name) for name, _ in STILLS]}]
    for key, title, files, why in parts(rec, folder):
        out = []
        for path, label in files:
            name = os.path.basename(path)
            shutil.copyfile(os.path.join(folder, path), os.path.join(part, name))
            out.append(entry(part, name, label))
        items.append({'key': key, 'title': title, 'files': out, **({'missing': why} if why else {})})
        if key == 'mouth':
            items.append({'key': 'moods', 'title': 'Feelings, silent and talking', 'files': mood_files(part), **({'missing': no_moods} if no_moods else {})})
    return {'schema': SCHEMA, 'id': rec['id'], 'name': rec['name'], 'version': rec['version'], 'kind': rec.get('kind', 'character'),
            'style': rec['style'], 'made': models.now(), 'made_from': made_from, 'gates': results, 'stats': STATS, 'items': items}


# ---------------------------------------------------------------- the numbers (plain Python)
def read(folder, name):
    """A check file's JSON object, None when it is not there. ModelError when it cannot be read."""
    path = os.path.join(folder, 'check', name)
    if not os.path.isfile(path):
        return None
    try:
        with open(path, encoding='utf-8') as fh:
            data = json.load(fh)
        if not isinstance(data, dict):
            raise ValueError('not a JSON object')
        return data
    except ValueError as e:
        raise models.ModelError(f'refused: check/{name} cannot be read ({e})') from None


def measure(name, value, limit, state, note=None):
    """One number of a gate. state: ok, fail, warn (past the limit, and allowed to be) or reported (held to no limit)"""
    return {'name': name, 'value': value, 'limit': limit, 'state': state, **({'note': note} if note else {})}


def import_measures(facts):
    """The import's: the head's share of the height, and how far the arms hang from a T-pose. Neither for an own rig"""
    h2h, arms, out = facts.get('head_to_height') or {}, facts.get('arm_angle_deg'), []
    if h2h.get('value') is not None:
        lo, hi = h2h.get('band') or (None, None)
        out.append(measure('head_to_height', h2h['value'], None if lo is None else f'{lo} to {hi}',
                           'reported' if lo is None else 'ok' if lo <= h2h['value'] <= hi else 'fail'))
    if arms is not None:
        out.append(measure('arm_angle_deg', arms, f'<= {meshfit.TPOSE}', 'ok' if arms <= meshfit.TPOSE else 'fail'))
    return out


def rig_measures(facts):
    """rig.py's, each at its worst joint: at rest, and in its joint test. Path C's are the author's weights, past a limit
    allowed (rig.json's gated)"""
    held, worst = not str(facts.get('gated', '')).startswith('no'), {}
    posed = [('at rest', facts.get('static') or {})] + sorted((facts.get('joint_test') or {}).items())
    for where, got in posed:
        for name, m in got.items():
            if name == 'joints':
                continue                                        # the seams' own numbers, not a measure
            v, bad = m['value'], not m['ok']                    # (null: it could not be measured)
            over = (bad, (math.inf if bad else -math.inf) if v is None else -v if name in meshfit.AT_LEAST else v)
            if name not in worst or over > worst[name][0]:
                worst[name] = (over, where, m)
    def one(name, where, m):
        lim = m.get('limit')
        state = 'reported' if lim is None else 'ok' if m['ok'] else 'fail' if held else 'warn'
        return measure(name, m['value'], None if lim is None else f'{">=" if name in meshfit.AT_LEAST else "<="} {lim}', state, f'worst {where}')
    return [one(name, where, m) for name, (_, where, m) in worst.items()]


def face_measures(facts):
    """face.py's: the mouth card's and the lids' gap and the painted cells they leave uncovered; for shape keys, how far
    each cue moves the mouth (m)"""
    out, blink = [], facts.get('blink') or {}
    def gap(name, g, value):
        if value is not None: out.append(measure(name, value, f'<= {g["limit"]}', 'ok' if value <= g['limit'] else 'fail'))
    def none_left(name, cells):
        if cells is not None: out.append(measure(name, cells, '<= 0', 'fail' if cells else 'ok'))
    card, lids = (facts.get('checks') or {}).get('gap_m') or {}, blink.get('gap_m') or {}
    gap('mouth.gap_m', card, card.get('value'))
    none_left('mouth.uncovered_cells', facts.get('uncovered'))
    gap('lids.gap_m', lids, max((lids[p] for p in ('rest', 'look', 'nod') if p in lids), default=None))
    none_left('lids.uncovered_cells', blink.get('uncovered'))
    return out + [measure(f'moves_m.{cue}', m, None, 'reported') for cue, m in (facts.get('moves_m') or {}).items()]


def scene_measures(facts):
    """figure_check.py's or clip_check.py's, as they wrote them"""
    def state(m):
        if not m['ok']: return 'warn' if m.get('out_of_reach') else 'fail'
        if m.get('past_limit'): return 'warn'
        return 'reported' if str(m['limit']).startswith(('reported', 'skipped')) else 'ok'
    return [measure(name, m['value'], m['limit'], state(m), m.get('note')) for name, m in facts['measures'].items()]


def gates(rec, folder):
    """The version's gates, always these four and in this order: {key, title, result, from, failed, measures}. result is the
    record's check (pass, fail, not_run, n/a), the scene's its file's (an own rig's is the record's weights, clip_check.py's
    verdict); a pass whose file names a failure (a blink face.py dropped) is warn. from is null when there is no such file"""
    checks, rig = {c: 'not_run' for c in models.WANTED} | (rec.get('checks') or {}), rec.get('rig') or {}
    own, prop = rig.get('kind') == 'own', rec.get('kind') == 'prop'
    def gate(key, title, name, result, measures, failed=lambda facts: facts.get('failed') or []):
        facts = read(folder, name)
        if facts is None:
            return {'key': key, 'title': title, 'result': result or ('n/a' if prop else 'not_run'), 'from': None, 'failed': [], 'measures': []}
        try:
            bad, got = failed(facts), measures(facts)
        except (KeyError, TypeError, AttributeError, ValueError) as e:
            raise models.ModelError(f'refused: check/{name} is not as its tool writes it ({type(e).__name__}: {e})') from None
        wrong = bool(bad) or any(m['state'] == 'fail' for m in got)
        said = result or ('fail' if wrong else 'pass')
        return {'key': key, 'title': title, 'result': 'warn' if said == 'pass' and wrong else said, 'from': f'check/{name}', 'failed': bad, 'measures': got}
    why = lambda facts: [w for w in [(facts.get('proportions') or {}).get('why')] if w]
    return [gate('import', 'Import', 'import.json', checks['proportions'], import_measures, why),
            gate('rig', 'Rig', 'rig.json', 'n/a' if own else checks['weights'], rig_measures),
            gate('face', 'Face', 'face.json', checks['mouth'], face_measures),
            gate('scene', *(('Clip check', 'clip-check.json', checks['weights']) if own else ('Figure check', 'figure-check.json', None)), scene_measures)]


def cost(folder):
    """What the model has cost on fal.ai so far, every round of it: {eur, cap_eur, from}, from its bench's spend.md; None
    without a bench. ModelError when the bench is not the model's own."""
    try:
        bench = models.bench_folder(folder)
        return {'eur': round(fal.spent(bench)[0], 2), 'cap_eur': fal.cap(bench)[0], 'from': f'{models.BENCH}/spend.md'}
    except (models.NoModel, fal.NoFilm):
        return None
    except fal.FalError as e:
        raise models.ModelError(f'refused: the bench\'s spend cannot be read: {e}') from None


def rig_path(rig):
    """A rig's path, A to D; None for an own rig, which has none"""
    return 'D' if rig['kind'] == 'auto_weights' and rig.get('map') else PATHS.get(rig['kind'])


def stats(rec, folder, model_folder, drawn):
    """stats.json: the version in numbers. drawn: what Blender counted in its .blend (polys, materials)"""
    rig, face, facts = rec.get('rig'), rec.get('face'), read(folder, 'import.json') or {}
    return {'schema': SCHEMA, 'id': rec['id'], 'version': rec['version'], 'height': rec.get('height'),
            'polys': {**drawn['polys'], 'imported': facts.get('triangles_out'), 'budget': facts.get('budget')}, 'materials': drawn['materials'],
            'rig': rig and {'kind': rig['kind'], 'path': rig_path(rig), 'map': rig.get('map'), 'skinning': rig.get('skinning'), 'clips': sorted(rig.get('clips') or {}), 'paid': rig.get('paid')},
            'face': face and {'mouth': face['mouth'], 'images': len(face.get('images') or []), 'blink': face.get('blink', 'none')},
            'gates': gates(rec, folder), 'provenance': rec['provenance'], 'cost': cost(model_folder)}


# ---------------------------------------------------------------- the turntable's files (ffmpeg)
def frame(i): return 'f%04d.png' % i


def stills(frames, part):
    """The four stills, frames of the turn, in part"""
    for name, deg in STILLS:
        shutil.copyfile(os.path.join(frames, frame(FRAMES * deg // 360)), os.path.join(part, f'{name}.png'))


def film(frames, part):
    """turntable.mp4 of the frames, in part: H.264 every browser plays (yuv420p), BT.709 and tagged so, a keyframe every
    half second, so a page can scrub it"""
    r = subprocess.run(['ffmpeg', '-y', '-v', 'error', '-framerate', str(FPS), '-i', os.path.join(frames, 'f%04d.png'),
                        '-vf', 'scale=out_color_matrix=bt709:out_range=tv,format=yuv420p', '-c:v', 'libx264', '-crf', '18', '-g', str(FPS // 2),
                        '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709', '-color_range', 'tv',
                        '-movflags', '+faststart', os.path.join(part, 'turntable.mp4')], capture_output=True, text=True)
    if r.returncode:
        raise models.ModelError(f'refused: ffmpeg could not make turntable.mp4: {r.stderr.strip()[-300:]}')


# ---------------------------------------------------------------- what it feels, in its style's look (a Blender of its own)
def style_of(rec, v):
    """the style the version was made in: its bench's frozen one, else the library's or the studio's of that name"""
    bench = os.path.join(os.path.dirname(v), models.BENCH)
    if os.path.isfile(os.path.join(bench, 'blender', 'style.json')):
        s = models.styles.load(rec['style']['id'], bench)
        if s['id'] == rec['style']['id']:
            return s
    return models.styles.load(rec['style']['id'])


def mood_film(rec, v, film):
    """a film with nobody but the version in it, as MODEL: what look_check.py asks for. The model's files are copies"""
    to, k = os.path.join(film, 'cast', f'{models.BENCH_CID}-model', 'model', 'v1'), rec['version']
    os.makedirs(os.path.join(to, 'check'))
    shutil.copyfile(os.path.join(v, f'{rec["id"]}-model-v{k}.blend'), os.path.join(to, f'{models.BENCH_CID}-model-v1.blend'))
    for name in ('extents.json', 'rig.json', 'import.json', 'face.json'):
        if os.path.isfile(os.path.join(v, 'check', name)):
            shutil.copyfile(os.path.join(v, 'check', name), os.path.join(to, 'check', name))
    for path, data in ((os.path.join(to, 'model.json'), cast_model._record(rec, models.BENCH_CID, 1, {})),
                       (os.path.join(film, 'previz', 'film.json'), {'title': 'What it feels', 'ratio': '16:9', 'fps': FPS, 'res': 540, 'cast': {'MODEL': {'height': rec['height']}}}),
                       (os.path.join(film, 'blender', 'cast.json'), {'cast': {'MODEL': {'cid': models.BENCH_CID, 'version': 1}}}),
                       (os.path.join(film, 'blender', 'style.json'), style_of(rec, v))):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as fh:
            json.dump(data, fh, ensure_ascii=False)
    with open(os.path.join(film, 'brief.md'), 'w', encoding='utf-8') as fh:
        fh.write(f'# What it feels\n\n- Aspect ratio: 16:9\n- Video: Blender, style {rec["style"]["id"]}\n')


def feelings(rec, v, part):
    """mood-<mood>.png in part for each it can show: silent over talking. Returns why there is none, or not all: a face the look
    can't be put on leaves the rest of the sheet as it is"""
    can, why = feels(rec)
    if not can:
        return why
    film = os.path.join(part, '.film')
    try:
        mood_film(rec, v, film)
        looks = [(m, m, 'open' if m == 'rest' else f'{m}-open') for m in can]
        r = subprocess.run([bpy.app.binary_path, '-b', '--python-exit-code', '1', '--disable-autoexec', '-P', os.path.join(TOOLS, 'previz', 'look_check.py'), '--', '--film', film, '--who', 'MODEL',
                            '--beauty', 'draft', '--shots', 'mood', '--faces', ','.join(f for _, *two in looks for f in two), '--behind', 'light', '--name', 'mood'], capture_output=True, text=True)
        at = lambda f: os.path.join(film, 'previz', 'LOOK', 'beauty', 'check', f'mood-mood-{f}.png')
        lost = []
        for m, shut, talks in looks:
            if not (os.path.isfile(at(shut)) and os.path.isfile(at(talks))) or two_faces(at(shut), at(talks), os.path.join(part, f'mood-{m}.png')):
                lost.append(MOODS[m])
        said = [x.strip() for x in r.stderr.split('\n') if x.strip() and not x.startswith((' ', 'Blender quit', 'Traceback', 'Info:'))]
        if lost:
            print(f'REVIEW moods: {r.stdout[-1500:]}{r.stderr[-1500:]}', file=sys.stderr)
        return f'no picture of it {", ".join(lost)}: {said[-1][:200] if said else "tools/previz/look_check.py made none"}' if lost else None
    except (OSError, models.ModelError, models.styles.StyleError) as e:
        return f'its pictures could not be made: {str(e)[:200]}'
    finally:
        shutil.rmtree(film, ignore_errors=True)


def two_faces(silent, talks, out):
    """the middle squares of two stills, one over the other, at out. Returns ffmpeg's exit code"""
    return subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', silent, '-i', talks, '-filter_complex', '[0]crop=ih:ih[a];[1]crop=ih:ih[b];[a][b]vstack', '-frames:v', '1', '-update', '1', out], capture_output=True).returncode


# ---------------------------------------------------------------- the turntable (Blender)
def load(blend):
    """The version's .blend in an empty scene, at rest, under an Empty to turn it by: (the Empty, its meshes). A bone's
    drawn shape (a Rigify control's) is no part of the model; a clip on the shape keys would open its mouth"""
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    with bpy.data.libraries.load(blend, link=False) as (src, dst):
        dst.objects = list(src.objects)
    objs = [o for o in dst.objects if o is not None]
    arms = [o for o in objs if o.type == 'ARMATURE']
    shapes = {pb.custom_shape for a in arms for pb in a.pose.bones if pb.custom_shape}
    spin = bpy.data.objects.new('turntable', None)
    bpy.context.scene.collection.objects.link(spin)
    for o in objs:
        if o not in shapes:
            bpy.context.scene.collection.objects.link(o)
            if o.parent is None:
                o.parent = spin
    for a in arms:
        a.data.pose_position = 'REST'
    meshes = [o for o in objs if o.type == 'MESH' and o not in shapes]
    if not meshes:
        raise models.ModelError(f'refused: {os.path.basename(blend)} holds no mesh')
    kcast.quiet_keys(meshes)
    bpy.context.view_layer.update()
    return spin, meshes


def count(meshes):
    """What the model is made of: its triangles and vertices (face.py's cards apart, as face_triangles) and its materials,
    each with its textures"""
    tris = lambda ms: sum(len(p.vertices) - 2 for o in ms for p in o.data.polygons)
    body, cards = [o for o in meshes if not faces.is_face(o)], [o for o in meshes if faces.is_face(o)]
    mats = {s.material.name: s.material for o in meshes for s in o.material_slots if s.material}
    images = lambda m: {n.image.name: n.image for n in (m.node_tree.nodes if m.node_tree else ()) if n.type == 'TEX_IMAGE' and n.image}
    return {'polys': {'triangles': tris(body), 'vertices': sum(len(o.data.vertices) for o in body), 'face_triangles': tris(cards)},
            'materials': [{'name': name, 'textures': [{'name': i, 'w': im.size[0], 'h': im.size[1]} for i, im in sorted(images(m).items())]}
                          for name, m in sorted(mats.items())]}


def turntable(spin, meshes, height, part):
    """turntable.mp4 and the four stills, its own frames, in part"""
    sc = imports.neutral_scene(SIDE)
    v = imports.posed(meshes)
    reach = float(np.max(np.hypot(v[:, 0], v[:, 1])))
    tall = max(height or 0.0, float(v[:, 2].max()))
    imports.camera(sc, 'turntable', 1.08 * max(tall, 2 * reach), (0, -10 * max(tall, reach), tall / 2), 30 * max(tall, reach))
    frames = os.path.join(part, '.frames')
    os.makedirs(frames)
    for i in range(FRAMES):
        spin.rotation_euler = (0, 0, math.radians(-360 * i / FRAMES))
        sc.render.filepath = os.path.join(frames, frame(i))
        bpy.ops.render.render(write_still=True)
    stills(frames, part)
    film(frames, part)
    shutil.rmtree(frames)


def write(part, name, data):
    """index.json or stats.json in part. ModelError for a number no JSON reader takes (NaN)"""
    try:
        text = json.dumps(data, indent=1, ensure_ascii=False, allow_nan=False)
    except ValueError:
        raise models.ModelError(f'refused: {name} would hold a number that is not one (NaN or infinite), from a file in check/') from None
    with open(os.path.join(part, name), 'w', encoding='utf-8') as fh:
        fh.write(text + '\n')


def make(ref):
    """The open version's sheet made: (its number, its review/, the index, the gates)"""
    folder = os.path.abspath(models.model_folder(ref))
    k, v, made_from = models.open_version(folder)
    rec = models.load(os.path.join(v, 'model.json'))
    part = models.review_part(folder)
    try:
        spin, meshes = load(os.path.join(v, f'{rec["id"]}-model-v{k}.blend'))
        drawn = count(meshes)
        turntable(spin, meshes, rec.get('height'), part)
        numbers = stats(rec, v, folder, drawn)
        sheet = index(rec, v, part, made_from, {g['key']: g['result'] for g in numbers['gates']}, feelings(rec, v, part))
        write(part, STATS, numbers)
        write(part, INDEX, sheet)
        return k, models.put_review(folder, k, part), sheet, numbers['gates']
    finally:
        shutil.rmtree(part, ignore_errors=True)                 # review/ by now, unless it failed


def lane():
    """Why this run may not go on, or None: only blender_run.py's beauty lane renders a sheet (its slots, its memory check)"""
    if bpy is None or not os.environ.get('PREVIZ_SLOT', '').startswith('beauty-'):
        return ('a review sheet is rendered only through the slot wrapper\'s beauty lane: .venv/bin/python '
                'tools/previz/blender_run.py tools/blender/review_sheet.py -- <id> --beauty draft')
    lost = [t for t in ('ffmpeg', 'ffprobe') if not shutil.which(t)]
    return f'{" and ".join(lost)} not found (setup.sh installs it)' if lost else None


def main(argv):
    ap = argparse.ArgumentParser(prog='review_sheet.py', description=__doc__.split('\n')[0])
    ap.add_argument('ref', help='the library id, or the model\'s folder')
    ap.add_argument('--beauty', choices=('draft',), help='the beauty lane (blender_run.py reads it too)')
    A, t0 = ap.parse_args(argv), time.time()
    why = lane()
    if why:
        print(f'REVIEW refused: {why}', file=sys.stderr)
        return 1
    try:
        k, folder, sheet, checked = make(A.ref)
    except models.NoModel as e:
        print(f'REVIEW {e}', file=sys.stderr)
        return 2
    except models.ModelError as e:
        print('\n'.join('REVIEW ' + (line if line.startswith('refused') else f'refused: {line}') for line in str(e).split('\n')), file=sys.stderr)
        return 1
    except OSError as e:                                        # a full disk, a .blend that does not load
        print(f'REVIEW refused: {e}', file=sys.stderr)
        return 1
    for item in sheet['items']:
        print(f'REVIEW {item["key"]}: ' + '; '.join(filter(None, [', '.join(f['file'] for f in item['files']), item.get('missing')])))
    for g in checked:
        if g['result'] in ('fail', 'warn'):
            print(f'REVIEW gate {g["key"]}: {g["result"]}, {"; ".join(g["failed"]) or "see " + STATS}')
    print(f'REVIEW {sheet["id"]} v{k} ok -> {folder} ({time.time() - t0:.1f} s)')
    return 0


if __name__ == '__main__':
    code = main(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:])
    sys.stdout.flush()
    sys.exit(code)
