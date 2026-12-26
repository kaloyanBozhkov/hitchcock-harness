"""Offline tests of a Blender scene's take (take.py), on a tiny film and a stand-in Blender: a whole take (the clip's streams
and size, its sound in step, its records, card, spend row and job id), the next take, what is refused before a render, a
render that is refused, stopped, killed outright or run twice at once, a landing that failed or was stopped and is done by the next run
(never when the scene has changed since), the quote, the quick look, and an hour as the most on the Mac's runner.
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_take.py [-v]
Needs ffmpeg and ffprobe. Each case makes its film under the studio's scratch.nosync/ (a tone burst for its one line) and
removes it after. BLENDER_BIN is a small Python script that writes what a beauty run of the kit writes (kit/beauty.py,
record()), and does what the film's previz/stand-in.json tells it. lipsync.py is the real one, behind a script that writes down
when it ran, with a Rhubarb that always fails: the mouth follows the loudness."""
import array, fcntl, json, os, re, shutil, signal, socket, subprocess, sys, tempfile, threading, time, unittest
from unittest import mock
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
STUDIO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
import film_video, take
from test_judge_word import EARNED, agreed_on
SCRATCH = os.path.join(STUDIO, 'scratch.nosync')
BLENDER = '''#!%s
import glob, json, os, subprocess, sys, time
a = sys.argv; F = a[a.index('--film') + 1]; script = a[a.index('-P') + 1]
if os.path.basename(script) == 'take_check.py':        # (the numbers of the scene file)
    do = json.load(open(F + '/previz/stand-in.json')); g = a[a.index('--id') + 1]
    if os.environ.get('BLENDER_RUN_LANE') != 'fast': print('take_check: in the line of the renders'); sys.exit(1)
    if do.get('slow_numbers'): open(F + '/previz/pid', 'w').write(str(os.getpid())); time.sleep(do['slow_numbers'])
    if do.get('no_numbers'): print('take_check: the scene file is gone'); sys.exit(1)
    out = a[a.index('--out') + 1] if '--out' in a else '%%s/generations/%%s/takes/take%%s/%%s-take%%s-numbers.json' %% (F, g, a[a.index('--take') + 1], g, a[a.index('--take') + 1])
    import hashlib; clip = a[a.index('--clip') + 1] if '--clip' in a else out.replace('-numbers.json', '-480p.mp4')
    json.dump({'numbers': do.get('numbers', []), 'clip_sha1': hashlib.sha1(open(clip, 'rb').read()).hexdigest()}, open(out, 'w')); open(F + '/previz/counted', 'a').write(' '.join(a[a.index('--id'):]) + '\\n'); sys.exit(0)
G = os.path.basename(script)[:-3]; style = json.load(open(F + '/blender/style.json'))
level = a[a.index('--beauty') + 1]; do = json.load(open(F + '/previz/stand-in.json'))
print('previz kit: beauty', level, flush=True)
if do.get('refuse'): print('previz kit: ' + G + ': ' + do['refuse'], flush=True); sys.exit(1)
d = F + '/previz/' + G + '/beauty'; os.makedirs(d + '/check', exist_ok=True)
if '--check' in a:
    for i in range(6): open(d + '/check/shot%%02d-1.png' %% i, 'w').close(); time.sleep(do.get('still', 0.05))
    print('CHECK DONE'); sys.exit(0)
if do.get('sleep'): open(F + '/previz/pid', 'w').write(str(os.getpid())); time.sleep(do['sleep'])
T = json.load(open(sorted(glob.glob(F + '/previz/' + G + '/' + G + '-previz-take-*.json'))[-1])); T.update(do.get('take', {}))
n = 1 + len([x for x in os.listdir(d) if x.endswith('.mp4')]); mp4 = d + '/%%s-beauty-%%d.mp4' %% (G, n)
short = 1080 if level == 'final' else 480; size = do.get('size') or [short, {1080: 1920, 480: 854}[short]]
subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'color=c=%%s:s=%%dx%%d:r=%%d' %% (do.get('color', 'navy'), *size, T['fps']), '-frames:v', str(T['frames']),
                '-c:v', 'libx264', '-preset', 'ultrafast', '-pix_fmt', 'yuv420p', mp4], check=True)
open(mp4[:-4] + '.blend', 'w').close()
T['beauty'] = dict(level=level, style=dict(id=style['id'], version=style['version']), cast={t: dict(p, rig='auto_weights') for t, p in json.load(open(F + '/blender/cast.json'))['cast'].items()}, background=None,
                   look=None, lipsync=dict(mode='visemes', cues=sorted(os.path.relpath(p, F) for p in glob.glob(F + '/generations/' + G + '/blender/' + G + '-mouth-*.json'))), samples=style['render']['samples_final'], size=size, render_s=T['frames'] * 2.0,
                   blend=os.path.relpath(mp4[:-4] + '.blend', F))
json.dump(T, open(mp4[:-4] + '.json', 'w'))
print('WROTE /somewhere/else' + mp4)
if do.get('break_cards'): open(F + '/review/cards.json', 'w').write('{')
if do.get('block'): os.mkdir(sorted(glob.glob(F + '/generations/S1/takes/take*'))[-1] + '/S1-take1-action.txt')     # (no landing can write it)
''' % sys.executable
LIPSYNC = '''import os, sys
sys.argv[0] = os.environ['LIPSYNC']
F = sys.argv[sys.argv.index('--film') + 1]; G = sys.argv[sys.argv.index('--id') + 1]; d = F + '/generations/' + G + '/blender/'
open(F + '/cues.log', 'a').write('%d %s\\n' % (os.path.exists(d + G + '-dialogue.json'), '--phonetic' in sys.argv))
os.execv(sys.executable, [sys.executable] + sys.argv)
'''
DRIVER = 'import sys; sys.path.insert(0, %r); import take; take.LIPSYNC = sys.argv.pop(1); exec(sys.argv.pop(1)); sys.exit(take.main())' % HERE
SPEND = '| date | stage | service | job id | units | rate | cost | version or take | purpose | the user\'s go |\n' + '|---' * 10 + '|\n'
YES = {'id': 'ASK-previz', 'ask': 'yes', 'at': 'previz', 'title': 'The whole-film previz', 'answer': {'option': 'yes', 'at': '2999-01-01T00:00:00Z'}}
AT = 0.5                                                   # s: where the line's first word is


