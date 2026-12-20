"""Offline tests of check.py's STOP 10 (start and end pictures and frames of the film; Flow v3.5 - 8 Redos, steps 3, 5, 9, 9b and 14;
Flow v3.5 - Task - About to send paid videos, step 3) and of a part-numbered scene id (S2.1).
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/prompts/test_check.py [-v]
Each case builds a tiny film in a folder of its own under the studio's scratch.nosync/ (empty stand-in files, no video, no
network), runs check.py on it and removes the folder."""
import json, os, shutil, subprocess, sys, tempfile, unittest
sys.dont_write_bytecode = True
CHECK = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'check.py')
SCRATCH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'scratch.nosync')

PROMPT = """ACTIVE REFERENCES
[IRIS] IMAGE REFERENCE 1: Iris, the young woman, exactly as in this picture.
[ROOM BACK] IMAGE REFERENCE 2: the room behind her, empty of people.

SHOT 1: Iris at the window (CAM FACING: north)
[IRIS] stands at the window in front of [ROOM BACK], looking out.
"""


def entry(kind, tag, f, n, view=False, **kw):
    role = {'VIDEO': 'video_references', 'IMAGE': 'image_references', 'AUDIO': 'audio_references'}[kind]
    d = dict(kind=kind, tag=tag, file=f, desc='x', view=view, n=n, role=role); d.update(kw)
    return d


def wjson(obj, path):
    with open(path, 'w') as fh: json.dump(obj, fh)


def wtext(text, path, mode='w'):
    with open(path, mode) as fh: fh.write(text)


class Film:
    """A film folder with one generation G: prompt v1, media list v1, shots file, previz take, the media files."""
    def __init__(self, gen, media, redo=None, span=None, take_medias=None, registry=None, extra=None):
        os.makedirs(SCRATCH, exist_ok=True); self.root = tempfile.mkdtemp(prefix='checktest-', dir=SCRATCH); self.gen = gen
        gd = os.path.join(self.root, 'generations', gen); os.makedirs(os.path.join(gd, 'prompt'))
        parent = 'S4' if gen.startswith('FIX-') else gen
        os.makedirs(os.path.join(self.root, 'previz', parent))
        wjson(dict(duration=4, shot_plan=[dict(label='1', t0=0, t1=4)], lines=[]),
              os.path.join(self.root, 'previz', parent, f'{parent}-previz-take-1.json'))
        wjson(dict(duration=4, shots=[dict(id='1', in_frame=['IRIS'])]), os.path.join(gd, f'{gen}-shots.json'))
        wtext(PROMPT, os.path.join(gd, 'prompt', f'{gen}-prompt-v1.txt'))
        M = dict(block=gen, version='v1', settings=dict(model='seedance_2_5', duration=5 if span else 4),
                 previz_take=f'previz/{parent}/{parent}-previz-take-1.json', media=media)
        if span: M['span'] = span
        if redo is not None: M['redo'] = redo
        if extra: M.update(extra)
        wjson(M, os.path.join(gd, 'prompt', f'{gen}-media-v1.json'))
        for m in media:
            p = os.path.join(self.root, m['file']); os.makedirs(os.path.dirname(p), exist_ok=True); wtext(b'stand-in', p, 'wb')
        if take_medias is not None:
            wjson(take_medias, os.path.join(gd, 'prompt', f'{gen}-take-medias-v1.json'))
        if registry is not None:
            wjson(registry, os.path.join(self.root, 'generations', 'upload-registry.json'))

    def check(self):
        env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1')
        r = subprocess.run([sys.executable, CHECK, self.root, self.gen, '--version', 'v1'], capture_output=True, text=True, env=env)
        shutil.rmtree(self.root, ignore_errors=True)
        return r.returncode, r.stdout + r.stderr


