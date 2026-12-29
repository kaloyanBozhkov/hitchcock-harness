"""Offline tests of a talk's tool (talk.py): the folder it makes, the link it prints and the list; files written whole and by no link; the
transcript; and a recording that is written down: how far it is, killed halfway, two runs at once, a limit, a language whose model is not
there, words that nobody said.
    PYTHONDONTWRITEBYTECODE=1 python3 tools/voices/test_talk.py [-v]
new, list and write are run with the standard library only, as they promise; hear needs numpy and ffmpeg (skipped without). Whisper never runs:
a stand-in for uv gives each recording the words written beside it. Each case has a studio folder of its own in a temp folder, removed after."""
import json, os, pathlib, shutil, signal, subprocess, sys, tempfile, time, unittest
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

    def test_what_the_phone_did(self):
        T = os.path.join(self.root, 'assets', 'talks', 'a'); os.makedirs(T)
        put = lambda rel, d: pathlib.Path(T, rel).write_text(json.dumps(d), 'utf-8')
        put('talk.json', dict(version=1, title='The dark', made='2026-12-29T10:00:00.000Z')); self.assertIn('nothing recorded yet', self.run_('seen', '--talk', 'a'))
        seen = dict(by='Chrome 143 on iOS 18.5', seconds=87, hidden=[[10, 83]], muted=[[10]], still=[], lock=[[0, 'on'], [10, 'taken back']], dark=dict(pieces=2, bytes=4000), bytes=90000, end='stop')
        put('page.json', dict(rev=0, parts=[dict(part='P01', counts='P01-1', recordings=[dict(id='P01-1', file='recordings/P01-1.m4a', seconds=13.2, seen=seen), dict(id='P01-2', file='recordings/P01-2.m4a', seconds=5, cut=True)])]))
        out = self.run_('seen', '--talk', 'a')
        for x in ('P01-1: 0:13 of sound', 'Chrome 143 on iOS 18.5; ran 1:27; ended: stop', 'out of sight: 0:10 to 1:23; the recorder gave 2 pieces, 4 kB of 90', 'silenced: 0:10 on; page stood still: never', 'screen lock: on at 0:00, taken back at 0:10', 'P01-2: 0:05 of sound, cut off', 'did not say'): self.assertIn(x, out)
        self.assertIn('there is no talk', self.run_('seen', '--talk', 'b', code=1))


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

W = lambda *ws: [dict(text=t, start=a, end=b, type='word', probability=p) for t, a, b, p in ((*w, 0.9)[:4] for w in ws)]


