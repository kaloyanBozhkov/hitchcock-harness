"""Offline tests of a film's video route: the brief's "Video:" lines read by film_video.py, its command line, and
new_film.py's --video blender --style <id> and --project (a Higgsfield film's files and output byte for byte as before).
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_film_video.py [-v]
Each tool case makes its films in a folder of its own under the studio's scratch.nosync/ (no network, no spend); the
folder is removed after. The Higgsfield film's files and output are compared with fixtures/new-film-higgsfield/, written
by new_film.py before it had --video."""
import os, shutil, subprocess, sys, tempfile, time, unittest
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
STUDIO = os.path.dirname(TOOLS)
sys.path.insert(0, HERE)
import film_video
SCRATCH = os.path.join(STUDIO, 'scratch.nosync')
# a library with no styles (a folder never made), so new_film.py finds the shipped ones whatever this Mac's library holds
ENV = dict({k: v for k, v in os.environ.items() if k != 'HARNESS_FAL_BUDGET_EUR'}, PYTHONDONTWRITEBYTECODE='1',
           HARNESS_LIBRARY=os.path.join(SCRATCH, 'no-library'), HARNESS_APP=os.path.join(SCRATCH, 'no-app'))  # the fal default cap
GOLDEN = os.path.join(HERE, 'fixtures', 'new-film-higgsfield')
NEW_FILM = os.path.join(TOOLS, 'film', 'new_film.py')
FILM_VIDEO = os.path.join(HERE, 'film_video.py')
NOT_A_LINE = 'does not read as a Video line ("- Video: Blender, style <id>" or "- Video for S3: Higgsfield"); the line is ignored'
HIGGS = {'backend': 'higgsfield'}
BLOCKY = {'backend': 'blender', 'style': 'blocky'}


def tmpdir(prefix):
    os.makedirs(SCRATCH, exist_ok=True)
    return tempfile.mkdtemp(prefix=prefix, dir=SCRATCH)


def run(*args):
    r = subprocess.run([sys.executable] + list(args), capture_output=True, text=True, env=ENV)
    return r.returncode, r.stdout, r.stderr


def read(path):
    with open(path, encoding='utf-8') as fh: return fh.read()


def tree(film):
    return sorted(os.path.relpath(os.path.join(d, n), film) for d, dirs, files in os.walk(film) for n in dirs + files)


def new_film(d, *more):
    film = os.path.join(d, 'the-golden-film')
    code, out, err = run(NEW_FILM, film, '--title', 'The Golden Film', '--code', 'GLD', '--date', '2026-12-21', *more)
    return film, code, out, err


