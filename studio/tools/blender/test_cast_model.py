"""Offline tests of casting a library character into a film (cast_model.py, model.py cast; #39): what is copied and
renamed, the pin, the picture, the height, the voice and its recordings; every refusal, with the film as it was; the owner's
yes for a character that has a model and for another height; a failure, a stop or a kill at each step of moving in, taken
back; one cast at a time; the library only read. Blender is stood in for (renamer); the names in a real .blend, for every
rig path, were checked with Blender by hand (README, Casting).
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_cast_model.py [-v]
Each case works in a tiny film and library of its own under the studio's scratch.nosync/; the folder is removed after."""
import contextlib, io, json, os, shutil, signal, subprocess, sys, tempfile, time, unittest
from unittest import mock
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import cast_model as C
import model
from test_model import MODEL, SCRATCH, STUDIO, record, tree

NAMES = {'C01-model': 'C03-model', 'C01-mouth': 'C03-mouth', 'C01-mouth.001': 'C03-mouth.001', 'C01-rig': 'C03-rig', 'C01-hop': 'C03-hop'}
UNDONE = 'The cast of Bruno (C03) was cut off, so it was undone. Cast the character again.'
FINISHED = 'The cast of Bruno (C03) was cut off at its very end. Everything was there, so it is finished now.'
OWN = {'kind': 'own', 'armature': 'C01-rig', 'root': 'Root', 'feet': ['Paw'], 'clips': {'idle': {'action': 'C01-hop', 'loop': True}, 'sit': {'action': 'Sit', 'loop': False}}}


def stand_in(blend, to, cid):
    """The names, without Blender: the file with its CID, and what cast_model.rename() would answer"""
    with open(blend) as a, open(to, 'x') as b:
        b.write(a.read().replace('C01-', cid + '-'))
    return {k: v.replace('C03-', cid + '-') for k, v in NAMES.items()}


class Case(unittest.TestCase):
    ID = 'grumpy-baker'

    def setUp(self):
        os.makedirs(SCRATCH, exist_ok=True)
        self.d = tempfile.mkdtemp(prefix='cast-', dir=SCRATCH)
        self.film, self.lib = os.path.join(self.d, 'film'), os.path.join(self.d, 'library')
        self.env = mock.patch.dict(os.environ, {'HARNESS_LIBRARY': self.lib})
        self.env.start()
        self.write(os.path.join(self.film, 'brief.md'), '# The film\n\n- Video: Blender, style cute\n')
        model.styles.copy(self.film, 'cute')
        self.put(self.ID, 'Grumpy baker')

    def tearDown(self):
        self.env.stop()
        shutil.rmtree(self.d, ignore_errors=True)

    def write(self, path, data):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as fh:
            fh.write(data if isinstance(data, str) else json.dumps(data))
        return path

    def json(self, *path):
        with open(os.path.join(self.film, *path), encoding='utf-8') as fh:
            return json.load(fh)

    def put(self, id_, name, v=1, approve=True, type_='character', tags=(), **over):
        """A library model with v1 to v<v> handed in, the last one approved"""
        folder = os.path.join(self.lib, 'models', id_)
        now, rounds = model.now(), []
        self.write(os.path.join(folder, 'source', 'baker.glb'), 'glb')
        for k in range(1, v + 1):
            d = os.path.join(folder, f'v{k}')
            self.write(os.path.join(d, f'{id_}-model-v{k}.blend'), f'blend v{k} C01-model C01-mouth C01-rig')
            self.write(os.path.join(d, 'model.json'), record(**{'id': id_, 'name': name, 'version': k, 'height': 1.0, 'style': {'id': 'cute', 'version': 2},
                                                               'provenance': {'kind': 'user', 'file': 'baker.glb'}, 'notes': 'from source/C01-model.glb', **over}))
            self.write(os.path.join(d, 'turntable.png'), f'turntable {k}')
            self.write(os.path.join(d, 'face', 'x.png'), 'x')
            self.write(os.path.join(d, 'review', 'front.png'), 'front')
            self.write(os.path.join(d, 'review', 'index.json'), {'made_from': {}})
            self.write(os.path.join(d, 'preview', 'C01-preview-v1.blend'), 'preview')
            self.write(os.path.join(d, 'check', 'bench.json'), {'bench_version': 1})
            self.write(os.path.join(d, 'check', 'import.json'), {'cid': 'C01', 'version': 9, 'source': {'name': 'C01-model-old.glb'}, 'rig': {'armature': 'C01-rig', 'bones': {'Root': 1, 'Paw': 1}, 'actions': {'C01-hop': {'slot': 'OBRoot'}, 'Sit': {}}}})
            self.write(os.path.join(d, 'check', 'face.json'), {'cid': 'C01', 'version': 9, 'card': 'C01-mouth.001', 'note': 'worst BAKER.model.C01-mouth at frame 3, C01-mouths, xC01-mouth'})
            self.write(os.path.join(d, 'check', 'extents.json'), {'version': 1, 'bones': {}})
            rounds.append({'n': k, 'at': now, 'by': 'owner', 'asked': 'a baker', 'v': k, 'handed': now, 'sums': model._files(d)[0], 'no_sheet': 'a test'})
        self.write(os.path.join(folder, 'meta.json'), {'id': id_, 'kind': 'model', 'name': name, 'type': type_, 'style': over.get('style', {}).get('id', 'cute'), 'made': '2026-12-25',
                                                      'rounds': rounds, 'approvals': [{'v': v, 'at': now, 'by': 'owner'}] if approve else [], 'tags': list(tags)})
        return folder

    def cast(self, cid='C03', ref=None, **more):
        return C.cast(self.film, cid, ref or f'library:{self.ID}@v1', **{'renamer': stand_in, **more})

    def refused(self, words, *args, **more):
        """Refused with these words, and not a byte of the film or the library changed"""
        before = tree(self.d)
        with self.assertRaisesRegex(model.ModelError, words) as e:
            self.cast(*args, **more)
        self.assertEqual(tree(self.d), before)
        return e.exception

    def voice(self, cid='C03', was='', row=None):
        """The folder the app makes with giveVoice"""
        d = tempfile.mkdtemp(prefix='voice-', dir=self.d)
        file = f'voices/options/{cid}-grumpy-baker-library-v.mp3'
        row = row or {'name': 'Grumpy baker', 'voice_id': 'fal:e#Roger', 'voice_type': 'fal', 'preview': file, 'fal': {'endpoint': 'e', 'voice': 'Roger', 'settings': {'stability': 0.5}}}
        self.write(os.path.join(d, 'voices', 'was.json'), was)
        self.write(os.path.join(d, 'voices', 'cast.json'), json.dumps({**json.loads(was or '{}'), cid: row}))
        self.write(os.path.join(d, file), 'a recording')
        return d


