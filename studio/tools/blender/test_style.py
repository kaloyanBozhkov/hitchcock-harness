"""Offline tests of the Blender styles: style.py (the check, resolve, the library over the shipped styles, list, copy and
copy --replace), prompt.py, and new_film.py --video blender --style <id> freezing the style into the film.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_style.py [-v]
Each case works in a folder of its own under the studio's scratch.nosync/, HARNESS_LIBRARY pointed at a library in it
(no network, no spend); the folder is removed after."""
import json, os, shutil, subprocess, sys, tempfile, unittest
from unittest import mock
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
STUDIO = os.path.dirname(TOOLS)
sys.path.insert(0, HERE)
import style
SCRATCH = os.path.join(STUDIO, 'scratch.nosync')
STYLE = os.path.join(HERE, 'style.py')
PROMPT = os.path.join(HERE, 'prompt.py')
NEW_FILM = os.path.join(TOOLS, 'film', 'new_film.py')
TEMPLATE = os.path.join(STUDIO, 'templates', 'blender', 'style.json')
MINIMAL = {'id': 'clay', 'version': 1, 'name': 'Clay'}
BAKER = ('prompt: low-poly blocky voxel style, pixel-art textures, a grumpy baker in an apron, cube head, rectangular box '
         'limbs, T-pose, full body, plain background, game asset\n'
         'avoid: realistic, photoreal, smooth skin, rounded shapes, detailed fingers\n')


def read(path):
    with open(path, encoding='utf-8') as fh: return fh.read()


def shipped(name):
    with open(os.path.join(style.SHIPPED, name, 'style.json'), encoding='utf-8') as fh: return json.load(fh)


class Case(unittest.TestCase):
    """A scratch folder with a library of its own, set in this process and in the tools it runs."""
    def setUp(self):
        os.makedirs(SCRATCH, exist_ok=True)
        self.d = tempfile.mkdtemp(prefix='style-', dir=SCRATCH)
        self.lib = os.path.join(self.d, 'library')
        self.env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', HARNESS_LIBRARY=self.lib)
        self.was = {k: os.environ.get(k) for k in ('HARNESS_LIBRARY', 'HARNESS_DRIVE_ROOT')}
        os.environ['HARNESS_LIBRARY'] = self.lib
        os.environ.pop('HARNESS_DRIVE_ROOT', None)

    def tearDown(self):
        for k, v in self.was.items():
            if v is None: os.environ.pop(k, None)
            else: os.environ[k] = v
        shutil.rmtree(self.d, ignore_errors=True)

    def run_tool(self, *args):
        r = subprocess.run([sys.executable] + list(args), capture_output=True, text=True, env=self.env, cwd=STUDIO)
        return r.returncode, r.stdout, r.stderr

    def put(self, name, data, root=None):
        """A style file in the library (or another styles root): a dict as JSON, a string as written."""
        p = os.path.join(root or os.path.join(self.lib, 'styles'), name, 'style.json')
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'w', encoding='utf-8') as fh:
            fh.write(data if isinstance(data, str) else json.dumps(data))
        return p

    def film(self, video_line='- Video: Blender, style blocky\n', name='film'):
        f = os.path.join(self.d, name)
        os.makedirs(f)
        with open(os.path.join(f, 'brief.md'), 'w', encoding='utf-8') as fh:
            fh.write(f'# A film\n\n- Aspect ratio: 9:16\n{video_line}- Budget: 2000 credits\n')
        return f


