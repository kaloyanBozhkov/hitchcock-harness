"""The Modeler's calls to Blender, run headless (#36): the Python of recipes/model.md, as it stands there, with the build
guide's numbers and a bench's paths filled in, so the recipe and tools/blender/build_guide.py are proved together before
anyone builds in the GUI. A Blender script:
    python3 scripts/blender-runner/submit.py blender --script studio/tools/blender/fixtures/hand_built.py -- --bench <bench>
        [--round 1] [--extra <file.py>] [--from <round> | --body <k>] [--stops]
--bench: a library model's bench (model.py bench; make it in a scratch library, HARNESS_LIBRARY under
studio/scratch.nosync/), whose frozen style and cast height give the guide. --extra: one more call after the parts (a
hat, a belly), a file of Python as the recipe's: it may use COLOURS, colour, part and GUIDE, which are put before it.
--from: a later round: that round's built file opened and its parts taken over into the work file, then --extra's change
alone, saved as --round. --body: a start from a generated model or a file (#115): the body of the bench's unrigged import
v<k> brought into the empty work file, --extra's change made on it, and the parts saved as --round, which is what the import
takes then (nothing is fused), with the provenance model.py base or generate.py left; <id>-built.json is not written.
--stops: after the round, someone else's file is opened in the middle of one, and every call must
stop without a change to it: the owner's work is never taken over, saved or lost.
Each call runs alone and in the 3D Viewport's context, as the MCP add-on runs it, and prints one CALL line. It writes
<id>-built-r<n>.blend and <id>-fused-r<n>.blend into the bench's source/ and <id>-built.json, the provenance; the chain
after it is the recipe's (import_model.py on the fused file, rig.py, face.py, rig.py --extents, figure_check.py). The
same calls are sent to the guard in scripts/blender-guard-test.ts. Ends HAND BUILT <id> r<n> ok; exit 1 when a call
failed, or did not stop where it must."""
import argparse, contextlib, hashlib, io, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.dirname(HERE), os.path.join(TOOLS, 'previz')]
import bpy
import build_guide, style as styles

RECIPE = os.path.join(os.path.dirname(os.path.dirname(TOOLS)), 'recipes', 'model.md')
BUILD, SAVE, BACK, BODY = "build the guide's parts", 'save the parts', 'back to the parts', 'bring the body in'


def argv():
    ap = argparse.ArgumentParser(prog='hand_built.py', description=__doc__.split('\n')[0])
    ap.add_argument('--bench', required=True)
    ap.add_argument('--round', default='1', help='the files\' round: 1, or 1b after a failed gate')
    ap.add_argument('--extra', help='a file of Python sent after the parts')
    ap.add_argument('--from', dest='before', help='a later round: the built round it starts from')
    ap.add_argument('--body', type=int, help='a start from another model: the bench version, imported and not rigged, whose body it is')
    ap.add_argument('--stops', action='store_true', help='then check that every call stops at someone else\'s file')
    A = ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    if (A.before or A.body) and not A.extra:
        ap.error('--from and --body need --extra, the change')
    if A.before and A.body:
        ap.error('--from or --body, one of them')
    return A


def recipe_calls():
    """{a call's first comment: its code}, in the recipe's order"""
    with open(RECIPE, encoding='utf-8') as fh:
        blocks = re.findall(r'^```python\n(.*?)^```', fh.read(), re.S | re.M)
    return {b.split('\n', 1)[0].lstrip('# '): b for b in blocks}


def viewport():
    """The context the add-on runs a script in: the first window's 3D Viewport"""
    window = bpy.context.window_manager.windows[0]
    area = next(a for a in window.screen.areas if a.type == 'VIEW_3D')
    return bpy.context.temp_override(window=window, area=area, region=next(r for r in area.regions if r.type == 'WINDOW'))


def call(name, code):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), viewport():
        exec(compile(code, name, 'exec'), {'bpy': bpy})
    print(f'CALL {name}: {" ".join(out.getvalue().split()) or "ok"}')


def stopped(name, code, words):
    """The call, which must stop with words and leave the open file and its objects as they were"""
    state = lambda: (bpy.data.filepath, sorted(o.name for o in bpy.data.objects))
    before = state()
    try:
        call(name, code)
    except RuntimeError as e:
        if words in str(e) and state() == before:
            return print(f'STOP {name}: {e}')
        sys.exit(f'{name}: stopped, but with {e!r}, {before} now {state()}')
    sys.exit(f'{name}: did not stop ({words})')