class TestCast(Case):
    def test_the_copy(self):
        library = tree(self.lib)
        got = self.cast()
        self.assertEqual({k: got[k] for k in ('cid', 'name', 'folder', 'version', 'tags', 'height', 'from', 'picture')},
                         {'cid': 'C03', 'name': 'Grumpy baker', 'folder': 'cast/C03-grumpy-baker', 'version': 1, 'tags': ['GRUMPY_BAKER'], 'height': 1.0, 'from': 'library:grumpy-baker@v1', 'picture': 'cast/C03-grumpy-baker/pick-model.png'})
        v1 = os.path.join(self.film, 'cast', 'C03-grumpy-baker', 'model', 'v1')
        files = {k for k, (_, data) in tree(v1).items() if data}
        self.assertEqual(files, {'C03-model-v1.blend', 'model.json', 'turntable.png', 'front.png', 'face/x.png', 'check/import.json', 'check/face.json', 'check/extents.json', 'check/library.json'})
        with open(os.path.join(v1, 'C03-model-v1.blend')) as fh:
            self.assertEqual(fh.read(), 'blend v1 C03-model C03-mouth C03-rig')
        rec, was = self.json(v1, 'model.json'), self.json(self.lib, 'models', self.ID, 'v1', 'model.json')
        self.assertEqual(rec, dict(was, id='C03', version=1))
        self.assertEqual(self.json('blender', 'cast.json'), {'cast': {'GRUMPY_BAKER': {'cid': 'C03', 'version': 1, 'from': 'library:grumpy-baker@v1'}}})
        self.assertEqual(self.json('previz', 'film.json'), {'cast': {'GRUMPY_BAKER': {'name': 'Grumpy baker', 'height': 1.0}}})
        self.assertEqual([p for _, probs in model.film_problems(self.film) for p in probs], [])
        self.assertEqual(tree(self.lib), library)
        self.assertEqual(model.library_problems(os.path.join(self.lib, 'models', self.ID))[2], [])
        self.assertEqual(C.left_over(self.film), [])

    def test_names_in_the_records(self):
        self.put('hopper', 'Hopper', rig=OWN, height=0.6)
        self.cast('C03', 'library:hopper@v1')
        at = ('cast', 'C03-hopper', 'model', 'v1')
        rig = self.json(*at, 'model.json')['rig']
        self.assertEqual((rig['armature'], rig['clips']['idle']['action'], rig['clips']['sit']['action'], rig['root']), ('C03-rig', 'C03-hop', 'Sit', 'Root'))
        kept = self.json(*at, 'check', 'import.json')
        self.assertEqual((kept['cid'], kept['version'], kept['rig']['armature'], sorted(kept['rig']['actions']), kept['source']['name']), ('C03', 1, 'C03-rig', ['C03-hop', 'Sit'], 'C01-model-old.glb'))
        face = self.json(*at, 'check', 'face.json')
        self.assertEqual((face['card'], face['note']), ('C03-mouth.001', 'worst BAKER.model.C03-mouth at frame 3, C01-mouths, xC01-mouth'))
        self.assertEqual(self.json(*at, 'check', 'extents.json'), {'version': 1, 'bones': {}})
        self.assertEqual(self.json(*at, 'model.json')['notes'], 'from source/C01-model.glb')      # a file's name is no name in Blender

    def test_c01_needs_no_blender(self):
        self.cast('C01', renamer=mock.Mock(side_effect=AssertionError))
        with open(os.path.join(self.film, 'cast', 'C01-grumpy-baker', 'model', 'v1', 'C01-model-v1.blend')) as a, open(os.path.join(self.lib, 'models', self.ID, 'v1', f'{self.ID}-model-v1.blend')) as b:
            self.assertEqual(a.read(), b.read())

    def test_someone_in_the_film(self):
        """Their folder and name are the film's; the tag is the one that has their name; what else the plan says stays"""
        os.makedirs(os.path.join(self.film, 'cast', 'C02-bruno'))
        plan = {'fps': 24, 'cast': {'rex': {'height': 0.5}, 'Baker_Man': {'height': 1.004, 'name': 'Bruno', 'note': 'x'}}, 'locations': {'L01': {'name': 'Bakery'}}}
        self.write(os.path.join(self.film, 'previz', 'film.json'), json.dumps(plan))
        got = self.cast('C02')
        self.assertEqual((got['name'], got['folder'], got['tags']), ('Bruno', 'cast/C02-bruno', ['BAKER_MAN']))
        plan['cast']['Baker_Man']['height'] = 1.0
        self.assertEqual(self.json('previz', 'film.json'), plan)
        self.assertEqual(self.cast('C04', name='Bruno')['tags'], ['BRUNO'])                 # his tag is taken, by another
        self.assertEqual(self.cast('C05', name='Мой пекарь')['folder'], 'cast/C05-moy-pekar')

    def test_whose_tag_it_is(self):
        """A name without Latin letters is nobody else's, and a nameless entry is only the one's whose tag it is"""
        P = lambda **e: {t: ({'name': n} if n else {}) for t, n in e.items()}
        for plan, name, want in ((P(BRUNO='', DOG=''), '面包师', 'MODEL'), (P(BRUNO='', DOG=''), 'Bruno', 'BRUNO'), (P(MODEL='面包师', MODEL_2='歌手'), '歌手', 'MODEL_2'),
                                 (P(MODEL='面包师'), '歌手', 'MODEL_2'), (P(MODEL=''), '歌手', 'MODEL_2'), (P(MODEL=''), 'Model', 'MODEL'), (P(BRUNO='Bruno the cook'), 'Bruno', 'BRUNO_2'),
                                 (P(A='', B='🐶'), '🐶', 'B'), (P(A='🐱'), '🐶', 'MODEL'), (P(BAKER='Пекар'), 'Pekar', 'BAKER')):
            with self.subTest(plan=plan, name=name):
                self.assertEqual(C._tags(plan, {}, 'C02', name), [want])
        self.write(os.path.join(self.film, 'previz', 'film.json'), {'cast': {'BRUNO': {'height': 1.7}, 'DOG': {'height': 0.6}}})
        self.cast('C02', name='面包师')
        self.assertEqual(self.json('previz', 'film.json')['cast'], {'BRUNO': {'height': 1.7}, 'DOG': {'height': 0.6}, 'MODEL': {'name': '面包师', 'height': 1.0}})
        self.assertEqual(list(self.json('blender', 'cast.json')['cast']), ['MODEL'])

    def test_a_tag_that_is_none(self):
        self.write(os.path.join(self.film, 'previz', 'film.json'), {'cast': {'Baker-man': {'name': 'Bruno', 'height': 1.0}}})
        self.refused('the film\'s plan calls Bruno "BAKER-MAN", and such a name may hold only capitals.*Ask Alma to rename it', name='Bruno')

    def test_the_voice(self):
        was = json.dumps({'C09': {'name': 'Rex'}}, indent=1) + '\n'
        self.write(os.path.join(self.film, 'voices', 'cast.json'), was)
        self.assertTrue(self.cast(voice=self.voice(was=was))['voice'])
        cast = self.json('voices', 'cast.json')
        self.assertEqual((cast['C09'], cast['C03']['fal']['settings']), ({'name': 'Rex'}, {'stability': 0.5}))
        self.assertTrue(os.path.isfile(os.path.join(self.film, cast['C03']['preview'])))

    def test_two_characters_in_one_film(self):
        """The second changes nothing of the first: not a file, not a pin, a height or a voice"""
        self.put('singer', 'Singer', height=1.4)
        self.cast('C01', voice=self.voice('C01'))
        first = tree(self.film)
        with open(os.path.join(self.film, 'voices', 'cast.json')) as fh:
            voices = fh.read()
        self.cast('C02', 'library:singer@v1', voice=self.voice('C02', was=voices, row={'voice_id': 'fal:e#Aria', 'preview': 'voices/options/C02-grumpy-baker-library-v.mp3', 'fal': {'voice': 'Aria'}}))
        now, shared = tree(self.film), {C.FILM_JSON, C.CAST_JSON, C.VOICES_JSON}
        self.assertEqual({k: v for k, v in now.items() if k in first and k not in shared}, {k: v for k, v in first.items() if k not in shared})
        for name, keys in ((C.FILM_JSON, 'cast'), (C.CAST_JSON, 'cast'), (C.VOICES_JSON, None)):
            was, is_ = (json.loads(t[name][1]) for t in (first, now))
            was, is_ = (was[keys], is_[keys]) if keys else (was, is_)
            self.assertEqual((len(is_), {k: v for k, v in is_.items() if k in was}), (2, was))

    def test_the_voice_refused(self):
        self.write(os.path.join(self.film, 'voices', 'cast.json'), '{"C09": {}}')
        self.refused('voices changed', voice=self.voice())
        d = self.voice(was='{"C09": {}}')
        os.remove(os.path.join(d, 'voices', 'options', 'C03-grumpy-baker-library-v.mp3'))
        self.refused('is not there', voice=d)
        self.write(os.path.join(self.film, 'voices', 'options', 'C03-grumpy-baker-library-v.mp3'), 'another')
        self.refused('another recording', voice=self.voice(was='{"C09": {}}'))
        self.refused('cannot be read', voice=self.voice(was='{"C09": {}}', row={'preview': '../../x.mp3'}))
        self.refused('is not there', voice=self.voice(was='{"C09": {}}', row={'preview': '../secret.mp3', 'fal': {'voice': 'Roger'}}))

    def test_refused(self):
        self.refused('not a character id', 'baker')
        self.refused('is not library:', ref='grumpy-baker')
        self.refused('no such model', ref='library:nobody@v1')
        self.refused('v2 is not the approved version', ref='library:grumpy-baker@v2')
        self.put('new', 'New', approve=False)
        self.refused('no version of new is approved', ref='library:new@v1')
        self.put('two', 'Two', v=2)
        self.refused('v1 is not the approved version of two, v2 is', ref='library:two@v1')
        self.put('gone', 'Gone', tags=['discarded'])
        self.refused('discarded', ref='library:gone@v1')
        self.put('chair', 'Chair', type_='prop', kind='prop')
        self.refused('a prop', ref='library:chair@v1')
        self.refused('its files are others', files='sha256:x')
        files = C.handed_in_as(C._round(self.json(self.lib, 'models', self.ID, 'meta.json'), 1)['sums'])
        self.cast(files=files)

    def test_files_changed_since(self):
        path = os.path.join(self.lib, 'models', self.ID, 'v1')
        for name in ('model.json', 'grumpy-baker-model-v1.blend', 'more.txt'):
            with self.subTest(name):
                was = C._text(os.path.join(path, name))
                self.write(os.path.join(path, name), (was or '') + ' ')
                self.refused('does not pass its check')
                self.write(os.path.join(path, name), was) if was is not None else os.remove(os.path.join(path, name))
        os.symlink(os.path.join(path, 'model.json'), os.path.join(path, 'link'))
        self.refused('does not pass its check')

    def test_the_library_changes_while_blender_works(self):
        meta = os.path.join(self.lib, 'models', self.ID, 'meta.json')
        def meanwhile(*args):
            data = json.loads(C._text(meta))
            self.write(meta, dict(data, tags=['discarded']))
            return stand_in(*args)
        film = tree(self.film)
        with self.assertRaisesRegex(model.ModelError, 'discarded'):
            self.cast(renamer=meanwhile)
        self.assertEqual(tree(self.film), film)

    def test_the_style(self):
        self.put('blocky', 'Blocky', style={'id': 'blocky', 'version': 2})
        self.refused('made in blocky v2; the film is cute', ref='library:blocky@v1')
        self.put('older', 'Older', style={'id': 'cute', 'version': 1})
        e = self.refused(r'made in cute v1; the film is cute v\d \(other proportions\); --made-in 1', ref='library:older@v1')
        self.assertEqual((e.asks['ask'], e.asks['was'], e.asks['parts']), ('style', 1, ['proportions']))
        self.refused('--made-in 1', ref='library:older@v1', made_in=2)
        os.remove(os.path.join(self.film, 'blender', 'style.json'))              # not frozen yet: the brief's, as it is now
        self.refused('made in cute v1', ref='library:older@v1')
        self.cast('C07', 'library:older@v1', made_in=1)
        self.cast()
        for brief, words in (('- Video: Blender', 'names no style yet'), ('- Video: Higgsfield', 'not made in Blender'), ('', 'not made in Blender')):
            self.write(os.path.join(self.film, 'brief.md'), f'# The film\n\n{brief}\n')
            self.refused(words, 'C04')

    def test_a_new_look_asks_nothing(self):
        """A later version of the style that changes no model (R2's v3: the look only) takes a model made before; the check too"""
        path = os.path.join(self.film, 'blender', 'style.json')
        style = self.json(path)
        style['version'] += 1
        style['materials']['saturation'] = 0.5
        style['render']['samples_final'] = 16
        self.write(path, style)
        self.cast()
        self.assertEqual([p for _, probs in model.film_problems(self.film) for p in probs], [])
        style['face']['blink'] = False
        self.write(path, style)
        self.refused(r'\(other face\); --made-in 2', 'C04')
        with contextlib.redirect_stdout(io.StringIO()) as out:                       # cast before the face changed: said, no problem
            self.assertEqual(model._check_film(self.film), 0)
        self.assertIn('other face); it was cast from the library so', out.getvalue())
        os.remove(os.path.join(self.film, 'cast', 'C03-grumpy-baker', 'model', 'v1', 'check', 'library.json'))
        with contextlib.redirect_stdout(io.StringIO()):                              # a pin's own words are no cast
            self.assertEqual(model._check_film(self.film), 1)

    def test_twice(self):
        self.cast()
        self.refused(r'Grumpy baker v1 is Grumpy Baker \(C03\) in this film already')
        self.refused('already', over=1)
        self.assertEqual(self.cast('C04', name='His twin')['tags'], ['HIS_TWIN'])

    def test_over_another(self):
        self.cast()
        self.put('two', 'Two', v=2, height=1.2)
        v1 = tree(os.path.join(self.film, 'cast', 'C03-grumpy-baker', 'model', 'v1'))
        self.refused(r'has a model already, v1 from library:grumpy-baker@v1; --over 1', ref='library:two@v2')
        self.refused('--over 1', ref='library:two@v2', over=2)
        e = self.refused('at 1 m and the character is 1.2 m tall', ref='library:two@v2', over=1)
        self.assertEqual(e.asks, {'ask': 'height', 'was': 1.0, 'is': 1.2})
        self.refused('--height-was 1 ', ref='library:two@v2', over=1, height_was=1.5)
        got = self.cast(ref='library:two@v2', over=1, height_was=1.0)
        self.assertEqual((got['version'], got['over'], got['tags'], got['picture']), (2, 1, ['GRUMPY_BAKER'], 'cast/C03-grumpy-baker/pick-model-v2.png'))
        self.assertEqual(tree(os.path.join(self.film, 'cast', 'C03-grumpy-baker', 'model', 'v1')), v1)
        self.assertEqual(self.json('blender', 'cast.json')['cast']['GRUMPY_BAKER'], {'cid': 'C03', 'version': 2, 'from': 'library:two@v2'})
        self.assertEqual(self.json('previz', 'film.json')['cast']['GRUMPY_BAKER']['height'], 1.2)
        self.refused('has no model that v7 could be', 'C08', over=7)

    def test_a_source_of_the_same_name(self):
        self.cast()
        folder = self.put('two', 'Two')
        self.write(os.path.join(folder, 'source', 'baker.glb'), 'another glb')
        self.cast(ref='library:two@v1', over=1)
        name = self.json('cast', 'C03-grumpy-baker', 'model', 'v2', 'model.json')['provenance']['file']
        self.assertRegex(name, r'^baker-[0-9a-f]{8}\.glb$')
        self.assertEqual(C._text(os.path.join(self.film, 'cast', 'C03-grumpy-baker', 'model', 'source', name)), 'another glb')

    def test_a_broken_film(self):
        for name, data, words in (('blender/cast.json', '{"cast": 3}', 'cast list'), ('previz/film.json', '{', 'previz plan'), ('previz/film.json', '{"cast": [1]}', 'previz plan')):
            with self.subTest(name):
                was = C._text(os.path.join(self.film, name))
                self.write(os.path.join(self.film, name), data)
                self.refused(words)
                os.remove(os.path.join(self.film, name)) if was is None else self.write(os.path.join(self.film, name), was)
        os.makedirs(os.path.join(self.film, 'cast', 'C03-a')); os.makedirs(os.path.join(self.film, 'cast', 'C03-b'))
        self.refused('2 cast folders')