class Check(Case):
    def test_whether_a_model_fits(self):
        """A model fits every version of its style whose proportions, rig and face are those it was made to; another is the
        owner's to decide, another style nobody's"""
        now = style.load('cute')
        look = json.loads(json.dumps(now)); look['version'] += 1; look['materials'].update(saturation=0.2); look['face']['min_hold_frames'] = 4
        self.assertIsNone(style.fit({'id': 'cute', 'version': now['version']}, look))
        self.assertIsNone(style.fit({'id': 'cute', 'version': 2}, look))
        self.assertEqual(style.fit({'id': 'cute', 'version': 1}, now), {'why': 'version', 'words': f'made in cute v1; the film is cute v{now["version"]} (other proportions)', 'parts': ['proportions']})
        look['rig']['default'] = 'rigid_parts'; look['face']['blink'] = False
        self.assertEqual(style.fit({'id': 'cute', 'version': 2}, look)['parts'], ['rig', 'face'])
        self.assertEqual(style.fit({'id': 'cute', 'version': 77}, now), {'why': 'version', 'words': f'made in cute v77; the film is cute v{now["version"]} (what changed cannot be told)', 'parts': []})
        self.assertEqual(style.fit({'id': 'blocky', 'version': 2}, now)['why'], 'style')
        for key, other in (('lipsync', 'open_close'), ('mouth', 'shape_keys')):
            changed = json.loads(json.dumps(now)); changed['version'] += 1; changed['face'][key] = other
            self.assertEqual(style.fit({'id': 'cute', 'version': 2}, changed)['parts'], ['face'], key)
        self.assertIsNone(style.fit({'id': 'blocky', 'version': 3}, style.load('blocky')))                 # other mouth shapes only: it has its own

    def test_the_mouths_width(self):
        """cute's own, and what a style that names none gets: a film frozen before the key was there, a style of one's own"""
        self.assertEqual(style.load('cute')['face']['mouth_width'], 0.29)
        self.assertEqual(style.resolve({'id': 'mine', 'version': 1, 'name': 'Mine'})['face']['mouth_width'], 0.22)

    def test_the_versions_before_are_kept(self):
        """styles/<id>/models.json has what models depend on for every version before this one; a new version that forgot it is
        named here: add the keys of the version before (git show <commit>:studio/styles/<id>/style.json, model_keys())"""
        for name in sorted(os.listdir(style.SHIPPED)):
            if not os.path.isdir(os.path.join(style.SHIPPED, name)): continue
            now = style.load(name); kept = json.loads(read(os.path.join(style.SHIPPED, name, style.MODELS)))
            self.assertLessEqual({str(v) for v in range(1, now['version'])}, set(kept), name)
            for v, keys in kept.items(): self.assertEqual(set(keys), set(style.model_keys(now)), (name, v))
            if str(now['version']) in kept: self.assertEqual(kept[str(now['version'])], style.model_keys(now), name)

    def test_shipped_and_template_pass(self):
        for ref, said in (('blocky', 'ok: blocky v4 (styles/blocky/style.json)\n'), ('cute', 'ok: cute v4 (styles/cute/style.json)\n'),
                          (TEMPLATE, 'ok: my-style v1 (templates/blender/style.json)\n')):
            self.assertEqual(self.run_tool(STYLE, 'check', ref), (0, said, ''))

    def test_broken_copy_names_each_problem(self):
        p = style._rel(self.put('blocky', {
            'id': 'cute', 'version': 1, 'flavour': 'x',
            'modelling': {'generator': 'Fal/Tripo', 'poly_budget': 100},
            'materials': {'outline': {'width': 2}, 'saturation': True, 'shader': 'glossy'},
            'lighting': {'key_power': '3'},
            'render': {'samples_draft': 64, 'samples_final': 32},
            'face': {'lipsync': 'visemes', 'mouth': 'texture', 'shapes': {'A': 'a', 'B': 'b', 'C': 'c', 'D': 'd', 'E': 'a',
                                                                         'F': 'b', 'G': 'c', 'H': 'd', 'X': 'a'}}}))
        code, out, _ = self.run_tool(STYLE, 'check', 'blocky')
        self.assertEqual(code, 1, out)
        lines = out.splitlines()
        self.assertTrue(all(l.startswith(p + ': ') for l in lines), out)
        keys = [l[len(p) + 2:].split(':')[0] for l in lines]
        for key in ('flavour', 'materials.outline.width', 'lighting.key_power', 'materials.saturation',
                    'modelling.poly_budget', 'materials.shader', 'name', 'id', 'render.samples_final', 'face.shapes',
                    'modelling.generator'):
            self.assertEqual(keys.count(key), 1, (key, out))
        self.assertIn(f'{p}: id: "cute" but the folder is "blocky"', lines)
        self.assertIn(f'{p}: lighting.key_power: a number from 0.1 to 10 (got "3")', lines)
        self.assertIn(f'{p}: materials.saturation: a number from 0 to 2 (got true)', lines)
        self.assertIn(f'{p}: face.shapes: visemes needs 9 different mouth images (got 4)', lines)
        self.assertIn(f'{p}: materials.outline.width: not a style key (outline has on, width_px, color, uneven, redraw, of_height, fold)', lines)
        self.assertEqual(len(style.problems({'version': 1, 'name': 'X'})), 1)
        self.assertEqual(style.problems({'id': 'Blocky', 'version': 1, 'name': 'X'}),
                         ['id: a style id (lower case, digits and hyphens) (got "Blocky")'])
        self.assertEqual(style.problems({'id': 'x', 'version': 1.0, 'name': 'X', 'rig': {'default': 'auto_weights'}}), [])

    def test_bad_json_line_and_column(self):
        p = style._rel(self.put('clay', '{\n  "id": "clay",\n  "version" 1\n}\n'))
        code, out, _ = self.run_tool(STYLE, 'check', 'clay')
        self.assertEqual((code, out), (1, f'{p}: not JSON: Expecting \':\' delimiter at line 3, column 13\n'))

    def test_minimal_style_resolves(self):
        p = self.put('clay', MINIMAL)
        self.assertEqual(self.run_tool(STYLE, 'check', 'clay')[0], 0)
        r = style.resolve(MINIMAL)
        self.assertEqual({k: r[k] for k in MINIMAL}, MINIMAL)
        self.assertEqual({k: v for k, v in r.items() if k not in MINIMAL}, {**style.DEFAULTS, 'face': {
            **style.DEFAULTS['face'], 'shapes': style.DEFAULT_SHAPES['open_close']}})
        self.assertEqual(list(r['face']), ['lipsync', 'mouth', 'shapes', 'mouth_width', 'min_hold_frames', 'blink', 'moods'])
        self.assertEqual(style.load(p), r)
        template = json.loads(read(TEMPLATE))
        self.assertEqual(style.resolve(template), {**r, 'id': 'my-style', 'name': 'My style'})
        self.assertNotIn('_about', style.resolve(template))

    def test_face_combinations(self):
        def face(**f):
            return [p for p in style.problems({**MINIMAL, 'face': f}) if p.startswith('face')]
        letters = lambda names: dict(zip(style.LETTERS, names))
        self.assertEqual(face(lipsync='open_close', shapes=letters(['a', 'b'] * 4 + ['a'])), [])
        self.assertEqual(face(lipsync='shapes', shapes=letters('abcabcabc')), [])
        self.assertEqual(face(lipsync='visemes', shapes=letters('abcdefghx')), [])
        self.assertEqual(face(lipsync='visemes', mouth='shape_keys'), [])
        self.assertEqual(face(mouth='bone'), [])
        self.assertEqual(face(lipsync='shapes', shapes=letters('ab' * 4 + 'a')), ['face.shapes: shapes needs 3 to 5 different mouth images (got 2)'])
        self.assertEqual(face(lipsync='open_close', shapes=letters('abcabcabc')), ['face.shapes: open_close needs 2 different mouth images (got 3)'])
        self.assertEqual(face(shapes={'A': 'a'}), ['face.shapes: needs exactly the letters A B C D E F G H X (missing B C D E F G H X)'])
        self.assertEqual(face(shapes={**letters('ababababa'), 'Z': 'a'}), ['face.shapes: needs exactly the letters A B C D E F G H X (not a cue: Z)'])
        self.assertEqual(face(shapes={**letters('ababababa'), 'A': 'Open'}), ['face.shapes.A: a mouth image name, lower case, letters, digits, _ and -, up to 24 characters (got "Open")'])
        self.assertEqual(face(mouth='shape_keys', shapes=letters('ababababa')), ['face.shapes: not with mouth shape_keys (the model\'s own keys map the cues, in model.json)'])
        self.assertEqual(face(mouth='bone', shapes=letters('ababababa')), ['face.shapes: not with mouth bone (a jaw bone opens and closes)'])
        self.assertEqual(face(mouth='bone', lipsync='visemes'), ['face.lipsync: mouth bone takes open_close only (got "visemes")'])
        self.assertEqual(style.resolve({**MINIMAL, 'face': {'lipsync': 'shapes'}})['face']['shapes'], style.DEFAULT_SHAPES['shapes'])
        self.assertNotIn('shapes', style.resolve({**MINIMAL, 'face': {'mouth': 'shape_keys'}})['face'])