def stops(calls, source, mid):
    """Someone else at the open Blender, in the middle of a round"""
    files = lambda: {f: hashlib.sha256(open(os.path.join(source, f), 'rb').read()).hexdigest() for f in sorted(os.listdir(source)) if f.endswith('.blend')}
    theirs = os.path.join(os.path.dirname(source), 'theirs.blend')             # not in source/: it is no file of the model's
    call('open the work file', calls['open the work file'])
    was = files()
    stopped(SAVE, calls[SAVE], 'is there already')                              # a save sent twice
    call('fuse', "import bpy\nbpy.context.scene['fused'] = True\n")
    stopped(SAVE, calls[SAVE], 'the parts are fused')                           # the save of a round sent again after the fuse
    for name in ('fuse the boxes', 'fuse the rounded parts'):
        stopped(name, calls[name], 'the parts are fused already')
    bpy.ops.wm.read_factory_settings()                                          # they start a file, not saved yet
    bpy.data.objects['Cube'].name = 'their work'
    for name in ('open the work file', 'open the newest built file'):
        stopped(name, calls[name], 'never saved')
    bpy.ops.wm.save_as_mainfile(filepath=theirs)
    kept = hashlib.sha256(open(theirs, 'rb').read()).hexdigest()
    checked = [n for n in calls if n not in ('first look', 'open the work file', 'open the newest built file')]
    for name in checked:                                                        # their file, saved: is_dirty says nothing
        stopped(name, calls[name], 'another file is open')
    bpy.ops.mesh.primitive_cube_add('EXEC_DEFAULT', True)                       # their edit, as the interface makes one
    if not bpy.data.is_dirty:
        sys.exit('an edit with undo did not mark the file as unsaved')
    for name in ('open the work file', 'open the newest built file'):
        stopped(name, calls[name], 'unsaved work')
    for name in checked:
        stopped(name, calls[name], 'another file is open')
    if files() != was or hashlib.sha256(open(theirs, 'rb').read()).hexdigest() != kept:
        sys.exit('a call that stopped changed a file')
    os.remove(theirs)
    print(f'STOPS {mid} ok: every call stopped, no file changed')


def main():
    A = argv()
    bench = os.path.abspath(A.bench)
    folder = next((d for d in sorted(os.listdir(os.path.join(bench, 'cast'))) if d.startswith('C01-')), None)
    if not folder:
        sys.exit(f'{bench} has no cast/C01-<id>/: not a bench')
    mid, source = folder[len('C01-'):], os.path.join(bench, 'cast', folder, 'model', 'source')
    with open(os.path.join(bench, 'previz', 'film.json'), encoding='utf-8') as fh:
        height = next(iter(json.load(fh)['cast'].values()))['height']
    guide = build_guide.guide(styles.load(os.path.join(bench, 'blender', 'style.json')), height)
    calls = recipe_calls()
    if A.extra:
        with open(A.extra, encoding='utf-8') as fh:
            calls['the change'] = calls[BUILD].split('for bone, p in ')[0] + fh.read()
    fill = lambda code: (code.replace('<source>', source).replace('<id>', mid).replace('<n>', A.round).replace('<k>', A.before or A.round)
                         .replace('<version>', os.path.join(os.path.dirname(source), f'v{A.body or 1}')).replace('<v>', str(A.body or 1))
                         .replace('<guide>', json.dumps(guide)).replace('<voxel>', repr(guide['voxel'])))
    calls = {name: fill(code) for name, code in calls.items()}
    names = (['open the newest built file', 'take the parts over'] if A.before else ['open the work file', BODY] if A.body else ['open the work file', BUILD, 'add a detail with a modifier'])
    names += ['the change'] if A.extra else []
    names += [SAVE] if A.body else [SAVE, 'fuse the boxes' if guide['path'] == 'A' else 'fuse the rounded parts', BACK]
    bpy.ops.wm.read_factory_settings()
    for name in ['first look'] + names:
        call(name, calls[name])
    if not A.body:
        with open(os.path.join(source, f'{mid}-built.json'), 'w', encoding='utf-8') as fh:
            json.dump({'kind': 'built', 'by': 'modeler', 'base': None}, fh)
    if A.stops:
        stops(calls, source, mid)
    print(f'HAND BUILT {mid} r{A.round} ok, path {guide["path"]}, {height:g} m: {source}/{mid}-{"built" if A.body else "fused"}-r{A.round}.blend')


if __name__ == '__main__':
    main()