class Lines(unittest.TestCase):
    def video(self, md):
        return film_video.brief_video(md)

    def test_no_line(self):
        for md in (read(os.path.join(GOLDEN, 'film', 'brief.md')), read(os.path.join(STUDIO, 'templates', 'brief.md')),
                   '# T\n\nThe video is a short one; we made a video of it.\n- **Video elements: 1920x1080, 5 s**\n'):
            self.assertEqual(self.video(md), (None, []))
        self.assertEqual(film_video.video_of(None, 'S1'), HIGGS)

    def test_blender_and_a_scene(self):
        v, w = self.video('# T\n- Aspect ratio: 9:16\n- Video: Blender, style blocky\n- Video for S3: Higgsfield\n')
        self.assertEqual(w, [])
        self.assertEqual(v, {'backend': 'blender', 'style': 'blocky', 'scenes': {'S3': HIGGS}})
        self.assertEqual([film_video.video_of(v, g) for g in ('S1', 'S3', 'S2.1', None, 'FIX-door-S3')], [BLOCKY, HIGGS, BLOCKY, BLOCKY, BLOCKY])

    def test_parents(self):
        v, _ = self.video('- Video: Blender, style blocky\n- Video for S2: Higgsfield\n- Video for S4.1: Higgsfield\n- Video for S5: Blender\n')
        for g in ('S2', 'S2.1', 'S2b', 'S2.1b', 'S2.10', 'S4.1', 'S4.1b'):
            self.assertEqual(film_video.video_of(v, g), HIGGS, g)
        for g in ('S4', 'S4.10', 'S4b', 'S1'):
            self.assertEqual(film_video.video_of(v, g), BLOCKY, g)
        self.assertEqual(film_video.video_of(v, 'S5'), BLOCKY)              # a Blender scene line takes the film's style

    def test_scene_ids_as_folders_name_them(self):
        v, w = self.video('- Video: Blender, style blocky\n- Video for s3: Higgsfield\n- Video for S04: Higgsfield\n'
                          '- Video for S2.1B: Higgsfield\n- Video for S2.1b: Blender\n')
        self.assertEqual(v['scenes'], {'S3': HIGGS, 'S4': HIGGS, 'S2.1b': HIGGS})
        self.assertEqual(w, ['Video for S2.1b: more than one line; the first one counts'])
        for g in ('S3', 's3', 'S03', 'S4', 'S4.1', 'S2.1b', 'S2.1B'):
            self.assertEqual(film_video.video_of(v, g), HIGGS, g)
        for g in ('S2.1', 'x3', 'FIX-S3'):
            self.assertEqual(film_video.video_of(v, g), BLOCKY, g)

    def test_whole_words_on_one_line(self):
        self.assertEqual(self.video('- Video:\nBlender, style blocky\n'), (None, [f'Video: "- Video:" {NOT_A_LINE}']))   # the route is on the line
        for word in ('Blender3', 'Higgsfield-only'):
            self.assertEqual(self.video(f'- Video: {word}, style blocky'), ({'backend': 'higgsfield', 'scenes': {}},
                             [f'Video: "{word}" is not a video route (Higgsfield or Blender); the film stays on Higgsfield']))
        self.assertEqual(self.video('- Video: Blender, style blocky\n- Video for S3: Blender3')[1],
                         ['Video for S3: "Blender3" is not a video route (Higgsfield or Blender); the line is ignored'])

    def test_bold_route_word(self):
        for md in ('**Video:** **Blender**, style blocky', '- **Video:** **Blender**, style blocky\n', '> **Video:** **blender**, style blocky.',
                   '- Video: **Blender**, style blocky', '- **Video: Blender**, style blocky'):
            self.assertEqual(self.video(md), ({'backend': 'blender', 'style': 'blocky', 'scenes': {}}, []), md)
        self.assertEqual(self.video('- **Video:** **Blender**, style blocky\n- **Video for S3:** **Higgsfield**\n'),
                         ({'backend': 'blender', 'style': 'blocky', 'scenes': {'S3': HIGGS}}, []))
        self.assertEqual(self.video('- **Video:** **Unreal**'), ({'backend': 'higgsfield', 'scenes': {}},
                         ['Video: "Unreal" is not a video route (Higgsfield or Blender); the film stays on Higgsfield']))

    def test_near_misses_are_warned(self):
        for line in ('- Video:', '- Video: "Blender", style blocky', '- **Video:** _Blender_', '- Video = 3D', '> Video: ***',
                     '- Video for S3.x: Higgsfield', '- Video for S3 Higgsfield', '- Video for the trailer: Blender',
                     '- Video for S\u0663: Blender, style k', '- Video \u2014 Blender, style blocky', '- Video\u2013Blender, style blocky',
                     '- **Video** - Blender, style blocky', '- Video - Blender'):
            self.assertEqual(self.video(f'# T\n  {line}  \r\n'), (None, [f'Video: "{line}" {NOT_A_LINE}']), line)
        v, w = self.video('- Video: Blender, style blocky\n- Video: ??\n- Video for S3: Higgsfield\n- Video for S3 - Blender\n')
        self.assertEqual(v, {'backend': 'blender', 'style': 'blocky', 'scenes': {'S3': HIGGS}})
        self.assertEqual(w, [f'Video: "- Video: ??" {NOT_A_LINE}', f'Video: "- Video for S3 - Blender" {NOT_A_LINE}'])
        for md in ('- **Video elements: 1920x1080, 5 s**', '- Video camera: static', '- Videos: two', 'Video games are out',
                   '- Video-first edit', '- Video -first'):
            self.assertEqual(self.video(md), (None, []), md)

    def test_ascii_only_as_the_app(self):
        self.assertEqual(self.video('- Video: Blender, \u017ftyle k'), ({'backend': 'blender', 'scenes': {}}, ['Video: Blender names no style; add ", style <id>"']))
        self.assertEqual(self.video('- VIDEO: Blender, style k\n- V\u0131deo: Higgsfield\n'), ({'backend': 'blender', 'style': 'k', 'scenes': {}}, []))

    def test_long_star_runs(self):
        for md in ('*' * 50000, '- Video:' + '*' * 50000, '- Video for S3:' + '*' * 50000 + 'x'):
            t = time.time()
            self.video(md)
            self.assertLess(time.time() - t, 1, md[:16])

    def test_bad_lines(self):
        self.assertEqual(self.video('- Video: Unreal'), ({'backend': 'higgsfield', 'scenes': {}},
                         ['Video: "Unreal" is not a video route (Higgsfield or Blender); the film stays on Higgsfield']))
        self.assertEqual(self.video('- Video: Blender, style Blocky Style!'), ({'backend': 'higgsfield', 'scenes': {}},
                         ['Video: style "Blocky Style!" is not a style id (lower case, digits and hyphens); the film stays on Higgsfield']))
        self.assertEqual(self.video('- Video: Blender'), ({'backend': 'blender', 'scenes': {}}, ['Video: Blender names no style; add ", style <id>"']))
        v, w = self.video('> **Video:** blender, style cute.\n- Video = Higgsfield\n- Video for S3: Unreal\n'
                          '- Video for S4: Higgsfield\n- Video for S4: Blender, style x\n')
        self.assertEqual(v, {'backend': 'blender', 'style': 'cute', 'scenes': {'S4': HIGGS}})
        self.assertEqual(w, ['Video: more than one line; the first one counts',
                             'Video for S3: "Unreal" is not a video route (Higgsfield or Blender); the line is ignored',
                             'Video for S4: more than one line; the first one counts'])
        v, w = self.video('- Video for S3: Unreal\n- Video for S3: Blender, style cute\n')   # the first line counts, bad or not
        self.assertEqual(v, {'backend': 'higgsfield', 'scenes': {}})
        self.assertEqual(w, ['Video for S3: "Unreal" is not a video route (Higgsfield or Blender); the line is ignored',
                             'Video for S3: more than one line; the first one counts'])


