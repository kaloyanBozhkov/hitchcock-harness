"""Offline tests of the Blender slot wrapper, blender_run.py: the lane a run takes (render, fast, beauty), the slots of each
lane and their live files, the memory check (a previz render decides as before; a beauty render has its own need and its
own floor, on one shared pool), and whole runs through a stand-in Blender (the beauty lane queues on its own, the final
line and the runs log name the lane, first come first served, the exit code, a raising script's exit 1, the pycache
expression before -P, -h).
    PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/previz/test_blender_run.py [-v]
No real Blender runs: BLENDER_BIN is a small Python script written into a temp folder, which prints PREVIZ_SLOT and its
args, sleeps STANDIN_SECONDS and exits with STANDIN_EXIT (with STANDIN_RAISE, as Blender does when the -P script raises:
0, or the --python-exit-code given before -P). Every file of the line (BLENDER_RUN_PREFIX, BLENDER_RUN_LOG)
lives in that temp folder, so the real line is never touched; the folder is removed after."""
import fcntl, importlib.util, json, os, re, shutil, subprocess, sys, tempfile, threading, time, unittest
from unittest import mock
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from timing import FINAL_LINE   # the regex timing.py reads the final line with
WRAPPER = os.path.join(HERE, 'blender_run.py')
STANDIN = '''#!%s
import os, sys, time
tag = sys.argv[-1]
print('PREVIZ_SLOT=%%s' %% os.environ.get('PREVIZ_SLOT'), flush=True)
print('ARGS %%s' %% ' '.join(sys.argv[1:]), flush=True)
if os.environ.get('STANDIN_ORDER'):
    with open(os.environ['STANDIN_ORDER'], 'a') as fh: fh.write(tag + '\\n')
time.sleep(float(os.environ.get('STANDIN_SECONDS') or 0))
if os.environ.get('STANDIN_RAISE'):   # the -P script raises: as Blender, exit 0 unless --python-exit-code says otherwise
    print('Traceback (most recent call last):', flush=True)
    a = sys.argv
    sys.exit(int(a[a.index('--python-exit-code') + 1]) if '--python-exit-code' in a[:a.index('-P')] else 0)
sys.exit(int(os.environ.get('STANDIN_EXIT') or 0))
''' % sys.executable
LINE_ENV = ('SLOTS', 'FAST_SLOTS', 'BEAUTY_SLOTS', 'MEM_CHECK', 'MEM_NEED_GB', 'MEM_RAMP_S', 'MEM_MIN_PARALLEL',
            'BEAUTY_MEM_NEED_GB', 'BEAUTY_MEM_MIN_PARALLEL', 'BLENDER_RUN_PREFIX', 'BLENDER_RUN_LOG', 'BLENDER_BIN')


