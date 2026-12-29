"""Offline tests of a talk's tool (talk.py): the folder it makes and the link it prints. The standard library only, as the tool.
    PYTHONDONTWRITEBYTECODE=1 python3 tools/voices/test_talk.py [-v]
Each case has a studio folder of its own in a temp folder, removed after."""
import json, os, shutil, subprocess, sys, tempfile, unittest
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
    def test_a_talk_with_prompts(self):
        out = self.run_('new', '--title', "lil jimmy  jim-jam's spoon", '--ask', 'Where did it go?', 'Who had it last?', '--ask', 'Why does it matter?', '--language', 'bg', HARNESS_URL='http://this-mac.example/')
        t = self.talk('lil-jimmy-jim-jams-spoon'); made = t.pop('made')
        self.assertEqual(t, dict(version=1, title="lil jimmy jim-jam's spoon", ask=['Where did it go?', 'Who had it last?', 'Why does it matter?'], language='bg'))
        self.assertRegex(made, r'^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z$')
        self.assertIn('\nhttp://this-mac.example/talk/lil-jimmy-jim-jams-spoon\n', out); self.assertIn('dev:remote', out)
        self.assertEqual(os.listdir(os.path.join(self.root, 'assets', 'talks', 'lil-jimmy-jim-jams-spoon')), ['talk.json'])

    def test_the_phones_address(self):
        os.makedirs(os.path.join(self.root, 'harness'))
        with open(os.path.join(self.root, 'harness', 'phone-url'), 'w') as fh: fh.write('https://my-mac.example.ts.net:8443\n')
        out = self.run_('new', '--title', 'Buns'); self.assertIn('\nhttps://my-mac.example.ts.net:8443/talk/buns\n', out); self.assertNotIn('dev:remote', out)

    def test_names(self):
        for title, slug in (('Buns', 'buns'), ('Buns', 'buns-2'), ('Мой пекар: Zoë!', 'moy-pekar-zoe'), ('中', 'talk'), ('../../etc', 'etc'), ('x' * 100, 'x' * 60)):
            self.run_('new', '--title', title); self.assertEqual(self.talk(slug)['title'], title)
        self.run_('new', '--title', 'Buns', '--slug', 'my-buns'); self.talk('my-buns')
        self.assertIn('already', self.run_('new', '--title', 'Other', '--slug', 'my-buns', code=1)); self.assertEqual(self.talk('my-buns')['title'], 'Buns')

    def test_refused(self):
        for args in (['--title', ' '], ['--title', 'x' * 121], ['--title', 'a', '--slug', '../a'], ['--title', 'a', '--slug', 'A'], ['--title', 'a', '--ask', *'abcdefghi'], ['--title', 'a', '--ask', 'x' * 301]): self.run_('new', *args, code=1)
        self.run_('new', '--title', 'a', '--language', 'xx', code=2); self.assertFalse(os.path.exists(os.path.join(self.root, 'assets')) and os.listdir(os.path.join(self.root, 'assets', 'talks')))


if __name__ == '__main__': unittest.main()