class Library(Case):
    def test_library_wins_and_broken_listed(self):
        self.put('cute', {**shipped('cute'), 'version': 4})
        self.put('clay', MINIMAL)
        self.put('mud', {'id': 'mud', 'version': 1.0, 'name': 'Mud', 'flavour': 1, 'lighting': {'key_power': 99}, 'rig': 3})
        bad = style._rel(self.put('Bad Name', {'id': 'bad-name', 'version': 1, 'name': 'Bad'}))
        self.assertEqual(style.find('cute'), (os.path.join(self.lib, 'styles', 'cute', 'style.json'), 'library'))
        self.assertEqual(style.find('blocky')[1], 'shipped')
        self.assertIsNone(style.find('nope'))
        code, out, _ = self.run_tool(STYLE, 'list')
        self.assertEqual((code, out), (0, f'Bad Name  v1  Bad  library  BROKEN: 1 problem, run style.py check "{bad}"\n'
                                          'blocky  v4  Blocky  shipped\nclay  v1  Clay  library\n'
                                          'cute  v4  Cute  library (over the shipped one)\n'
                                          'mud  v1  Mud  library  BROKEN: 3 problems, run style.py check mud\n'))
        listed = json.loads(self.run_tool(STYLE, 'list', '--json')[1])
        self.assertEqual([(s['id'], s['version'], s['source'], s['shadows_shipped'], len(s['problems'])) for s in listed],
                         [('Bad Name', 1, 'library', False, 1), ('blocky', 4, 'shipped', False, 0), ('clay', 1, 'library', False, 0), ('cute', 4, 'library', True, 0), ('mud', 1, 'library', False, 3)])
        self.assertEqual(self.run_tool(STYLE, 'check', 'nope')[0], 2)
        self.assertEqual(self.run_tool(STYLE, 'check', bad), (1, f'{bad}: folder: "Bad Name" is not a style id (lower case, digits '
                                                                 'and hyphens); name it as the style\'s id\n', ''))
        self.assertEqual(style.ids(), ['blocky', 'clay', 'cute', 'mud'])
        with self.assertRaises(style.StyleError):
            style.load('mud')
        with self.assertRaises(style.NoStyle):
            style.load('nope')

    def test_library_root_from_env(self):
        self.assertEqual(style.library_dir(), os.path.join(self.lib, 'styles'))
        del os.environ['HARNESS_LIBRARY']
        os.environ['HARNESS_DRIVE_ROOT'] = os.path.join(self.d, 'drive')
        self.assertEqual(style.library_dir(), os.path.join(self.d, 'drive', 'library', 'styles'))
        self.put('clay', MINIMAL, os.path.join(self.d, 'drive', 'library', 'styles'))
        self.assertEqual(style.find('clay')[1], 'library')
        del os.environ['HARNESS_DRIVE_ROOT']
        self.assertEqual(style.library_dir(), os.path.join(STUDIO, 'assets', 'library', 'styles'))
        os.environ['HARNESS_LIBRARY'] = '~/lib'
        self.assertEqual(style.library_dir(), os.path.join(os.path.expanduser('~'), 'lib', 'styles'))


