"""Offline tests of an own rig's playback, kit/clips.py (#76, story 76b #93): a clip read from the table and the import's
facts (a loop's one cycle to its loop point, cycle_seconds and not seconds, a one-shot's whole range, the table's layer,
hold and rate); a verb the table lacks and a humanoid move refused in one line naming the clips; the walk's rate from the
path, its stride and the figure's size, the WARN outside 0.6-1.6x and the refusal past 2.5x; and the NLA layout: the
base never has a gap (idle before the first play, after a one-shot, to the end), a one-shot held on its last frame
until the next play, every crossfade 0.25 s with the play before going on under it, the newer play on the higher track,
an over strip (COMBINE) above every base track, a loop's repeat and a rate's scale; a walk a one-shot cuts going on
after it in its own phase, and a one-shot's length from its seconds. The look (#94, story 76c): the Damped Track axis
nearest the gaze (a head whose bone points up turns its face), a direction's yaw and pitch in the figure's frame, and a
look clamped to max_yaw and max_pitch from the way the clip holds the head.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/previz/test_clips.py [-v]
No Blender: the layout is plain Python."""
import os, sys, unittest
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from kit import clips

FPS = 24
REC = {'clips': {'idle': {'action': 'Idle', 'loop': True}, 'walk': {'action': 'Walk', 'loop': True, 'stride': 0.5},
                 'sit': {'action': 'Sit', 'loop': False, 'hold_last': True}, 'wag': {'action': 'Wag', 'loop': True, 'layer': 'over'},
                 'eat': {'action': 'Eat', 'loop': False}}}
FACTS = {'Idle': {'frames': [1, 49], 'fps': 24.0, 'slot': 'OBroot', 'cycle_frames': 48, 'cycle_seconds': 2.0},
         'Walk': {'frames': [1, 24], 'fps': 24.0, 'slot': 'OBroot', 'cycle_frames': 24, 'cycle_seconds': 1.0},   # a loop point after its last frame
         'Sit': {'frames': [1, 25], 'fps': 24.0, 'slot': 'OBroot', 'cycle_frames': None, 'cycle_seconds': None, 'seconds': 1.0},
         'Wag': {'frames': [1, 13], 'fps': 24.0, 'slot': 'OBroot', 'cycle_frames': 12, 'cycle_seconds': 0.5},
         'Eat': {'frames': [0, 36], 'fps': 24.0, 'slot': 'OBroot', 'cycle_frames': None, 'cycle_seconds': None, 'seconds': 1.5}}


def cl(verb): return clips.clip('DOG', REC, FACTS, verb)


def base(strips): return [s for s in strips if s['layer'] == 'base']


class Clip(unittest.TestCase):
    def test_a_loop_is_one_cycle_to_its_loop_point(self):
        w = cl('walk')
        self.assertEqual((w['a0'], w['a1'], w['seconds'], w['slot']), (1.0, 25.0, 1.0, 'OBroot'))   # cycle_seconds, not 23/24 s
        self.assertEqual((cl('idle')['a0'], cl('idle')['a1']), (1.0, 49.0))

    def test_a_one_shot_is_its_whole_range(self):
        s = cl('sit')
        self.assertEqual((s['a0'], s['a1'], s['loop'], s['hold']), (1.0, 25.0, False, True))
        self.assertEqual(cl('wag')['layer'], 'over')
        self.assertEqual(cl('eat')['seconds'], 1.5)

    def test_a_missing_verb_is_refused_naming_the_clips(self):
        with self.assertRaises(clips.ClipError) as e: cl('fly')
        self.assertEqual(str(e.exception), "DOG has no 'fly' clip (its clips: idle, walk, sit, wag, eat): add one with model.py clips, "
                                           "or change the scene")

    def test_a_humanoid_move_is_refused_naming_the_clips(self):
        self.assertEqual(clips.humanoid_move('DOG', 'kneel', REC),
                         'DOG (own rig) has no kneel: its clips are idle, walk, sit, wag, eat. Add a clip, or use act()')


