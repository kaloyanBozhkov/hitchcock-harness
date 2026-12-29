"""Offline tests of a talk's tool (talk.py): the folder it makes, the link it prints and the list; files written
whole and by no link. The standard library only, as the tool.
    PYTHONDONTWRITEBYTECODE=1 python3 tools/voices/test_talk.py [-v]
Each case has a studio folder of its own in a temp folder, removed after."""
import json, os, pathlib, shutil, subprocess, sys, tempfile, unittest
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
TOOL = os.path.join(HERE, 'talk.py')


class Talks(unittest.TestCase):
    def setUp(self):
        self.root = tempfile.mkdtemp(prefix='talk-'); self.addCleanup(shutil.rmtree, self.root, True)

    def run_(self, *args, code=0, **env):
        env = {**{k: v for k, v in os.environ.items() if not k.startswith('HARNESS_')}, 'HARNESS_APP': self.root, 'HARNESS_FILM_REPO': self.root, **env}
        r = subprocess.run([sys.executable, '-S', TOOL, *args], env=env, capture_output=True, text=True)       # -S: no package of this Python's
        self.assertEqual(r.returncode, code, r.stdout + r.stderr); return r.stdout + r.stderr

    def talk(self, slug):
        with open(os.path.join(self.root, 'assets', 'talks', slug, 'talk.json'), encoding='utf-8') as fh: return json.load(fh)


class New(Talks):
    def made(self, out):
        slug = os.path.basename(out.splitlines()[0]); return slug, self.talk(slug)

    def test_a_talk_with_prompts(self):
        out = self.run_('new', '--title', "lil jimmy  jim-jam's spoon", '--ask', 'Where did it go?', 'Who had it last?', '--ask', 'Why does it matter?', '--language', 'bg', HARNESS_URL='http://this-mac.example/')
        slug, t = self.made(out); made = t.pop('made')
        self.assertEqual(t, dict(version=1, title="lil jimmy jim-jam's spoon", ask=['Where did it go?', 'Who had it last?', 'Why does it matter?'], language='bg'))
        self.assertRegex(made, r'^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$'); self.assertRegex(slug, r'^\d{4}-\d\d-\d\d-[a-km-np-z2-9]{4}$')      # nothing of the title: it stands in logs
        self.assertIn(f'\nhttp://this-mac.example/talk/{slug}\n', out); self.assertIn('dev:remote', out)
        self.assertEqual(os.listdir(os.path.join(self.root, 'assets', 'talks', slug)), ['talk.json'])

    def test_the_phones_address(self):
        os.makedirs(os.path.join(self.root, 'harness'))
        with open(os.path.join(self.root, 'harness', 'phone-url'), 'w') as fh: fh.write('https://my-mac.example.ts.net:8443\n')
        out = self.run_('new', '--title', 'Buns', '--slug', 'my-buns'); self.assertIn('\nhttps://my-mac.example.ts.net:8443/talk/my-buns\n', out); self.assertNotIn('dev:remote', out)

    def test_names(self):
        self.assertEqual(len({self.made(self.run_('new', '--title', 'Buns'))[0] for _ in range(3)}), 3)
        self.run_('new', '--title', 'Buns', '--slug', 'my-buns'); self.talk('my-buns')
        self.assertIn('already', self.run_('new', '--title', 'Other', '--slug', 'my-buns', code=1)); self.assertEqual(self.talk('my-buns')['title'], 'Buns')

    def test_refused(self):
        for args in (['--title', ' '], ['--title', 'x' * 121], ['--title', 'a', '--slug', '../a'], ['--title', 'a', '--slug', 'A'], ['--title', 'a', '--ask', *'abcdefghi'], ['--title', 'a', '--ask', 'x' * 301]): self.run_('new', *args, code=1)
        self.run_('new', '--title', 'a', '--language', 'xx', code=2); self.assertFalse(os.path.exists(os.path.join(self.root, 'assets')) and os.listdir(os.path.join(self.root, 'assets', 'talks')))

    def test_the_list(self):
        self.assertEqual(self.run_('list').strip(), 'no talk yet'); T = os.path.join(self.root, 'assets', 'talks')
        def put(slug, rel, d):
            os.makedirs(os.path.join(T, slug), exist_ok=True)
            with open(os.path.join(T, slug, rel), 'w', encoding='utf-8') as fh: fh.write(d if isinstance(d, str) else json.dumps(d))
        rec = lambda rid, s: dict(id=rid, seconds=s)
        for slug, title, made in (('a', 'Мой пекар', '2026-12-01T10:00:00.000Z'), ('b', 'The spoon', '2026-12-03T10:00:00.000Z')): put(slug, 'talk.json', dict(version=1, title=title, made=made))
        put('b', 'page.json', dict(done='x', parts=[dict(part='P01', counts='P01-2', recordings=[rec('P01-1', 500), rec('P01-2', 60.5)]), dict(part='P02', counts='P02-1', out=True, recordings=[rec('P02-1', 70)]), dict(part='P03', counts='P03-1', recordings=[rec('P03-1', 10)])]))
        put('half', 'talk.json', '{"title": "Ha'); os.symlink(os.path.join(T, 'b'), os.path.join(T, 'linked')); os.makedirs(os.path.join(T, 'c')); os.symlink(os.path.join(T, 'b', 'talk.json'), os.path.join(T, 'c', 'talk.json'))
        good = ['The spoon · 2026-12-03 · 2 parts, 1:10 · done · http://mac/talk/b', 'Мой пекар · 2026-12-01 · nothing recorded yet · open · http://mac/talk/a']
        lines = self.run_('list', HARNESS_URL='http://mac').splitlines(); self.assertEqual(lines[:-1], good); self.assertEqual(lines[-1], "can't be read, their recordings are safe in the folder: c, half")
        for k in ('c', 'half'): shutil.rmtree(os.path.join(T, k))
        t, p = dict(version=1, title='Odd', made='2026-12-02'), dict(parts=[dict(part='P01', counts='P01-1', recordings=[rec('P01-1', 5)])]); part = p['parts'][0]
        for i, (talk, page) in enumerate([(dict(t, made=7), p), (dict(t, made=None), p), ({k: t[k] for k in ('title',)}, p), (dict(t, title=None), p), (dict(t, title=['x']), p), ([], p), ('', p), (t, dict(parts='x')), (t, dict(parts=None)), (t, dict(parts=[7])),
                                          (t, dict(parts=[dict(part='P01', counts='P01-1')])), (t, dict(parts=[dict(part, recordings=[dict(id='P01-1')])])), (t, dict(parts=[dict(part, recordings=None)])), (t, dict(parts=[dict(part, recordings=[rec('P01-1', 'x')])])), (t, '{"parts": ['), (t, [])]):
            put('odd', 'talk.json', talk); put('odd', 'page.json', page); lines = self.run_('list', HARNESS_URL='http://mac').splitlines(); self.assertEqual((lines[:-1], lines[-1][-5:]), (good, ': odd'), i)