class Copy(Case):
    def test_copy_once_same_refused(self):
        film = self.film()
        target = os.path.join(film, 'blender', 'style.json')
        code, out, _ = self.run_tool(STYLE, 'copy', '--film', film)
        self.assertEqual((code, out), (0, 'blender/style.json written: blocky v4, frozen for this film\n'))
        self.assertEqual(read(target), json.dumps(style.resolve(shipped('blocky')), indent=2, ensure_ascii=False) + '\n')
        before = read(target)
        self.assertEqual(self.run_tool(STYLE, 'copy', 'blocky', '--film', film)[:2], (0, 'blender/style.json already holds blocky v4; left as it is\n'))
        self.put('blocky', {**shipped('blocky'), 'version': 5})
        code, _, err = self.run_tool(STYLE, 'copy', '--film', film)
        self.assertEqual(code, 1)
        self.assertEqual(err, 'refused: blender/style.json holds blocky v4, which differs from the preset blocky v5; a film\'s '
                              'style is frozen once picked (--replace changes it and keeps this one as blender/style-v1.json)\n')
        self.assertEqual(read(target), before)
        self.assertEqual(os.listdir(os.path.join(film, 'blender')), ['style.json'])

    def test_copy_refuses_not_blender_and_other_style(self):
        self.put('mud', {'id': 'mud', 'version': 1})
        for line, args, code, said in (
                ('', (), 1, 'refused: brief.md puts the film on higgsfield; a style is for a film whose brief says "- Video: Blender, style <id>"'),
                ('- Video: Blender\n', (), 1, 'refused: brief.md\'s Video line names no style; add ", style <id>" to it'),
                ('- Video: Blender, style blocky\n', ('cute',), 1, 'refused: brief.md says style blocky, not cute; --replace changes the film\'s style'),
                ('- Video: Blender, style mud\n', (), 1, 'refused: style mud: it has problems; run tools/blender/style.py check mud'),
                ('- Video: Blender, style clay\n', (), 2, 'style clay: no such style (the styles are: blocky, cute, mud)')):
            film = self.film(line, name=f'film-{code}-{len(line)}-{len(args)}')
            self.assertEqual(self.run_tool(STYLE, 'copy', *args, '--film', film), (code, '', said + '\n'), line)
            self.assertFalse(os.path.exists(os.path.join(film, 'blender')), line)
        self.assertEqual(self.run_tool(STYLE, 'copy', '--film', os.path.join(self.d, 'nowhere'))[0], 2)

    def test_copy_replace_keeps_the_one_before(self):
        film = self.film('> **Video:** Blender, style blocky.\n')
        blender = os.path.join(film, 'blender')
        self.assertEqual(self.run_tool(STYLE, 'copy', '--film', film)[0], 0)
        v1 = read(os.path.join(blender, 'style.json'))
        self.put('blocky', {**shipped('blocky'), 'version': 5})
        code, out, _ = self.run_tool(STYLE, 'copy', '--film', film, '--replace')
        self.assertEqual((code, out), (0, 'blender/style.json now holds blocky v5, frozen for this film; the one before (blocky v4) '
                                          'is kept as blender/style-v1.json; takes made before were made in blocky v4\n'))
        self.assertEqual(read(os.path.join(blender, 'style-v1.json')), v1)
        self.assertEqual(style.load(None, film)['version'], 5)
        brief = read(os.path.join(film, 'brief.md'))
        code, out, _ = self.run_tool(STYLE, 'copy', 'cute', '--film', film, '--replace')
        self.assertEqual((code, out), (0, 'blender/style.json now holds cute v4, frozen for this film; the one before (blocky v5) '
                                          'is kept as blender/style-v2.json; brief.md now says "- Video: Blender, style cute"; '
                                          'takes made before were made in blocky v5\n'))
        self.assertEqual(read(os.path.join(film, 'brief.md')), brief.replace('style blocky.', 'style cute.'))
        self.assertEqual(style.load(None, film), style.resolve(shipped('cute')))
        self.assertEqual(sorted(os.listdir(blender)), ['style-v1.json', 'style-v2.json', 'style.json'])
        self.assertEqual(self.run_tool(STYLE, 'copy', '--film', film, '--replace')[:2], (0, 'blender/style.json already holds cute v4; left as it is\n'))
        self.assertEqual(self.run_tool(STYLE, 'copy', 'cute', '--film', film)[0], 0)

    def test_copy_replace_keeps_a_bold_route_word(self):
        film = self.film('- **Video:** **Blender**, style blocky\n')
        self.assertEqual(self.run_tool(STYLE, 'copy', '--film', film)[0], 0)
        brief = read(os.path.join(film, 'brief.md'))
        code, out, _ = self.run_tool(STYLE, 'copy', 'cute', '--film', film, '--replace')
        self.assertEqual(code, 0, out)
        self.assertIn('brief.md now says "- Video: Blender, style cute"', out)
        self.assertEqual(read(os.path.join(film, 'brief.md')), brief.replace('**Blender**, style blocky', '**Blender**, style cute'))
        self.assertEqual(style.load(None, film), style.resolve(shipped('cute')))

    def test_copy_replace_keeps_crlf_and_names_scene_lines(self):
        film = self.film()
        brief = os.path.join(film, 'brief.md')
        raw = '# A film\r\n\r\n- Video: Blender, style blocky\r\n- Video for S3: Blender, style blocky\r\n- Video for S4: Blender\r\nCaf\u00e9.\r\n'
        with open(brief, 'w', encoding='utf-8', newline='') as fh: fh.write(raw)
        os.chmod(brief, 0o640)
        self.assertEqual(self.run_tool(STYLE, 'copy', '--film', film)[0], 0)
        code, out, _ = self.run_tool(STYLE, 'copy', 'cute', '--film', film, '--replace')
        self.assertEqual(code, 0, out)
        self.assertIn('; brief.md now says "- Video: Blender, style cute"; its "Video for S3" line still names style blocky; '
                      'change it by hand; takes made before', out)
        self.assertNotIn('S4', out)
        with open(brief, 'rb') as fh:
            self.assertEqual(fh.read(), raw.replace('- Video: Blender, style blocky\r', '- Video: Blender, style cute\r', 1).encode())
        self.assertEqual(os.stat(brief).st_mode & 0o777, 0o640)
        self.assertEqual(sorted(os.listdir(film)), ['blender', 'brief.md'])
        self.assertEqual(sorted(os.listdir(os.path.join(film, 'blender'))), ['style-v1.json', 'style.json'])

    def test_copy_replace_refuses_a_brief_not_utf8(self):
        film = self.film()
        brief = os.path.join(film, 'brief.md')
        raw = b'# A film\n\n- Video: Blender, style blocky\nCaf\xe9 (Latin-1)\n'
        with open(brief, 'wb') as fh: fh.write(raw)
        code, _, err = self.run_tool(STYLE, 'copy', 'cute', '--film', film, '--replace')
        self.assertEqual((code, err), (1, 'refused: brief.md cannot be changed by this tool (it is not UTF-8 or cannot be read); '
                                          'change its Video line to "- Video: Blender, style cute", then run this again\n'))
        with open(brief, 'rb') as fh:
            self.assertEqual(fh.read(), raw)
        self.assertFalse(os.path.exists(os.path.join(film, 'blender')))

    def test_copy_replace_with_no_copy_yet_and_a_brief_it_cannot_write(self):
        film = self.film()
        code, out, _ = self.run_tool(STYLE, 'copy', 'cute', '--film', film, '--replace')
        self.assertEqual((code, out), (0, 'blender/style.json now holds cute v4, frozen for this film; brief.md now says '
                                          '"- Video: Blender, style cute"\n'))
        self.assertEqual(os.listdir(os.path.join(film, 'blender')), ['style.json'])
        before = read(os.path.join(film, 'blender', 'style.json'))
        with mock.patch.object(style.os, 'access', return_value=False):        # a brief this tool may not write
            said = style.copy(film, 'blocky', replace=True)
        self.assertEqual(said, ('refused', 'refused: brief.md cannot be changed by this tool (it is read-only); '
                                          'change its Video line to "- Video: Blender, style blocky", then run this again'))
        self.assertEqual(read(os.path.join(film, 'blender', 'style.json')), before)
        self.assertEqual(os.listdir(os.path.join(film, 'blender')), ['style.json'])