def rjson(p):
    with open(p, encoding='utf-8') as fh: return json.load(fh)


class Film(unittest.TestCase):
    def setUp(self):
        os.makedirs(SCRATCH, exist_ok=True)
        self.dir = tempfile.mkdtemp(prefix='take-', dir=SCRATCH); self.film = os.path.join(self.dir, 'the-film')
        self.addCleanup(shutil.rmtree, self.dir, True)
        for name, body in (('blender', BLENDER), ('lipsync.py', LIPSYNC)): self.put('../' + name, body)
        os.chmod(self.at('../blender'), 0o755)
        self.put('brief.md', '# The film\n\n- Aspect ratio: 9:16\n- Video: Blender, style cute\n- Judge redos: on · the-film · "yes" · 2026-12-26\n'); agreed_on(self.dir, *EARNED)
        self.put('spend.md', '# Spend\n\n' + SPEND)
        self.cards(YES)
        self.put('previz/scenes/S1.py', '# the scene\n'); self.stand_in()
        os.makedirs(self.at('generations/S1'))
        shutil.copytree(os.path.join(STUDIO, 'styles', 'cute'), self.at('blender'), dirs_exist_ok=True)
        self.put('blender/cast.json', {'cast': {'ANNA': {'cid': 'C01', 'version': 1}}})
        os.makedirs(self.at('audio/lines'))
        subprocess.run(['ffmpeg', '-v', 'error', '-f', 'lavfi', '-i', 'sine=f=440:r=44100:d=0.5', '-af', 'volume=4,adelay=100,apad=pad_dur=0.2', '-ac', '1', self.at('audio/lines/V01.wav')], check=True)
        self.put('audio/lines.json', [dict(id='V01', character='C01', name='Anna', file='audio/lines/V01.wav', text='Not again.', seconds=0.8, speech_start=0.1, speech_end=0.6)])
        self.put('voices/cast.json', {'C01': {'name': 'Anna'}})
        self.previz()

    def at(self, rel): return os.path.join(self.film, rel)
    def put(self, rel, body):
        os.makedirs(os.path.dirname(self.at(rel)), exist_ok=True)
        with open(self.at(rel), 'w', encoding='utf-8') as fh: fh.write(body if isinstance(body, str) else json.dumps(body))
    def cards(self, *cards): self.put('review/cards.json', {'title': 'x', 'sections': [{'heading': 'Previz', 'cards': [{'type': 'group', 'title': 'All', 'cards': list(cards)}]}]})
    def stand_in(self, **do): self.put('previz/stand-in.json', do)

    def previz(self, frames=48, G='S1', n=1, **more):
        script = f'/Users/someone/the-film/previz/scenes/{G}.py'     # (a previz made on the Mac: its folder there)
        shots = [dict(id='1', t0=0.0, t1=0.99, board='medium of Anna'), dict(id='2', t0=0.99, t1=frames / 24, board='close-up of Anna')]
        self.put(f'previz/{G}/{G}-previz-take-{n}.json', dict(dict(generation=G, take=n, fps=24, frames=frames, duration=frames / 24, ratio='9:16', shots=shots,
                 shot_plan=[dict(label=s['id'], t0=s['t0'], t1=s['t1']) for s in shots], moves=[dict(who='ANNA', what='shrugs', t=[1.2, 1.5])],
                 lines=[dict(who='ANNA', text='Not again.', t=[AT, 1.0])], script=script,
                 built_from={script: self.sha(f'previz/scenes/{G}.py')}), **more))

    def sha(self, rel):
        with open(self.at(rel), 'rb') as fh: return take.hashlib.sha256(fh.read()).hexdigest()[:16]
    def harness(self, **answer):
        """a cut with the scene's two planned shots, and an app that gives every drop into it this answer; the drops' notes"""
        clips = [dict(id=f'p{i}', at=i, out=1, plan='shot', scene='S1', **{'in': 0}) for i in (0, 1)]
        self.put('cut/working.json', dict(rev=1, fps=24, markers=[], tracks=[dict(id='V1', kind='video', clips=clips), dict(id='A1', kind='audio', clips=[])]))
        notes, over = [], threading.Event(); self.addCleanup(over.set)
        def app():
            while not over.wait(0.05):
                d = self.at('cut/alma')
                for x in sorted(os.listdir(d)) if os.path.isdir(d) else []:
                    if x.endswith('.json') and not x.endswith('.answer.json') and not os.path.exists(f'{d}/{x[:-5]}.answer.json'):
                        notes.append(rjson(f'{d}/{x}')['note']); self.put(f'cut/alma/{x[:-5]}.answer.json', answer)
        threading.Thread(target=app, daemon=True).start()
        return notes

    def env(self, **more):
        return dict(os.environ, PYTHONDONTWRITEBYTECODE='1', BLENDER_BIN=self.at('../blender'), BLENDER_RUN_PREFIX=self.at('../line'),
                    BLENDER_RUN_LOG=self.at('../runs.log'), MEM_CHECK='0', HARNESS_DIR=self.at('../harness'), HARNESS_UV='/nowhere/uv',
                    LIPSYNC=take.LIPSYNC, RHUBARB_BIN='/bin/false', **more)
    patch = ''                                              # Python the run does first
    def start(self, *args, G='S1'):
        return subprocess.Popen([sys.executable, '-c', DRIVER, self.at('../lipsync.py'), self.patch, '--film', self.film, '--id', G, *args], env=self.env(),
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
    def take(self, *args, **kw):
        p = self.start(*args, **kw); out = p.communicate(timeout=120)[0]
        return p.returncode, out
    def ok(self, *args, **kw):
        code, out = self.take(*args, **kw); self.assertEqual(code, 0, out); return out
    def refused(self, words, code=1):
        got, out = self.take()
        self.assertEqual(got, code, out); self.assertIn(words, out.strip().splitlines()[-1])
    def folder(self, n): return self.at(f'generations/S1/takes/take{n}')
    def names(self, n): return sorted(os.listdir(self.folder(n)))
    def takes(self): return sorted(os.listdir(self.at('generations/S1/takes'))) if os.path.isdir(self.at('generations/S1/takes')) else []
    def why(self, n):
        with open(os.path.join(self.folder(n), 'failed.txt')) as fh: return fh.read().strip()
    def rows(self):
        with open(self.at('spend.md'), encoding='utf-8') as fh: return [l for l in fh if 'Blender (local)' in l]
    def until(self, what, seconds=20):
        end = time.time() + seconds
        while not what():
            self.assertLess(time.time(), end, 'nothing happened'); time.sleep(0.05)

    def rendering(self):
        """a run that has reached its render, and the stand-in Blender's process id"""
        self.stand_in(sleep=60); p = self.start()
        self.until(lambda: os.path.exists(self.at('previz/pid')) and os.path.getsize(self.at('previz/pid')))
        with open(self.at('previz/pid')) as fh: pid = int(fh.read())
        os.remove(self.at('previz/pid')); self.stand_in()
        return p, pid
    def gone(self, pid):
        def dead():
            try: os.kill(pid, 0)
            except ProcessLookupError: return True
            try:
                with open(f'/proc/{pid}/stat') as fh: return fh.read().rsplit(')', 1)[1].split()[0] == 'Z'   # (a container may not reap it)
            except OSError: return False
        self.until(dead)

    # ---- a take

    def test_a_whole_take(self):
        self.ok()
        d = self.folder(1); clip = os.path.join(d, 'S1-take1-480p.mp4')
        self.assertEqual([n for n in self.names(1) if not n.startswith('check')], ['S1-take1-480p.mp4', 'S1-take1-action.txt', 'S1-take1-numbers.json', 'S1-take1-render.json',
                         'S1-take1-run.json', 'S1-take1-sent.json', 'S1-take1.jobid', 'cuts.json'])
        self.assertEqual(rjson(os.path.join(d, 'S1-take1-run.json'))['cues_sha1'], {'generations/S1/blender/S1-mouth-C01.json': take.filehash.sha1(self.at('generations/S1/blender/S1-mouth-C01.json'))})      # (judge_pack.py: whose letters)
        s = {x['codec_type']: x for x in json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_streams', '-of', 'json', clip], capture_output=True).stdout)['streams']}
        v, a = s['video'], s['audio']
        self.assertEqual((v['codec_name'], v['pix_fmt'], v['width'], v['height'], v['nb_frames'], a['codec_name']), ('h264', 'yuv420p', 1080, 1920, '48', 'aac'))
        self.assertAlmostEqual(float(a['duration']), 2.0, delta=0.002)
        with open(os.path.join(d, 'S1-take1.jobid')) as fh: job = fh.read().strip()
        self.assertIsNone(film_video.not_blender_job(job))
        self.assertEqual(rjson(os.path.join(d, 'cuts.json')), {'cuts': [1.0]})
        sent = rjson(os.path.join(d, 'S1-take1-sent.json')); st = sent['settings']
        self.assertEqual((sent['model'], sent['job_id'], sent['spend'], sent['differences']), ('blender', job, {'row': True, 'cost': '0 cr'}, []))
        self.assertEqual((st['resolution'], st['samples'], st['script'], st['previz_take'], st['final']),
                         ('1080p', rjson(self.at('blender/style.json'))['render']['samples_final'], 'previz/scenes/S1.py', 'previz/S1/S1-previz-take-1.json', False))
        self.assertIn('ANNA: "Not again."', sent['prompt']['text'])
        row = [c.strip() for c in self.rows()[0].strip().strip('|').split('|')]
        self.assertEqual((len(self.rows()), row[2:4], row[6], 'ASK-previz' in row[9]), (1, ['Blender (local) · EEVEE 1080p', job], '0 cr', True))
        card = rjson(self.at('review/cards.json'))['sections'][0]['cards'][0]
        self.assertEqual((card['file'], card['sub']), (os.path.relpath(clip, self.film), 'Blender · 2.0 s · 1080x1920 · 0 credits'))
        with open(self.at('cues.log')) as fh: self.assertEqual(fh.read(), '1 False\n')      # the cues, after the track

    # ---- made again after the judge (judge_redo.py; the stop rules are in test_judge_redo.py)

    def judged(self, n, grade='really bad'):
        """the judge's report on take n: nobody moves in frames 5 to 40"""
        self.put(f'qc/take-S1-r{n}.json', dict(take=n, look=2, grade=grade, inputs=[dict(sha1=take.filehash.sha1(os.path.join(self.folder(n), f'S1-take{n}-480p.mp4')))], misses=[dict(id='frozen', fault='frozen', where='shot 1', title='She stands like a statue.', fix='A gesture.', open=True, severity='really bad')],
                 answers=[dict(fault='frozen', grade='really bad', frames=[5, 40])]))
    def redo(self, *args): return subprocess.run([sys.executable, os.path.join(HERE, 'judge_redo.py'), *args, '--film', self.film, '--id', 'S1'], env=self.env(), capture_output=True, text=True)
    def runs(self): return len([x for x in os.listdir(self.at('previz/S1/beauty')) if x.endswith(('.mp4', '.json'))]) if os.path.isdir(self.at('previz/S1/beauty')) else 0

    def test_a_redo_changes_something_and_there_is_no_third(self):
        self.assertEqual(self.ok().strip().splitlines()[-1], 'judge due: S1 take 1'); self.judged(1); one = {n: self.sha(f'generations/S1/takes/take1/{n}') for n in self.names(1)}
        again = lambda n, *more: self.take('--redo-of', str(n), *more); last = lambda out: out.strip().splitlines()[-1]
        code, out = again(1); self.assertEqual((code, self.takes()), (1, ['take1'])); self.assertIn('was not started', last(out))
        p = self.redo('start', '--change', 'she waves'); self.assertEqual(p.returncode, 0, p.stderr); was = self.runs()
        code, out = again(1); self.assertEqual((code, self.runs(), self.takes()), (1, was, ['take1']), out); self.assertIn('nothing was changed since take 1', last(out))        # refused before any render
        def change(text, n): self.put('previz/scenes/S1.py', text); p = self.redo('changed'); self.assertEqual(p.returncode, 0, p.stderr); self.previz(n=n)
        self.put('previz/scenes/S1.py', '# the user was here\n'); self.previz(n=2); code, out = again(1); self.assertEqual((code, self.runs()), (1, was)); self.assertIn("nobody said that this is the redo's own change", last(out))
        change('# the scene, a comment more\n', 2); code, out = again(1); self.assertEqual((code, self.takes(), self.runs()), (1, ['take1'], was), out); self.assertIn('the 480p look shows take 1 again', last(out))      # …and by the look, which leaves one clip to see
        self.assertTrue(os.path.isfile(self.at('blender/S1/S1-look-missed.mp4'))); self.assertEqual(self.redo('start', '--change', 'she waves at him').returncode, 0)
        self.stand_in(color='olive'); code, out = again(1, '--method', 'loudness'); self.assertEqual(code, 0, out); self.assertEqual(last(out), 'judge due: S1 take 2')
        R = rjson(os.path.join(self.folder(2), 'S1-take2-redo.json')); self.assertEqual((R['replaces'], R['change'], R['faults'], R['went_in']), (1, 'she waves at him', ['frozen'], 'script (S1.py), cues (S1-mouth-C01.json)')); self.assertIn('differs from take 1 by', R['look'])
        self.assertEqual({n: self.sha(f'generations/S1/takes/take1/{n}') for n in one}, one); self.assertIn('take 1 made again', self.rows()[1]); self.assertIn('judge · take 2', self.redo('next').stdout)
        self.assertEqual(rjson(os.path.join(self.folder(2), 'S1-take2-run.json'))['flags'], ['--method', 'loudness'])
        # the second one fails at its look: it goes on from the files
        self.judged(2); self.assertIn('--method loudness goes on', self.redo('start', '--change', 'she turns').stdout); change('# she turns\n', 3); self.stand_in(refuse='no room')
        code, out = again(2); self.assertEqual((code, self.takes()), (1, ['take1', 'take2']), out); self.assertIn('started: she turns', self.redo('next').stdout)
        self.stand_in(color='red'); code, out = again(2); self.assertEqual(code, 0, out); self.judged(3)
        self.assertEqual(rjson(os.path.join(self.folder(3), 'S1-take3-run.json'))['flags'], ['--method', 'loudness'])                        # (what mended take 2 stays)
        self.assertIn('S1: ask · take 3 · 2 redos were made', self.redo('next').stdout); p = self.redo('start', '--change', 'a third'); self.assertEqual(p.returncode, 1); self.assertIn('take.py --user-asked', p.stderr)
        self.put('blender/S1/S1-redo.json', dict(replaces=3)); self.put('generations/S1/takes/take3/S1-take3-redo.json', dict(replaces=2)); was = self.runs()                # (a record that lost its reason)
        code, out = again(3); self.assertEqual((code, self.runs(), self.takes()), (1, was, ['take1', 'take2', 'take3'])); self.assertIn('2 redos were made', last(out)); self.assertTrue(last(out).endswith('If the user asked for this take, run it again with --user-asked'), last(out))
        out = self.ok(); self.assertIn('written down as number 3 in a row, made after take 3. --method loudness goes on', out); self.assertIn('S1 take 4 counts as redo number 3 in a row. A take the user asks for is made with --user-asked', out.strip().splitlines()[-4:])
        self.assertEqual(rjson(os.path.join(self.folder(4), 'S1-take4-run.json'))['flags'], ['--method', 'loudness']); self.judged(4); self.assertIn('S1: ask · take 4 · 3 redos were made', self.redo('next').stdout)      # a plain run is never refused, and never starts the count again
        self.assertNotIn('in a row', self.ok('--user-asked')); self.judged(5); self.assertIn('S1: redo · take 5', self.redo('next').stdout)      # the user can always ask for one

    def test_a_redo_is_put_in_the_film_by_the_user_alone(self):
        """the boards are in the cut again (the user undid take 1's place, or it never had one): no redo takes it, not even one the next run lands"""
        notes = self.harness(taken=True, rev=2); self.ok(); self.assertEqual(len(notes), 1); shutil.rmtree(self.at('cut/alma')); self.judged(1)
        self.assertEqual(self.redo('start', '--change', 'she waves').returncode, 0); self.put('previz/scenes/S1.py', '# she waves\n'); self.redo('changed'); self.previz(n=2); self.stand_in(color='olive')
        self.patch = 'real = take.beauty\ndef beauty(F, *a):\n    out = real(F, *a); take.write(F + "/blender/S1/S1-hold.json", dict(take=1, words="I like it")); return out\ntake.beauty = beauty'
        code, out = self.take('--redo-of', '1'); self.assertEqual((code, self.takes()), (1, ['take1']), out); self.assertIn('the user said to leave it ("I like it")', out); os.remove(self.at('blender/S1/S1-hold.json'))      # said while the look was rendered
        self.patch = 'real = take.run\ndef run(cmd, quiet=False):\n    if take.LAND in cmd: raise take.Stopped("the run was stopped")\n    return real(cmd, quiet)\ntake.run = run'
        code, out = self.take('--redo-of', '1'); self.assertEqual(code, 1, out); self.assertFalse(os.path.exists(os.path.join(self.folder(2), 'S1-take2-480p.mp4')))
        self.patch = ''; out = self.ok('--redo-of', '1'); self.assertIn('landing it now, nothing is rendered', out); self.assertIn("it is not put in the film, that is the user's to do", out)
        self.assertEqual((self.takes(), len(notes), rjson(self.at('blender/S1/S1-redo.json'))['take']), (['take1', 'take2'], 1, 2))

    HAND = dict(name='hand_depth', who='ANNA', fault='hand-through-body', value=0.05, limit=0.02, unit='m', ok=False, frame=9, frames=[[8, 12]])
    def test_the_numbers_of_a_take_and_of_its_redos_look(self):
        """measured after the landing, and they never unmake it; a redo for a fault with a number has to bring the number within its limit in the look"""
        self.stand_in(numbers=[self.HAND, dict(self.HAND, name='jump', ok=True)]); out = self.ok().strip().splitlines(); self.assertEqual((out[-2:], self.takes()), (['numbers: 1 hold, 1 past their limit: hand_depth (ANNA, frame 9)', 'judge due: S1 take 1'], ['take1']))
        R = dict(take=1, grade='really bad', inputs=[dict(sha1=take.filehash.sha1(os.path.join(self.folder(1), 'S1-take1-480p.mp4')))], misses=[dict(id='h', fault='hand-through-body', where='shot 1', title='Her hand goes in.', fix='Another.', open=True, severity='really bad')], answers=[dict(fault='hand-through-body', grade='really bad', frames=[8, 9])])
        self.put('qc/take-S1-r1.json', R); self.assertEqual(self.redo('start', '--change', 'the hand higher').returncode, 0); self.put('previz/scenes/S1.py', '# higher\n'); self.redo('changed'); self.previz(n=2)
        self.stand_in(color='olive', numbers=[self.HAND]); code, out = self.take('--redo-of', '1'); self.assertEqual((code, self.takes()), (1, ['take1']), out); self.assertIn('the picture changed, but by the numbers of the 480p look hand_depth of ANNA is 0.05 at frame 8 (limit 0.02): the change missed the fault', out)
        with open(self.at('previz/counted')) as fh: self.assertIn('--blend', fh.read().splitlines()[-1])
        self.assertEqual(self.redo('start', '--change', 'no hand at all').returncode, 0); self.stand_in(color='olive', numbers=[dict(self.HAND, value=0.02, frames=[[30, 34]])]); self.assertIn('and its numbers hold there', self.ok('--redo-of', '1')); self.assertFalse(os.path.exists(self.at('blender/S1/S1-look-numbers.json')))
        self.assertEqual(rjson(os.path.join(self.folder(2), 'S1-take2-run.json'))['blend_sha1'], take.filehash.sha1(self.at(rjson(self.at(rjson(os.path.join(self.folder(2), 'S1-take2-run.json'))['beauty'][:-4] + '.json'))['beauty']['blend'])))      # (whose scene file it is)
        self.stand_in(no_numbers=True); out = self.ok('--user-asked'); self.assertIn('numbers: not measured (take_check: the scene file is gone)', out); self.assertIn('S1 take 3 landed', out)

    def test_numbers_that_never_come(self):
        """a check that hangs is stopped, the take has landed, and the judge is due"""
        self.patch = 'take.COUNTING = 1.5'; self.stand_in(slow_numbers=60); t = time.time(); out = self.ok(); self.assertLess(time.time() - t, 45)
        self.assertIn('numbers: not measured (stopped after 0.025 minutes)', out); self.assertEqual(out.strip().splitlines()[-1], 'judge due: S1 take 1')
        with open(self.at('previz/pid')) as fh: self.gone(int(fh.read()))

    def test_the_sound_is_in_step(self):
        self.ok()
        r = subprocess.run(['ffmpeg', '-v', 'error', '-i', os.path.join(self.folder(1), 'S1-take1-480p.mp4'), '-f', 's16le', '-ac', '1', '-ar', '48000', '-'], capture_output=True)
        a = array.array('h', r.stdout); loud = next(i for i, x in enumerate(a) if abs(x) > 1000) / 48000
        self.assertAlmostEqual(loud, AT, delta=0.004)      # a tenth of a frame

    def test_the_next_run_makes_the_next_take(self):
        self.ok(); clip = os.path.join(self.folder(1), 'S1-take1-480p.mp4'); was = os.stat(clip).st_mtime_ns
        self.previz()                                       # (a previz made again after the yes holds only the first take)
        os.utime(self.at('previz/S1/S1-previz-take-1.json'), (4e10, 4e10))
        self.ok()
        self.assertEqual((self.takes(), len(self.rows()), os.stat(clip).st_mtime_ns), (['take1', 'take2'], 2, was))
        self.assertIn('S1-take2-480p.mp4', self.names(2))

    def test_landed_but_not_on_the_timeline(self):
        notes = self.harness(taken=False, why='the cut is locked')
        code, out = self.take()
        self.assertEqual((code, len(notes)), (3, 1), out); self.assertIn('the cut is locked', out)
        self.assertTrue(rjson(os.path.join(self.folder(1), 'S1-take1-run.json'))['landed'])

    def test_a_stop_during_the_checks_says_the_take_has_landed(self):
        self.patch = 'def cut(*a): raise take.Stopped("the run was stopped")\ntake.verify = cut'
        self.assertIn('checks: not finished (the run was stopped); the take has landed', self.ok())
        self.assertNotIn('failed.txt', self.names(1))

    # ---- refused before anything is made

    def test_the_yes_on_the_previz(self):
        no = dict(YES, answer=None)
        for cards, words in (((), 'no yes on the previz is on file'), ((no,), 'still waits'), ((dict(YES, answer={'option': 'no', 'at': '2999-01-01'}),), 'is no yes'),
                             ((dict(YES, answer='replaced by ASK-2'),), 'is no yes'), ((dict(YES, **{'for': ['S2']}),), 'no yes on the previz'),
                             ((dict(YES, at='edit'),), 'no yes on the previz'), ((YES, dict(no, id='ASK-2', updated='2999-02-01')), 'still waits'),
                             ((dict(YES, answer={'option': 'yes', 'at': '2020-01-01'}),), 'was made after the user\'s yes')):
            with self.subTest(words=words, cards=cards):
                self.cards(*cards); self.refused(words)
        self.assertEqual((self.takes(), self.rows()), ([], []))
        self.cards(no); self.put('../harness/answers.json', {'the-film': {'ASK-previz': {'option': 'yes', 'at': '2999-01-01T00:00:00Z', 'kind': 'yes'}}})
        self.ok()                                           # the click alone, before Alma marks the card

    def test_what_a_card_is_about(self):
        for text, about in (('The whole-film previz v2', 'S1 S2 S3 S2b'), ('S1 to S3: the previz', 'S1 S2 S3 S2b'), ('S1–S2', 'S1 S2'), ('S1 and S3', 'S1 S3'),
                            ('FIX-S1-door', ''), ('FIX-door-S1 and S2', 'S2'), ('S2.1', '')):
            with self.subTest(text=text): self.assertEqual([g for g in ('S1', 'S2', 'S3', 'S2b') if take.covers(text, g)], sorted(about.split(), key='S1 S2 S3 S2b'.split().index))

    def test_a_helper_script_that_went(self):
        self.put('previz/scenes/moves.py', 'x'); self.previz(built_from={'/Users/someone/the-film/previz/scenes/moves.py': self.sha('previz/scenes/moves.py'),
                                                                       '/Users/someone/tools/previz/other.py': 'not on this machine'})
        with mock.patch.object(take, 'on_runner', lambda: False): self.assertTrue(take.scene_script(self.film, 'S1', self.at('previz/S1/S1-previz-take-1.json'), None))
        os.remove(self.at('previz/scenes/moves.py')); self.refused('moves.py changed or went after S1-previz-take-1')

    def test_a_line_recorded_or_changed_after_the_previz(self):
        """the previz's acting follows its lines' sound (`heard`, kit/talk.py): a take on another sound would act another scene"""
        take.dialogue(self.film, 'S1'); line = take.track(self.film, 'S1')['lines'][0]; at = lambda: dict({k: line[k] for k in ('who', 'text', 't', 'sha1', 'offset', 'speech')})
        late = '"Not again.": recorded or changed after S1-previz-take-1'; records = rjson(self.at('audio/lines.json'))
        self.previz(heard=[dict(who='ANNA', text='Not again.', t=line['t'], sha1=None)]); self.refused(late)              # timed from its text then, recorded since
        self.previz(heard=[at()]); take.dialogue(self.film, 'S1')                                                         # as it was
        self.put('audio/lines.json', records + [dict(records[0], id='V02', text='Another line.')]); take.dialogue(self.film, 'S1')      # another line is no change of this one
        self.put('audio/lines.json', [dict(records[0], speech_start=0.15)]); self.refused(late)
        self.put('audio/lines.json', records)
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-f', 'lavfi', '-i', 'sine=f=300:r=44100:d=0.8', '-ac', '1', self.at('audio/lines/V01.wav')], check=True); self.refused(late)
        self.assertEqual(self.takes(), [])

    def test_what_a_render_would_be_wasted_on(self):
        for rel, body, words in (('previz/scenes/S1.py', '# changed\n', 'S1.py changed or went after S1-previz-take-1'), ('review/cards.json', '{', 'cards.json is missing or not valid'),
                                 ('spend.md', '# Spend\n', 'no spend table'), ('audio/lines.json', [], 'no recorded line for ANNA'),
                                 ('brief.md', '# The film\n\n- Video: Higgsfield\n', 'S1 is not on Blender')):
            with self.subTest(rel=rel):
                with open(self.at(rel), encoding='utf-8') as fh: was = fh.read()
                self.put(rel, body); self.refused(words); self.put(rel, was)
        self.assertEqual((self.takes(), self.rows()), ([], []))

    def test_an_hour_is_the_most_on_the_runner(self):
        self.put('blender/S1/S1-render-quote.json', dict(minutes=61, minutes_low=40, basis='x'))
        with mock.patch.object(take, 'on_runner', lambda: True), mock.patch.object(take, 'scene_script', lambda *a: 'x'):
            with self.assertRaisesRegex(take.Refused, 'up to 61 minutes, and a job on the Mac\'s runner gets an hour'):
                take.make(self.film, 'S1', self.at('generations/S1'), None, [])
        with mock.patch.object(take, 'on_runner', lambda: True), mock.patch.object(take, 'run', lambda *a: (143, [])):
            with self.assertRaisesRegex(take.Refused, 'limit of an hour'): take.render(self.film, 'S1', 'x', 'final')

    # ---- a run that goes wrong

    def test_a_refused_render(self):
        self.stand_in(refuse='grey stand-ins would show in the beauty render, so nothing is rendered:\\n  L01-floor\\n  CASE: CASE-box'.replace('\\n', '\n'))
        self.refused('nothing is rendered: L01-floor; CASE: CASE-box')
        self.assertIn('L01-floor', self.why(1)); self.assertNotIn('S1-take1-480p.mp4', self.names(1))
        self.stand_in(); self.ok()
        self.assertIn('S1-take2-480p.mp4', self.names(2)); self.assertIn('L01-floor', self.why(1))

    def test_a_clip_that_is_not_the_scene_never_lands(self):
        for do, words in ((dict(take=dict(lines=[])), 'length or lines are not the previz take\'s'), (dict(take=dict(frames=40)), 'length or lines'),
                          (dict(size=[1080, 1080]), 'height 1080, not 1920')):
            with self.subTest(words=words):
                self.stand_in(**do); self.refused(words); n = len(self.takes())
                self.assertEqual([x for x in self.names(n) if '.mp4' in x], []); self.assertIn(words, self.why(n))
                self.stand_in(); self.assertNotIn('landing it now', self.ok())      # (and is never tried again)
                self.assertIn(f'S1-take{n + 1}-480p.mp4', self.names(n + 1)); shutil.rmtree(self.at('generations/S1/takes'))

    def test_the_cuts_a_camera_makes_inside_a_shot(self):
        self.assertEqual(take.cuts_seen(dict(cuts=[1.88, 3.6], meant_cuts=[1.87])), 'cuts seen at [3.6], and at [1.88] inside a shot, where the camera is meant to cut'); self.assertEqual(take.cuts_seen(dict(cuts=[])), 'cuts seen at none')
        self.ok(); d = 'generations/S1/takes/take1/'; beauty = rjson(self.at(d + 'S1-take1-run.json'))['beauty'][:-4] + '.json'; T = rjson(self.at(beauty)); verify = lambda: (subprocess.run([sys.executable, take.VERIFY, self.at(d), '--film', self.film, '--no-stt'], env=self.env(), capture_output=True), rjson(self.at(d + 'check.json')))[1]
        self.assertNotIn('meant_cuts', verify()); self.put(beauty, dict(T, shots=[dict(id='1', follow=dict(cuts=[25], views=[], moves=[]))])); self.assertEqual(verify()['meant_cuts'], [1.0])
        self.put(beauty, dict(T, shots=[dict(id='1', follow='a word')])); c = verify(); self.assertNotIn('meant_cuts', c); self.assertIn("can't be read", c['meant_cuts_from'])

    def test_only_a_whole_clip_passes(self):
        def clip(*sound):
            subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', 'color=c=navy:s=64x64:r=24:d=2', *sound, '-pix_fmt', 'yuv420p', '-f', 'mp4', self.at('c.part')], check=True)
            return self.at('c.part'), (64, 64), 24, 48
        tone = lambda s: ('-f', 'lavfi', '-i', f'sine=r=48000:d={s}')
        take.check_clip(*clip(*tone(2)))
        for sound, words in ((tone(1.9), 'the sound runs from'), (tone(2.1), 'the sound runs from'), (('-itsoffset', '0.1', *tone(1.98)), 'the sound runs from 0.0[78]'),
                             ((), 'no AAC sound')):
            with self.subTest(sound=sound), self.assertRaisesRegex(take.Refused, words): take.check_clip(*clip(*sound))

    def test_a_run_that_is_stopped(self):
        for how in (signal.SIGTERM, signal.SIGKILL):
            with self.subTest(how=how):
                p, pid = self.rendering(); n = len(self.takes())
                self.assertEqual((self.names(n), self.refused('being rendered by another run')), ([f'S1-take{n}-run.json', f'S1-take{n}.jobid'], None))
                J = rjson(os.path.join(self.folder(n), f'S1-take{n}-run.json'))       # (what the app looks for: src/server/films/read/renderRun.ts)
                ps = subprocess.run(['/bin/ps', '-o', 'lstart=', '-p', str(p.pid)], capture_output=True, text=True, env=dict(os.environ, LC_ALL='C', TZ='UTC')).stdout
                stamp = lambda s: time.mktime(time.strptime(s.strip(), '%a %b %d %H:%M:%S %Y'))
                self.assertEqual((J['pid'], J['host'], J['platform']), (p.pid, socket.gethostname(), sys.platform)); self.assertLessEqual(abs(stamp(J['pid_start']) - stamp(ps)), 1)
                p.send_signal(how); p.communicate(timeout=30)
                self.until(lambda: 'failed.txt' in self.names(n)); self.gone(pid)
                self.assertIn('stopped' if how == signal.SIGTERM else 'killed', self.why(n))
        self.ok(); self.assertEqual(self.takes(), ['take1', 'take2', 'take3'])

    def test_a_landing_that_failed_is_done_by_the_next_run(self):
        with open(self.at('review/cards.json')) as fh: cards = fh.read()
        self.stand_in(break_cards=True); self.assertEqual(self.take()[0], 1)
        self.put('review/cards.json', cards)
        self.stand_in(refuse='it must not render again')
        self.assertIn('landing it now', self.ok()); self.assertEqual(self.takes(), ['take1'])
        self.assertNotIn('failed.txt', self.names(1)); self.assertEqual(len(self.rows()), 1)
        self.assertIn('S1 take 1', rjson(self.at('review/cards.json'))['sections'][0]['cards'][0]['title'])
        self.stand_in(); self.ok(); self.assertEqual(self.takes(), ['take1', 'take2'])

    def test_a_landing_that_failed_twice_is_left(self):
        self.stand_in(block=True); self.assertEqual(self.take()[0], 1)
        self.stand_in(refuse='it must not render'); code, out = self.take()
        self.assertEqual(code, 1); self.assertIn('landing it now', out)
        self.stand_in(); self.assertNotIn('landing it now', self.ok())
        self.assertIn('failed.txt', self.names(1)); self.assertIn('S1-take2-480p.mp4', self.names(2))

    def test_a_landing_that_was_stopped_waits_for_the_next_run(self):
        """stopped twice while another scene's take is landing, and landed by the third run with nothing rendered again"""
        self.stand_in(sleep=1); p = self.start(); self.until(lambda: os.path.exists(self.at('previz/pid'))); self.stand_in(refuse='it must not render')
        with open(self.at('blender/.landing.lock'), 'w') as fh:
            fcntl.flock(fh, fcntl.LOCK_EX)
            for turn in range(2):
                if turn: p = self.start()
                self.until(lambda: os.path.exists(os.path.join(self.folder(1), 'S1-take1-sent.json')) and 'S1-take1-480p.mp4.part' in self.names(1)); time.sleep(0.5)
                self.assertEqual((p.poll(), 'S1-take1-480p.mp4' in self.names(1)), (None, False))
                p.terminate(); p.communicate(timeout=30); self.assertIn('stopped', self.why(1))
        self.assertIn('landing it now', self.ok()); self.assertEqual((self.takes(), 'failed.txt' in self.names(1)), (['take1'], False))
        self.assertTrue(os.path.exists(self.at('generations/S1/blender/S1-mouth-C01.json')))

    def test_a_render_from_before_a_change_never_lands_as_the_scene(self):
        """a line recorded again, another version of the character, another style, a new previz: a new take each time"""
        def line():
            subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'lavfi', '-i', 'sine=f=880:r=44100:d=0.8', self.at('audio/lines/V01.wav')], check=True)
        def scene():
            self.put('previz/scenes/S1.py', '# other moves\n'); self.previz(n=2)
        changes = (line, lambda: self.put('blender/cast.json', {'cast': {'ANNA': {'cid': 'C01', 'version': 2}}}),
                   lambda: self.put('blender/style.json', dict(rjson(self.at('blender/style.json')), version=99)),
                   lambda: self.put('blender/style.json', dict(rjson(self.at('blender/style.json')), render=dict(rjson(self.at('blender/style.json'))['render'], samples_final=128))), scene)
        for k, change in enumerate(changes):
            with self.subTest(change=k):
                self.stand_in(block=True); self.assertEqual(self.take()[0], 1)
                change(); self.stand_in(); self.assertNotIn('landing it now', self.ok())
                self.assertIn('failed.txt', self.names(1)); self.assertIn('S1-take2-480p.mp4', self.names(2)); shutil.rmtree(self.at('generations/S1/takes'))
        self.stand_in(block=True); self.assertEqual(self.take()[0], 1)         # (and a mouth made another way)
        self.stand_in(); self.assertNotIn('landing it now', self.ok('--phonetic'))

    def test_a_clip_from_before_a_change_gets_no_place_on_the_timeline(self):
        with open(self.at('review/cards.json')) as fh: cards = fh.read()
        self.stand_in(break_cards=True); self.assertEqual(self.take()[0], 1); self.assertIn('S1-take1-480p.mp4', self.names(1))
        self.put('review/cards.json', cards); self.stand_in(); self.put('previz/scenes/S1.py', '# other moves\n'); self.previz(n=2)
        job = os.path.join(self.folder(1), 'S1-take1.jobid')
        with open(job) as fh: mine = fh.read()
        self.put(job, 'another job')                        # (its card fails, once)
        notes = self.harness(taken=True, rev=2, version='v2'); self.assertIn('take 1 has no card in the app yet', self.ok())
        titles = lambda: [c['title'][:9] for x in rjson(self.at('review/cards.json'))['sections'] for c in x['cards'] if c['title'].startswith('S1')]
        self.assertEqual((titles(), self.takes()), (['S1 take 2'], ['take1', 'take2']))
        self.put(job, mine); self.ok()                      # and is made by the next run
        self.assertEqual(sorted(titles()), ['S1 take 1', 'S1 take 2', 'S1 take 3']); self.assertFalse([x for x in notes if 'take 1' in x])

    # ---- the quote and the look

    def test_the_quote_is_measured(self):
        quoted = lambda: rjson(self.at('blender/S1/S1-render-quote.json'))
        samples = rjson(self.at('blender/style.json'))['render']['samples_final']
        self.stand_in(still=0.2); self.cards(); self.ok('--quote'); q = quoted()
        self.assertRegex(q['basis'], r'^48 frames at 0\.[1-9]\d to \d\.\d\d s each with %d samples, measured on 6 stills of S1' % samples)
        self.assertTrue(0 < q['minutes_low'] < q['minutes'] < 2, q); self.assertEqual((q['resolution'], self.takes()), ('1080p', []))
        self.cards(YES); self.ok()                          # (the stand-in's record: 2 s a frame)
        self.stand_in(refuse='nothing to measure'); self.ok('--quote'); q = quoted()
        self.assertIn(f'48 frames at 1.45 to 3.80 s each with {samples} samples, measured on 1 take of S1', q['basis'])
        self.assertTrue(1.1 <= q['minutes_low'] < 1.4 and 3.0 <= q['minutes'] < 3.4, q)
        style = rjson(self.at('blender/style.json')); self.stand_in(still=0.2)
        for other in (dict(style, version=99), dict(style, render=dict(style['render'], samples_final=128))):
            self.put('blender/style.json', other); self.ok('--quote'); self.assertIn('stills of S1', quoted()['basis'])
        self.put('blender/style.json', style); self.ok('--quote'); self.assertIn('1 take of S1', quoted()['basis'])
        self.previz(n=2); self.ok('--quote'); self.assertIn('stills of S1', quoted()['basis'])       # (a new previz: maybe other shots)

    def test_a_scene_is_never_quoted_on_another(self):
        self.ok(); self.put('previz/scenes/S2.py', '# heavier\n'); self.previz(G='S2'); os.makedirs(self.at('generations/S2'))
        self.stand_in(still=0.5); self.ok('--quote', G='S2'); q = rjson(self.at('blender/S2/S2-render-quote.json'))
        self.assertRegex(q['basis'], r'48 frames at 0\.[3-9]\d to .* measured on 6 stills of S2')

    def test_minutes_in_words(self):
        for q, words in (((4.7, 7.4), '5 to 8 min'), ((7.1, 7.4), '8 min'), ((50, 70), '50 min to 1 h 10 min'), ((60, 60), '1 h')):
            self.assertEqual(take.minutes_words(dict(minutes_low=q[0], minutes=q[1])), words)

    def test_a_look_is_no_take(self):
        self.cards(); self.ok('--look', '--phonetic')
        with open(self.at('cues.log')) as fh: self.assertEqual(fh.read(), '1 True\n')
        self.assertEqual((os.path.exists(self.at('blender/S1/S1-look-1.mp4')), self.takes(), self.rows()), (True, [], []))


if __name__ == '__main__':
    unittest.main()