class Speed(unittest.TestCase):
    def test_the_rate_is_the_path_speed_over_the_clip_speed(self):
        w = cl('walk')
        self.assertAlmostEqual(clips.walk_rate(4.0, 4.0, w, 1.0), 2.0)                 # 1 m/s against 0.5 m/s
        self.assertAlmostEqual(clips.walk_rate(4.0, 4.0, w, 2.0), 1.0)                 # twice the model's height: twice the stride
        self.assertAlmostEqual(clips.walk_rate(4.0, 4.0, dict(w, rate=2.0), 1.0), 1.0)  # a clip whose own rate is 2

    def test_warn_outside_the_band_and_refused_past_it(self):
        self.assertEqual(clips.rate_line('DOG', 'walk', 1.0, 2.0, 4.0)[0], None)
        self.assertEqual(clips.rate_line('DOG', 'walk', 2.1, 4.0, 2.0),
                         ('warn', "DOG walks at 2.1x its walk clip (4.0 m in 2.0 s): use gait='run' or give it longer"))
        self.assertEqual(clips.rate_line('DOG', 'walk', 0.4, 1.0, 5.0), ('warn', 'DOG walks at 0.4x its walk clip (1.0 m in 5.0 s): give it less time'))
        self.assertEqual(clips.rate_line('DOG', 'run', 0.5, 1.0, 5.0)[1], "DOG runs at 0.5x its run clip (1.0 m in 5.0 s): use gait='walk' or give it less time")
        k, line = clips.rate_line('DOG', 'walk', 8.0, 4.0, 1.0)
        self.assertEqual((k, line), ('refuse', "DOG walks at 8.0x its walk clip (4.0 m in 1.0 s): past 2.5x; use gait='run' or give it longer"))
        self.assertEqual(clips.rate_line('DOG', 'walk', 1.6, 1.0, 1.0)[0], None)
        self.assertEqual(clips.rate_line('DOG', 'walk', 2.5, 1.0, 1.0)[0], 'warn')

    def test_a_caption_leaves_out_the_kit_s_move_under_the_scene_s(self):
        """an own rig's plays (auto) are said only while the scene has no move of its own for that figure"""
        scene = dict(who='DOG', what='walks down the yard', t=[1.0, 9.0])
        walk = dict(who='DOG', what='walk (clip Walk, 1.0x)', t=[1.0, 8.75], auto=True)
        fox = dict(who='FOX', what='idle (clip Survey)', t=[0.0, 9.0], auto=True)
        self.assertEqual(clips.unrepeated([scene, walk, fox]), [scene, fox])
        self.assertEqual(clips.unrepeated([walk]), [walk])

    def test_the_what_line(self):
        self.assertEqual(clips.what(dict(verb='walk', action='Walk', rate=1.1)), 'walk (clip Walk, 1.1x)')
        self.assertEqual(clips.what(dict(verb='sit', action='Sit', rate=1.0)), 'sit (clip Sit)')


