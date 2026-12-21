"""M0 spike (#3): one previz scene (walk, sit, look_at, reach) played by a generated character through rig path A, B or C.
Spike code: may be thrown away. The scene is the kit's minimal kitchen (tools/previz/examples/minimal) with one figure,
BAKER, 1.70 m, so the kit's 1.70 m constants are met by the mannequin and broken only by the character's proportions.

    SPIKE_G=S1A SPIKE_GLB=<file.glb> SPIKE_PATH=A SPIKE_TURN=-90 [SPIKE_BUDGET=15000] [SPIKE_MAP=<map.json>] \\
      .venv/bin/python tools/previz/blender_run.py tools/blender/spike/rig_scene.py -- --film <film> --res 480 --samples 16

SPIKE_PATH: A rigid parts (every vertex on one bone), B automatic weights (voxel-proxy fallback), C the file's own rig
by a bone map (Mixamo names, or SPIKE_MAP, a JSON {kit bone: its bone}). Without SPIKE_GLB the grey mannequin plays it
(the reference clip). The take lands as <film>/previz/<SPIKE_G>/<SPIKE_G>-previz-take-N.mp4, its json carrying a `spike`
block (the path, the import and fit facts, every `spike:` line)."""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(HERE)), 'previz'))
sys.path.insert(0, HERE)
from kit import *  # noqa: F401,F403
import rig_fit

KITCHEN = {"floor": [0, 0, 4, 3], "height": 2.6, "wall": 0.15,
           "openings": [{"name": "window", "wall": "E", "at": 1.5, "w": 1.2, "h": 1.1, "sill": 0.95}],
           "furniture": [{"name": "table", "kind": "table", "at": [2.4, 1.6], "size": [1.2, 0.8, 0.75]},
                         {"name": "chair", "kind": "chair", "at": [2.4, 2.25], "size": [0.45, 0.45, 0.46], "facing": 270}],
           "lights": [{"kind": "window", "opening": "window", "power": 600, "target": [2.4, 1.6, 0.75], "cone": 70},
                      {"kind": "point", "name": "lamp", "at": [2.0, 1.5, 2.4], "power": 40}]}
ENV = {k: os.environ.get('SPIKE_' + k) for k in ('G', 'GLB', 'PATH', 'TURN', 'BUDGET', 'MAP')}

setup(ENV['G'] or 'S1', 8.0, title='The baker sits down')
R = room(KITCHEN, name='L01')
arm, T = figure('BAKER', height=1.70)
CUP = (2.25, 1.55, 0.80)

stand(arm, 0.0, loc=(0.6, 0.5), facing=45, hands='side')
walk(arm, [(0.6, 0.5), (1.3, 1.6), (1.95, 2.35)], 0.3, 2.9)
sit(arm, 3.5, R.seat('chair'), hands='lap')
look_at(arm, 4.2, CUP)
hands(arm, 4.4, 'lap')
reach(arm, 5.2, 'R', CUP)
look_at(arm, 6.2, (3.6, 0.4, 1.4), hold=8.0)
hands(arm, 6.6, 'lap')
idle(arm, 6.6, 8.0, head=False)

spike = {'path': ENV['PATH'] or 'mannequin', 'glb': ENV['GLB'] and os.path.basename(ENV['GLB'])}
if ENV['GLB']:
    path = (ENV['PATH'] or 'B').upper()
    mesh, ext, spike['import'] = rig_fit.load(ENV['GLB'], float(ENV['TURN'] or 0), 1.70,
                                              int(ENV['BUDGET']) if ENV['BUDGET'] else None)
    rig_fit.hide_mannequin(arm)
    if path == 'C':
        if not ext:
            sys.exit('spike: path C needs a file with its own rig')
        rig_fit.drive(ext, arm, rig_fit.bone_map(ext, ENV['MAP']))
    else:
        rig, spike['landmarks'] = rig_fit.char_rig(mesh, 'BAKER-char')
        if path == 'A':
            rig_fit.bind_rigid(mesh, rig)
        else:
            spike['weights'] = rig_fit.bind_auto(mesh, rig)
        rig_fit.drive(rig, arm)
spike['log'] = rig_fit.LOG

shot('1', 0.0, 3.5, 63, (3.7, 0.3, 1.5), (1.4, 1.5, 0.9), in_frame=['BAKER'])
shot('2', 3.5, 8.0, 47, (3.4, 0.6, 1.3), (2.3, 2.0, 0.85), in_frame=['BAKER'])
run(moves=[dict(who='BAKER', what='walks to the chair, sits, reaches for the cup', t=[0.3, 5.2])], extra={'spike': spike})
