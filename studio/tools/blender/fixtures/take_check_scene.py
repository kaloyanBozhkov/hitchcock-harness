"""The scene test_take_check.py measures: two box people of 1.70 m, a second and a shot for each case, good ones among the planted faults. Built with
the kit and saved as a take's scene file is; nothing is rendered.
    <Blender> -b -P tools/blender/fixtures/take_check_scene.py -- --film <an empty film> --save <the .blend>
CASES names each shot and the numbers that must be past their limit in it. (ANNA's chest is 24 cm deep, its front at y -0.12 of her own space.)"""
import json, os, sys

CASES = [('stands', ()), ('a hand 6 cm in her chest', ('hand_rests',)), ('a hand 2 cm in front of it', ()), ('a hand on her hip, 3 cm in', ()),
         ('a forearm through her, the hand out at the back', ('hand_rests',)), ('a hand that goes through her side', ('hand_depth',)),
         ('a hand 5 cm in her side', ('hand_rests',)), ('a hand 6 cm in his chest', ('hand_rests',)), ('a hand 2 cm in front of his', ()), ('one leg glides, the other stands', ('foot_slide',)), ('kneels, her toes in the floor', ()),
         ('stands 5 cm in the floor', ('foot_height',)), ('floats', ('foot_height',)), ('her arm twisted', ('arm_twist',)), ('her arm held out', ('arm_out',)), ('a hand jumps', ('jump',)), ('she bounces along, hands and all', ()),
         ('a rod through her, in her hand', ('prop_depth',)), ('a rod before her', ()), ('a hand in her chest, behind BEN', ()),
         ('a hand before her face', ('face_covered',)), ('a hand beside her head', ()), ('a hand that passes before her face', ()), ('a hand on her brow, as a movement asks', ()), ('a hand that stops 5 cm before her brow', ('touch_gap',)), ('a hand 5 cm in her brow', ('hand_rests',)), ('a hand on her ear, which should be on her brow', ('touch_gap',)), ('a hand on her hip, which should be on her brow', ('touch_gap',)), ('her arm out for 14 frames', ())]