SHEET = 'cast/C01-iris/pick.png'
VIEW = 'locations/L01-room/L01-room-back-v1.png'
FIX = 'FIX-window-S4'
START = f'generations/{FIX}/refs/{FIX}-shot1-first-frame.png'
EMPTY = f'generations/{FIX}/refs/{FIX}-shot1-painted-out.png'
LAST = f'generations/{FIX}/refs/{FIX}-shot1-last-frame.png'
PAINTED = 'locations/L01-room/start-S4-v1.png'


def base(view_file=VIEW, **view_kw):
    return [entry('IMAGE', 'IRIS', SHEET, 1), entry('IMAGE', 'ROOM BACK', view_file, 2, view=True, **view_kw)]


class Stop10(unittest.TestCase):
    def assertPass(self, film):
        code, out = film.check()
        self.assertEqual(code, 0, out); self.assertEqual(out.strip().splitlines()[-1], 'PASS', out)

    def assertStop10(self, film):
        code, out = film.check()
        self.assertEqual(code, 1, out); self.assertIn('STOP 10', out)

    # --- what the flow allows
    def test_redo_keeps_pose_with_its_first_frame_as_start_image(self):
        start = dict(role='start_image', kind='IMAGE', file=START, film_frame='start')
        self.assertPass(Film(FIX, [start] + base(), redo=dict(replaces='1', pose='kept'), span=['1']))

    def test_redo_start_image_in_take_medias_matching_the_declared_frame(self):
        start = dict(role='start_image', kind='IMAGE', file=START, film_frame='start')
        self.assertPass(Film(FIX, [start] + base(), redo=dict(replaces='1', pose='kept'), span=['1'],
                             take_medias=[dict(role='start_image', value='id-start'), dict(role='image_references', value='id-sheet')],
                             registry={START: 'id-start', SHEET: 'id-sheet'}))

    def test_redo_changes_pose_with_painted_out_frame_as_location_view(self):
        self.assertPass(Film(FIX, base(view_file=EMPTY, film_frame='background'), redo=dict(replaces='1', pose='changed'), span=['1']))

    # --- what it still forbids
    def test_first_take_with_a_take_frame_as_start_image(self):
        self.assertStop10(Film('S4', [dict(role='start_image', kind='IMAGE', file='generations/S4/takes/take1/S4-take1-f0001.png')] + base()))

    def test_first_take_with_a_take_frame_as_reference(self):
        self.assertStop10(Film('S4', [entry('IMAGE', 'IRIS', 'generations/S4/takes/take1/S4-take1-f0001.png', 1),
                                      entry('IMAGE', 'ROOM BACK', VIEW, 2, view=True)]))

    def test_first_take_with_a_declared_start_frame(self):
        self.assertStop10(Film('S4', [dict(role='start_image', kind='IMAGE', file='generations/S4/refs/first.png', film_frame='start')] + base(),
                               redo=dict(replaces='1', pose='kept')))

    def test_redo_changes_pose_but_feeds_the_whole_frame(self):
        start = dict(role='start_image', kind='IMAGE', file=START, film_frame='start')
        self.assertStop10(Film(FIX, [start] + base(), redo=dict(replaces='1', pose='changed'), span=['1']))

    def test_redo_start_image_without_the_redo_declaration(self):
        start = dict(role='start_image', kind='IMAGE', file=START, film_frame='start')
        self.assertStop10(Film(FIX, [start] + base(), span=['1']))

    def test_redo_start_image_not_declared_as_the_first_frame(self):
        self.assertStop10(Film(FIX, [dict(role='start_image', kind='IMAGE', file=START)] + base(), redo=dict(replaces='1', pose='kept'), span=['1']))

    def test_redo_whole_frame_as_an_image_reference(self):
        self.assertStop10(Film(FIX, [entry('IMAGE', 'IRIS', START, 1, film_frame='start'), entry('IMAGE', 'ROOM BACK', VIEW, 2, view=True)],
                               redo=dict(replaces='1', pose='kept'), span=['1']))

    def test_redo_painted_out_frame_when_the_pose_stays(self):
        self.assertStop10(Film(FIX, base(view_file=EMPTY, film_frame='background'), redo=dict(replaces='1', pose='kept'), span=['1']))

    def test_redo_painted_out_frame_not_given_as_a_view(self):
        self.assertStop10(Film(FIX, [entry('IMAGE', 'IRIS', SHEET, 1), entry('IMAGE', 'ROOM BACK', EMPTY, 2, view=False, film_frame='background')],
                               redo=dict(replaces='1', pose='changed'), span=['1']))

    def test_redo_frame_outside_its_refs_folder(self):
        start = dict(role='start_image', kind='IMAGE', file='generations/S4/takes/take1/S4-take1-f0001.png', film_frame='start')
        self.assertStop10(Film(FIX, [start] + base(), redo=dict(replaces='1', pose='kept'), span=['1']))

    def test_redo_replaces_a_shot_outside_its_span(self):
        start = dict(role='start_image', kind='IMAGE', file=START, film_frame='start')
        self.assertStop10(Film(FIX, [start] + base(), redo=dict(replaces='7', pose='kept'), span=['1']))

    def test_redo_undeclared_take_frame_as_reference(self):
        self.assertStop10(Film(FIX, [entry('IMAGE', 'IRIS', 'generations/S4/takes/take2/S4-take2-f0010.png', 1), entry('IMAGE', 'ROOM BACK', VIEW, 2, view=True)],
                               redo=dict(replaces='1', pose='kept'), span=['1']))

    def test_redo_end_image(self):
        start = dict(role='start_image', kind='IMAGE', file=START, film_frame='start')
        end = dict(role='end_image', kind='IMAGE', file=f'generations/{FIX}/refs/last.png', film_frame='start')
        self.assertStop10(Film(FIX, [start, end] + base(), redo=dict(replaces='1', pose='kept'), span=['1']))

    def test_redo_take_medias_start_image_without_one_in_the_media_list(self):
        self.assertStop10(Film(FIX, base(), redo=dict(replaces='1', pose='kept'), span=['1'],
                               take_medias=[dict(role='start_image', value='id-x')]))

    # --- what the flow allows besides a redo's first frame: a long take's start, a start from the clip before, first and last frame
    def test_first_and_last_frame_redo_passes(self):
        start = dict(role='start_image', kind='IMAGE', file=START, film_frame='start')
        end = dict(role='end_image', kind='IMAGE', file=LAST, film_frame='end')
        self.assertPass(Film(FIX, [start, end] + base(), redo=dict(replaces='1', pose='kept', method='first_last_frame'), span=['1'],
                             take_medias=[dict(role='start_image', value='id-start'), dict(role='end_image', value='id-end'),
                                          dict(role='image_references', value='id-sheet')],
                             registry={START: 'id-start', LAST: 'id-end', SHEET: 'id-sheet'}))

    def test_first_and_last_frame_end_image_not_declared_as_the_last_frame(self):
        start = dict(role='start_image', kind='IMAGE', file=START, film_frame='start')
        end = dict(role='end_image', kind='IMAGE', file=LAST)
        self.assertStop10(Film(FIX, [start, end] + base(), redo=dict(replaces='1', pose='kept', method='first_last_frame'), span=['1']))

    def test_first_and_last_frame_without_its_first_frame(self):
        end = dict(role='end_image', kind='IMAGE', file=LAST, film_frame='end')
        self.assertStop10(Film(FIX, [end] + base(), redo=dict(replaces='1', pose='kept', method='first_last_frame'), span=['1']))

    def test_first_and_last_frame_end_image_outside_refs(self):
        start = dict(role='start_image', kind='IMAGE', file=START, film_frame='start')
        end = dict(role='end_image', kind='IMAGE', file='generations/S4/takes/take1/S4-take1-f0096.png', film_frame='end')
        self.assertStop10(Film(FIX, [start, end] + base(), redo=dict(replaces='1', pose='kept', method='first_last_frame'), span=['1']))

    def test_take_medias_end_image_not_in_the_media_list(self):
        start = dict(role='start_image', kind='IMAGE', file=START, film_frame='start')
        self.assertStop10(Film(FIX, [start] + base(), redo=dict(replaces='1', pose='kept'), span=['1'],
                               take_medias=[dict(role='start_image', value='id-start'), dict(role='end_image', value='id-end')],
                               registry={START: 'id-start'}))

    def test_plain_take_with_an_end_image(self):
        self.assertStop10(Film('S4', base() + [dict(role='end_image', kind='IMAGE', file='generations/S4/refs/end.png', film_frame='end')]))

    def test_plain_take_with_a_painted_start_picture(self):
        self.assertStop10(Film('S4', [dict(role='start_image', kind='IMAGE', file=PAINTED)] + base()))

    def test_long_take_with_a_painted_start_picture(self):
        self.assertPass(Film('S4', [dict(role='start_image', kind='IMAGE', file=PAINTED, tag='START FRAME')] + base(), extra={'long_take': True}))

    def test_long_take_with_a_frame_of_the_clip_before(self):
        f = dict(role='start_image', kind='IMAGE', file='generations/S4/refs/S3-take2-f0240.png', film_frame='before')
        self.assertPass(Film('S4', [f] + base(), extra={'long_take': True}))

    def test_long_take_with_an_undeclared_take_frame(self):
        f = dict(role='start_image', kind='IMAGE', file='generations/S4/refs/S3-take2-f0240.png')
        self.assertStop10(Film('S4', [f] + base(), extra={'long_take': True}))

    def test_long_take_with_an_end_image(self):
        self.assertStop10(Film('S4', [dict(role='start_image', kind='IMAGE', file=PAINTED),
                                      dict(role='end_image', kind='IMAGE', file='locations/L01-room/end-S4-v1.png')] + base(),
                               extra={'long_take': True}))

    def test_take_starting_from_the_clip_before(self):
        f = dict(role='start_image', kind='IMAGE', file='generations/S4/refs/S3-take2-last.png', film_frame='before')
        self.assertPass(Film('S4', [f] + base()))

    def test_clip_before_frame_sent_straight_from_a_take(self):
        f = dict(role='start_image', kind='IMAGE', file='generations/S3/takes/take2/S3-take2-f0240.png', film_frame='before')
        self.assertStop10(Film('S4', [f] + base()))

    def test_refusal_says_which_cases_are_allowed(self):
        code, out = Film('S4', base() + [dict(role='end_image', kind='IMAGE', file='generations/S4/refs/end.png', film_frame='end')]).check()
        self.assertEqual(code, 1, out); self.assertIn('first-and-last-frame', out); self.assertIn('"method": "first_last_frame"', out)
        code, out = Film('S4', [dict(role='start_image', kind='IMAGE', file=PAINTED)] + base()).check()
        self.assertEqual(code, 1, out); self.assertIn('long take', out); self.assertIn('"film_frame": "before"', out)

    # --- a part-numbered scene id (S2.1)
    def test_part_numbered_generation_passes(self):
        self.assertPass(Film('S2.1', base()))

    def test_part_numbered_block_named_in_the_prompt_is_said_whole(self):
        film = Film('S2.1', base()); p = os.path.join(film.root, 'generations', 'S2.1', 'prompt', 'S2.1-prompt-v1.txt')
        wtext(PROMPT + 'As in S3.1, she waits.\n', p)
        code, out = film.check()
        self.assertEqual(code, 1, out); self.assertIn('mentions block S3.1', out)

    # --- the rest unchanged
    def test_plain_first_take_passes(self):
        self.assertPass(Film('S4', base()))


if __name__ == '__main__':
    unittest.main()
