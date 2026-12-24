"""The empty .blend model.py bench copies into a bench as its work file (templates/blender/work.blend, #114): Blender's
factory settings with no objects, saved compressed. A Blender script, from the sandbox through the Mac's runner:
    python3 scripts/blender-runner/submit.py blender --script studio/tools/blender/fixtures/empty_blend.py -- --out <file>
--out is under studio/scratch.nosync/; the file is then copied to templates/blender/work.blend by hand. Prints
EMPTY <out> ok, with its size."""
import argparse, os, sys
import bpy


def argv():
    ap = argparse.ArgumentParser(prog='empty_blend.py', description=__doc__.split('\n')[0])
    ap.add_argument('--out', required=True, help='the .blend to write, under studio/scratch.nosync/')
    return ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])


A = argv()
out = os.path.abspath(A.out)
os.makedirs(os.path.dirname(out), exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
print('EMPTY %s ok, %d bytes, %d objects' % (out, os.path.getsize(out), len(bpy.data.objects)))