def main():
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'previz'))
    import bpy, kit
    from kit import attach, detach, figure, kneel, make_cameras, place, rod, setup, shot, stand
    from kit import body, figures as FG
    from kit.cameras import PLAN, SHOTS, shot_plan
    from kit.core import F, S, arg
    setup('S1', float(len(CASES)), title='take check'); at = {name: i for i, (name, _) in enumerate(CASES)}; out = arg('--save')
    size = {'hips': (0.17, 0.11, 0.03), 'spine': (0.17, 0.12, 0), 'neck': (0.05, 0.05, 0), 'head': (0.09, 0.1, 0), 'uarm': (0.045, 0.045, 0), 'farm': (0.035, 0.035, 0), 'hand': (0.03, 0.015, 0),
            'thigh': (0.06, 0.06, 0), 'shin': (0.05, 0.05, 0), 'foot': (0.04, 0.03, 0.0)}

    def person(tag, x):
        fig = figure(tag, proportions=body.mannequin_record()); arm = fig[0]; me = bpy.data.meshes.new(tag); vs, fs, on = [], [], []
        for b in arm.data.bones:                          # a box round each bone, cut into 5 along and 3 across, so that it has points to measure
            w, d, more = size[b.name.split('.')[0]]; n = len(vs); a, z = b.head_local, b.tail_local; up = (z - a).normalized(); side = up.orthogonal().normalized()
            side = (kit.Vector((1, 0, 0)) - up * up.x).normalized(); front = up.cross(side); grid = {}
            def point(i, j, k):
                if (i, j, k) not in grid: grid[i, j, k] = n + len(grid); vs.append(a - up * more + (z - a + up * 2 * more) * (k / 5) + side * w * (i * 2 / 3 - 1) + front * d * (j * 2 / 3 - 1)); on.append(b.name)
                return grid[i, j, k]
            for i in range(3):
                for j in range(3): fs += [[point(i, j, 0), point(i, j + 1, 0), point(i + 1, j + 1, 0), point(i + 1, j, 0)], [point(i, j, 5), point(i + 1, j, 5), point(i + 1, j + 1, 5), point(i, j + 1, 5)]]
                for k in range(5): fs += [[point(i, 0, k), point(i + 1, 0, k), point(i + 1, 0, k + 1), point(i, 0, k + 1)], [point(i, 3, k), point(i, 3, k + 1), point(i + 1, 3, k + 1), point(i + 1, 3, k)],
                                          [point(0, i, k), point(0, i, k + 1), point(0, i + 1, k + 1), point(0, i + 1, k)], [point(3, i, k), point(3, i + 1, k), point(3, i + 1, k + 1), point(3, i, k + 1)]]
        me.from_pydata(vs, [], fs); o = bpy.data.objects.new(tag + '.body', me); S.sc.collection.objects.link(o); o.parent = arm; o['character'] = tag; m = o.modifiers.new('body', 'ARMATURE'); m.object = arm
        for b in arm.data.bones: o.vertex_groups.new(name=b.name).add([i for i, g in enumerate(on) if g == b.name], 1.0, 'REPLACE')
        for c in arm.children_recursive:
            if c.type == 'MESH' and c is not o: c.hide_render = True
        for i in range(len(CASES)):
            for t in (i, i + 0.95): stand(fig, t, loc=(x, 0), facing=270)
        return fig
    anna, ben = person('ANNA', 0.0), person('BEN', 0.95)

    def hold(case, key, *way, fig=anna):
        """one of ANNA's targets, in her own space, through the case's second: one place, or from one to another"""
        a, b = way[0], way[-1]; i = at[case]; FG.tgt(fig[1], key, F(i), a); FG.tgt(fig[1], key, F(i + 0.95), b)
    chest = lambda deep, x=0.06, z=1.22: (x, -0.12 - 0.015 + deep, z); before = (0.5, -0.5, 1.1)
    hold('a hand 6 cm in her chest', 'hand.L', chest(0.06)); hold('a hand 6 cm in her chest', 'elbow.L', before)
    hold('a hand 2 cm in front of it', 'hand.L', chest(-0.03)); hold('a hand 2 cm in front of it', 'elbow.L', before)
    hold('a hand on her hip, 3 cm in', 'hand.L', (0.15, -0.02, 1.0)); hold('a hand on her hip, 3 cm in', 'elbow.L', (0.7, 0.1, 1.1))
    hold('a forearm through her, the hand out at the back', 'hand.L', (0.0, 0.3, 1.2)); hold('a forearm through her, the hand out at the back', 'elbow.L', (0.4, -0.7, 1.15))
    hold('a hand that goes through her side', 'hand.L', (0.10, -0.3, 1.05), (0.10, 0.3, 1.05)); hold('a hand that goes through her side', 'elbow.L', (0.8, 0.0, 1.2))
    hold('a hand 5 cm in her side', 'hand.L', (0.135, 0.0, 1.2)); hold('a hand 5 cm in her side', 'elbow.L', (0.8, 0.0, 1.2))
    hold('a hand 6 cm in his chest', 'hand.L', chest(0.06, 0.56)); hold('a hand 2 cm in front of his', 'hand.L', chest(-0.03, 0.56))
    for c in ('a hand 6 cm in his chest', 'a hand 2 cm in front of his'):
        hold(c, 'elbow.L', (0.4, -0.7, 0.9))
        for t in (0, 0.95): stand(ben, at[c] + t, loc=(0.52, 0), facing=270)
    P = FG._body(anna[0]); foot = (body.foot_x(P, 0.11), body.fy(P, 0.01), P['ankle_h']); hold('one leg glides, the other stands', 'foot.L', foot, (foot[0] + 0.2, *foot[1:]))
    for t in (0, 0.95): kneel(anna, at['kneels, her toes in the floor'] + t, (0, 0), 270)
    for c, z in (('stands 5 cm in the floor', -0.05), ('floats', 0.08)):
        for t in (0, 0.95): place(anna, F(at[c] + t), (0, 0, z), (0, 0, 360))
    for k in range(24): place(anna, F(at['she bounces along, hands and all']) + k, (0, 0.07 * k, 0.035 * (k % 2)), (0, 0, 360))
    hold('her arm twisted', 'elbow.L', (0.9, -0.5, 1.05))
    from kit.talk import swung
    for key, p in zip(('hand.L', 'elbow.L'), body.HANDS['side'](1)): hold('her arm held out', key, swung(P, 'L', p, 38))
    for key, p in zip(('hand.L', 'elbow.L'), body.HANDS['side'](1)):
        for k in range(24): FG.tgt(anna[1], key, F(at['her arm out for 14 frames']) + k, swung(P, 'L', p, 18 + 20 * (lambda u: u * u * (3 - 2 * u))(max(0.0, min(1.0, k / 5, (24 - k) / 5)))))
    c = 'a hand jumps'; hold(c, 'hand.L', (0.3, -0.35, 1.0)); FG.tgt(anna[1], 'hand.L', F(at[c]) + 12, (0.3, -0.35, 1.0)); FG.tgt(anna[1], 'hand.L', F(at[c]) + 13, (0.32, -0.32, 1.25)); FG.tgt(anna[1], 'hand.L', F(at[c] + 0.95), (0.32, -0.32, 1.25))
    for c, turn in (('a rod through her, in her hand', -90), ('a rod before her', 0)):          # (it lies along y, or stands)
        hold(c, 'hand.R', (-0.06, -0.3, 1.2)); hold(c, 'elbow.R', (-0.5, -0.5, 1.1)); p = 'rod-%d' % abs(turn); rod(p, 0.6, r=0.01, grip=0.1)
        FG.clear_probes(); S.sc.frame_set(F(at[c])); hand = anna[0].matrix_world @ anna[0].pose.bones['hand.R'].matrix
        attach(p, anna, 'hand.R', float(at[c]), offset=hand.inverted() @ kit.Matrix.LocRotScale((-0.06, -0.3, 1.2), kit.Euler((kit.math.radians(turn), 0, 0)), None)); detach(p, at[c] + 0.97)
    c = 'a hand in her chest, behind BEN'; hold(c, 'hand.L', chest(0.06)); hold(c, 'elbow.L', before)
    for t in (0, 0.95): stand(ben, at[c] + t, loc=(0.0, -0.7), facing=270)
    for c, way in (('a hand before her face', (0.02, -0.3, 1.65)), ('a hand beside her head', (0.24, -0.2, 1.65)), ('a hand on her brow, as a movement asks', (0.0, -0.13, 1.6)), ('a hand that stops 5 cm before her brow', (0.0, -0.18, 1.6)), ('a hand 5 cm in her brow', (0.0, -0.05, 1.6)), ('a hand on her ear, which should be on her brow', (0.115, 0.05, 1.62)), ('a hand on her hip, which should be on her brow', (0.2, 0.0, 0.95))): hold(c, 'hand.L', way); hold(c, 'elbow.L', (0.9, -0.5, 1.0) if 'brow' in c else (0.7, 0.0, 0.9))
    c = 'a hand that passes before her face'; hold(c, 'elbow.L', (0.7, 0.0, 0.9)); hold(c, 'hand.L', (0.3, -0.3, 1.2)); FG.tgt(anna[1], 'hand.L', F(at[c]) + 12, (0.02, -0.3, 1.62)); FG.tgt(anna[1], 'hand.L', F(at[c]) + 23, (0.3, -0.3, 1.2))
    for i in range(len(CASES)): shot(str(i + 1), float(i), i + 1.0, 60, (0.3, -3.6, 0.95), (0.3, 0, 0.9), in_frame=['ANNA', 'BEN'])
    make_cameras(); shot_plan(); FG.clear_probes(); S.sc.frame_start, S.sc.frame_end = 1, S.nf; S.sc.render.fps = S.fps; bpy.ops.wm.save_as_mainfile(filepath=out)
    with open(out[:-6] + '.json', 'w') as fh: json.dump(dict(fps=S.fps, frames=S.nf, lines=[], movements=[dict(who='ANNA', name='facepalm', t=[i, i + 0.95], touches=[dict(hand='L', on='brow', t=[i, i + 0.95])]) for c, i in at.items() if 'her brow' in c], shot_plan=[dict(label=l, t0=a, t1=b) for l, _, a, b in PLAN], beauty=dict(cast={}, lipsync=None, blend=os.path.basename(out))), fh)
    print('SAVED')


if __name__ == '__main__': main()
