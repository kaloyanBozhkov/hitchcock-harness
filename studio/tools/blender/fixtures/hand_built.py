"""The Modeler's calls to Blender, run headless (#36): the Python of recipes/model.md, as it stands there, with the build
guide's numbers and a bench's paths filled in, so the recipe and tools/blender/build_guide.py are proved together before
anyone builds in the GUI. A Blender script:
    python3 scripts/blender-runner/submit.py blender --script studio/tools/blender/fixtures/hand_built.py -- --bench <bench> [--round 1] [--extra <file.py>]
--bench: a library model's bench (model.py bench; make it in a scratch library, HARNESS_LIBRARY under
studio/scratch.nosync/), whose frozen style and cast height give the guide. --extra: one more call after the parts (a
hat, a belly), a file of Python as the recipe's: it may use COLOURS, colour, part and GUIDE, which are put before it.
Each call runs alone and in the 3D Viewport's context, as the MCP add-on runs it, and prints one CALL line. It writes
<id>-built-r<n>.blend and <id>-fused-r<n>.blend into the bench's source/ and <id>-built.json, the provenance; the chain
after it is the recipe's (import_model.py on the fused file, rig.py, face.py, rig.py --extents, figure_check.py). The
same calls are sent to the guard in scripts/blender-guard-test.ts. Refused when the round's files are there already."""
import argparse, contextlib, io, json, os, re, sys
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.dirname(HERE), os.path.join(TOOLS, 'previz')]
import bpy
import build_guide, style as styles

RECIPE = os.path.join(os.path.dirname(os.path.dirname(TOOLS)), 'recipes', 'model.md')
BUILD = "build the guide's parts"


def argv():
    ap = argparse.ArgumentParser(prog='hand_built.py', description=__doc__.split('\n')[0])
    ap.add_argument('--bench', required=True)
    ap.add_argument('--round', default='1', help='the files\' round: 1, or 1b after a failed gate')
    ap.add_argument('--extra', help='a file of Python sent after the parts')
    return ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])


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


def main():
    A = argv()
    bench = os.path.abspath(A.bench)
    folder = next((d for d in sorted(os.listdir(os.path.join(bench, 'cast'))) if d.startswith('C01-')), None)
    if not folder:
        sys.exit(f'{bench} has no cast/C01-<id>/: not a bench')
    mid, source = folder[len('C01-'):], os.path.join(bench, 'cast', folder, 'model', 'source')
    for kind in ('built', 'fused'):
        if os.path.exists(os.path.join(source, f'{mid}-{kind}-r{A.round}.blend')):
            sys.exit(f'{mid}-{kind}-r{A.round}.blend is there already: give another --round')
    with open(os.path.join(bench, 'previz', 'film.json'), encoding='utf-8') as fh:
        height = next(iter(json.load(fh)['cast'].values()))['height']
    guide = build_guide.guide(styles.load(None, bench), height)
    calls = recipe_calls()
    fill = lambda code: (code.replace('<source>', source).replace('<id>', mid).replace('<n>', A.round)
                         .replace('<guide>', json.dumps(guide)).replace('<voxel>', repr(guide['voxel'])))
    names = ['first look', 'open the work file', BUILD, 'add a detail with a modifier']
    if A.extra:
        with open(A.extra, encoding='utf-8') as fh:
            calls['extra'] = calls[BUILD].split('for bone, p in ')[0] + fh.read()
        names.append('extra')
    names += ['save the parts', 'fuse the boxes' if guide['path'] == 'A' else 'fuse the rounded parts', 'open the work file']
    bpy.ops.wm.read_factory_settings()
    for name in names:
        call(name, fill(calls[name]))
    with open(os.path.join(source, f'{mid}-built.json'), 'w', encoding='utf-8') as fh:
        json.dump({'kind': 'built', 'by': 'modeler', 'base': None}, fh)
    print(f'HAND BUILT {mid} r{A.round} ok, path {guide["path"]}, {height:g} m: {source}/{mid}-fused-r{A.round}.blend')


if __name__ == '__main__':
    main()