class Line(unittest.TestCase):
    """a temp folder of its own for each case: the line's files, the runs log and the stand-in Blender"""
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix='blender-run-test-')
        self.prefix = os.path.join(self.tmp, 'line')
        self.log = os.path.join(self.tmp, 'blender-runs.log')
        self.blender = os.path.join(self.tmp, 'blender')
        with open(self.blender, 'w') as fh: fh.write(STANDIN)
        os.chmod(self.blender, 0o755)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def env(self, **extra):
        e = {k: v for k, v in os.environ.items() if k not in LINE_ENV}
        e.update(PYTHONDONTWRITEBYTECODE='1', BLENDER_RUN_PREFIX=self.prefix, BLENDER_RUN_LOG=self.log, BLENDER_BIN=self.blender)
        e.update({k: str(v) for k, v in extra.items()})
        return e

    def load(self, **extra):
        """the wrapper as a module, imported with this environment (it reads its settings at import)"""
        return self.under(extra)[0]

    def slots(self, lane, **extra):
        """slots(lane) as a run with this environment sees it (it reads the environment at the call too)"""
        return self.under(extra, lane)[1]

    def under(self, extra, lane=None):
        saved = dict(os.environ)
        try:
            os.environ.clear(); os.environ.update(self.env(**extra))
            spec = importlib.util.spec_from_file_location('blender_run_under_test', WRAPPER)
            mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
            return mod, lane and mod.slots(lane)
        finally:
            os.environ.clear(); os.environ.update(saved)

    def write(self, suffix, text):
        with open(self.prefix + suffix, 'w') as fh: fh.write(text)

    def start(self, script, args, **extra):
        return subprocess.Popen([sys.executable, WRAPPER, script] + args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                text=True, env=self.env(MEM_CHECK=0, **extra))

    def started(self, p):
        """p, once its output has reached the slot line (the run holds its slot from then on)"""
        p.head = ''
        while not p.head.endswith('\n') or not p.head.split('\n')[-2].startswith('slot '):
            line = p.stdout.readline()
            if not line: break
            p.head += line
        return p

    def queued(self, lane, k):
        """waits until k tickets have joined the lane's queue behind the first run (its counter only ever goes up, so a
        ticket already served still counts)"""
        q = {'render': self.prefix + '-queue', 'beauty': self.prefix + '-queue-beauty'}[lane]
        end = time.time() + 10
        while time.time() < end:
            try:
                with open(os.path.join(q, 'counter')) as fh: n = int(fh.read().strip() or 0)
            except (OSError, ValueError):
                n = 0
            if n >= k + 1: return
            time.sleep(0.05)
        self.fail('%d tickets never waited in %s' % (k, q))

    def finish(self, p):
        out = getattr(p, 'head', '') + p.communicate(timeout=30)[0]
        last = out.strip().split('\n')[-1]
        m = FINAL_LINE.fullmatch(last.rsplit(', exit', 1)[0])
        self.assertTrue(m, out)
        return dict(out=out, rc=p.returncode, slot_line=next(l for l in out.split('\n') if l.startswith('slot ')), lane=m.group(1), slot=int(m.group(2)), waited=float(m.group(3)),
                    standin=re.search(r'PREVIZ_SLOT=(\S+)', out).group(1))

    def runs_log(self):
        with open(self.log) as fh: return [json.loads(line) for line in fh]


class LaneChoice(Line):
    def test_lanes(self):
        br = self.load()
        for f in ('--facts', '--project', '--shots-file', '--build'):
            self.assertEqual(br.lane_of('take.py', ['--film', 'F', f]), 'fast', f)
        self.assertEqual(br.lane_of('tools/previz/build_location.py', ['--film', 'F']), 'fast')
        self.assertEqual(br.lane_of('take.py', ['--film', 'F', '--beauty', 'draft']), 'beauty')
        self.assertEqual(br.lane_of('take.py', ['--film', 'F', '--beauty=final']), 'beauty')
        self.assertEqual(br.lane_of('take.py', ['--beauty', 'final', '--facts']), 'fast')
        self.assertEqual(br.lane_of('take.py', ['--film', 'F', '--res', '540']), 'render')
        self.assertEqual(br.lane_of('take.py', ['--film', 'F', '--check']), 'render')
        self.assertEqual(br.lane_of('take.py', ['--film', 'F', '--beautyful']), 'render')
        for env, script, lane in (({'BLENDER_RUN_LANE': 'fast'}, 'tools/blender/take_check.py', 'fast'), ({}, 'tools/blender/take_check.py', 'render'), ({'BLENDER_RUN_LANE': 'fast'}, 'S1.py', 'render')):      # nobody else can ask for it
            with mock.patch.dict(os.environ, env): self.assertEqual(br.lane_of(script, ['--film', 'F']), lane)
        for flags, lane in ((['--size', '2'], 'beauty'), (['--wide', '2.5', '--size', '1.5'], 'beauty'), (['--size', '1'], 'render'), (['--wide', '3'], 'render'), (['--size', 'big'], 'render'), (['--size'], 'render')):
            self.assertEqual(br.lane_of('bakery.py', ['--film', 'F', '--location', 'L01'] + flags), lane, flags)      # a large place takes a beauty render's memory
        self.assertEqual(br.lane_of('take.py', ['--film', 'F', '--size', '2']), 'render')


