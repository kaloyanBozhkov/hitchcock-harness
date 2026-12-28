"""The scene movement_check.py measures: one movement on one body, a shot for each way it is played (CASES). Built with the kit and saved as a take's
scene file is; nothing is rendered. A Blender script:
    <Blender> -b -P tools/blender/fixtures/movement_scene.py -- --film <a body's film> --move <name> --beauty draft --save <the .blend>
        [--bare: the same scene without the movement] [--clip: only the first case, rendered small by run()]
Prints MOVEMENT CASE <name> <its first frame> for each. The hands rest beside the body, as talk() holds them: where stand() leaves them, some lie in it."""
import json, os, sys

SAID = 'Good morning! The bread is ready, and it is still warm. Who wants the first one?'
CASES = [('standing', dict(side='R')), ('the other side', dict(side='L')), ('small', dict(side='R', size=0.7)), ('large', dict(side='L', size=1.3)), ('walking', dict(side='R')), ('talking', dict(side='R'))]


def main():
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'previz'))
    import bpy, kit
    from kit import backdrop, figure, make_cameras, play, run, setup, shot, stand, talk, walk, world
    from kit import cast, figures as FG, movements as V
    from kit.cameras import PLAN, shot_plan
    from kit.core import F, S, arg, has
    K = sys.modules['kit.talk']; name = arg('--move'); cases = CASES[:1] if has('--clip') else CASES; S.film_dir = os.path.abspath(arg('--film')); data = V._load(name)[0]
    D = round(1.5 * data['length'] + 1.4); setup('S1', float(D * len(cases)), title='movement check'); world((0.35,) * 3); fig = figure('BODY'); arm, T = fig; P = FG._body(arm); H = P['head_top'] * arm.scale[0]

    def rest(t):
        """standing at t, the hands beside the body"""
        stand(fig, t, loc=(0, 0), facing=270); f = F(t); at = K.at_rest(P, {s: (tuple(FG._loc_at(T['hand.' + s], f)), tuple(FG._loc_at(T['elbow.' + s], f))) for s in 'LR'})[0]
        for s in 'LR': FG.tgt(T, 'hand.' + s, f, at[s][0]); FG.tgt(T, 'elbow.' + s, f, at[s][1])
    for i, (case, _) in enumerate(cases):
        t = float(i * D); last = t + D - 1 / S.fps; far = max(1.0, 0.25 * (D - 0.6)) if case == 'walking' else 1.0; shot(str(i + 1), t, t + D, 50, (0.0, -3.2 * H * far, 0.55 * H), (0, 0, 0.55 * H), in_frame=['BODY']); print('MOVEMENT CASE', F(t), case)
        if case == 'walking':
            way = 0.25 * H * (D - 0.6); stand(fig, t, loc=(-way / 2, 0), facing=0); walk(fig, [(-way / 2, 0), (way / 2, 0)], t + 0.1, last - 0.3); stand(fig, last, loc=(way / 2, 0), facing=0)
        else:
            rest(t)
            if case != 'talking': rest(last)
    if has('--clip'): backdrop(colours='mint')
    for i, (case, how) in enumerate(cases):
        t = float(i * D); last = t + D - 1 / S.fps
        if case == 'talking': talk(fig, [dict(who='BODY', text=SAID, t=[t + 0.4, last - 0.6])], t0=t + 1 / S.fps, t1=last)
        if not has('--bare'): play(fig, t + 0.6, name, **how)
    if has('--clip'): return run()
    make_cameras(); shot_plan(); FG.clear_probes(); cast.bake_all(); S.sc.frame_start, S.sc.frame_end = 1, S.nf; out = arg('--save'); os.makedirs(os.path.dirname(out), exist_ok=True); bpy.ops.wm.save_as_mainfile(filepath=out)
    with open(out[:-6] + '.json', 'w') as fh: json.dump(dict(fps=S.fps, frames=S.nf, lines=[], movements=json.loads(S.sc.get(V.NOTED) or '[]'), shot_plan=[dict(label=l, t0=a, t1=b) for l, _, a, b in PLAN], beauty=dict(cast={}, lipsync=None, blend=os.path.basename(out))), fh)
    print('SAVED', out)


if __name__ == '__main__': main()
