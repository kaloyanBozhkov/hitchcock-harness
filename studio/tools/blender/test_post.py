"""Offline tests of the posts, tools/blender/post.py: every command and every refusal, nothing left behind by one that is refused, the old video kept
beside a new one, an old rev, and two writers at once. What the app reads alike is in fixtures/post-cases.json.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_post.py [-v]
Each case has a studio and a library of its own under the studio's scratch.nosync/ (its tools/ and styles/ are links to these); it is removed after.
No Blender, no network."""
import datetime, hashlib, json, os, shutil, subprocess, sys, tempfile, unittest
from unittest import mock
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import post as P, style
SCRATCH = os.path.join(style.STUDIO, 'scratch.nosync')
with open(os.path.join(HERE, 'fixtures', 'post-cases.json'), encoding='utf-8') as fh: CASES = json.load(fh)
MP4 = b'\x00\x00\x00\x20ftypisom' + b'x' * 40
PNG, JPG = b'\x89PNG\r\n\x1a\n' + b'x' * 40, b'\xff\xd8\xff' + b'x' * 40
TEXT = 'One bun. Two bakers.\n\nWho gets it?'


def raw(path):
    with open(path, 'rb') as fh: return fh.read()


class Posts(unittest.TestCase):
    def setUp(self):
        os.makedirs(SCRATCH, exist_ok=True); self.studio = tempfile.mkdtemp(prefix='posts-', dir=SCRATCH); self.addCleanup(shutil.rmtree, self.studio, True)
        for d in ('tools', 'styles', 'moments'): os.symlink(os.path.join(style.STUDIO, d), os.path.join(self.studio, d))
        self.lib = os.path.join(self.studio, 'assets', 'library'); os.makedirs(self.lib)
        env = {k: v for k, v in os.environ.items() if k not in ('HARNESS_LIBRARY', 'HARNESS_DRIVE_ROOT', 'FILM')}
        p = mock.patch.dict(os.environ, {**env, 'HARNESS_LIBRARY': self.lib}, clear=True); p.start(); self.addCleanup(p.stop)
        for i, name in (('sunny-bakery', 'Sunny Bakery'), ('moon-radio', 'Moon Radio')): self.put('assets', 'library', 'universes', i, 'universe.json', data={'format': 1, 'id': i, 'name': name})
        self.video, self.cover = self.put('final cut.mp4', data=MP4), self.put('Cover.PNG', data=PNG)

    def put(self, *path, data='x'):
        p = os.path.join(self.studio, *path); os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p, 'wb') as fh: fh.write(data if isinstance(data, bytes) else (data if isinstance(data, str) else json.dumps(data)).encode())
        return p

    def run_(self, *args, code=0):
        r = subprocess.run([sys.executable, os.path.join(self.studio, 'tools', 'blender', 'post.py'), *args], capture_output=True, text=True, cwd=self.studio)
        self.assertEqual(r.returncode, code, r.stdout + r.stderr); return (r.stdout + r.stderr).strip()

    def made(self, i, **other):
        """The command that makes a post, with other values for some of its flags (None: without it)"""
        flags = {'title': 'The Last Bun', 'video': self.video, 'cover': self.cover, 'caption': TEXT, 'tags': 'baking smallshop cartoon', **other}
        return 'new', i, *(f'--{k}={v}' for k, v in flags.items() if v is not None)

    def bun(self, **other): return self.run_(*self.made('the-last-bun', **other))
    def at(self, *path): return os.path.join(self.lib, 'posts', *path)
    def file(self, i='the-last-bun'): return json.loads(raw(self.at(i, 'post.json')))
    def rev(self, i='the-last-bun'): return hashlib.sha256(raw(self.at(i, 'post.json'))).hexdigest()[:12]
    def tree(self): return {os.path.relpath(os.path.join(d, f), self.lib): raw(os.path.join(d, f)) for d, ds, fs in os.walk(self.lib) for f in [*fs, *ds] if os.path.isfile(os.path.join(d, f))}, sorted(d for d, _, _ in os.walk(self.lib))

    def refused(self, *args, said, code=1):
        before = self.tree(); out = self.run_(*args, code=code); self.assertIn(said, out); self.assertNotIn('Traceback', out); self.assertEqual(self.tree(), before, args)

    # ---- what the app reads alike

    def test_the_cases_the_app_answers_alike(self):
        for c in CASES['files']:
            data = {k: v for k, v in {**CASES['least'], **c.get('with', {})}.items() if v is not None}
            self.put('assets', 'library', 'posts', 'x', 'post.json', data=bytes.fromhex(c['hex']) if 'hex' in c else c.get('text', data))
            there, broken = P.read_posts(); self.assertEqual((len(there), len(broken)), (1, 0) if c['ok'] else (0, 1), (c['what'], broken))
        for c in CASES['captions']: self.assertEqual(P.caption_of(c['raw']), c['kept'])
        for c in CASES['texts']: self.assertEqual(P.post_text(c), c['text'])
        for c in CASES['orders']: self.assertEqual([p['id'] for p in P.in_order(c['posts'])], c['ids'], c['what'])

    # ---- the commands

    def test_new_show_and_list(self):
        self.assertEqual(self.run_('list'), 'no post yet'); self.assertEqual(self.run_('list', '--json'), '[]'); self.assertEqual(self.run_('check'), 'ok: 0 posts')
        self.assertEqual(self.bun(universe='sunny-bakery', tags='#baking, smallshop  #cartoon'), 'ok: The Last Bun (the-last-bun): in sunny-bakery, to post')
        now = self.file(); made = datetime.datetime.fromisoformat(now.pop('created')); self.assertLess(abs((datetime.datetime.now().astimezone() - made).total_seconds()), 60)
        self.assertEqual(now, {'format': 1, 'id': 'the-last-bun', 'title': 'The Last Bun', 'universe': 'sunny-bakery', 'video': 'the-last-bun.mp4', 'cover': 'the-last-bun-cover.png', 'caption': TEXT, 'tags': ['baking', 'smallshop', 'cartoon']})
        self.assertEqual(sorted(os.listdir(self.at('the-last-bun'))), ['post.json', 'the-last-bun-cover.png', 'the-last-bun.mp4']); self.assertEqual(raw(self.at('the-last-bun', 'the-last-bun.mp4')), MP4)
        self.run_(*self.made('night', title='Night', posted='2027-01-02', cover=self.put('c.jpeg', data=JPG), caption=None), '--caption-file', self.put('t.txt', data='\ufeffOn air.\r\n'))
        self.assertEqual((self.file('night')['caption'], self.file('night')['cover'], self.file('night')['posted']), ('On air.', 'night-cover.jpg', '2027-01-02'))
        self.assertEqual(self.run_('list'), 'the-last-bun · The Last Bun · sunny-bakery · to post\nnight · Night · no universe · 2027-01-02')
        for which, ids in (('sunny-bakery', ['the-last-bun']), ('moon-radio', []), ('none', ['night'])): self.assertEqual([p['id'] for p in json.loads(self.run_('list', '--universe', which, '--json'))], ids)
        a = json.loads(self.run_('show', 'the-last-bun', '--json')); self.assertEqual((a['video'], a['rev'], a['posted'], a['text']), ('assets/library/posts/the-last-bun/the-last-bun.mp4', self.rev(), None, TEXT + '\n\n#baking #smallshop #cartoon'))
        out = self.run_('show', 'the-last-bun'); self.assertTrue(out.endswith(a['text']), out); self.assertIn('assets/library/posts/the-last-bun/the-last-bun-cover.png', out); self.assertEqual(self.run_('check'), 'ok: 2 posts')

    def test_what_is_refused_leaves_nothing(self):
        big = self.put('big.mp4', data=MP4)
        with open(big, 'r+b') as fh: fh.truncate(P.VIDEO_MAX + 1)
        bad = (({'title': ' '}, 'is no title'), ({'title': 'x' * 81}, 'longer than 80'), ({'video': 'gone.mp4'}, 'no file gone.mp4'), ({'video': self.put('a.mov', data=MP4)}, 'is an mp4'), ({'video': self.put('a.mp4', data='x' * 40)}, 'is an mp4'),
               ({'video': big}, 'larger than 300 MB'), ({'cover': self.put('a.png', data=b'RIFF\x00\x00\x00\x00WEBP')}, 'a png or jpg'), ({'cover': self.put('b.png', data=PNG + b'x' * P.COVER_MAX)}, 'larger than 10 MB'), ({'caption': ' \n'}, 'needs a caption'),
               ({'caption': 'x' * 2001}, '2,001 characters'), ({'caption': 'One bun\n#baking'}, '#baking is a hashtag'), ({'tags': 'baking cartoon'}, 'exactly 3 tags, and this is 2'), ({'tags': 'a b c d'}, 'this is 4'), ({'tags': 'baking Baking cartoon'}, '#Baking is there twice'),
               ({'tags': 'small-shop a b'}, '"small-shop" is no tag'), ({'tags': '2027 a b'}, '"2027" is no tag'), ({'posted': '2027-02-30'}, 'is no day'), ({'caption': None, 'caption-file': 'gone.txt'}, 'gone.txt cannot be read'), ({'caption': None, 'caption-file': self.put('b.txt', data=b'\xff')}, 'not UTF-8'))
        for other, said in bad: self.refused(*self.made('the-last-bun', **other), said=said)
        self.refused(*self.made('the-last-bun', universe='gone'), said='no universe gone', code=2)
        for i in ('The-Bun', '../bun', '-bun'): self.refused('new', *self.made('x')[2:], '--', i, said='is no id')
        self.assertFalse(os.path.exists(self.at())); self.bun(); self.refused(*self.made('the-last-bun'), said='already')
        for other, said in bad[:-2]: self.refused('set', 'the-last-bun', *(f'--{k}={v}' for k, v in other.items()), said=said)
        self.refused('set', 'the-last-bun', said='say what to change'); self.refused('set', 'the-last-bun', '--title', 'New', '--tags', 'a', said='exactly 3')                 # all of it, or nothing
        for args in (('show',), ('set', '--title', 'x'), ('remove',), ('check',)): self.refused(args[0], 'gone', *args[1:], said='no post gone: the-last-bun', code=2)
        self.refused('list', '--universe', 'gone', said='no universe gone', code=2)

    def test_set(self):
        self.bun(universe='sunny-bakery'); s = ('set', 'the-last-bun'); created = self.file()['created']
        self.run_(*s, '--posted', 'today'); self.assertEqual(self.file()['posted'], datetime.date.today().isoformat()); self.run_(*s, '--posted', '2027-01-02'); self.assertEqual(self.file()['posted'], '2027-01-02')
        self.assertEqual(self.run_(*s, '--posted', 'none', '--universe', 'none', '--title', ' Bun  two ', '--caption', 'New\r\ntext ', '--tags', 'a,b,c'), 'ok: Bun two (the-last-bun): in no universe, to post')
        self.assertEqual(self.file(), {'format': 1, 'id': 'the-last-bun', 'title': 'Bun two', 'video': 'the-last-bun.mp4', 'cover': 'the-last-bun-cover.png', 'caption': 'New\ntext', 'tags': ['a', 'b', 'c'], 'created': created})
        before = self.rev(); self.run_(*s, '--universe', 'none'); self.assertEqual(self.rev(), before)

    def test_a_new_file_stands_beside_the_old_one(self):
        self.bun(); s = ('set', 'the-last-bun'); names = lambda: sorted(os.listdir(self.at('the-last-bun')))
        self.run_(*s, '--video', self.video, '--cover', self.cover); self.assertEqual(len(names()), 3)                                       # the same ones again
        self.run_(*s, '--video', self.put('two.mp4', data=MP4 + b'2'), '--cover', self.put('two.jpg', data=JPG)); self.run_(*s, '--cover', self.put('three.png', data=PNG + b'3'))
        self.assertEqual(names(), ['post.json', 'the-last-bun-2.mp4', 'the-last-bun-cover-2.png', 'the-last-bun-cover.jpg', 'the-last-bun-cover.png', 'the-last-bun.mp4'])
        self.assertEqual((self.file()['video'], self.file()['cover']), ('the-last-bun-2.mp4', 'the-last-bun-cover-2.png')); self.assertEqual(raw(self.at('the-last-bun', 'the-last-bun.mp4')), MP4)

    def test_an_old_rev_is_refused(self):
        self.bun(); old = self.rev(); s = ('set', 'the-last-bun'); self.run_(*s, '--caption', 'One', '--rev', old)
        self.refused(*s, '--caption', 'Two', '--rev', old, said='refused: it was changed in the meantime'); self.refused(*s, '--video', self.put('two.mp4', data=MP4 + b'2'), '--rev', old, said='changed in the meantime')
        self.run_(*s, '--posted', 'today'); self.assertEqual(self.file()['caption'], 'One'); self.run_(*s, '--caption', 'Two', '--rev', self.rev())

    def test_remove_puts_it_aside(self):
        self.bun(); self.assertIn('posts/.removed-the-last-bun-', self.run_('remove', 'the-last-bun')); self.assertEqual(self.run_('list'), 'no post yet')
        aside = next(d for d in os.listdir(self.at()) if d.startswith('.removed-')); self.assertEqual(len(os.listdir(self.at(aside))), 3); self.bun()

    def test_check_names_what_is_missing(self):
        self.bun(universe='moon-radio'); self.run_(*self.made('night')); os.unlink(self.at('the-last-bun', 'the-last-bun.mp4')); shutil.rmtree(os.path.join(self.lib, 'universes', 'moon-radio'))
        out = self.run_('check', code=1); self.assertEqual(out.split('\n'), ['assets/library/posts/the-last-bun/post.json: video: the-last-bun.mp4 is missing', 'assets/library/posts/the-last-bun/post.json: universe: there is no universe moon-radio any more'])
        self.assertEqual(self.run_('check', 'night'), 'ok: 1 post'); self.assertEqual([p['id'] for p in json.loads(self.run_('list', '--universe', 'none', '--json'))], ['night', 'the-last-bun'])
        self.assertIn('it is missing', self.run_('show', 'the-last-bun')); self.run_('set', 'the-last-bun', '--video', self.video, '--universe', 'sunny-bakery'); self.assertEqual(self.run_('check'), 'ok: 2 posts')
        self.put('assets', 'library', 'universes', 'sunny-bakery', 'universe.json', data='{'); self.assertIn('universe: sunny-bakery cannot be read', self.run_('check', code=1)); self.refused('set', 'night', '--universe', 'sunny-bakery', said='cannot be read')

    def test_check_names_what_was_left_over(self):
        self.bun(); self.put('assets', 'library', 'posts', '.new-night-77', 'night.mp4'); self.assertIn('posts/.new-night-77: left over from a post that was not finished', self.run_('check', code=1))
        self.assertEqual(self.run_('check', 'the-last-bun'), 'ok: 1 post'); self.assertEqual(len(self.run_('list').split('\n')), 1); shutil.rmtree(self.at('.new-night-77')); self.assertEqual(self.run_('check'), 'ok: 1 post')

    def test_broken_ones_and_links_are_named(self):
        self.bun(); self.put('assets', 'library', 'posts', 'night', 'post.json', data='{'); self.put('assets', 'library', 'posts', 'empty', 'note.txt'); os.symlink(self.at('the-last-bun'), self.at('linked'))
        out = self.run_('list'); self.assertIn('the-last-bun · The Last Bun', out); self.assertIn('night/post.json cannot be read: not JSON', out); self.assertIn('linked/post.json cannot be read: its folder is a link', out)
        self.assertEqual(len(self.run_('check', code=1).split('\n')), 3)
        for i in ('night', 'linked'): self.refused('set', i, '--title', 'X', said='cannot be read'); self.run_('remove', i)
        self.run_('remove', 'empty'); self.assertEqual(self.run_('check'), 'ok: 1 post')                            # the link went, not what it led to

    # ---- two at once, and no library

    def test_two_writers_at_once(self):
        go = lambda *a: subprocess.Popen([sys.executable, os.path.join(self.studio, 'tools', 'blender', 'post.py'), *a], cwd=self.studio, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        runs = [go(*self.made('the-last-bun')) for _ in range(4)]; said = [p.communicate()[0].decode() for p in runs]; self.assertEqual(sorted(p.returncode for p in runs), [0, 1, 1, 1], said)
        runs = [go('set', 'the-last-bun', *a) for a in (('--title', 'New'), ('--posted', 'today'), ('--tags', 'a b c'), ('--universe', 'moon-radio'), ('--video', self.put('two.mp4', data=MP4 + b'2')), ('--video', self.put('three.mp4', data=MP4 + b'3')))]
        said = [p.communicate()[0].decode() for p in runs]; self.assertEqual([p.returncode for p in runs], [0] * 6, said); now = self.file()
        self.assertEqual((now['title'], now['tags'], now['universe'], 'posted' in now), ('New', ['a', 'b', 'c'], 'moon-radio', True)); self.assertEqual(len([f for f in os.listdir(self.at('the-last-bun')) if f.endswith('.mp4')]), 3)
        self.assertEqual([f for d in ((), ('the-last-bun',)) for f in os.listdir(self.at(*d)) if f.startswith('.')], [])
        self.put('assets', 'library', 'posts', '.lock'); self.refused('set', 'the-last-bun', '--title', 'X', said='being written by somebody else')

    def test_no_library_no_write(self):
        with mock.patch.dict(os.environ, HARNESS_LIBRARY=os.path.join(self.studio, 'gone', 'library')):
            self.assertEqual(self.run_('list'), 'no post yet'); self.assertIn('the library is not there', self.run_(*self.made('x'), code=1)); self.assertFalse(os.path.exists(os.path.join(self.studio, 'gone')))


if __name__ == '__main__': unittest.main()
