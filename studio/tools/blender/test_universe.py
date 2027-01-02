"""Offline tests of the universes, tools/blender/universe.py, and of the brief's Project line, tools/lib/project.py: every command and every
refusal, two writers at once, a film's brief of which one line changes and no other byte, and that nothing under models/ is ever written. What
the app reads alike is in fixtures/universe-cases.json.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_universe.py [-v]
Each case has a studio and a library of its own under the studio's scratch.nosync/ (its tools/ and styles/ are links to these); it is removed after.
No Blender, no network."""
import hashlib, json, os, shutil, subprocess, sys, tempfile, unittest
from unittest import mock
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import style, universe as U
from project import brief_project, with_project
SCRATCH = os.path.join(style.STUDIO, 'scratch.nosync')
with open(os.path.join(HERE, 'fixtures', 'universe-cases.json'), encoding='utf-8') as fh: CASES = json.load(fh)
PNG = b'\x89PNG\r\n\x1a\n' + b'x' * 40
AT = '2026-12-31T08:00:00Z'


def raw(path):
    with open(path, 'rb') as fh: return fh.read()


class Universes(unittest.TestCase):
    def setUp(self):
        os.makedirs(SCRATCH, exist_ok=True); self.studio = tempfile.mkdtemp(prefix='universes-', dir=SCRATCH); self.addCleanup(shutil.rmtree, self.studio, True)
        for d in ('tools', 'styles', 'moments'): os.symlink(os.path.join(style.STUDIO, d), os.path.join(self.studio, d))
        self.lib = os.path.join(self.studio, 'assets', 'library'); os.makedirs(self.lib); os.makedirs(os.path.join(self.studio, 'assets', 'films'))
        env = {k: v for k, v in os.environ.items() if k not in ('HARNESS_LIBRARY', 'HARNESS_DRIVE_ROOT', 'FILM')}
        p = mock.patch.dict(os.environ, {**env, 'HARNESS_LIBRARY': self.lib}, clear=True); p.start(); self.addCleanup(p.stop)
        self.model('grumpy-baker', 'Grumpy Baker', 'cute', approved=True); self.model('tired-cat', 'Tired Cat', 'blocky')

    def put(self, *path, data='x'):
        p = os.path.join(self.studio, *path); os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'wb') as fh: fh.write(data if isinstance(data, bytes) else (data if isinstance(data, str) else json.dumps(data)).encode())
        return p

    def model(self, i, name, style_, approved=False):
        at = ('assets', 'library', 'models', i)
        self.put(*at, 'v1', 'model.json', data={'height': 1.1}); self.put(*at, 'v1', 'turntable.png')
        self.put(*at, 'meta.json', data={'id': i, 'kind': 'model', 'name': name, 'type': 'character', 'style': style_, 'made': '2026-12-31', 'tags': [],
            'rounds': [{'n': 1, 'at': AT, 'by': 'owner', 'asked': 'x', 'v': 1, 'handed': AT, 'sums': {'model.json': 'sha256:' + '0' * 64}}], 'approvals': [{'v': 1, 'at': AT, 'by': 'owner'}] if approved else []})

    def moment(self, i): self.put('assets', 'library', 'moments', i, 'card.json', data={'id': i})

    def film(self, name, brief):
        with open(os.path.join(self.studio, 'films.txt'), 'a') as fh: fh.write(name + '\n')
        return self.put('assets', 'films', name, 'brief.md', data=brief)

    def run_(self, *args, code=0):
        r = subprocess.run([sys.executable, os.path.join(self.studio, 'tools', 'blender', 'universe.py'), *args], capture_output=True, text=True, cwd=self.studio)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr); return (r.stdout + r.stderr).strip()

    def bakery(self, *more): return self.run_('new', 'sunny-bakery', '--name', 'Sunny Bakery', *more)
    def raw(self, i='sunny-bakery'): return raw(os.path.join(self.lib, 'universes', i, 'universe.json')).decode()
    def file(self, i='sunny-bakery'): return json.loads(self.raw(i))

    def refused(self, *args, said, code=1):
        before = self.tree(); out = self.run_(*args, code=code); self.assertIn(said, out); self.assertNotIn('Traceback', out); self.assertEqual(self.tree(), before, args)

    def tree(self, *under):
        top = os.path.join(self.studio, 'assets', *under)
        return {os.path.relpath(os.path.join(d, f), top): hashlib.sha256(raw(os.path.join(d, f))).hexdigest() for d, _, fs in os.walk(top) for f in fs if os.path.isfile(os.path.join(d, f))}

    # ---- what the app reads alike

    def test_the_cases_the_app_answers_alike(self):
        for c in CASES['briefs']: self.assertEqual(brief_project(c['brief']), c['project'], c['what'])
        full = [{'was': [], **u} for u in CASES['universes']]
        for c in CASES['of']: self.assertEqual((U.universe_of(c['project'], full) or {}).get('id'), c['id'], c)
        for c in CASES['files']:
            self.put('assets', 'library', 'universes', 'x', 'universe.json', data=bytes.fromhex(c['hex']) if 'hex' in c else c.get('text', c.get('file')))
            there, broken = U.read_universes(); self.assertEqual((len(there), len(broken)), (1, 0) if c['ok'] else (0, 1), (c['what'], broken))

    # ---- the commands

    def test_new_list_show_and_check(self):
        self.assertEqual(self.run_('list'), 'no universe yet'); self.assertEqual(self.run_('check'), 'ok: 0 universes')
        self.assertEqual(self.bakery('--style', 'cute', '--in', 'grumpy-baker', 'tired-cat'), 'ok: Sunny Bakery (sunny-bakery): 2 characters, usual style cute')
        self.assertEqual(self.file(), {'format': 1, 'id': 'sunny-bakery', 'name': 'Sunny Bakery', 'was': [], 'style': 'cute', 'characters': ['grumpy-baker', 'tired-cat'], 'moments': []})
        self.run_('new', 'moon-radio', '--name', '  Moon   Radio ', '--in', 'tired-cat'); self.assertNotIn('style', self.file('moon-radio'))
        self.film('the-last-bun', '# The Last Bun (named by the user)\n\n- Video: Blender, style cute\n- Project: sunny bakery\n- Budget: 1\n'); self.film('night-shift', '# Night Shift\n\n- Project: Night Shift\n')
        self.put('assets', 'films', 'the-last-bun', 'locations', 'L01-bakery', 'bakery.py')
        self.assertEqual(self.run_('list'), 'moon-radio · Moon Radio · 1 character · 0 films\nsunny-bakery · Sunny Bakery · 2 characters · 1 film')
        lib = 'assets/library/models'
        self.assertEqual(self.run_('show', 'sunny-bakery').split('\n'), [
            'Sunny Bakery (sunny-bakery)', '  usual style: cute', '  characters:',
            f'    grumpy-baker · Grumpy Baker · cute · approved v1, 1.1 m · {lib}/grumpy-baker/v1/turntable.png',
            f'    tired-cat · Tired Cat · blocky · v1 waits for approval · {lib}/tired-cat/v1/turntable.png · also in Moon Radio · another style than cute: not in one film with the others',
            '  voices: none yet', '  films:', '    the-last-bun · The Last Bun · Blender, cute · assets/films/the-last-bun · places: bakery', '  brand: none yet', '  moments: none'])
        self.assertEqual(self.run_('show', '--film', 'the-last-bun'), self.run_('show', 'sunny-bakery'))
        a = json.loads(self.run_('show', '--film', 'assets/films/the-last-bun', '--json'))
        self.assertEqual([c['id'] for c in a['characters']], ['grumpy-baker', 'tired-cat']); self.assertEqual(a['films'][0]['places'], ['bakery'])
        self.assertEqual(self.run_('show', '--film', 'night-shift'), 'This film is in no universe.'); self.assertEqual(self.run_('show', '--film', 'night-shift', '--json'), 'null')
        self.assertEqual(self.run_('check'), 'ok: 2 universes'); self.assertEqual(self.run_('check', 'moon-radio'), 'ok: 1 universe')

    def test_what_new_and_set_refuse(self):
        self.bakery('--in', 'grumpy-baker'); self.run_('set', 'sunny-bakery', '--name', 'The Bun Shop'); self.moment('bakery-outro')
        new = ('new', 'moon-radio', '--name')
        for name, said in (('the bun SHOP', 'has that name already'), ('sunny bakery', 'was called sunny bakery before'), ('None', 'is no name'), ('  ', 'is no name'), ('x' * 61, 'longer than 60')): self.refused(*new, name, said=said)
        self.refused('new', 'Moon', '--name', 'Moon', said='is no id'); self.refused('new', '../moon', '--name', 'Moon', said='is no id'); self.refused('new', 'sunny-bakery', '--name', 'Other', said='already')
        self.refused(*new, 'Moon', '--style', 'gone', said='no such style'); self.refused(*new, 'Moon', '--in', 'nobody', said='no model nobody', code=2)
        s = ('set', 'sunny-bakery')
        self.refused(*s, said='say what to change'); self.refused('set', 'gone', '--name', 'x', said='no universe gone', code=2); self.refused(*s, '--in', '../models', said='no model', code=2)
        self.refused(*s, '--name', 'New', '--in', 'tired-cat', 'nobody', said='no model nobody', code=2)                                    # all of it, or nothing
        self.refused(*s, '--out', 'nobody', said='no model nobody', code=2); self.refused(*s, '--in', 'tired-cat', '--out', 'tired-cat', said='in and out at once')
        self.refused(*s, '--moment', 'gone', said='no moment gone', code=2); self.refused(*s, '--moment', 'thought-bubble', said='comes with the app')
        self.run_(*s, '--moment', 'bakery-outro'); self.run_(*new, 'Moon Radio'); self.refused('set', 'moon-radio', '--moment', 'bakery-outro', said='is The Bun Shop\'s')
        self.refused('show', 'gone', said='no universe gone: moon-radio, sunny-bakery', code=2); self.refused('check', 'gone', said='no universe gone', code=2)

    def test_set(self):
        self.bakery('--style', 'cute', '--in', 'grumpy-baker'); s = ('set', 'sunny-bakery')
        self.run_(*s, '--in', 'tired-cat', '--in', 'grumpy-baker'); self.assertEqual(self.file()['characters'], ['grumpy-baker', 'tired-cat'])
        self.run_(*s, '--out', 'grumpy-baker', '--style', 'none'); self.assertEqual(self.file()['characters'], ['tired-cat']); self.assertNotIn('style', self.file())
        before = self.raw(); self.run_(*s, '--out', 'grumpy-baker'); self.assertEqual(self.raw(), before)                                    # a second device says the same
        self.run_(*s, '--name', 'SUNNY Bakery'); self.assertEqual((self.file()['name'], self.file()['was']), ('SUNNY Bakery', []))
        self.run_(*s, '--name', 'Bun'); self.run_(*s, '--name', 'Loaf'); self.assertEqual(self.file()['was'], ['SUNNY Bakery', 'Bun'])
        self.run_(*s, '--name', 'sunny bakery'); self.assertEqual((self.file()['name'], self.file()['was']), ('sunny bakery', ['Bun', 'Loaf']))    # an old one taken back
        shutil.rmtree(os.path.join(self.lib, 'models', 'tired-cat')); self.assertIn('tired-cat: this character is not in the library', self.run_('check', code=1))
        self.assertIn('nobody yet', self.run_('show', 'sunny-bakery')); self.run_(*s, '--out', 'tired-cat'); self.assertEqual(self.run_('check'), 'ok: 1 universe')

    def test_the_voices(self):
        self.bakery('--in', 'grumpy-baker', 'tired-cat'); v = ('voice', 'sunny-bakery'); before = self.raw()
        self.assertEqual(self.run_(*v, 'grumpy-baker', 'gentleman', '--how', 'studio'), 'ok: Sunny Bakery (sunny-bakery): grumpy-baker: Gentleman, studio')
        self.assertEqual(self.run_(*v, 'grumpy-baker', 'deep-man'), 'ok: Sunny Bakery (sunny-bakery): grumpy-baker: Deep man, studio'); self.run_(*v, 'grumpy-baker', 'gentleman')               # the edit stays
        self.assertEqual(self.run_(*v, 'narrator', 'own'), "ok: Sunny Bakery (sunny-bakery): narrator: the person's own voice, clean")
        self.assertEqual(self.file()['voices'], {'grumpy-baker': {'voice': 'gentleman', 'how': 'studio'}, 'narrator': {'voice': 'own'}})
        self.assertIn("  voices:\n    grumpy-baker · Gentleman, studio\n    narrator · the person's own voice, clean\n  films:", self.run_('show', 'sunny-bakery')); self.assertEqual(self.run_('check'), 'ok: 1 universe')
        self.refused(*v, 'nobody', 'own', said='nobody is no character of Sunny Bakery', code=2); self.refused(*v, 'narrator', 'gone', said='there is no voice gone: own, or warm-girl', code=2)
        self.model('flour-mouse', 'Flour Mouse', 'cute'); self.refused(*v, 'flour-mouse', 'own', said='it goes in with: set sunny-bakery --in flour-mouse', code=2)
        self.refused(*v, 'narrator', 'none', '--how', 'raw', said='none has no --how'); self.refused(*v, 'narrator', 'own', '--how', 'loud', said='invalid choice', code=2)
        u = self.file(); u['voices'].update({'flour-mouse': {'voice': 'own'}, 'tired-cat': {'voice': 'gone'}}); self.put('assets', 'library', 'universes', 'sunny-bakery', 'universe.json', data=u); out = self.run_('check', code=1)
        self.assertIn('voices.flour-mouse: flour-mouse is not one of its characters', out); self.assertIn('voices.tired-cat: there is no voice gone', out)
        self.run_(*v, 'flour-mouse', 'none'); self.run_('set', 'sunny-bakery', '--out', 'tired-cat'); self.assertEqual(list(self.file()['voices']), ['grumpy-baker', 'narrator'])       # who goes takes the voice along
        self.run_(*v, 'grumpy-baker', 'none'); self.run_(*v, 'narrator', 'none'); self.run_('set', 'sunny-bakery', '--in', 'tired-cat'); self.assertEqual(self.raw(), before)               # a file without the key, as before

    def test_the_brand(self):
        self.bakery(); self.moment('bakery-outro'); self.moment('bun-song'); b = ('brand', 'sunny-bakery'); logo = self.put('My logo!.PNG', data=PNG); it = lambda: self.file()['brand']
        self.assertEqual(self.run_(*b, '--web', 'sunnybakery.example', '--colour', 'crust=#c98b3c', 'warm = milk=#FFF8E7', '--logo', logo, '--outro', 'bakery-outro', '--note', ' Friendly,\n never loud. '), 'ok: Sunny Bakery (sunny-bakery): web, colours, logo, outro, note')
        self.assertEqual(it(), {'web': 'sunnybakery.example', 'colours': [{'name': 'crust', 'hex': '#C98B3C'}, {'name': 'warm = milk', 'hex': '#FFF8E7'}], 'logo': 'My-logo.png', 'outro': 'bakery-outro', 'note': 'Friendly, never loud.'})
        self.assertEqual(self.file()['moments'], ['bakery-outro'])
        self.assertIn('  brand: sunnybakery.example · crust #C98B3C, warm = milk #FFF8E7 · logo assets/library/universes/sunny-bakery/brand/My-logo.png · outro bakery-outro · "Friendly, never loud."\n  moments: bakery-outro', self.run_('show', 'sunny-bakery'))
        self.run_(*b, '--logo', logo); self.assertEqual(it()['logo'], 'My-logo.png'); self.put('My logo!.PNG', data=PNG + b'2'); self.run_(*b, '--logo', logo); self.assertEqual(it()['logo'], 'My-logo-2.png')      # never over another
        self.refused('set', 'sunny-bakery', '--no-moment', 'bakery-outro', said='is its outro')
        self.put('no.png', data='<svg/>'); self.put('big.png', data=PNG + b'x' * U.LOGO_MAX)
        for args, said in ((('--logo', 'no.png'), 'png, jpg or webp'), (('--logo', 'big.png'), 'larger than 5 MB'), (('--logo', 'gone.png'), 'no file'), (('--web', 'not an address'), 'brand.web'), (('--colour', 'crust'), 'is no colour'), (('--colour', *(f'c{n}=#00000{n}' for n in range(9))), 'brand.colours'),
                           (('--note', 'x' * 401), 'brand.note'), (('--outro', 'thought-bubble'), 'comes with the app'), (('--logo', logo, '--web', 'bad one'), 'brand.web'), ((), 'say what to change')): self.refused(*b, *args, said=said)
        self.refused(*b, '--outro', 'gone', said='no moment gone', code=2)
        self.run_(*b, '--web', 'none', '--colour', 'none', '--logo', 'none', '--outro', 'none', '--note', 'none'); self.assertNotIn('brand', self.file()); self.assertEqual(self.file()['moments'], ['bakery-outro'])
        self.run_('set', 'sunny-bakery', '--moment', 'bun-song', '--no-moment', 'bakery-outro'); self.assertEqual(self.file()['moments'], ['bun-song'])
        self.run_(*b, '--logo', logo); os.unlink(os.path.join(self.lib, 'universes', 'sunny-bakery', 'brand', 'My-logo-2.png')); self.assertIn('brand: none yet', self.run_('show', 'sunny-bakery')); self.assertIn('is not in brand/', self.run_('check', code=1))
        self.moment('bakery-outro'); self.run_(*b, '--logo', 'none', '--outro', 'bakery-outro'); shutil.rmtree(os.path.join(self.lib, 'moments', 'bakery-outro')); self.assertIn('brand: none yet', self.run_('show', 'sunny-bakery')); self.assertIn('bakery-outro: this moment is not', self.run_('check', code=1))

    def test_remove_puts_it_aside(self):
        self.bakery('--in', 'grumpy-baker'); film = self.film('bun', '# Bun\n- Project: Sunny Bakery\n'); was = self.raw(); models = self.tree('library', 'models')
        self.assertIn('/.removed-sunny-bakery-', self.run_('remove', 'sunny-bakery')); self.assertEqual(self.run_('list'), 'no universe yet'); self.assertEqual(self.tree('library', 'models'), models)
        aside = next(d for d in os.listdir(os.path.join(self.lib, 'universes')) if d.startswith('.removed-')); self.assertEqual(raw(os.path.join(self.lib, 'universes', aside, 'universe.json')).decode(), was)
        self.assertEqual(raw(film), b'# Bun\n- Project: Sunny Bakery\n'); self.refused('remove', 'sunny-bakery', said='no universe', code=2); self.bakery(); self.run_('remove', 'sunny-bakery')

    def test_broken_files_are_named(self):
        self.bakery(); self.put('assets', 'library', 'universes', 'moon-radio', 'universe.json', data='{'); self.put('assets', 'library', 'universes', 'empty', 'note.txt')
        out = self.run_('list'); self.assertIn('sunny-bakery · Sunny Bakery', out); self.assertIn('moon-radio/universe.json cannot be read: not JSON', out); self.assertIn('empty/universe.json cannot be read: has no', out)
        self.assertEqual(len(self.run_('check', code=1).split('\n')), 2); self.assertEqual(self.run_('check', 'sunny-bakery'), 'ok: 1 universe')
        for args in (('show', 'moon-radio'), ('set', 'moon-radio', '--name', 'Moon')): self.refused(*args, said='cannot be read')
        self.run_('remove', 'moon-radio'); self.run_('remove', 'empty'); self.assertEqual(self.run_('check'), 'ok: 1 universe')
        for i in ('a', 'b'): self.put('assets', 'library', 'universes', i, 'universe.json', data={'format': 1, 'id': i, 'name': 'Twin', 'moments': ['song'], 'style': 'gone'})
        self.moment('song'); out = self.run_('check', code=1); self.assertIn('a/universe.json: name: Twin is a name of Twin (b) too', out); self.assertIn('song: this moment is in Twin too', out); self.assertIn('style: gone: no such style', out)

    def test_links_are_named_and_never_written_through(self):
        top = os.path.join(self.lib, 'universes'); self.bakery(); os.symlink(os.path.join(top, 'sunny-bakery'), os.path.join(top, 'linked')); os.symlink('nowhere', os.path.join(top, 'gone'))
        out = self.run_('check', code=1); self.assertIn('gone/universe.json: its folder is a link', out); self.assertIn('linked/universe.json: its folder is a link', out); self.assertIn('sunny-bakery · Sunny Bakery', self.run_('list'))
        for i in ('gone', 'linked'):
            self.refused('new', i, '--name', 'Other', said='already'); self.refused('set', i, '--name', 'Other', said='is a link'); self.run_('remove', i)
        self.assertEqual(self.run_('check'), 'ok: 1 universe')                                   # the link went, not what it led to
        os.symlink(os.path.join(self.lib, 'models', 'grumpy-baker', 'v1'), os.path.join(top, 'sunny-bakery', 'brand')); self.refused('brand', 'sunny-bakery', '--logo', self.put('logo.png', data=PNG), said='brand/ is a link')

    def test_one_damaged_model_hides_nobody_else(self):
        self.bakery('--in', 'tired-cat', 'grumpy-baker'); p = os.path.join(self.lib, 'models', 'tired-cat', 'meta.json')
        for data in (b'{"name": "\xff"}', b'{', b'[]', b'{"id": 5}'):
            self.put(p, data=data); out = self.run_('show', 'sunny-bakery'); self.assertIn('tired-cat · tired-cat · its record cannot be read: model.py check tired-cat', out); self.assertIn('grumpy-baker · Grumpy Baker · cute · approved v1', out)

    def test_what_cannot_be_written_is_said_in_a_line(self):
        self.refused('set', 'gone', '--name', 'X', said='no universe gone', code=2); self.refused('new', 'x', '--name', 'X', '--in', 'nobody', said='no model nobody', code=2)
        self.assertFalse(os.path.exists(os.path.join(self.lib, 'universes')))                     # a refusal makes no folder
        self.put('assets', 'library', 'universes', data='a file in its place'); self.assertEqual(self.run_('new', 'x', '--name', 'X', code=1), 'refused: could not be written: File exists')
        os.unlink(os.path.join(self.lib, 'universes')); self.bakery(); d = os.path.join(self.lib, 'universes'); os.chmod(d, 0o555); self.addCleanup(os.chmod, d, 0o755)
        if not os.access(d, os.W_OK): self.assertEqual(self.run_('set', 'sunny-bakery', '--name', 'X', code=1), 'refused: could not be written: Permission denied')   # root may write all the same

    # ---- a film's brief

    def test_a_films_line(self):
        self.bakery(); self.run_('new', 'moon-radio', '--name', 'Moon Radio')
        p = self.film('bun', b'# Bun\r\n\r\n- Aspect ratio: 9:16\r\n- Budget: 1\r\n\r\n## Story\r\nProject: \xc3\xa9clair.\r\n')
        self.assertEqual(self.run_('film', 'bun', '--in', 'sunny-bakery'), 'bun is in Sunny Bakery now')
        self.assertEqual(raw(p), b'# Bun\r\n\r\n- Aspect ratio: 9:16\r\n- Project: Sunny Bakery\r\n- Budget: 1\r\n\r\n## Story\r\nProject: \xc3\xa9clair.\r\n')
        self.run_('set', 'sunny-bakery', '--name', 'The Bakery'); self.assertIn('the-', self.run_('show', '--film', 'bun').lower().replace(' ', '-'))                 # a renamed one keeps its films
        self.assertIn('already', self.run_('film', 'bun', '--in', 'sunny-bakery')); self.assertIn(b'- Project: Sunny Bakery\r\n', raw(p))
        self.refused('film', 'bun', '--in', 'moon-radio', said='the project of bun is Sunny Bakery (sunny-bakery); --replace'); self.run_('film', 'bun', '--in', 'moon-radio', '--replace'); self.assertIn(b'- Project: Moon Radio\r\n- Budget', raw(p))
        self.assertEqual(self.run_('film', 'bun', '--out'), 'bun is in no universe now'); self.assertEqual(raw(p), b'# Bun\r\n\r\n- Aspect ratio: 9:16\r\n- Budget: 1\r\n\r\n## Story\r\nProject: \xc3\xa9clair.\r\n')
        self.assertIn('nothing changed', self.run_('film', 'bun', '--out'))
        self.film('shift', '# Shift\n- Project: Night Shift\n'); self.refused('film', 'shift', '--in', 'moon-radio', said='which is no universe'); self.refused('film', 'shift', '--out', said='which is no universe'); self.run_('film', 'shift', '--out', '--replace')
        self.refused('film', 'gone', '--in', 'moon-radio', said='no film folder', code=2); self.refused('film', 'bun', '--in', 'gone', said='no universe gone', code=2)
        self.film('odd', b'# Odd \xff\n'); self.refused('film', 'odd', '--in', 'moon-radio', said='not UTF-8'); self.put('assets', 'films', 'none', 'x.txt'); self.refused('film', 'none', '--in', 'moon-radio', said='no brief found')

    def test_where_the_line_goes(self):
        for before, after in (
            ('# T\n\n- Title: T\n- Aspect ratio: 9:16\n- Video: Blender, style cute\n- fal budget: 10\n', '# T\n\n- Title: T\n- Aspect ratio: 9:16\n- Video: Blender, style cute\n- Project: X\n- fal budget: 10\n'),
            ('# T\n\nA film.\n\n- Title: T\n', '# T\n\nA film.\n\n- Project: X\n- Title: T\n'), ('# T', '# T\n- Project: X\n'), ('# T\n\n## Story\n- Budget: 3', '# T\n\n- Project: X\n## Story\n- Budget: 3'),
            ('# T\n- Project: none\r\n- Budget: 1\n', '# T\n- Project: X\r\n- Budget: 1\n'), ('# T\n> - **Project:** Y  ', '# T\n- Project: X'), ('# T\n- Aspect ratio: 9:16', '# T\n- Aspect ratio: 9:16\n- Project: X\n')):
            self.assertEqual(with_project(before, 'X'), after); self.assertEqual(brief_project(after), 'X')
        self.assertEqual(with_project('# T\n- Project: A\n- Budget: 1\n- Project: B', None), '# T\n- Budget: 1\n')
        for end in ('\r', chr(0x2028), chr(0x2029)):                                              # the app sees another line there, which would go with the old name
            for name in ('X', None):
                with self.assertRaises(ValueError): with_project(f'# T\n- Project: A{end}- Budget: 1\n', name)

    # ---- what never changes, and two at once

    def test_two_writers_at_once_keep_both_changes(self):
        for n in range(8): self.model(f'cat-{n}', f'Cat {n}', 'cute')
        self.bakery(); go = lambda *a: subprocess.Popen([sys.executable, os.path.join(self.studio, 'tools', 'blender', 'universe.py'), *a], cwd=self.studio, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        runs = [go('set', 'sunny-bakery', '--in', f'cat-{n}') for n in range(8)]; said = [p.communicate()[0].decode() for p in runs]
        self.assertEqual([p.returncode for p in runs], [0] * 8, said); self.assertEqual(sorted(self.file()['characters']), [f'cat-{n}' for n in range(8)])
        runs = [go('new', f'twin-{n}', '--name', 'Twin') for n in range(4)]; [p.communicate() for p in runs]; self.assertEqual(sorted(p.returncode for p in runs), [0, 1, 1, 1])                 # one name, one universe
        self.assertEqual([f for f in os.listdir(os.path.join(self.lib, 'universes')) if f.startswith('.')], [])

    def test_nothing_under_models_is_written(self):
        before = self.tree('library', 'models'); self.moment('song')
        self.bakery('--in', 'grumpy-baker', 'tired-cat'); self.film('bun', '# Bun\n')
        for args in (('set', 'sunny-bakery', '--out', 'tired-cat', '--name', 'Loaf', '--moment', 'song'), ('brand', 'sunny-bakery', '--web', 'loaf.example'), ('film', 'bun', '--in', 'sunny-bakery'), ('show', 'sunny-bakery'), ('list',), ('check',), ('remove', 'sunny-bakery')): self.run_(*args)
        self.assertEqual(self.tree('library', 'models'), before)

    def test_no_library_no_write(self):
        with mock.patch.dict(os.environ, HARNESS_LIBRARY=os.path.join(self.studio, 'gone', 'library')):
            self.assertEqual(self.run_('list'), 'no universe yet'); self.assertIn('the library is not there', self.run_('new', 'x', '--name', 'X', code=1)); self.assertFalse(os.path.exists(os.path.join(self.studio, 'gone')))


if __name__ == '__main__': unittest.main()