class Prompt(Case):
    def test_prompt_blocky_exact(self):
        self.assertEqual(self.run_tool(PROMPT, 'blocky', 'a grumpy baker in an apron'), (0, BAKER, ''))
        self.assertEqual(self.run_tool(PROMPT, 'blocky', ' , a grumpy baker in an apron. ')[1], BAKER)
        self.assertEqual(self.run_tool(PROMPT, 'blocky', ' . ')[0], 1)
        self.assertEqual(self.run_tool(PROMPT, 'clay', 'a baker')[0], 2)

    def test_prompt_prop_and_json(self):
        self.put('clay', MINIMAL)
        self.assertEqual(self.run_tool(PROMPT, 'blocky', 'a rolling pin', '--kind', 'prop')[1].splitlines()[0],
                         'prompt: low-poly blocky voxel style, pixel-art textures, a rolling pin, single object, plain background, game asset')
        self.assertEqual(self.run_tool(PROMPT, 'clay', 'a baker'), (0, 'prompt: a baker, T-pose, full body, plain background\n', ''))
        self.assertEqual(self.run_tool(PROMPT, 'blocky', 'a brown dog', '--kind', 'creature')[1].splitlines()[0],
                         'prompt: low-poly blocky voxel style, pixel-art textures, a brown dog, four-legged, standing on all '
                         'fours, side on, legs apart, full body, plain background')   # the style's person words left out
        got = json.loads(self.run_tool(PROMPT, 'cute', 'a cat', '--json')[1])
        self.assertEqual(got, {'style': 'cute', 'version': 4, 'kind': 'character', 'generator': None,
                               'prompt': 'cute stylised 3D cartoon style, smooth soft shapes, soft pastel colours, a cat, child-like '
                                         'proportions about 3 heads tall, slightly large head on a distinct neck, shoulders, chest, waist and '
                                         'hips, two long separate legs, fitted clothes, simple face with a closed mouth, T-pose, full body, '
                                         'plain background, game asset',
                               'avoid': 'realistic, photoreal, horror, sharp edges, detailed teeth, open mouth, apron, skirt, dress, robe, '
                                        'long coat, cape, tiny legs, short legs, egg-shaped body, round belly, ball-shaped body, head merged '
                                        'with body, chibi'})

    def test_prompt_backdrop_is_a_priced_quotes_input(self):
        got = json.loads(self.run_tool(PROMPT, 'cute', 'a small bakery in the morning.', '--kind', 'backdrop', '--json')[1])
        self.assertTrue(got['prompt'].startswith('cute stylised 3D cartoon style, smooth soft shapes, soft pastel colours, a small bakery in the '
                                                 'morning, an empty place with nobody in it, '), got['prompt'])
        for words in ('upright 9:16', 'no people', 'no text'):
            self.assertIn(words, got['prompt'])
        self.assertNotIn('T-pose', got['prompt'])                                    # the style's person words left out
        self.assertEqual(got['input']['prompt'], got['prompt'])
        with open(os.path.join(STUDIO, 'tools', 'fal', 'endpoints.json'), encoding='utf-8') as fh:
            sizes = [a['priced_as']['image_size'] for a in json.load(fh)['endpoints']['fal-ai/flux-2']['price']['also']]
        self.assertIn(got['input']['image_size'], sizes)                             # else its quote has no price without a key
        self.assertNotIn('avoid:', self.run_tool(PROMPT, 'cute', 'a bakery', '--kind', 'backdrop')[1])

    def test_prompt_film_frozen(self):
        film = self.film()
        self.assertEqual(self.run_tool(STYLE, 'copy', '--film', film)[0], 0)
        self.put('blocky', {**shipped('blocky'), 'version': 2, 'modelling': {'prompt_prefix': 'clay'}})
        self.assertEqual(self.run_tool(PROMPT, 'blocky', 'a baker')[1].splitlines()[0], 'prompt: clay, a baker, T-pose, full body, plain background')
        self.assertEqual(self.run_tool(PROMPT, '--film', film, 'a grumpy baker in an apron'), (0, BAKER, ''))
        self.assertEqual(self.run_tool(PROMPT, 'blocky', 'a grumpy baker in an apron', '--film', film)[1], BAKER)
        self.assertEqual(self.run_tool(PROMPT, 'cute', 'a baker', '--film', film)[0], 1)
        self.assertEqual(self.run_tool(PROMPT, '--film', self.film(name='bare'), 'a baker')[0], 2)