class Slots(Line):
    def test_render_slots(self):
        self.assertEqual(self.slots('render', SLOTS=5), 3)
        self.assertEqual(self.slots('render', SLOTS=0), 1)
        self.assertEqual(self.slots('render'), 3)
        self.write('-slots', '2')
        self.assertEqual(self.slots('render'), 2)
        self.assertEqual(self.slots('render', SLOTS=1), 1)
        self.assertEqual(self.slots('beauty'), 2, 'the render live file is not the beauty one')

    def test_beauty_slots(self):
        self.assertEqual(self.slots('beauty'), 2)
        self.assertEqual(self.slots('beauty', BEAUTY_SLOTS=1), 1)
        self.assertEqual(self.slots('beauty', BEAUTY_SLOTS=9), 3)
        self.write('-beauty-slots', '1')
        self.assertEqual(self.slots('beauty'), 1)
        self.assertEqual(self.slots('beauty', BEAUTY_SLOTS=3), 3, 'an explicit BEAUTY_SLOTS beats the live file')
        self.assertEqual(self.slots('render'), 3, 'the beauty live file is not the render one')
        self.write('-beauty-slots', 'two')
        self.assertEqual(self.slots('beauty'), 2)


def main_room(free, level, n, young, need, floor=4):
    """main's previz memory decision before the beauty lane, kept here to compare with"""
    if free is None or n < floor: return True, '', free
    if level > 1: return False, 'macOS reports memory pressure', free
    if free - young * need < need:
        return False, '%.1f GB free, %.0f GB needed%s' % (free, need, ', %d render%s just started' % (young, '' if young == 1 else 's') if young else ''), free
    return True, '', free


def fake(free, level=1):
    return lambda: (free, level)


def renders(*lanes):
    """running renders as live_renders() gives them, and the beauty slots they hold: 'r'/'b' a render/beauty started a
    while ago, 'R'/'B' a young one"""
    return dict(running=lambda: [('beauty' if c in 'bB' else 'render', c.isupper()) for c in lanes],
                held=lambda: sum(1 for c in lanes if c in 'bB'))