class Layout(unittest.TestCase):
    def lay(self, plays, dur=10.0):
        return clips.layout(plays, clips.play(cl('idle'), 0.0), dur, FPS)

    def test_nothing_played_is_idle_throughout(self):
        s = self.lay([])
        self.assertEqual([(x['verb'], x['start'], x['stop']) for x in s], [('idle', 1.0, 241.0)])
        self.assertEqual(clips.gaps(s, 240), [])

    def test_the_base_has_no_gap_and_each_play_fades_in_over_the_one_before(self):
        p = [clips.play(cl('idle'), 0.0), clips.play(cl('walk'), 1.0, 4.75, rate=2.0), clips.play(cl('idle'), 4.75),
             clips.play(cl('eat'), 6.0)]
        s = self.lay(p)
        self.assertEqual([x['verb'] for x in s], ['idle', 'walk', 'idle', 'eat', 'idle'])   # idle after the one-shot
        self.assertEqual([x['track'] for x in s], [0, 1, 2, 3, 4])                         # the newer above
        self.assertEqual(clips.gaps(s, 240), [])
        walk = s[1]
        self.assertEqual(walk['keys'], [(25.0, 0.0), (31.0, 1.0)])                        # in over 0.25 s (6 frames)
        self.assertEqual(s[0]['stop'], 31.0)                                              # the idle goes on under it
        self.assertAlmostEqual(walk['scale'], 0.5)                                        # twice its rate
        self.assertAlmostEqual(walk['stop'], 4.75 * FPS + 1 + 6)                          # to the next play, under its fade
        self.assertAlmostEqual(walk['repeat'], (4.0 * FPS) / 12.0)                        # 12-frame cycles at 2x
        eat = s[3]
        self.assertEqual((eat['start'], eat['stop'], eat['hold']), (145.0, 181.0, True))    # its own 1.5 s, then held under the idle's fade
        self.assertEqual(s[4]['keys'][0], (181.0 - 0.0, 0.0))                             # idle from its end
        self.assertEqual(s[4]['start'], 181.0)

    def test_a_one_shot_after_its_end_is_held_on_its_last_frame_and_cut(self):
        s = self.lay([clips.play(cl('idle'), 0.0), clips.play(cl('eat'), 2.0)])
        eat = s[1]
        self.assertTrue(eat['hold'])          # under the idle's fade it holds its last frame
        self.assertEqual(eat['keys'][-2:], [(3.75 * FPS + 1, 1.0), (3.75 * FPS + 2, 0.0)])

    def test_a_held_one_shot_fills_until_the_next_play(self):
        s = self.lay([clips.play(cl('sit'), 1.0), clips.play(cl('walk'), 5.0, 7.0)])
        self.assertEqual([x['verb'] for x in s], ['idle', 'sit', 'walk', 'idle'])
        sit = s[1]
        self.assertTrue(sit['hold']); self.assertEqual(sit['repeat'], 1.0)
        self.assertEqual(sit['keys'][-2:], [(5.25 * FPS + 1, 1.0), (5.25 * FPS + 2, 0.0)])   # cut once the walk is in
        self.assertEqual(clips.gaps(s, 240), [])

    def test_a_play_cut_by_the_next_and_one_the_next_hides(self):
        s = self.lay([clips.play(cl('eat'), 1.0), clips.play(cl('walk'), 1.5, 3.0), clips.play(cl('idle'), 1.5)])
        self.assertEqual([x['verb'] for x in s], ['idle', 'eat', 'idle'])                  # the walk the idle starts with: never seen
        self.assertAlmostEqual(s[1]['repeat'], (0.75 * FPS) / 36.0)                       # eat cut under the fade

    def test_a_walk_a_one_shot_cuts_goes_on_after_it_in_its_phase(self):
        """a base act() during a walk: the walk comes back after the one-shot, to its own end, its strip starting where the
        walk first did (its phase kept), faded in where it comes back; never idle while the root glides"""
        p = [clips.play(cl('idle'), 0.0), clips.play(cl('walk'), 1.0, 8.75), clips.play(cl('eat'), 3.0), clips.play(cl('idle'), 8.75)]
        s = self.lay(p)
        self.assertEqual([x['verb'] for x in s], ['idle', 'walk', 'eat', 'walk', 'idle'])
        back = s[3]
        self.assertEqual(back['start'], s[1]['start'])                                   # the same phase
        self.assertEqual(back['keys'][:2], [(4.5 * FPS + 1, 0.0), (4.75 * FPS + 1, 1.0)])   # in after the eat's 1.5 s
        self.assertAlmostEqual(back['repeat'], (9.0 - 1.0) * FPS / 24.0)                 # to the idle's fade
        self.assertEqual(clips.gaps(s, 240), [])

    def test_a_loop_the_next_play_replaces_is_over(self):
        """a walk a stand cuts does not come back after a later one-shot"""
        p = [clips.play(cl('walk'), 0.0, 8.0), clips.play(cl('idle'), 2.0), clips.play(cl('eat'), 4.0)]
        self.assertEqual([x['verb'] for x in self.lay(p)], ['walk', 'idle', 'eat', 'idle'])

    def test_a_one_shot_is_its_seconds_long(self):
        """a one-shot's length is its seconds (frames as the samples run), not a record's truncated frames"""
        f = dict(FACTS, Eat=dict(FACTS['Eat'], frames=[0, 27], seconds=28 / 24.0))
        self.assertEqual(clips.clip('DOG', REC, f, 'eat')['a1'], 28.0)

    def test_an_over_play_is_combined_above_every_base_track(self):
        p = [clips.play(cl('walk'), 0.0, 4.0), clips.play(cl('wag'), 1.0, 3.0)]
        s = self.lay(p)
        over = [x for x in s if x['layer'] == 'over']
        self.assertEqual(len(over), 1)
        w = over[0]
        self.assertEqual((w['blend'], w['start'], w['fade']), ('COMBINE', 25.0, 6.0))
        self.assertGreater(w['track'], max(x['track'] for x in base(s)))
        self.assertAlmostEqual(w['repeat'], 48 / 12.0)
        self.assertEqual(clips.gaps(s, 240), [])

    def test_an_influence_below_one_and_the_first_play_at_zero(self):
        s = self.lay([clips.play(cl('idle'), 0.0, 4.0, influence=0.5)])
        self.assertEqual(s[0]['keys'], [(1.0, 0.5)])                                       # no fade at the start


class Look(unittest.TestCase):
    def test_the_axis_nearest_the_gaze(self):
        self.assertEqual(clips.track_axis((0.0, 0.9, 0.1)), 'TRACK_Y')                     # the dog's head bone: along its face
        self.assertEqual(clips.track_axis((0.05, 0.2, -0.95)), 'TRACK_NEGATIVE_Z')         # a bone pointing up (the Fox's)
        self.assertEqual(clips.track_axis((-3.0, 1.0, 0.0)), 'TRACK_NEGATIVE_X')

    def test_yaw_and_pitch_in_the_figure_frame(self):
        self.assertEqual(clips.yaw_pitch((0, -1, 0)), (0.0, 0.0))                          # it faces -Y
        self.assertAlmostEqual(clips.yaw_pitch((1, 0, 0))[0], 90.0)                        # + to its left
        self.assertAlmostEqual(clips.yaw_pitch((0, -1, 1))[1], 45.0)

    def test_a_look_within_its_turn(self):
        self.assertEqual(clips.clamp_look((10.0, -5.0), (40.0, 20.0), 60, 35), (40.0, 20.0, False))
        self.assertEqual(clips.clamp_look((0.0, 0.0), (100.0, -50.0), 60, 35), (60.0, -35.0, True))
        y, p, c = clips.clamp_look((170.0, 0.0), (-170.0, 0.0), 60, 35)                   # across the wrap: 20 deg, not 340
        self.assertEqual((y, c), (-170.0, False))                                         # in (-180, 180]
        self.assertEqual(clips.clamp_look((-170.0, 0.0), (180.0, 0.0), 60, 35)[0], 180.0)


if __name__ == '__main__':
    unittest.main()