class Files(Talks):
    def test_whole_or_not_at_all_and_by_no_link(self):
        sys.path.insert(0, HERE); import talk
        d = os.path.join(self.root, 'x'); os.makedirs(d); out = os.path.join(self.root, 'out'); os.makedirs(out); read = lambda p: pathlib.Path(p).read_text('utf-8')
        talk.whole(d, 'a', 'one'); talk.whole(d, 'a', 'two'); self.assertEqual((read(os.path.join(d, 'a')), os.listdir(d)), ('two', ['a']))
        with self.assertRaises(FileExistsError): talk.whole(d, 'a', 'three', fresh=True)
        with self.assertRaises(UnicodeEncodeError): talk.whole(d, 'a', 'half \ud800')                       # it stops in the middle: the one before stays
        self.assertEqual((read(os.path.join(d, 'a')), os.listdir(d)), ('two', ['a']))
        with open(os.path.join(out, 'secret'), 'w') as fh: fh.write('{"a": 1}')
        os.symlink(os.path.join(out, 'secret'), os.path.join(d, 'l')); os.symlink(out, os.path.join(d, 'sub'))
        for rel in ('l', 'sub/secret'):
            with self.assertRaises(talk.Linked): talk.whole(d, rel, 'x')
            with self.assertRaises(talk.Linked): talk.read_json(d, rel)
        self.assertEqual(read(os.path.join(out, 'secret')), '{"a": 1}')

if __name__ == '__main__': unittest.main()