class Command(unittest.TestCase):
    def setUp(self):
        self.d = tmpdir('filmvideo-')

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_film_folder_and_brief_file(self):
        film = os.path.join(self.d, 'film'); os.makedirs(film)
        with open(os.path.join(film, 'README.md'), 'w') as fh: fh.write('# New film: start here\n- Video: Blender, style x\n')
        with open(os.path.join(film, 'story.md'), 'w') as fh: fh.write('# A story\n- Video: Blender, style blocky\n- Video for S3: Higgsfield\n')
        self.assertEqual(run(FILM_VIDEO, film)[:2], (0, 'blender, style blocky\n'))
        self.assertEqual(run(FILM_VIDEO, film, '--scene', 'S3.1')[:2], (0, 'higgsfield\n'))
        code, out, _ = run(FILM_VIDEO, os.path.join(film, 'story.md'), '--json', '--scene', 'S3')
        self.assertEqual((code, out.strip()), (0, '{"of": {"backend": "higgsfield"}, "video": {"backend": "blender", '
                                                  '"scenes": {"S3": {"backend": "higgsfield"}}, "style": "blocky"}, "warnings": []}'))

    def test_no_brief(self):
        film = os.path.join(self.d, 'empty'); os.makedirs(film)
        with open(os.path.join(film, 'brief.md'), 'w') as fh: fh.write('no heading\n- Video: Blender, style blocky\n')
        self.assertEqual(run(FILM_VIDEO, film)[0], 2)
        self.assertEqual(run(FILM_VIDEO, os.path.join(self.d, 'nowhere'))[0], 2)

    def test_warnings_go_to_stderr(self):
        p = os.path.join(self.d, 'brief.md')
        with open(p, 'w') as fh: fh.write('# T\n- Video: Unreal\n')
        code, out, err = run(FILM_VIDEO, p)
        self.assertEqual((code, out), (0, 'higgsfield\n'))
        self.assertIn('warning: brief.md: Video: "Unreal" is not a video route', err)