class Transcript(Talks):
    def setUp(self):
        super().setUp(); self.run_('new', '--title', 'The spoon', '--ask', 'Where did it go?', '--slug', 'the-spoon')
        self.dir = os.path.join(self.root, 'assets', 'talks', 'the-spoon'); os.makedirs(os.path.join(self.dir, 'recordings'))
        self.parts = [self.part('P01', 65.2), self.part('P02', 10.0), self.part('P03', 5.0, cut=True)]; self.page()

    def part(self, pid, seconds, language='en', n=1, out=False, **more):
        rec = dict(id=f'{pid}-{n}', file=f'recordings/{pid}-{n}.m4a', take=f'take-{pid}-{n}', seconds=seconds, bytes=1, at='2026-12-01T10:00:00.000Z', language=language, **more)
        return dict(part=pid, counts=rec['id'], recordings=[rec], **({'out': True} if out else {}))

    def page(self, rev=1, **more):
        with open(os.path.join(self.dir, 'page.json'), 'w') as fh: json.dump(dict(version=1, rev=rev, parts=self.parts, **more), fh)

    def words(self, rid, words, language='en', invented=()):
        with open(os.path.join(self.dir, 'recordings', rid + '.stt.json'), 'w') as fh: json.dump(dict(language=language, words=words, invented=list(invented)), fh)

    def read(self, rel='transcript.json'):
        with open(os.path.join(self.dir, rel), encoding='utf-8') as fh: return fh.read() if rel.endswith('.md') else json.load(fh)

    def write(self): self.run_('write', '--talk', 'the-spoon'); return self.read()

    def test_what_is_there(self):
        self.words('P01-1', W(('It', 3.2, 3.4), ('went.', 3.4, 3.9), ('Then', 5.4, 5.6), ('Neve', 5.6, 6.0, 0.2), ('came', 6.0, 6.2), ('Thank', 9.0, 9.5), ('you.', 9.5, 9.9), ('back', 62.0, 62.5)), invented=(5, 6))
        self.words('P02-1', [])
        T = self.write()
        self.assertEqual([(p['part'], p['state']) for p in T['parts']], [('P01', 'written'), ('P02', 'nothing'), ('P03', 'waiting')])
        self.assertEqual(T['parts'][0]['text'], [dict(at=3.2, text='It went.', first=0), dict(at=5.4, text='Then Neve came', first=2), dict(at=62.0, text='back', first=5)])
        self.assertEqual([(w['n'], w['text'], w.get('unsure')) for w in T['parts'][0]['words']], [(0, 'It', None), (1, 'went.', None), (2, 'Then', None), (3, 'Neve', True), (4, 'came', None), (7, 'back', None)])
        self.assertEqual((T['done'], T['complete'], T['rev'], T['asked']), (False, False, 1, ['Where did it go?']))
        md = self.read('transcript.md')
        for has in ('# The spoon\n', 'done: no · complete: no · 2 of 3 parts written down · 1:20', '- Where did it go?', '## Part 1 (P01) · 1:05 · English\n\n[0:03] It went.\n\n[0:05] Then Neve (?) came\n\n[1:02] back\n', '## Part 2 (P02) · 0:10 · English\n\nNo words were heard in it.', '## Part 3 (P03) · 0:05 · English · cut off\n\nNot written down yet.'): self.assertIn(has, md)
        self.assertNotIn('Thank', md); self.assertFalse([f for f in os.listdir(self.dir) if f.startswith('.half')])

    def test_the_one_to_read_is_never_behind(self):
        self.words('P01-1', W(('Yes.', 0, 1))); self.write(); self.parts[0]['out'] = True; self.page(rev=2)
        p = os.path.join(self.dir, 'transcript.md'); os.remove(p); os.makedirs(p); self.run_('write', '--talk', 'the-spoon', code=1); self.assertEqual(self.read()['rev'], 1)       # the app goes by this one, and tries again
        os.rmdir(p); self.assertEqual(self.write()['rev'], 2); self.assertNotIn('Yes.', self.read('transcript.md'))

    def test_why_a_part_stopped(self):
        self.run_('write', '--talk', 'the-spoon', '--stopped', 'P02-1', 'It stopped 3 times.', '--stopped', 'P09-1', 'x'); self.assertEqual([p.get('why') for p in self.read()['parts']], [None, 'It stopped 3 times.', None])
        self.assertIn('## Part 2 (P02) · 0:10 · English\n\nNot written down yet. It stopped 3 times.', self.read('transcript.md'))

    def test_done_and_complete(self):
        for rid in ('P01-1', 'P02-1'): self.words(rid, W(('Yes.', 0, 1)))
        self.page(done='2026-12-01T11:00:00.000Z'); T = self.write(); self.assertEqual((T['done'], T['complete']), (True, False))
        self.parts[2]['out'] = True; self.page(done='2026-12-01T11:00:00.000Z'); T = self.write()
        self.assertEqual((T['complete'], [p['part'] for p in T['parts']], [p['part'] for p in T['left_out']]), (True, ['P01', 'P02'], ['P03'])); self.assertIn('Left out by the owner: part 3 (P03, 0:05). Do not use it.', self.read('transcript.md'))
        os.makedirs(os.path.join(self.dir, '.incoming')); coming = os.path.join(self.dir, '.incoming', 'take-0001.refused.json'); open(coming, 'w').close(); self.assertTrue(self.write()['complete'])

        for name, d in (('notes.json', {}), ('some-notes.json', {'a': 1}), ('take-0001.json', dict(take='other-01', part='P04', ext='m4a', language='en', at='x'))):
            with open(os.path.join(self.dir, '.incoming', name), 'w') as fh: json.dump(d, fh)
            self.assertTrue(self.write()['complete'], name)                                                         # no recording of the page's
        with open(os.path.join(self.dir, '.incoming', 'take-0001.json'), 'w') as fh: json.dump(dict(take='take-0001', part='P04', ext='m4a', language='en', at='x'), fh)
        self.assertFalse(self.write()['complete'])

    def test_the_number_a_person_reads(self):
        self.parts = [self.part('P01', 5.0, out=True), self.part('P03', 185.0), self.part('P04', 7.0)]; self.page(); T = self.write()
        self.assertEqual([(p['n'], p['part']) for p in T['left_out'] + T['parts']], [(1, 'P01'), (2, 'P03'), (3, 'P04')]); md = self.read('transcript.md')
        for has in ('## Part 2 (P03) · 3:05 · English', '## Part 3 (P04) · 0:07', 'Left out by the owner: part 1 (P01, 0:05).'): self.assertIn(has, md)

    def test_a_word_put_right(self):
        raw = W(('Save', 0, 0.4), ('it', 0.4, 0.6), ('to', 0.6, 0.8), ('spoon', 1.0, 1.4, 0.2), ('bocks,', 1.4, 2.0), ('said', 2.2, 2.5), ('jimmyjamjam', 2.6, 3.7, 0.1), ('twice.', 4.0, 4.4)); self.words('P01-1', raw); rec = self.parts[0]['recordings'][0]
        mend = lambda a, b, text, was=None: dict({'from': a, 'to': b}, at=raw[max(a, 0)]['start'], text=text, was=was or ' '.join(w['text'] for w in raw[a:b + 1]))
        rec['mends'] = [mend(3, 4, 'SpoonBox,'), mend(6, 6, 'jimmy jim-jam')]; self.page(rev=2); p = self.write()['parts'][0]
        self.assertEqual(p['text'], [dict(at=0.0, text='Save it to SpoonBox, said jimmy jim-jam twice.', first=0)]); self.assertIn('Save it to SpoonBox, said jimmy jim-jam twice.', self.read('transcript.md'))
        self.assertEqual(p['words'][3], dict(n=3, to=4, text='SpoonBox,', start=1.0, end=2.0, heard='spoon bocks,'))                    # two to one: the time of both
        self.assertEqual(p['words'][5:], [dict(n=6, to=6, text='jimmy', start=2.6, end=3.058, heard='jimmyjamjam'), dict(n=6, to=6, text='jim-jam', start=3.058, end=p['words'][6]['end'], heard='jimmyjamjam'), dict(n=7, text='twice.', start=4.0, end=4.4)])
        self.assertAlmostEqual(p['words'][6]['end'], 3.7); self.assertEqual(self.read('recordings/P01-1.stt.json')['words'], raw)       # Whisper's own stay
        rec['mends'] = []; self.page(rev=3); self.assertIn('Save it to spoon (?) bocks, said jimmyjamjam (?) twice.', (self.write(), self.read('transcript.md'))[1])
        many = W(*[(f'w{k}', k * 0.3, k * 0.3 + 0.3) for k in range(90)]); self.words('P01-1', many); rec['mends'] = [{'from': 84, 'to': 84, 'at': 25.2, 'was': 'w84', 'text': 'Mr. Jim Jam'}]; self.page(rev=4)
        self.assertEqual(len(self.write()['parts'][0]['text']), 1); self.words('P01-1', raw)                                       # its dot ends no paragraph
        # not for these words, or no mend at all: nothing is changed
        for bad in (mend(3, 4, 'SpoonBox', was='spoon box'), mend(7, 9, 'x'), mend(4, 3, 'x'), mend(-1, 0, 'x'), mend(3, 3, '  '), dict(mend(3, 3, 'x'), text=7), {'from': 3}, 'x', None, dict(mend(3, 3, 'x'), **{'from': True}), dict(mend(3, 3, 'x'), at='1')):
            rec['mends'] = [bad]; self.page(rev=4); self.assertEqual([w['text'] for w in self.write()['parts'][0]['words']], [w['text'] for w in raw], bad)

    def test_a_mend_goes_with_its_word(self):
        said = lambda *w: self.words('P01-1', W(*w)); rec = self.parts[0]['recordings'][0]; mend = lambda n, at, was, text, to=None: {'from': n, 'to': n if to is None else to, 'at': at, 'was': was, 'text': text}
        now = lambda: (lambda p: (p['text'][0]['text'], [(w['n'], w['text']) for w in p['words'] if 'heard' in w], p.get('mends_gone')))(self.write()['parts'][0])
        rec['mends'] = [mend(0, 1.0, 'Jimmey', 'Kim'), mend(5, 3.0, 'Agnes,', 'Agnés,'), mend(6, 4.0, 'spoon bocks', 'SpoonBox', to=7)]; self.page()
        said(('Jimmey', 1.0, 1.4), ('told', 1.4, 1.7), ('Jimmey', 1.8, 2.2), ('that', 2.2, 2.5), ('to', 2.6, 2.8), ('Agnes,', 3.0, 3.4), ('spoon', 4.0, 4.4), ('bocks', 4.4, 4.8)); self.assertEqual(now(), ('Kim told Jimmey that to Agnés, SpoonBox', [(0, 'Kim'), (5, 'Agnés,'), (6, 'SpoonBox')], None))
        # written down anew: two words more in front, and one word is another one now
        said(('Well', 0.2, 0.5), ('so', 0.5, 0.8), ('jimmey', 1.2, 1.5), ('told', 1.5, 1.7), ('Jimmey', 1.9, 2.2), ('that', 2.2, 2.5), ('to', 2.6, 2.8), ('a', 2.9, 3.0), ('nest', 3.0, 3.4), ('spoon', 3.8, 4.4), ('bocks.', 4.4, 4.8))
        self.assertEqual(now(), ('Well so Kim told Jimmey that to a nest SpoonBox', [(2, 'Kim'), (9, 'SpoonBox')], [dict(at=3.0, was='Agnes,', text='Agnés,')])); md = self.read('transcript.md'); self.assertIn('[0:03] (the owner put “Agnes,” right here: “Agnés,”.', md); self.assertLess(md.index('Well so Kim'), md.index('(the owner put'))
        # the same word at another time is another word; and two that are near each other stay two
        said(('Well', 0.2, 0.5), ('Jimmey', 1.8, 2.2)); self.assertEqual(now()[:2], ('Well Jimmey', []))
        rec['mends'] = [mend(1, 1.3, 'no', 'yes')]; self.page(); said(('Oh', 0.5, 0.9), ('no', 1.0, 1.2), ('no', 1.3, 1.5), ('no', 1.6, 1.8)); self.assertEqual(now()[:2], ('Oh no yes no', [(2, 'yes')]))

    def test_a_part_done_again_and_another_language(self):
        self.words('P01-1', W(('Old.', 0, 1))); again = self.part('P01', 4.0, n=2); self.parts[0]['recordings'] += again['recordings']; self.parts[0]['counts'] = 'P01-2'; self.page()
        self.assertEqual(self.write()['parts'][0]['state'], 'waiting'); self.words('P01-2', W(('New.', 0, 1))); T = self.write(); self.assertEqual((T['parts'][0]['recording'], T['parts'][0]['text'][0]['text']), ('P01-2', 'New.'))
        self.parts[0]['recordings'][1]['language'] = 'bg'; self.page(); self.assertEqual(self.write()['parts'][0]['state'], 'waiting')         # its words are not Bulgarian ones
        self.words('P01-2', W(('Да.', 0, 1)), language='bg'); self.assertEqual(self.write()['parts'][0]['state'], 'written'); self.assertIn('Bulgarian', self.read('transcript.md'))

    def test_nothing_recorded_and_broken_files(self):
        os.remove(os.path.join(self.dir, 'page.json')); T = self.write(); self.assertEqual((T['parts'], T['complete'], T['rev']), ([], False, 0))
        with open(os.path.join(self.dir, 'page.json'), 'w') as fh: fh.write('{"parts": [')
        self.assertIn('does not read', self.run_('write', '--talk', 'the-spoon', code=1)); self.assertEqual(self.read()['parts'], [])

    def test_no_link_is_followed(self):
        self.words('P01-1', W(('Yes.', 0, 1))); out = pathlib.Path(self.root, 'secret.json'); out.write_text('{"language": "en", "words": [{"text": "secret", "start": 0, "end": 1}]}')
        for rel in ('transcript.md', 'transcript.json', '.transcript.lock', 'recordings/P02-1.stt.json', 'recordings/P02-1.hearing.json'):
            p = os.path.join(self.dir, rel); os.path.exists(p) and os.remove(p); os.symlink(out, p)
            self.assertIn('is a link to another place', self.run_('write', '--talk', 'the-spoon', code=1), rel); os.remove(p); self.assertIn('secret', out.read_text())
        self.assertEqual(self.write()['parts'][0]['state'], 'written')

    def test_no_way_out_of_the_folder(self):
        with open(os.path.join(self.root, 'memo.m4a'), 'w') as fh: fh.write('private')
        for key, value in (('file', '../../../memo.m4a'), ('file', 'recordings/../../x.m4a'), ('file', '/etc/passwd'), ('file', 'recordings/P02-1.m4a'), ('file', ''), ('id', '../x'), ('id', 'P01-1/..'), ('id', 7)):
            self.parts = [self.part('P01', 5.0)]; rec = self.parts[0]['recordings'][0]; rec[key] = value; self.parts[0]['counts'] = rec['id']; self.page()
            for args in (('write',), ('hear', '--take', str(rec['id']))): self.assertIn('page.json does not read', self.run_(args[0], '--talk', 'the-spoon', *args[1:], code=1), (key, value))
        self.assertEqual(sorted(os.listdir(self.root)), ['assets', 'memo.m4a']); sys.path.insert(0, HERE); import talk
        for rel in ('../x', 'a/../../x', '/etc/passwd', 'a//b', './a', ''):
            with self.assertRaises(talk.Linked): talk.own(self.dir, rel)

    def test_no_such_talk(self):
        for slug in ('nobody', '../talks/the-spoon', ''): self.assertIn('no talk', self.run_('write', '--talk', slug, code=1))