class TestAllOrNothing(Case):
    """A cast that stops anywhere leaves the film as it was"""
    def setUp(self):
        super().setUp()
        os.makedirs(os.path.join(self.film, 'cast', 'C03-bruno'))
        self.write(os.path.join(self.film, 'previz', 'film.json'), '{"cast": {"BRUNO": {"height": 1.7, "name": "Bruno"}}}')
        self.write(os.path.join(self.film, 'voices', 'cast.json'), '{"C09": {}}')
        self.args = dict(height_was=1.7, voice=self.voice(was='{"C09": {}}'))
        self.before = tree(self.film)

    def steps(self):
        """Every call that changes the film while a cast moves in, counted on a cast that goes well"""
        n = []
        with self.cut(0, n):
            self.cast(**self.args)
        shutil.rmtree(self.film); self.restore()
        return len(n)

    def restore(self):
        for name, (_, data) in sorted(self.before.items()):
            p = os.path.join(self.film, name)
            if data or name.endswith('.json') or name.endswith('.md'):
                os.makedirs(os.path.dirname(p), exist_ok=True)
                with open(p, 'wb') as fh: fh.write(data)
            else:
                os.makedirs(p, exist_ok=True)

    @contextlib.contextmanager
    def cut(self, at, seen, how=OSError('the disk is full'), after=False):
        """The at-th change of the film (1 first) fails, before it is made or right after"""
        real = {(m, f): getattr(m, f) for m, f in ((os, 'rename'), (os, 'mkdir'), (os, 'remove'), (model, 'replace_whole'))}
        def wrap(key):
            def run(*a, **k):
                counts = str(a[0]).endswith(C.JOURNAL) if key[1] == 'remove' else key[1] != 'mkdir' or not os.path.isdir(a[0])
                if counts: seen.append(key[1])
                stop = counts and len(seen) == at
                if stop and not after: raise how
                try:
                    return real[key](*a, **k)
                finally:
                    if stop: raise how
            return run
        with contextlib.ExitStack() as s:
            for key in real: s.enter_context(mock.patch.object(*key, wrap(key)))
            yield

    def test_a_failure_at_each_step(self):
        n = self.steps()
        self.assertGreater(n, 15)
        for at in range(1, n + 1):
            for how in (OSError('the disk is full'), SystemExit(1)):
                with self.subTest(at=at, how=type(how).__name__):
                    with self.cut(at, [], how), self.assertRaises((model.ModelError, SystemExit)):
                        self.cast(**self.args)
                    self.assertEqual(tree(self.film), self.before)

    def kill(self, at, after=False):
        """A cast killed at its at-th change: no line of ours runs after it, neither the undoing nor the tidying up"""
        class Killed(BaseException): pass
        with self.cut(at, [], Killed(), after), mock.patch.object(C, '_take_back'), mock.patch.object(C, '_tidy'), self.assertRaises(Killed):
            self.cast(**self.args)

    def test_killed_at_each_step(self):
        """The next one settles it: as it was, or, once the last list is written, finished; never something between"""
        n, ends = self.steps(), []
        for at in range(1, n + 1):
            for after in (False, True):
                with self.subTest(at=at, after=after):
                    self.kill(at, after)
                    said = C.undo(self.film)
                    self.assertEqual(C.undo(self.film), [])
                    self.assertEqual(C.left_over(self.film), [])
                    ends.append(tree(self.film) != self.before)
                    if ends[-1]:
                        self.assertEqual([p for _, probs in model.film_problems(self.film) for p in probs], [])
                        self.assertEqual((self.json('voices', 'cast.json')['C03']['voice_id'], self.json('previz', 'film.json')['cast']['BRUNO']['height']), ('fal:e#Roger', 1.0))
                        self.assertEqual(said, [] if (at, after) == (n, True) else [FINISHED])
                        shutil.rmtree(self.film); self.restore()
                    else:
                        self.assertIn(said, ([UNDONE], []) if at < 3 else ([UNDONE],))
        self.assertEqual(ends, [False] * (2 * n - 3) + [True] * 3)   # after the last list's write, and around the journal's end

    def test_work_done_since_is_kept(self):
        """Cut off with only the tidying up left, a cast is finished, whatever was done in the film since"""
        self.kill(self.steps())
        v1 = os.path.join('cast', 'C03-bruno', 'model', 'v1')
        self.write(os.path.join(self.film, v1, 'check', 'mine.txt'), 'my work')
        self.write(os.path.join(self.film, 'cast', 'C03-bruno', 'pick-model.png'), 'another picture')
        self.write(os.path.join(self.film, v1, 'model.json'), dict(self.json(v1, 'model.json'), notes='mine'))
        cast = self.json('voices', 'cast.json')
        cast['C03']['note'] = 'softer'
        self.write(os.path.join(self.film, 'voices', 'cast.json'), cast)
        pins = self.json('blender', 'cast.json')
        pins['cast'] = {'TWIN': pins['cast']['BRUNO']}
        self.write(os.path.join(self.film, 'blender', 'cast.json'), pins)
        there = {k: v for k, v in tree(self.film).items() if not k.startswith('.cast-')}
        with contextlib.redirect_stdout(io.StringIO()) as out:
            model._check_film(self.film)
        self.assertIn('cut off', out.getvalue())
        self.assertEqual(C.undo(self.film), [FINISHED])
        self.assertEqual(tree(self.film), there)

    def half(self):
        """A cast killed before its last list, blender/cast.json, is written: the rest is in the film"""
        seen = []
        with self.cut(0, seen):
            self.cast(**self.args)
        shutil.rmtree(self.film); self.restore()
        self.kill(max(i for i, x in enumerate(seen, 1) if x == 'replace_whole'))

    def test_taken_back_after_somebody_wrote(self):
        """Half done, it is taken back; what somebody wrote into the same lists meanwhile stays, only the cast's own keys go"""
        self.half()
        for name, keys in (('previz/film.json', ('cast', 'REX')), ('voices/cast.json', ('C10',))):
            data = self.json(name)
            here = data
            for k in keys[:-1]: here = here[k]
            here[keys[-1]] = {'height': 2}
            self.write(os.path.join(self.film, name), data)
        self.assertEqual(C.undo(self.film), [UNDONE])
        self.assertEqual(self.json('previz', 'film.json'), {'cast': {'BRUNO': {'height': 1.7, 'name': 'Bruno'}, 'REX': {'height': 2}}})
        self.assertEqual(self.json('voices', 'cast.json'), {'C09': {}, 'C10': {'height': 2}})
        self.assertEqual(os.listdir(os.path.join(self.film, 'cast', 'C03-bruno')), [])
        self.assertFalse(os.path.exists(os.path.join(self.film, 'blender', 'cast.json')))

    def test_taken_back_but_what_changed_stays(self):
        """Half done, and something of it changed or used since: that stays in the film, and the line names it"""
        v1, sound = 'cast/C03-bruno/model/v1', 'voices/options/C03-grumpy-baker-library-v.mp3'
        def added(): self.write(os.path.join(self.film, v1, 'check', 'mine.txt'), 'my work')
        def picture(): self.write(os.path.join(self.film, 'cast', 'C03-bruno', 'pick-model.png'), 'another picture')
        def voice():
            cast = self.json('voices', 'cast.json')
            self.write(os.path.join(self.film, 'voices', 'cast.json'), {**cast, 'C03': {**cast['C03'], 'note': 'softer'}})
        def pinned(): self.write(os.path.join(self.film, 'blender', 'cast.json'), {'cast': {'BRUNO': {'cid': 'C03', 'version': 1}}})
        for do, stays in ((added, v1), (picture, 'cast/C03-bruno/pick-model.png'), (voice, sound), (pinned, v1)):
            with self.subTest(do.__name__):
                self.half()
                do()
                was = tree(self.film)
                said = C.undo(self.film)
                self.assertRegex(said[0], 'again. These stayed in the film.*' + stays)
                now = tree(self.film)
                for name in ([v1 + '/model.json', v1 + '/check/mine.txt'] if do is added else [stays + '/model.json'] if do is pinned else [stays]):
                    self.assertEqual(now[name], was[name])
                self.assertEqual((sound in now, v1 in now), (do is voice, do is not voice))
                self.assertEqual(self.json('previz', 'film.json')['cast']['BRUNO']['height'], 1.7)
                self.assertEqual(C.left_over(self.film), [])
                shutil.rmtree(self.film); self.restore()

    def test_a_taking_back_that_is_cut_off_is_never_finished(self):
        """The lists are put back first and the files after: cut off in between, or held up by a list somebody writes, every
        file is in the film and the journal had said that all was written"""
        class Killed(BaseException): pass
        bad = mock.patch.object(C, '_problems', return_value=['cast.BRUNO: bad'])
        with bad, mock.patch.object(C, '_still_named', side_effect=Killed()), mock.patch.object(C, '_tidy'), self.assertRaises(Killed):
            self.cast(**self.args)
        self.assertTrue(os.path.isfile(os.path.join(self.film, 'cast', 'C03-bruno', 'model', 'v1', 'model.json')))
        self.assertFalse(os.path.exists(os.path.join(self.film, 'blender', 'cast.json')))
        self.assertEqual(C.undo(self.film), [UNDONE])
        self.assertEqual(tree(self.film), self.before)
        real = C._put_back
        for held in ('voices/cast.json', 'previz/film.json', 'blender/cast.json'):
            def put_back(path, change):
                if path.endswith(held): raise model.Changed('it is being written by another writer')
                real(path, change)
            with self.subTest(held=held):
                with bad, mock.patch.object(C, '_put_back', put_back), self.assertRaisesRegex(model.ModelError, 'could not be put back yet'):
                    self.cast(**self.args)
                self.assertEqual(C.undo(self.film), [UNDONE])
                self.assertEqual(tree(self.film), self.before)

    def test_one_with_problems_is_not_finished(self):
        """All written and never checked, as the end came first: a result with a problem is taken back, not declared done"""
        self.kill(self.steps())
        with mock.patch.object(C, '_problems', return_value=['cast.BRUNO: bad']):
            self.assertEqual(C.undo(self.film), [UNDONE])
        self.assertEqual(tree(self.film), self.before)

    def test_cut_off_while_tidying_up(self):
        """A cast that is there is never called undone, whichever file of its folder went first"""
        self.kill(self.steps(), after=True)
        part = C.left_over(self.film)[0]
        with mock.patch.object(shutil, 'rmtree'):
            C._tidy(part)
        os.remove(os.path.join(part, C.DONE))
        self.assertEqual((C.undo(self.film), C.left_over(self.film)), ([], []))
        self.assertEqual(self.json('blender', 'cast.json')['cast']['BRUNO']['cid'], 'C03')

    def test_killed_in_the_middle_of_a_list(self):
        """The writer's lock and its half-written file go too; those of a writer at work are left alone"""
        self.half()
        lock, tmp = (os.path.join(self.film, 'previz', x) for x in ('film.json.lock', '.film.json.ab12'))
        for p in (lock, tmp): self.write(p, '')
        C.undo(self.film)
        self.assertEqual(tree(self.film), self.before)
        self.write(lock, ''); self.write(tmp, '')
        time_sleep = time.sleep
        with mock.patch.object(C.time, 'sleep', lambda s: (time_sleep(s), os.utime(lock, ns=(1, time.monotonic_ns())))):
            C._clear_writer(os.path.join(self.film, 'previz', 'film.json'))
        self.assertTrue(os.path.exists(lock) and os.path.exists(tmp))

    def test_a_copy_that_is_not_what_was_approved(self):
        """Each file is summed as it is copied: one that arrives another is refused, though the library is as it was"""
        real = shutil.copyfile
        def spoils(have, to, **k):
            real(have, to, **k)
            if have.endswith('x.png'):
                with open(to, 'a') as fh: fh.write('!')
        with mock.patch.object(shutil, 'copyfile', spoils):
            self.refused('x.png changed while it was being copied', **self.args)

    def test_blender_fails(self):
        self.refused('no room', renamer=mock.Mock(side_effect=model.ModelError('refused: no room')), **self.args)

    def test_a_result_with_problems(self):
        with mock.patch.object(C, '_problems', return_value=['cast.BRUNO: bad']):
            self.refused('the film would have a problem: cast.BRUNO', **self.args)

    def test_two_at_once(self):
        def another(*args):
            with self.assertRaisesRegex(model.ModelError, 'being cast into this film right now'):
                self.cast('C05')
            return stand_in(*args)
        self.cast(renamer=another, **self.args)

    def test_the_command_stopped_and_run(self):
        """model.py cast in a process of its own, with a Blender that never ends: stopped, it leaves nothing; killed, the
        next run takes it back; with a Blender that fails, its words; C01, which needs none, is cast"""
        sleeper = self.write(os.path.join(self.d, 'blender'), '#!/bin/sh\necho $$ > "$0.pid"\nexec sleep 60\n')
        os.chmod(sleeper, 0o755)
        env = dict(os.environ, BLENDER_BIN=sleeper, PYTHONDONTWRITEBYTECODE='1', BLENDER_RUN_PREFIX=os.path.join(self.d, 'line', 'line'), BLENDER_RUN_LOG=os.path.join(self.d, 'line', 'log'))
        run = [sys.executable, MODEL, 'cast', self.film, 'C03', '--from', 'library:grumpy-baker@v1', '--height-was', '1.7', '--json']
        for sig in (signal.SIGTERM, signal.SIGALRM, signal.SIGKILL):
            with self.subTest(sig):
                p = subprocess.Popen(run, cwd=STUDIO, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                for _ in range(400):
                    if (C._text(sleeper + '.pid') or '').endswith('\n'): break
                    time.sleep(0.025)
                pid = int(C._text(sleeper + '.pid'))
                os.remove(sleeper + '.pid')
                p.send_signal(sig)
                out, err = p.communicate()
                self.assertEqual(len(C.left_over(self.film)), int(sig == signal.SIGKILL))
                if sig == signal.SIGKILL:
                    os.killpg(os.getpgid(pid), signal.SIGKILL)       # the stand-in and its blender_run.py, by their own group
                else:
                    self.assertEqual((p.returncode, out), (1, b''))
                    self.assertRegex(err.decode(), 'it took too long' if sig == signal.SIGALRM else 'it was stopped')
        r = subprocess.run([sys.executable, MODEL, 'cast', self.film, '--undo'], cwd=STUDIO, env=env, capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout, tree(self.film)), (0, UNDONE + '\n', self.before))
        r = subprocess.run([sys.executable, MODEL, 'cast', self.film, '--undo'], cwd=STUDIO, env=env, capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stdout), (0, 'nothing to take back\n'))
        self.write(sleeper, '#!/bin/sh\necho "cast_model: the model has two of them"\nexit 1\n')
        r = subprocess.run(run, cwd=STUDIO, env=env, capture_output=True, text=True)
        self.assertEqual((r.returncode, r.stderr.strip()), (1, 'refused: Blender could not make the film\'s copy of the character: the model has two of them'))
        self.assertEqual(tree(self.film), self.before)
        r = subprocess.run([*run[:4], 'C01', *run[5:]], cwd=STUDIO, env=env, capture_output=True, text=True)
        self.assertEqual((r.returncode, json.loads(r.stdout)['tags']), (0, ['GRUMPY_BAKER']), r.stderr)


if __name__ == '__main__':
    unittest.main()