class NewFilm(unittest.TestCase):
    def setUp(self):
        self.d = tmpdir('newfilm-')

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def assert_golden(self, *more):
        film, code, out, err = new_film(tempfile.mkdtemp(dir=self.d), *more)
        self.assertEqual((code, err), (0, ''))
        self.assertEqual(out, read(os.path.join(GOLDEN, 'stdout.txt')).replace('{film}', os.path.relpath(film, STUDIO), 1))
        self.assertEqual(tree(film), read(os.path.join(GOLDEN, 'tree.txt')).split())
        gfilm = os.path.join(GOLDEN, 'film')
        for d, _, files in os.walk(gfilm):
            for n in files:
                rel = os.path.relpath(os.path.join(d, n), gfilm)
                with open(os.path.join(gfilm, rel), 'rb') as a, open(os.path.join(film, rel), 'rb') as b:
                    self.assertEqual(b.read(), a.read(), rel)

    def test_higgsfield_as_before(self):
        self.assert_golden()
        self.assert_golden('--video', 'higgsfield')

    def test_blender(self):
        film, code, out, err = new_film(self.d, '--video', 'blender', '--style', 'blocky')
        self.assertEqual((code, err), (0, ''))
        brief = read(os.path.join(film, 'brief.md'))
        self.assertIn('- Aspect ratio: 9:16\n- Video: Blender, style blocky\n- Budget:', brief)
        self.assertTrue(os.path.isdir(os.path.join(film, 'blender')))
        self.assertIn(', blender, brief.md,', out)
        self.assertIn('Blender: the film renders in Blender, style blocky', out)
        self.assertEqual(run(FILM_VIDEO, film)[:2], (0, 'blender, style blocky\n'))
        golden = read(os.path.join(GOLDEN, 'film', 'brief.md'))
        self.assertEqual(brief, golden.replace('- Aspect ratio: 9:16\n', '- Aspect ratio: 9:16\n- Video: Blender, style blocky\n')
                         .replace('credits (the setup default)\n', 'credits (the setup default)\n- fal budget: €10 (the setup default)\n', 1))

    def test_project(self):
        film, code, out, err = new_film(self.d, '--project', ' **Night\r\n- Video: Blender,\u2028 style\u200b k** ')
        self.assertEqual((code, err), (0, ''))
        brief = read(os.path.join(film, 'brief.md'))
        line = '- Project: Night - Video: Blender, style k\n'                  # a line break never makes a second line
        self.assertEqual(brief.replace(line, '', 1), read(os.path.join(GOLDEN, 'film', 'brief.md')))
        self.assertIn('- Aspect ratio: 9:16\n' + line + '- Budget:', brief)   # below the ratio: a name may hold "16:9"
        self.assertEqual(out, read(os.path.join(GOLDEN, 'stdout.txt')).replace('{film}', os.path.relpath(film, STUDIO), 1))
        self.assertEqual(run(FILM_VIDEO, film)[:2], (0, 'higgsfield\n'))
        out = new_film(self.d, '--project', 'Harbour Tales')[2]
        self.assertIn('note: brief.md is kept as it was; write "- Project: Harbour Tales" in it by hand', out)
        self.assertEqual(read(os.path.join(film, 'brief.md')), brief)

    def test_kept_brief_is_not_edited(self):
        film, code, _, _ = new_film(self.d)
        self.assertEqual(code, 0)
        before = read(os.path.join(film, 'brief.md'))
        film, code, out, _ = new_film(self.d, '--video', 'blender', '--style', 'blocky')
        self.assertEqual(code, 0, out)
        self.assertEqual(read(os.path.join(film, 'brief.md')), before)
        self.assertIn('note: brief.md is kept as it was (its route: higgsfield); write "- Video: Blender, style blocky" in it by hand', out)
        self.assertNotIn('the film renders in Blender', out)
        self.assertTrue(os.path.isdir(os.path.join(film, 'blender')))

    def test_kept_brief_on_another_style(self):
        film, code, _, _ = new_film(self.d, '--video', 'blender', '--style', 'cute')
        self.assertEqual(code, 0)
        film, code, out, _ = new_film(self.d, '--video', 'blender', '--style', 'blocky')
        self.assertEqual(code, 0, out)
        self.assertIn('note: brief.md is kept as it was (its route: blender, style cute); write "- Video: Blender, style blocky" in it by hand', out)
        self.assertNotIn('the film renders in Blender', out)
        film, code, out, _ = new_film(self.d, '--video', 'blender', '--style', 'cute')
        self.assertEqual(code, 0, out)
        self.assertNotIn('note: brief.md is kept', out)
        self.assertIn('the film renders in Blender, style cute', out)

    def test_refusals(self):
        for more in (('--style', 'blocky'), ('--video', 'blender'), ('--video', 'blender', '--style', 'Bad Id'),
                     ('--video', 'higgsfield', '--style', 'blocky'), ('--project', ' ** '), ('--project', 'None'), ('--project', '<name>'), ('--project', 'é' * 81)):
            film, code, out, err = new_film(self.d, *more)
            self.assertNotEqual(code, 0, more)
            self.assertEqual((out, len(err.strip().splitlines())), ('', 1), (more, err))
            self.assertFalse(os.path.exists(film), more)


if __name__ == '__main__':
    unittest.main()