try: import numpy
except ImportError: numpy = None
UV = """#!{python}
import json, os, sys, time
a = sys.argv
if '-c' in a:
    open(os.environ['FETCHED'], 'a').write(a[-1] + chr(10)); sys.exit(os.environ.get('NO_NET') and 'no way to huggingface.co')
k = next(i for i, x in enumerate(a) if x.endswith('whisper_words.py')); said = os.path.splitext(a[k + 1])[0] + '.said.json'
S = json.load(open(said)); far = a[a.index('--progress') + 1]
if '--only' in a:
    open(said + '.only', 'w').write(a[a.index('--only') + 1]); json.dump(S.get('second', []), open(a[k + 2], 'w')); sys.exit(0)
open(said + '.ran', 'a').write(json.dumps(a[k + 3:]) + chr(10)); open(said + '.pid', 'w').write(str(os.getpid()))
for heard in S.get('far', []): json.dump(dict(heard=heard, of=100), open(far, 'w')); time.sleep(S.get('step', 1.2))
if S.get('fails'): sys.exit(S['fails'])
json.dump(S['words'], open(a[k + 2], 'w'))
"""


@unittest.skipUnless(numpy, 'needs numpy')
class Hear(Transcript):
    test_what_is_there = test_done_and_complete = test_a_part_done_again_and_another_language = test_nothing_recorded_and_broken_files = test_a_word_put_right = test_a_mend_goes_with_its_word = test_the_number_a_person_reads = test_no_link_is_followed = test_no_such_talk = test_no_way_out_of_the_folder = test_the_one_to_read_is_never_behind = test_why_a_part_stopped = None

    def setUp(self):
        super().setUp(); self.uv = os.path.join(self.root, 'uv')
        with open(self.uv, 'w') as fh: fh.write(UV.format(python=sys.executable))
        os.chmod(self.uv, 0o755); self.hub = os.path.join(self.root, 'hub')
        for m in ('Systran--faster-whisper-small.en',): self.model(m)

    def model(self, name):
        d = os.path.join(self.hub, f'models--{name}', 'snapshots', 'x'); os.makedirs(d); open(os.path.join(d, 'model.bin'), 'w').close()

    def record(self, rid, words, voice=(), room=0.0, seconds=10, rate=48000, loud=9000, **more):
        """A recording with a voice (a tone that swells, and goes up and down) in these stretches, over a room."""
        import wave; n = numpy.arange(rate * seconds); t = n / rate; x = numpy.random.default_rng(1).normal(0, 1, len(n)) * room * 32767
        for a, b in voice: k = (t >= a) & (t < b); x[k] += loud * numpy.sin(2 * numpy.pi * 220 * t[k] + 30 * numpy.sin(2 * numpy.pi * 1.5 * t[k])) * (0.6 + 0.4 * numpy.sin(2 * numpy.pi * 4 * t[k]))
        with wave.open(os.path.join(self.dir, 'recordings', rid + '.m4a'), 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate); w.writeframes(x.astype('<i2').tobytes())
        with open(os.path.join(self.dir, 'recordings', rid + '.said.json'), 'w') as fh: json.dump(dict(words=words, **more), fh)

    def env(self, **more): return {**{k: v for k, v in os.environ.items() if not k.startswith('HARNESS_') or k in ('HARNESS_FFMPEG',)}, 'HARNESS_APP': self.root, 'HARNESS_FILM_REPO': self.root, 'HARNESS_UV': self.uv, 'HF_HUB_CACHE': self.hub, 'FETCHED': os.path.join(self.root, 'fetched'), **more}
    def start(self, rid, *args, **env): return subprocess.Popen([sys.executable, TOOL, 'hear', '--talk', 'the-spoon', '--take', rid, *args], env=self.env(**env), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)

    def hear(self, rid, *args, code=0, **env):
        r = self.start(rid, *args, **env); out = r.communicate(timeout=60)[0]; self.assertEqual(r.returncode, code, out); return out

    def state(self, rid): return self.read(f'recordings/{rid}.hearing.json')
    def ran(self, rid):
        try:
            with open(os.path.join(self.dir, 'recordings', rid + '.said.json.ran')) as fh: return fh.read().splitlines()
        except OSError: return []

    def until(self, what):
        for _ in range(200):
            try:
                if what(): return
            except (OSError, ValueError, KeyError): pass
            time.sleep(0.05)
        self.fail('it did not come to it')

    def test_written_down_and_how_far_it_is(self):
        said = W(('Who', 1.0, 1.3), ('has', 1.3, 1.5), ('it?', 1.5, 2.0)); self.record('P02-1', said, voice=[(1, 2)], room=0.0005, far=[20, 60, 100])
        run = self.start('P02-1'); self.until(lambda: self.state('P02-1')['percent'] >= 60); s = self.state('P02-1')
        self.assertEqual((s['pid'], s['language'], s['tries']), (run.pid, 'en', 1)); self.assertLess(s['since'], s['until'])
        self.assertEqual(self.hear('P02-1', code=75).strip(), 'another run is writing it down')                      # two at once
        out = run.communicate()[0]; self.assertEqual((run.returncode, out), (0, '')); self.assertNotIn('pid', self.state('P02-1'))      # nothing said is printed
        self.assertEqual((self.read('recordings/P02-1.stt.json')['words'], self.read()['parts'][1]['text']), (said, [dict(at=1.0, text='Who has it?', first=0)]))
        self.hear('P02-1'); self.assertEqual(len(self.ran('P02-1')), 1); self.hear('P02-1', '--again'); self.assertEqual(len(self.ran('P02-1')), 2)

    def test_words_nobody_said(self):
        ty = lambda a, p=0.006: (('Thank', a, a + 0.5, p), ('you.', a + 0.5, a + 1, 0.98))
        self.record('P02-1', W(('Hello', 1.0, 1.9), *ty(4), ('and', 6.0, 6.9), *ty(8), ('You', 13.0, 14.0, 0.03)), voice=[(1, 2), (6, 7), (8, 9)], room=0.0005, seconds=16); self.hear('P02-1')
        self.assertEqual(self.read('recordings/P02-1.stt.json')['invented'], [1, 2, 6])                              # with a voice under it, it was said
        p = self.read()['parts'][1]; self.assertEqual(' '.join(q['text'] for q in p['text']), 'Hello and Thank you.'); self.assertEqual(len(self.read('recordings/P02-1.stt.json')['words']), 7)
        self.assertEqual(p['nobody_said'], dict(count=3, where=[dict(at=4.0, text='Thank you.'), dict(at=13.0, text='You')])); self.assertIn('(3 words that Whisper wrote where nobody spoke left out, at 0:04, 0:13; transcript.json has them.)', self.read('transcript.md'))
        for rid, room in (('P01-1', 0.0002), ('P03-1', 0.02)):                                                       # a room alone, also a loud one
            self.record(rid, W(('.', 1.0, 1.2, 0.5), *ty(3), *ty(4), *ty(7)), room=room); self.hear(rid); self.assertEqual(self.read('recordings/%s.stt.json' % rid)['invented'], [1, 2, 3, 4, 5, 6], rid)
        self.assertEqual([p['state'] for p in self.read()['parts']], ['nothing', 'written', 'nothing']); self.assertEqual(self.read()['parts'][0]['nobody_said'], dict(count=6, where=[dict(at=3.0, text='Thank you. Thank you.'), dict(at=7.0, text='Thank you.')]))      # a "." is no word

    def test_what_was_said_stays(self):
        said = lambda rid: [p for p in self.read()['parts'] if p['recording'] == rid][0]; hello = [(f'word{k}', 1 + 0.5 * k, 1.4 + 0.5 * k) for k in range(10)]
        # one sentence, then ten minutes of a phone that was forgotten
        self.record('P01-1', W(*hello, ('You', 375.0, 376.4, 0.033)), voice=[(1, 6)], room=0.001, seconds=606, rate=8000); self.hear('P01-1'); p = said('P01-1')
        self.assertEqual((p['state'], [w['text'] for w in p['words']], p['nobody_said']), ('written', [f'word{k}' for k in range(10)], dict(count=1, where=[dict(at=375.0, text='You')])))
        # a voice that is hardly over the room; and one that is not over it at all, as far as we can tell
        for loud in (40, 5):
            self.record('P02-1', W(*hello), voice=[(1, 6)], room=0.001, loud=loud); self.hear('P02-1', '--again'); self.assertEqual((said('P02-1')['state'], len(said('P02-1')['words'])), ('written', 10), loud); self.assertNotIn('nobody_said', said('P02-1'))
        # "Thank you for watching", said softly: Whisper is unsure of it, and not all but sure of nothing
        real = (('Thank', 7.0, 7.3, 0.21), ('you', 7.3, 7.5, 0.94), ('for', 7.5, 7.7, 0.99), ('watching.', 7.7, 8.1, 0.99)); self.record('P03-1', W(*hello, *real), voice=[(1, 6)], room=0.001); self.hear('P03-1')
        self.assertEqual([w['text'] for w in said('P03-1')['words']][-4:], ['Thank', 'you', 'for', 'watching.']); self.assertIn('Thank (?) you for watching.', self.read('transcript.md'))
        # a sign that stands by itself was said; a mark was not
        self.record('P03-1', W(*hello, ('50', 6.0, 6.2), ('%', 6.2, 6.5), ('&', 6.5, 6.6), ('...', 6.6, 6.7)), voice=[(1, 7)], room=0.001); self.hear('P03-1', '--again'); self.assertEqual([w['text'] for w in said('P03-1')['words']][-3:], ['50', '%', '&'])
        # the "you" of a sentence, however unsure
        self.record('P03-1', W(*hello, ('you', 6.0, 6.3, 0.03), ('know', 6.3, 6.6)), voice=[(1, 6)], room=0.001); self.hear('P03-1', '--again'); self.assertEqual(len(said('P03-1')['words']), 12)

    def sound(self, rid, seconds, words, *layers, **more):
        """A recording made of these, each added where it is: (what, from, to)."""
        import wave; R = 16000; t = numpy.arange(int(R * seconds)) / R; rng = numpy.random.default_rng(3); x = rng.normal(0, 8, len(t))
        def voice(t):                                                                      # syllables of 0.18 s with a pitch that moves, four a second, and a breath of rest now and then
            f = 130 + 25 * numpy.sin(2 * numpy.pi * 0.6 * t); ph = 2 * numpy.pi * numpy.cumsum(f) / R; on = numpy.clip(1.6 * numpy.sin(2 * numpy.pi * 2 * t) ** 2 - 0.2, 0, 1) * (t % 4 < 3.4)
            return 5000 * on * sum(numpy.sin(k * ph) / k for k in range(1, 12))
        make = dict(voice=voice, breath=lambda t: rng.normal(0, 2500, len(t)) * numpy.clip(numpy.sin(2 * numpy.pi * 0.3 * t), 0, 1), rain=lambda t: rng.normal(0, 3000, len(t)),
                    keys=lambda t: sum(rng.normal(0, 14000, len(t)) * numpy.exp(-((t - k) % 100) * 90) * (t >= k) for k in numpy.arange(0, len(t) / R, 0.13)), fridge=lambda t: 2500 * (numpy.sin(2 * numpy.pi * 100 * t) + 0.5 * numpy.sin(2 * numpy.pi * 200 * t)),
                    beeps=lambda t: 9000 * numpy.sign(numpy.sin(2 * numpy.pi * 400 * t)) * (t % 0.5 < 0.05), thumps=lambda t: 12000 * numpy.sin(2 * numpy.pi * 90 * t) * numpy.exp(-(t % 0.8) * 25))
        for what, a, b in layers: k = (t >= a) & (t < b); x[k] += make[what](t[k] - a)
        with wave.open(os.path.join(self.dir, 'recordings', rid + '.m4a'), 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(R); w.writeframes(numpy.clip(x, -32767, 32767).astype('<i2').tobytes())
        with open(os.path.join(self.dir, 'recordings', rid + '.said.json'), 'w') as fh: json.dump(dict(words=words, **more), fh)

    def test_a_voice_without_words_is_named(self):
        said = lambda a, n: W(*[(f'word{k}', a + 0.4 * k, a + 0.4 * k + 0.35) for k in range(n)]); gaps = lambda rid: [p.get('without_words') for p in self.read()['parts'] if p['recording'] == rid][0]
        self.sound('P01-1', 40, said(16, 20) + said(33, 15), ('voice', 1, 39)); self.hear('P01-1'); g = gaps('P01-1'); self.assertEqual(len(g), 2, g)         # at the beginning, and in between
        self.assertAlmostEqual(g[0]['at'], 1.0, delta=0.4); self.assertAlmostEqual(g[0]['to'], 16.0, delta=0.6); self.assertAlmostEqual(g[1]['at'], 24.0, delta=0.6); self.assertAlmostEqual(g[1]['to'], 33.0, delta=1.0)
        md = self.read('transcript.md'); self.assertLess(md.index('[0:01-0:1'), md.index('[0:16] word0')); self.assertLess(md.index('[0:16] word0'), md.index('(a voice, and no words were written down', md.index('[0:16] word0'))); self.assertEqual(md.count('(a voice, and no words'), 2)
        self.sound('P02-1', 12, [], ('voice', 2, 10)); self.hear('P02-1'); self.assertEqual(len(gaps('P02-1')), 1); self.assertNotIn('No words were heard', self.read('transcript.md'))          # not one word in it
        self.sound('P03-1', 12, said(1, 10) + said(7.5, 10), ('voice', 1, 5), ('voice', 7.5, 11.5)); self.hear('P03-1'); self.assertIsNone(gaps('P03-1'))         # words everywhere, and a pause

    def test_words_over_a_beep(self):
        ty = W(('Thanks', 10.0, 11.4, 0.005), ('for', 11.4, 11.4, 0.83), ('watching!', 11.4, 11.4, 0.95)); hello = W(*[(f'word{k}', 1 + 0.4 * k, 1.35 + 0.4 * k) for k in range(20)]); p = lambda: self.read()['parts'][0]
        self.sound('P01-1', 12, hello + ty, ('voice', 1, 9), ('beeps', 9.5, 12)); self.hear('P01-1'); self.assertEqual((len(p()['words']), p()['nobody_said']), (20, dict(count=3, where=[dict(at=10.5, text='Thanks for watching!')])))
        for what in ('voice', 'breath', 'rain'):                                                                     # breath and rain: a whisper sounds like them
            self.sound('P01-1', 12, hello + ty, ('voice', 1, 9), (what, 9.5, 12)); self.hear('P01-1', '--again'); self.assertEqual([w['text'] for w in p()['words']][-3:], ['Thanks', 'for', 'watching!'], what)
        self.sound('P01-1', 12, hello + W(('Beep', 10.0, 11.4, 0.05)), ('voice', 1, 9), ('beeps', 9.5, 12)); self.hear('P01-1', '--again'); self.assertEqual(len(p()['words']), 21)          # no known phrase
        self.sound('P01-1', 12, hello + W(('Thanks', 10.0, 11.4, 0.2), ('for', 11.4, 11.4, 0.83), ('watching!', 11.4, 11.4, 0.95)), ('voice', 1, 9), ('beeps', 9.5, 12)); self.hear('P01-1', '--again'); self.assertEqual(len(p()['words']), 23)      # Whisper is surer

    def test_a_second_try(self):
        said = lambda a, n, p=0.9, name='word': W(*[(f'{name}{k}', a + 0.4 * k, a + 0.4 * k + 0.35, p) for k in range(n)]); part = lambda: self.read()['parts'][0]; only = os.path.join(self.dir, 'recordings', 'P01-1.said.json.only')
        self.sound('P01-1', 30, said(16, 34), ('voice', 1, 29.6), second=said(1.2, 36, name='new')); self.hear('P01-1')
        with open(only) as fh: pieces = [tuple(map(float, p.split('-'))) for p in fh.read().split(',')]
        self.assertGreaterEqual(len(pieces), 3); self.assertTrue(all(0 < b - a <= 7.01 for a, b in pieces), pieces); self.assertEqual([b for _, b in pieces[:-1]], [a for a, _ in pieces[1:]])       # short, and nothing between them
        self.assertEqual([w['text'] for w in part()['words']], [f'new{k}' for k in range(36)] + [f'word{k}' for k in range(34)]); self.assertNotIn('without_words', part()); self.assertEqual(sum(w.get('second', False) for w in self.read('recordings/P01-1.stt.json')['words']), 36)
        # nothing came of it, or nothing that it is sure of: named as before
        for second in ([], said(1.2, 36, p=0.4, name='la')): self.sound('P01-1', 30, said(16, 34), ('voice', 1, 29.6), second=second); self.hear('P01-1', '--again'); self.assertEqual((len(part()['words']), len(part()['without_words'])), (34, 1))
        os.remove(only); self.sound('P01-1', 14, said(1, 32), ('voice', 1, 13.8), second=said(1, 3)); self.hear('P01-1', '--again'); self.assertFalse(os.path.exists(only))                           # words everywhere: no second try

    def test_what_is_no_voice_is_not_named(self):
        said = W(*[(f'word{k}', 1 + 0.4 * k, 1.35 + 0.4 * k) for k in range(20)])
        for what in ('breath', 'rain', 'keys', 'fridge', 'thumps'):
            for words, first in ((said, [('voice', 1, 9)]), ([], [])):
                self.sound('P01-1', 24, words, *first, (what, 9.5, 23)); self.hear('P01-1', '--again'); p = self.read()['parts'][0]; self.assertNotIn('without_words', p, (what, len(words)))
        self.sound('P01-1', 12, said, ('voice', 1, 11.5)); self.hear('P01-1', '--again'); self.assertNotIn('without_words', self.read()['parts'][0])               # 2.5 s: too short to say so

    def test_a_word_is_not_stretched_over_a_pause(self):
        self.record('P02-1', W(('process', 1.0, 7.0), ('ready', 7.0, 7.4), ('-made', 7.4, 8.0)), voice=[(1, 2), (7, 8)], room=0.0005); self.hear('P02-1'); d = self.read('recordings/P02-1.stt.json')
        self.assertEqual(d['words'][0]['end'], 7.0); self.assertAlmostEqual(d['times'][0][1], 2.0, delta=0.1)                       # what Whisper wrote stays
        (p, q), = [r for r in d['rests'] if r[0] < 7 and r[1] > 2]; self.assertAlmostEqual(p, 2.0, delta=0.1); self.assertAlmostEqual(q, 7.0, delta=0.1)       # where a line can be cut out (test_talk_lines.py)
        T = self.read()['parts'][1]; self.assertEqual([p['text'] for p in T['text']], ['process', 'ready-made']); self.assertAlmostEqual(T['words'][0]['end'], 2.0, delta=0.1)

    def test_killed_halfway(self):
        self.record('P02-1', W(('Yes.', 1, 2)), voice=[(1, 2)], far=[10] * 50)
        for tries in (1, 2):
            run = self.start('P02-1'); self.until(lambda: self.state('P02-1').get('tries') == tries and self.state('P02-1')['percent'] == 10); os.killpg(run.pid, signal.SIGKILL); run.communicate()
        self.record('P02-1', W(('Yes.', 1, 2)), voice=[(1, 2)]); self.hear('P02-1'); self.assertEqual((self.state('P02-1')['tries'], self.read()['parts'][1]['state']), (3, 'written'))

    def whisper_runs(self, rid):
        with open(os.path.join(self.dir, 'recordings', rid + '.said.json.pid')) as fh: pid = fh.read()
        stat = subprocess.run(['ps', '-o', 'stat=', '-p', pid], capture_output=True, text=True).stdout.strip(); return bool(stat) and not stat.startswith('Z')

    def test_somebody_elses_programs_are_left_alone(self):
        sys.path.insert(0, HERE); import datetime, platform, talk
        def group(name):
            """A program that goes on in the group of one that is gone; (the group's number, whether the program is still there)."""
            tool = os.path.join(self.root, name); pathlib.Path(tool).write_text('import time; time.sleep(60)'); r = subprocess.run([sys.executable, '-c', 'import os, subprocess, sys; print(os.getpid(), subprocess.Popen(sys.argv[1:], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).pid)', sys.executable, tool], capture_output=True, text=True, start_new_session=True)
            pid, child = map(int, r.stdout.split()); self.addCleanup(lambda: subprocess.run(['kill', '-9', str(child)], capture_output=True))
            def there():
                stat = subprocess.run(['ps', '-o', 'stat=', '-p', str(child)], capture_output=True, text=True).stdout.strip(); return bool(stat) and not stat.startswith('Z')
            return pid, there
        at = lambda ago: (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(seconds=ago)).isoformat().replace('+00:00', 'Z'); long = time.monotonic() + 3600
        mail, there = group('mail.py'); talk.end_the_rest(dict(pid=mail, on=platform.node(), since=at(1))); time.sleep(0.2); self.assertTrue(there())            # the number is a stranger's by now
        pid, there = group('whisper_words.py')
        for before in (dict(on=platform.node(), since=at(long)), dict(on='another-mac', since=at(1)), dict(on=platform.node()), dict(on=platform.node(), since='x')): talk.end_the_rest(dict(before, pid=pid)); time.sleep(0.1); self.assertTrue(there(), before)
        talk.end_the_rest(dict(pid=pid, on=platform.node(), since=at(1))); self.until(lambda: not there())

    def test_two_studios_with_a_talk_of_one_name(self):
        other = os.path.join(self.root, 'other'); self.record('P02-1', W(('Yes.', 1, 2)), voice=[(1, 2)], far=[10] * 3); shutil.copytree(os.path.join(self.root, 'assets'), os.path.join(other, 'assets'))
        runs = [self.start('P02-1'), self.start('P02-1', HARNESS_FILM_REPO=other)]; self.assertEqual([(r.communicate(timeout=60)[0], r.returncode) for r in runs], [('', 0)] * 2)

    def test_killed_alone(self):
        self.record('P02-1', [], far=[10], step=60); tmp = os.path.join(self.root, 'tmp'); os.mkdir(tmp); run = self.start('P02-1', TMPDIR=tmp); self.until(lambda: self.state('P02-1')['percent'] == 10)
        os.kill(run.pid, signal.SIGKILL); run.communicate(); self.assertTrue(self.whisper_runs('P02-1')); self.assertEqual(len(os.listdir(tmp)), 1); old = os.path.join(self.dir, 'recordings', 'P02-1.said.json.pid')
        os.rename(old, old + '.first'); self.record('P02-1', W(('Yes.', 1, 2)), voice=[(1, 2)]); self.hear('P02-1', TMPDIR=tmp); os.replace(old + '.first', old)
        self.until(lambda: not self.whisper_runs('P02-1')); self.assertEqual(os.listdir(tmp), [])                                      # its Whisper is ended, and what it left is cleared away

    def test_too_long_and_whisper_that_fails(self):
        self.record('P02-1', [], far=[10] * 50); run = self.start('P02-1', HARNESS_TALK_SECONDS='2'); run.communicate(timeout=20); s = self.state('P02-1')
        self.assertEqual(s['failed'], 'It took too long, and was stopped.'); self.assertNotIn('pid', s); self.until(lambda: not self.whisper_runs('P02-1'))      # with its children
        self.record('P02-1', [], fails='no space left'); self.hear('P02-1', code=1); s = self.state('P02-1')
        self.assertEqual((s['failed'], s['tries']), ('Whisper did not run on your Mac.', 1)); self.assertIn('no space left', s['detail'])
        self.assertIn('## Part 2 (P02) · 0:10 · English\n\nNot written down yet. Whisper did not run on your Mac.', self.read('transcript.md'))
        self.record('P02-1', W(('Yes.', 1, 2)), voice=[(1, 2)]); self.hear('P02-1', '--again'); self.assertNotIn('failed', self.state('P02-1'))

    def test_another_language(self):
        self.parts[1]['recordings'][0]['language'] = 'bg'; self.page(); self.record('P02-1', W(('Да.', 1, 2)), voice=[(1, 2)])
        with open(os.path.join(self.root, 'free.py'), 'w') as fh: fh.write(f'import shutil, sys, types; free = int(sys.argv.pop(1)); shutil.disk_usage = lambda p: types.SimpleNamespace(free=free); sys.path.insert(0, {HERE!r}); import talk; talk.main()')
        hear = lambda free, **env: subprocess.run([sys.executable, os.path.join(self.root, 'free.py'), str(int(free)), 'hear', '--talk', 'the-spoon', '--take', 'P02-1'], env=self.env(**env), capture_output=True, text=True)
        self.assertEqual(hear(4.9e9).returncode, 1); self.assertEqual(self.state('P02-1')['failed'], 'Bulgarian needs a model of 1.6 GB on your Mac first, and 5 GB free for it. Free some space, then try again.'); self.assertFalse(os.path.exists(os.path.join(self.root, 'fetched')))
        self.assertEqual(hear(9e9, NO_NET='1').returncode, 1); self.assertIn('no way to huggingface.co', self.state('P02-1')['detail']); self.assertEqual(self.ran('P02-1'), [])
        r = hear(9e9); self.assertEqual(r.returncode, 0, r.stderr); self.assertEqual(self.read()['parts'][1]['text'][0]['text'], 'Да.')
        with open(os.path.join(self.root, 'fetched')) as fh: self.assertEqual(fh.read().split(), ['large-v3-turbo'] * 2)
        self.assertIn('"--language", "bg"', self.ran('P02-1')[0]); self.model('mobiuslabsgmbh--faster-whisper-large-v3-turbo'); r = hear(1e9); self.assertEqual(r.returncode, 0, r.stderr)

    def test_what_nobody_foresaw_is_said(self):
        self.record('P02-1', W(('Yes.', 1, 2)), voice=[(1, 2)])
        with open(os.path.join(self.root, 'numpy.py'), 'w') as fh: fh.write("raise ImportError('no numpy here')")                   # another Python than the studio's
        self.hear('P02-1', code=1, PYTHONPATH=self.root); s = self.state('P02-1'); self.assertIn('Run setup.sh', s['failed']); self.assertIn('no numpy here', s['detail']); self.assertEqual(self.ran('P02-1'), [])
        os.remove(os.path.join(self.root, 'numpy.py')); self.record('P02-1', [dict(text='Yes.')]); self.hear('P02-1', code=1); s = self.state('P02-1')         # words without their times
        self.assertEqual(s['failed'], 'Something went wrong while it was written down.'); self.assertIn("KeyError: 'start'", s['detail']); self.assertNotIn('pid', s)

    def test_a_recording_that_is_a_link(self):
        self.record('P02-1', []); p = os.path.join(self.dir, 'recordings', 'P02-1.m4a'); os.rename(p, os.path.join(self.root, 'x.m4a')); os.symlink(os.path.join(self.root, 'x.m4a'), p)
        self.assertIn('is a link to another place', self.hear('P02-1', code=1)); self.assertEqual(self.ran('P02-1'), [])

    def test_no_such_recording(self):
        for rid in ('P02-9', '../page', ''): self.assertIn('no recording', self.hear(rid, code=1))

if __name__ == '__main__': unittest.main()
