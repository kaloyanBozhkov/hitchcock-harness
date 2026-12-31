"""Offline tests of the moments, tools/blender/moment.py: the shipped cards hold, against the kit's code as it is; the searches everybody has to
answer alike (moments/search-cases.json; the app's page reads them, too); what is wrong with a card is said in one line; a private one wins,
and may be only for one universe; and a clip that is cut on whole frames, whole or not at all.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_moment.py [-v]
Each case has a library of its own under the studio's scratch.nosync/; it is removed after. The clips need ffmpeg."""
import copy, json, os, shutil, subprocess, sys, tempfile, unittest
from unittest import mock
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import moment as M, style
SCRATCH = os.path.join(style.STUDIO, 'scratch.nosync')
FF, PROBE = os.environ.get('HARNESS_FFMPEG') or 'ffmpeg', os.environ.get('HARNESS_FFPROBE') or 'ffprobe'
CARD = dict(format=1, id='jam-jar', name='The jam jar', kind='effect', means='Nobody admits it.', says=['who ate the jam'], when='A crumb is left.', seconds=[1, 2], goes_with=['thought-bubble'],
            use="nametag(HER, 'Agnes', t=1.0)", knobs=[dict(name='t', does='when')], **{'not': 'Twice.'})


class Moments(unittest.TestCase):
    def setUp(self):
        os.makedirs(SCRATCH, exist_ok=True); self.lib = tempfile.mkdtemp(prefix='moments-', dir=SCRATCH); self.addCleanup(shutil.rmtree, self.lib, True)
        p = mock.patch.dict(os.environ, HARNESS_LIBRARY=self.lib, HARNESS_DRIVE_ROOT=self.lib); p.start(); self.addCleanup(p.stop)

    def put(self, card, folder=None):
        d = os.path.join(self.lib, 'moments', folder or card['id']); os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, 'card.json'), 'w', encoding='utf-8') as fh: fh.write(card if isinstance(card, str) else json.dumps(card))

    def universe(self, i, name, *moments, lib=None, **more):
        d = os.path.join(lib or self.lib, 'universes', i); os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, 'universe.json'), 'w', encoding='utf-8') as fh: json.dump({'format': 1, 'id': i, 'name': name, 'moments': list(moments), **more}, fh)

    def run_(self, *args, code=0):
        r = subprocess.run([sys.executable, os.path.join(HERE, 'moment.py'), *args], capture_output=True, text=True); self.assertEqual(r.returncode, code, r.stdout + r.stderr); return r.stdout + r.stderr

    def test_the_shipped_ones_hold(self):
        cards, faults = M.cards(); self.assertEqual(faults, []); self.assertGreaterEqual(len(cards), 6)
        for i, (c, _) in cards.items():
            self.assertEqual(M.problems(c, cards), [], i); self.assertGreaterEqual(len(c['says']), 6, i)
            for name, _, default in M.knobs(c): self.assertTrue(default is not None or name in ('t', 'width', 'to', 'screen'), (i, name))         # those have to be given
        self.assertIn(f'ok: {len(cards)} moments', self.run_('check'))

    def test_the_searches_the_page_answers_alike(self):
        with open(os.path.join(M.SHIPPED, 'search-cases.json'), encoding='utf-8') as fh: cases = json.load(fh)['cases']
        self.assertGreater(len(cases), 10); cards = [c for c, _ in M.cards()[0].values()]
        for c in cases: got = M.find(c['find'], cards); self.assertEqual(got[0][1]['id'] if got else None, c['first'], c['find'])
        self.assertEqual([c['id'] for _, c in M.find(' ', cards)], sorted(c['id'] for c in cards)); self.assertEqual(M.words("It’s the MÉMOIRES, dressed in wishes; planning a glass piece!"), ['memoir', 'dres', 'wish', 'plan', 'glass', 'piec'])
        out = self.run_('find', 'messages', 'pouring', 'in'); self.assertTrue(out.startswith('letters-pour-in · ')); self.assertIn('not: For one message', out); self.assertIn('clip: none here', out)
        self.assertEqual(self.run_('find', 'a car chase at night').strip(), M.NOTHING)

    def test_the_call_with_the_codes_own_defaults(self):
        out = self.run_('show', 'word-letter-by-letter'); self.assertIn("word_on('KEYS', (0, 2.2, 1.8), 3.0, t0=1.0, spring=0.6)", out); self.assertIn('spring = 0.0: ', out); self.assertIn('\n    width: how wide', out)
        self.assertIn('share = 0.86', self.run_('show', 'title-in-a-frame'))                    # the code has a name for it there
        self.assertIn('there is no moment jam', self.run_('show', 'jam', code=2))

    def test_what_is_wrong_with_a_card(self):
        """against the code: a function or a knob that isn't there, and a moment that doesn't exist"""
        def wrong(**more):
            self.put({k: v for k, v in dict(CARD, **more).items() if v is not None}); r = self.run_('check', 'jam-jar', code=1).strip().split('\n'); self.assertTrue(all('jam-jar' in l for l in r), r); return ' | '.join(l.split('card.json: ', 1)[1] for l in r)
        self.put(CARD); self.assertEqual(self.run_('check', 'jam-jar').strip(), 'ok: 1 moment')
        self.assertEqual(wrong(use="name_tag(HER, 'Agnes', t=1.0)"), 'use: the kit has no name_tag() | knobs: t: nothing in use has it')
        self.assertEqual(wrong(use="R.nametag(HER, 'Agnes', t=1.0)"), 'use: the kit has no method nametag() | knobs: t: nothing in use has it')
        self.assertIn('; there is no at', wrong(use="nametag(HER, 'Agnes', at=1.0)")); self.assertIn('use: word_on() takes word, at, width', wrong(use="word_on(1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13)", knobs=None))
        for use, said in (("nametag()", 'fig is missing; name is missing'), ("R.fade()", 'name is missing; t is missing'), ("word_on('KEYS')", 'at is missing; width is missing'), ("word_on('K', (0, 0, 0), 3, at=2)", 'at is given twice'), ("thinking_shot(HER, 0, 3, pusch=2)", 'there is no pusch'), ("thinking_shot(HER, 0, 3, diag=50)", 'there is no diag')):
            self.assertTrue(wrong(use=use, knobs=None).endswith(said), use)
        for use in ("thinking_shot(HER, 0, 3, handheld=True)", "word_on('K', **more)", "word_on(*these)", "room(PLAN, lamp='on')"):      # shot() takes it; what * and ** hold, and what room() does with it, nobody can tell from here
            self.put({k: v for k, v in dict(CARD, use=use).items() if k != 'knobs'}); self.assertEqual(self.run_('check', 'jam-jar').strip(), 'ok: 1 moment', use)
        shot = dict(CARD, use='thinking_shot(HER, 0, 3)', knobs=[dict(name='handheld', does='whether a hand holds the camera')]); self.put(shot); self.assertEqual(self.run_('check', 'jam-jar').strip(), 'ok: 1 moment'); self.assertRegex(self.run_('show', 'jam-jar'), r'\n    handheld = \S+: whether')      # shot() has it, and thinking_shot() hands it on
        self.assertEqual(wrong(use='thinking_shot(HER, 0, 3)', knobs=[dict(name='diag', does='how wide')]), 'knobs: diag: nothing in use has it')              # that one it sets itself
        self.assertEqual(wrong(knobs=[dict(name='speed', does='how fast')]), 'knobs: speed: nothing in use has it'); self.assertIn('use: is no Python', wrong(use='nametag(')); self.assertIn('use: calls nothing', wrong(use='HER', knobs=None))
        self.assertEqual(wrong(goes_with=['the-lid', 'jam-jar']), 'goes_with: there is no moment the-lid | goes_with: there is no moment jam-jar'); self.assertIn('no use that takes them', wrong(use=None))
        self.assertEqual(wrong(**{'not': 'Not in close_up().'}), 'not: "close_up" is code: say it in plain words, and the rest in build'); self.assertIn('knobs: t: ', wrong(knobs=[dict(name='t', does='a second, or None')])); self.assertIn('build: is a text', wrong(build=['x']))
        story = dict(kind='story', use=None, knobs=None, goes_with=None); self.assertEqual(wrong(**story, beats=[dict(what='all look', seconds=[1, 2], moment='the-lid')]), 'beats: there is no moment the-lid'); self.assertIn('beats: is a list', wrong(**story)); self.assertIn('a story has beats', wrong(kind='story', beats=[dict(what='x', seconds=[1, 1])]))
        for more, said in ((dict(says=[]), 'says: is a list'), (dict(says='jam'), 'says: is a list'), (dict(seconds=[2, 1]), 'seconds: '), (dict(means=' '), 'means: is a text'), (dict(format=2), 'format: is 1'), (dict(id='../x'), 'id: is the name of its folder'), (dict(id='jam-lid'), 'id: is the name of its folder'), (dict(kind='film'), 'kind: '), (dict(colour='red'), 'colour: no part of a card'), (dict(knobs=[dict(name='t')]), 'knobs: is a list')):
            self.put(dict(CARD, **more), 'jam-jar'); self.assertIn(said, self.run_('check', code=1))

    def test_a_way_to_tell_it(self):
        """a story: every beat with its seconds, some of them with a moment that has a call; as long together as the card says"""
        all_ = M.cards()[0]; stories = {i: c for i, (c, _) in all_.items() if c['kind'] == 'story'}; self.assertGreaterEqual(len(stories), 4)
        for i, c in stories.items():
            named = [b['moment'] for b in c['beats'] if 'moment' in b]; self.assertTrue(named, i); self.assertTrue(all(all_[m][0]['kind'] == 'effect' for m in named), i); self.assertLessEqual(max(b['seconds'][1] for b in c['beats']), 3, i)
            least, most = (sum(b['seconds'][k] for b in c['beats']) for k in (0, 1)); self.assertTrue(least - 1 <= c['seconds'][0] <= c['seconds'][1] <= most + 1, (i, least, most))
        out = self.run_('find', 'one is different'); self.assertTrue(out.startswith('the-odd-one-out · ')); self.assertIn('\n    2 to 3 s: the one who can\'t: the bubble comes up and stays empty  (thought-bubble)', out)

    def test_no_name_of_the_owners_goes_out(self):
        """their characters, their films, and whatever else they wrote down; in a shipped card, in any place of it. One's own may have them"""
        films = os.path.join(self.lib, 'assets', 'films', 'the-lost-lid'); os.makedirs(films); lib = os.path.join(self.lib, 'assets', 'library'); d = os.path.join(self.lib, 'moments', 'jam-jar'); self.put(CARD)
        for p, text in (('models/agnes/meta.json', '{"name": "Agnes Marmalade"}'), ('models/bram/meta.json', 'broken'), ('moments/private.txt', 'Spoon Box\n\nof\n')):
            os.makedirs(os.path.dirname(os.path.join(lib, p)), exist_ok=True)
            with open(os.path.join(lib, p), 'w') as fh: fh.write(text)
        with mock.patch.dict(os.environ, HARNESS_LIBRARY=lib):
            self.assertEqual(M.own_names(), ['agnes', 'agnes marmalade', 'bram', 'the lost lid', 'spoon box'])
            ours = lambda **more: [p for p in M.problems(dict(CARD, use="nametag(HER, 'Ines', t=1.0)", **more), {'jam-jar': (CARD, os.path.join(M.SHIPPED, 'jam-jar')), 'thought-bubble': (None, '')}) if 'your own' in p]
            self.assertEqual(ours(), []); self.assertEqual(ours(says=['who ate it, AGNES?', 'the bramble', 'a box']), ['says: "agnes" is a name of your own (one word: when the card only means the word, leave it), and this card goes out with the app'])
            self.assertEqual([p.split(' is ')[0] for p in ours(build='As in The Lost Lid.', knobs=[dict(name='t', does='when the Spoon-Box opens')])], ['knobs: "spoon box"', 'build: "the lost lid"'])
            self.assertEqual([p for p in M.problems(CARD, {'jam-jar': (CARD, d), 'thought-bubble': (None, '')}) if 'your own' in p], [])               # one's own card has Agnes in its call

    def test_the_names_of_the_universes_stay_here_too(self):
        """the ones they had before as well, and the folder's name of one that can't be read"""
        self.universe('sunny-bakery', 'Sunny Bakery', was=['Bun & Co.']); self.universe('moon-radio', 'Moon Radio', format=2)
        self.assertEqual(M.own_names(), ['sunny bakery', 'bun co', 'moon radio'])
        ours = lambda **more: [p.split(' is ')[0] for p in M.problems(dict(CARD, **more), {'jam-jar': (CARD, os.path.join(M.SHIPPED, 'jam-jar')), 'thought-bubble': (None, '')})]
        self.assertEqual(ours(), []); self.assertEqual(ours(when='At the end of every SUNNY-BAKERY reel.', says=['a bun', 'as in Bun & Co.'], build='From Moon Radio.'), ['says: "bun co"', 'when: "sunny bakery"', 'build: "moon radio"'])

    def test_only_for_one_universe(self):
        end = dict(CARD, name='The sign goes up', means='That was us.', says=['the end of a reel', 'how a reel ends']); self.put(dict(end, id='bakery-outro')); self.put(dict(end, id='any-outro', name='The curtain')); self.put(CARD)
        self.universe('sunny-bakery', 'Sunny Bakery', 'bakery-outro', 'long-gone', 'thought-bubble'); self.universe('moon-radio', 'Moon Radio'); find = ('find', 'the', 'end', 'of', 'a', 'reel')
        firsts = lambda out: [b.split(' · ')[0] for b in out.strip().split('\n\n')]
        self.assertEqual(firsts(self.run_(*find))[:2], ['any-outro', 'bakery-outro']); self.assertIn('bakery-outro · The sign goes up\n  only for: Sunny Bakery\n  means: ', self.run_(*find)); self.assertEqual(self.run_(*find).count('only for'), 1)
        its = firsts(self.run_(*find, '--universe', 'moon-radio')); self.assertEqual((its[0], 'bakery-outro' in its), ('any-outro', False)); self.assertEqual(self.run_('find', '--universe', 'sunny-bakery', *find[1:]), self.run_(*find))
        line = 'bakery-outro: That was us.  (only for: Sunny Bakery)\n'; every = self.run_('list'); self.assertIn(line, every); self.assertEqual(self.run_('list', '--universe', 'sunny-bakery'), every); self.assertEqual(self.run_('list', '--universe', 'moon-radio'), every.replace(line, ''))
        self.assertIn('\n  only for: Sunny Bakery\n', self.run_('show', 'bakery-outro')); self.assertNotIn('only for', self.run_('show', 'any-outro') + self.run_('show', 'thought-bubble'))      # a shipped one is for everybody, whatever a list says
        for do in (find, ('list',)): self.assertIn('no universe gone: moon-radio, sunny-bakery', self.run_(*do, '--universe', 'gone', code=2))
        self.universe('moon-radio', 'Moon Radio', format=2); self.assertIn('moon-radio/universe.json cannot be read', self.run_('list')); self.assertNotIn('looked for', self.run_('list')); self.assertIn('; its names are not looked for in the cards\n', self.run_('check')); self.assertIn('cannot be read', self.run_('list', '--universe', 'moon-radio', code=1)); self.assertIn('ok: ', self.run_('check'))

    def test_films_in_another_place_than_the_library(self):
        os.makedirs(os.path.join(self.lib, 'films', 'the-lost-lid'))
        with mock.patch.dict(os.environ, HARNESS_LIBRARY=os.path.join(self.lib, 'far', 'library')): self.assertEqual(M.own_names(), ['the lost lid'])

    def test_a_shipped_one_holds_by_itself(self):
        """also behind one of your own with its name, and without a moment that only you have"""
        ship = os.path.join(self.lib, 'shipped'); os.makedirs(os.path.join(ship, 'jam-jar')); os.makedirs(os.path.join(self.lib, 'films', 'the-lost-lid')); self.put(dict(CARD, goes_with=[])); self.put(dict(CARD, id='my-hat', goes_with=['jam-jar']))
        def check(**more):
            with open(os.path.join(ship, 'jam-jar', 'card.json'), 'w', encoding='utf-8') as fh: json.dump(dict(CARD, **{'goes_with': [], **more}), fh)
            with mock.patch.object(M, 'SHIPPED', ship), mock.patch.object(sys, 'argv', ['moment.py', 'check']), mock.patch('builtins.print') as p, self.assertRaises(SystemExit): M.main()
            return p.call_args[0][0]
        self.assertEqual(check(), 'ok: 2 moments'); card = os.path.join(ship, 'jam-jar', 'card.json')
        self.assertEqual(check(build='As in The Lost Lid.', goes_with=['my-hat']), f'{card}: goes_with: there is no moment my-hat\n{card}: build: "the lost lid" is a name of your own, and this card goes out with the app')

    def test_a_broken_one_is_named_and_the_others_are_there(self):
        self.put('{"format": 1,', 'jam-jar'); out = self.run_('list'); self.assertIn('letters-pour-in: ', out); self.assertIn('jam-jar', out); self.assertIn('does not read', out); self.assertIn('does not read', self.run_('show', 'jam-jar', code=2))

    def test_half_of_the_words(self):
        there = lambda text: bool(M.find(text, [CARD])); self.assertTrue(there('who ate jam')); self.assertTrue(there('ate the last jam yesterday')); self.assertFalse(there('ate the very last yesterday')); self.assertFalse(there('ja'))      # 2 of 4, 1 of 4; whole words only

    def test_what_a_word_counts(self):
        """3 in what it means or says, 2 in its name, 1 in when: the page's test has the same four cards"""
        def one(i, **more): return dict(CARD, id=i, **{**dict(name='The hat', means='A hat.', says=['a hat'], when='Always.'), **more})
        four = [one('a-both-in-when', when='A jam jar.'), one('b-name-and-when', name='The jam', when='A jar.'), one('c-one-in-says', says=['jam']), one('d-both-in-name', name='The jam jar')]
        self.assertEqual([(n, c['id'][0]) for n, c in M.find('jam jar', four)], [(4, 'd'), (3, 'b'), (3, 'c'), (2, 'a')]); self.assertEqual(M.find('jam', [one('x', name='Jam', means='Jam.', says=['jam'], when='Jam.')])[0][0], 3)      # the best place, once

    def test_your_own_wins(self):
        mine = copy.deepcopy(M.cards()[0]['thought-bubble'][0]); mine['means'] = 'What the owner of the jam thinks.'; self.put(mine); self.put(CARD); cards, faults = M.cards()
        self.assertEqual((faults, cards['thought-bubble'][0]['means'], 'jam-jar' in cards), ([], mine['means'], True)); self.assertTrue(self.run_('find', 'who ate the jam?').startswith('jam-jar · '))
        os.makedirs(os.path.join(self.lib, 'moments', 'photos-go-blank')); self.assertIn('photos-go-blank', M.cards()[0])         # a folder that has only a clip