class NewFilm(Case):
    def new_film(self, *more):
        film = os.path.join(self.d, 'the-style-film')
        return (film,) + self.run_tool(NEW_FILM, film, '--title', 'The Style Film', '--code', 'STY', '--date', '2026-12-21', *more)

    def test_new_film_copies_style(self):
        film, code, out, err = self.new_film('--video', 'blender', '--style', 'blocky')
        self.assertEqual((code, err), (0, ''))
        self.assertEqual(style.load(None, film), style.resolve(shipped('blocky')))
        self.assertIn(', generations/upload-registry.json, blender/style.json\n', out)
        self.assertTrue(out.endswith('  Blender: the film renders in Blender, style blocky; blender/style.json holds blocky v4, frozen for this film.\n'), out)
        film, code, out, err = self.new_film('--video', 'blender', '--style', 'blocky')
        self.assertEqual((code, err), (0, ''))
        self.assertIn('blender/style.json', out.split('kept as they were: ')[1])
        self.put('blocky', {**shipped('blocky'), 'version': 5})
        film, code, out, _ = self.new_film('--video', 'blender', '--style', 'blocky')
        self.assertEqual(code, 0)
        self.assertIn('note: refused: blender/style.json holds blocky v4, which differs from the preset blocky v5', out)
        self.assertNotIn('Blender: the film renders', out)
        film, code, out, _ = self.new_film('--video', 'blender', '--style', 'cute')
        self.assertIn(f'note: or change the film\'s style with tools/blender/style.py copy cute --film {os.path.relpath(film, STUDIO)} --replace', out)
        self.assertEqual(style.load(None, film)['version'], 4)

    def test_new_film_unknown_style_refused(self):
        self.put('mud', {'id': 'mud', 'version': 1})
        for name, said in (('clay', '--style clay: no such style (the styles are: blocky, cute, mud)\n'),
                           ('mud', '--style mud: it has problems; run tools/blender/style.py check mud\n')):
            film, code, out, err = self.new_film('--video', 'blender', '--style', name)
            self.assertEqual((code, out, err), (1, '', said))
            self.assertFalse(os.path.exists(film))


if __name__ == '__main__':
    unittest.main()