class Memory(Line):
    def test_previz_unchanged(self):
        br = self.load()
        for free in (None, 0.5, 2.0, 3.0, 5.9, 6.0, 9.0, 12.5, 30.0):
            for level in (1, 2, 4):
                for n in range(7):
                    for young in range(n + 1):
                        got = br.room('render', read=fake(free, level), **renders(*('R' * young + 'r' * (n - young))))
                        self.assertEqual(got, main_room(free, level, n, young, 3.0), (free, level, n, young))
        self.write('-mem-need', '0.7')
        br = self.load()
        for free in (1.0, 2.1, 2.8, 2.9, 3.5):
            for young in range(5):
                got = br.room('render', read=fake(free), **renders(*('R' * young + 'r' * (5 - young))))
                self.assertEqual(got, main_room(free, 1, 5, young, 0.7), (free, young))

    def test_previz_message(self):
        br = self.load()
        self.assertEqual(br.room('render', read=fake(8.0), **renders('R', 'R', 'r', 'r')),
                         (False, '8.0 GB free, 3 GB needed, 2 renders just started', 8.0))
        self.assertEqual(br.room('render', read=fake(8.0, 2), **renders(*'rrrr')), (False, 'macOS reports memory pressure', 8.0))
        self.assertEqual(br.room('render', read=fake(1.0), **renders(*'RRR')), (True, '', 1.0), 'the floor of 4')

    def test_beauty(self):
        br = self.load()
        self.assertEqual(br.room('beauty', read=fake(1.0), **renders(*'RRRRR')), (True, '', 1.0), 'the first beauty render always starts')
        self.assertTrue(br.room('beauty', read=fake(10.0), **renders('b'))[0])
        self.assertEqual(br.room('beauty', read=fake(5.0), **renders('b')), (False, '5.0 GB free, 6 GB needed', 5.0))
        self.assertEqual(br.room('beauty', read=fake(10.0, 2), **renders('b'))[1], 'macOS reports memory pressure')
        self.assertEqual(br.room('beauty', read=fake(10.0), **renders('B'))[1], '10.0 GB free, 6 GB needed, 1 render just started')
        self.assertTrue(br.room('beauty', read=fake(10.0), **renders('b', 'R'))[0], 'a young previz counts 3 GB: 10 - 3 >= 6')
        self.assertEqual(br.room('render', read=fake(8.0), **renders('B', 'r', 'r', 'r'))[1], '8.0 GB free, 3 GB needed, 1 render just started',
                         'a young beauty counts its 6 GB against a previz start')
        self.assertTrue(br.room('render', read=fake(8.0), **renders('R', 'r', 'r', 'r'))[0], 'a young previz counts 3 GB only')
        self.assertTrue(br.room('render', read=fake(1.0), **renders('b', 'b', 'r'))[0], 'the previz floor counts both lanes: 3 < 4')
        self.assertFalse(br.room('render', read=fake(1.0), **renders('b', 'b', 'r', 'r'))[0])
        self.assertEqual(self.load(BEAUTY_MEM_NEED_GB=8).room('beauty', read=fake(7.0), **renders('b'))[1], '7.0 GB free, 8 GB needed')
        self.write('-beauty-mem-need', '4')
        self.assertTrue(self.load(BEAUTY_MEM_NEED_GB=8).room('beauty', read=fake(5.0), **renders('b'))[0], 'the live file changes the need')
        self.assertTrue(self.load(MEM_CHECK=0).room('beauty', read=fake(0.5), **renders('b', 'b'))[0])
        self.assertEqual(br.room('fast', read=fake(0.1), **renders('b', 'b', 'b')), (True, '', None))

    def test_running_files(self):
        br = self.load()
        os.makedirs(br.RUNNING)
        for name, text in ((str(os.getpid()), ''), (str(os.getppid()), 'beauty'), ('999999999', 'render'), ('notes', 'x')):
            with open(os.path.join(br.RUNNING, name), 'w') as fh: fh.write(text)
        self.assertEqual(sorted(br.live_renders()), [('beauty', True), ('render', True)], 'an empty file is a render; a dead pid is cleared')
        self.assertFalse(os.path.exists(os.path.join(br.RUNNING, '999999999')))
        self.assertEqual(br.renders_running(), (2, 2))
        self.assertEqual(br.young_gb(br.live_renders()), 9.0)

    def test_bad_live_need(self):
        br = self.load()
        for bad in ('inf', '-inf', 'nan', 'six'):
            self.write('-beauty-mem-need', bad)
            self.assertEqual(br.need_gb('beauty'), 6.0, bad)
        br.need_gb = lambda lane: float('inf') if lane == 'beauty' else 3.0
        self.assertEqual(br.young_gb([('render', True), ('render', False)]), 3.0, 'a lane with no young run adds nothing, not inf * 0')

    def test_beauty_floor_from_locks(self):
        """a stale beauty running file whose pid now belongs to a live process does not hold the first beauty render"""
        br = self.load()
        os.makedirs(br.RUNNING)
        with open(os.path.join(br.RUNNING, str(os.getpid())), 'w') as fh: fh.write('beauty')
        self.assertEqual(br.beauty_held(), 0)
        self.assertEqual(br.room('beauty', read=fake(1.0)), (True, '', 1.0))
        with open(br.LANES['beauty']['slot'] % 1, 'w') as sl:
            fcntl.flock(sl, fcntl.LOCK_EX)
            self.assertEqual(br.beauty_held(), 1)
            self.assertEqual(br.room('beauty', read=fake(5.0)), (False, '5.0 GB free, 6 GB needed, 1 render just started', 5.0))
        self.assertEqual(br.beauty_held(), 0)

    def test_mem_gate(self):
        """while another run holds the memory gate, a render neither checks memory nor takes a slot; a fast run never waits"""
        br = self.load(MEM_CHECK=0)
        checked, real, got = [], br.room, []
        br.room = lambda lane: (checked.append(lane), real(lane))[1]
        with open(br.MEM_GATE, 'w') as g:
            fcntl.flock(g, fcntl.LOCK_EX)
            br.acquire('fast')[0].close()
            t = threading.Thread(target=lambda: got.append(br.acquire('render'))); t.start()
            t.join(1.0)
            self.assertTrue(t.is_alive())
            self.assertEqual(checked, ['fast'])
            self.assertFalse(os.path.exists(os.path.join(br.RUNNING, str(os.getpid()))))
        t.join(5)
        self.assertFalse(t.is_alive())
        self.assertEqual(checked, ['fast', 'render'])
        self.assertEqual(got[0][1], 0)
        got[0][0].close()