@unittest.skipUnless(shutil.which(FF) and shutil.which(PROBE), 'needs ffmpeg')
class Clip(Moments):
    test_the_shipped_ones_hold = test_the_searches_the_page_answers_alike = test_the_call_with_the_codes_own_defaults = test_what_is_wrong_with_a_card = test_a_broken_one_is_named_and_the_others_are_there = test_half_of_the_words = test_what_a_word_counts = test_a_way_to_tell_it = test_no_name_of_the_owners_goes_out = test_films_in_another_place_than_the_library = test_a_shipped_one_holds_by_itself = test_your_own_wins = test_the_names_of_the_universes_stay_here_too = test_only_for_one_universe = None

    def film(self, size='270x480', sound=True):
        """An upright film: a red second, a green one from frame 24 to 71, blue after that; its lower quarter is white, as captions are"""
        p = os.path.join(self.lib, 'film.mp4'); w, h = map(int, size.split('x')); shots = [('red', 1), ('lime', 2), ('blue', 7)]
        subprocess.run([FF, '-y', '-v', 'error', *(a for c, s in shots for a in ('-f', 'lavfi', '-i', f'color={c}:s={size}:r=24:d={s}')), *(['-f', 'lavfi', '-i', 'sine=300:d=10'] if sound else []), '-filter_complex', f'[0][1][2]concat=n=3,drawbox=0:{h * 3 // 4}:{w}:{h}:white:fill', *(['-map', '3:a'] if sound else []), '-pix_fmt', 'yuv420p', p], check=True); return p

    def colours(self, p):
        """The middle of each frame and of its lowest line, as one letter each"""
        raw = subprocess.run([FF, '-v', 'error', '-i', p, '-vf', 'scale=9:9:flags=neighbor', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-'], capture_output=True, check=True).stdout; at = lambda f, y: raw[f * 243 + (y * 9 + 4) * 3:][:3]; name = lambda c: 'W' if min(c) > 150 else 'RGB'[list(c).index(max(c))]
        return [name(at(f, 4)) + name(at(f, 8)) for f in range(len(raw) // 243)]

    def test_whole_frames_and_no_captions(self):
        out = self.run_('clip', 'thought-bubble', '--from', self.film(), '--at', '1.0', '--to', '3.0', '--top'); p = os.path.join(self.lib, 'moments', 'thought-bubble', 'clip.mp4'); self.assertIn(p, out)
        self.assertEqual(self.colours(p), ['GG'] * 48)                                                                                   # not one of the shot before or after
        for at, to in (('1.02', '3.01'), ('0.99', '2.99')): self.run_('clip', 'thought-bubble', '--from', self.film(), '--at', at, '--to', to, '--top'); self.assertEqual(self.colours(p), ['GG'] * 48, at)
        info = json.loads(subprocess.run([PROBE, '-v', 'error', '-show_streams', '-of', 'json', p], capture_output=True, text=True).stdout)['streams']; self.assertEqual([(s['codec_type'], s.get('width'), s.get('height')) for s in info], [('video', 432, 540), ('audio', None, None)])
        with open(os.path.join(os.path.dirname(p), 'clip.json')) as fh: note = json.load(fh)
        self.assertEqual((note['from'], note['video'], note['at'], note['seconds'], note['sound']), ('film', 'film.mp4', [1.0, 3.0], 2.0, True)); self.assertIn(f'clip: {p}', self.run_('show', 'thought-bubble')); self.assertEqual(sorted(os.listdir(os.path.dirname(p))), ['clip.json', 'clip.mp4'])
        self.run_('clip', 'thought-bubble', '--from', self.film(), '--at', '1', '--to', '3', '--down', '1'); self.assertEqual(set(self.colours(p)), {'GW'})
        self.run_('clip', 'thought-bubble', '--from', self.film('640x360', sound=False), '--at', '1', '--to', '3'); self.assertEqual(len(self.colours(p)), 48)
        with open(os.path.join(os.path.dirname(p), 'clip.json')) as fh: self.assertIs(json.load(fh)['sound'], False)

    def test_refused_and_the_one_that_was_there_stays(self):
        film = self.film(); at = lambda *a: self.run_('clip', 'thought-bubble', '--from', film, *a, code=1); self.run_('clip', 'thought-bubble', '--from', film, '--at', '1', '--to', '3', '--top'); p = os.path.join(self.lib, 'moments', 'thought-bubble', 'clip.mp4')
        with open(p, 'rb') as fh: was = fh.read()
        self.assertIn('0.5 to 6 s long', at('--at', '1', '--to', '8')); self.assertIn('0 to 10.00', at('--at', '9', '--to', '12')); self.assertIn('0 to 10.00', at('--at', '3', '--to', '1')); self.assertIn('--down is 0 to 1', at('--at', '1', '--to', '3', '--down', '2'))
        self.assertIn('there is no video', self.run_('clip', 'thought-bubble', '--from', film + 'x', '--at', '1', '--to', '3', code=1)); self.assertIn('there is no moment', self.run_('clip', 'jam', '--from', film, '--at', '1', '--to', '3', code=2))
        with mock.patch.object(M.shutil, 'disk_usage', lambda p: mock.Mock(free=1e9)), self.assertRaises(SystemExit) as e: M.clip(M.cards()[0]['thought-bubble'][0], film, 1, 3, 0.0)
        self.assertIn('less than 2 GB', str(e.exception)); real = subprocess.run
        def breaks(a, **k):
            if a[0] == FF: open(a[-1], 'wb').close(); raise subprocess.CalledProcessError(1, a)
            return real(a, **k)
        with mock.patch.object(M.subprocess, 'run', breaks), self.assertRaises(SystemExit): M.clip(M.cards()[0]['thought-bubble'][0], film, 1, 2, 0.0)
        with open(p, 'rb') as fh: self.assertEqual(fh.read(), was)
        self.assertEqual(sorted(os.listdir(os.path.dirname(p))), ['clip.json', 'clip.mp4'])

    def test_no_film_and_no_id(self):
        def no(name, *args):
            p = os.path.join(self.lib, name); subprocess.run([FF, '-y', '-v', 'error', *args, p], check=True); self.assertIn(f'{name} is no ', self.run_('clip', 'thought-bubble', '--from', p, '--at', '0', '--to', '1', code=1))
        red = ['-f', 'lavfi', '-i', 'color=red:s=64x64:r=24:d=2']; no('a.png', *red, '-frames:v', '1'); no('raw.h264', *red); no('song.mp3', '-f', 'lavfi', '-i', 'sine=300:d=2'); no('cover.mp3', '-f', 'lavfi', '-i', 'sine=300:d=2', '-i', os.path.join(self.lib, 'a.png'), '-map', '0', '-map', '1', '-disposition:v', 'attached_pic')
        self.assertIn('there is no moment', self.run_('clip', '', '--from', self.film(), '--at', '0', '--to', '1', code=2))

    def test_nothing_is_written_through_a_link(self):
        film, out = self.film(), os.path.join(self.lib, 'elsewhere'); os.makedirs(out); os.makedirs(os.path.join(self.lib, 'moments')); at = ('--from', film, '--at', '1', '--to', '2'); os.symlink(out, os.path.join(self.lib, 'moments', 'thought-bubble'))
        self.assertIn('is a link to another place', self.run_('clip', 'thought-bubble', *at, code=1)); self.assertEqual(os.listdir(out), [])
        os.symlink(self.lib, self.lib + '-link'); self.addCleanup(os.remove, self.lib + '-link')                                       # the library itself may be one
        with mock.patch.dict(os.environ, HARNESS_LIBRARY=self.lib + '-link'): self.run_('clip', 'photos-go-blank', *at)
        self.assertTrue(os.path.isfile(os.path.join(self.lib, 'moments', 'photos-go-blank', 'clip.mp4')))


if __name__ == '__main__': unittest.main()