class EndToEnd(Line):
    def test_beauty_lane(self):
        """BEAUTY_SLOTS=1: two beauty runs serialise while a previz render still starts; the final line, the slot line,
        the memory line, PREVIZ_SLOT and the runs log name the lane"""
        a = self.started(self.start('take.py', ['--', '--film', 'F', '--beauty', 'draft', 'A'], BEAUTY_SLOTS=1, STANDIN_SECONDS=3))
        b = self.start('take.py', ['--', '--film', 'F', '--beauty=final', 'B'], BEAUTY_SLOTS=1); self.queued('beauty', 1)
        c = self.start('take.py', ['--', '--film', 'F', 'C'], BEAUTY_SLOTS=1)
        f = self.start('take.py', ['--', '--film', 'F', '--facts', 'D'])
        a, b, c, f = map(self.finish, (a, b, c, f))
        self.assertGreaterEqual(b['waited'], 2.5, b['out'])
        self.assertLess(c['waited'], 1.5, c['out'])
        self.assertEqual([(r['lane'], r['slot']) for r in (a, b, c, f)], [('beauty', 0), ('beauty', 0), ('render', 0), ('fast', 0)])
        self.assertEqual([r['standin'] for r in (a, b, c, f)], ['beauty-0', 'beauty-0', '0', 'fast-0'])
        self.assertIn('waiting for a Blender beauty slot...', b['out'])
        for r in (a, b):
            self.assertTrue(r['slot_line'].endswith(' (beauty lane)'), r['out'])
            self.assertIn('blender_run: memory: ? GB free at the start', r['out'])
        self.assertTrue(c['slot_line'].endswith(' C'), c['out'])
        self.assertIn('blender_run: memory:', c['out'])
        self.assertNotIn('blender_run: memory:', f['out'])
        self.assertEqual(sorted(r['lane'] for r in self.runs_log() if r['lane'] != 'fast'), ['beauty', 'beauty', 'render'])
        self.assertEqual(len(self.runs_log()), 4)

    def test_previz_line(self):
        """SLOTS=1: previz runs serialise and start in ticket order, while a fast run starts at once"""
        order = os.path.join(self.tmp, 'order')
        a = self.started(self.start('take.py', ['--', '--film', 'F', 'A'], SLOTS=1, STANDIN_SECONDS=1.2, STANDIN_ORDER=order))
        rest = []
        for k, tag in enumerate('BCD', 1):
            rest.append(self.start('take.py', ['--', '--film', 'F', tag], SLOTS=1, STANDIN_SECONDS=0.1, STANDIN_ORDER=order)); self.queued('render', k)
        f = self.start('build_location.py', ['--', '--film', 'F', 'E'], SLOTS=1)
        a, f = self.finish(a), self.finish(f)
        b, c, d = map(self.finish, rest)
        self.assertLess(f['waited'], 1.0, f['out'])
        self.assertTrue(f['slot_line'].endswith(' (fast lane)'), f['out'])
        self.assertGreaterEqual(b['waited'], 0.6, b['out'])
        self.assertTrue(all(r['slot'] == 0 and r['lane'] == 'render' for r in (a, b, c, d)))
        with open(order) as fh: self.assertEqual(fh.read().split(), ['A', 'B', 'C', 'D'])

    def test_exit_code_and_help(self):
        r = self.finish(self.start('take.py', ['--', '--film', 'F', 'A'], STANDIN_EXIT=3))
        self.assertEqual(r['rc'], 3)
        self.assertTrue(r['out'].strip().endswith('exit 3'))
        r = self.finish(self.start('take.py', ['--', '--film', 'F', 'A'], STANDIN_RAISE=1))
        self.assertEqual(r['rc'], 1, r['out'])
        self.assertTrue(r['out'].strip().endswith('exit 1'), r['out'])
        self.assertEqual(self.runs_log()[-1]['exit'], 1)
        # Python's compiled files go out of the studio folder: the expression comes before -P
        args = re.search(r'^ARGS (.*)$', r['out'], re.M).group(1).split(' -P ')[0]
        self.assertTrue(args.startswith("-b --python-exit-code 1 --disable-autoexec --python-expr import sys; sys.pycache_prefix = '"), args)
        prefix = args.split("sys.pycache_prefix = '")[1].rstrip("'")
        self.assertTrue(prefix.endswith(os.path.join('Library', 'Caches', 'hitchcock-harness', 'pycache')) and not prefix.startswith(os.path.dirname(os.path.dirname(HERE))), prefix)
        h = subprocess.run([sys.executable, WRAPPER, '-h'], capture_output=True, text=True, env=self.env())
        self.assertEqual(h.returncode, 0)
        self.assertIn('Run Blender headless with at most SLOTS renders', h.stdout)
        self.assertIn('A beauty lane', h.stdout)


if __name__ == '__main__':
    unittest.main()
