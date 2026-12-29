"""The voice box: a line that a person spoke, said again in another voice, on this Mac: free, and nothing is sent anywhere. Their acting,
timing and feeling stay. It comes after the clean-up (polish.py), and record.py builds a character's lines with it once a voice is
chosen: polish.py voice C01 warm-girl.
    .venv/bin/python tools/voices/voice_box.py install [--yes]        asks first: about 2.5 GB, once; then it needs no network
    .venv/bin/python tools/voices/voice_box.py voices                 the voices, and where each is from
    .venv/bin/python tools/voices/voice_box.py say <in> <out.wav> --as <voice> [--device cpu|mps]
    .venv/bin/python tools/voices/voice_box.py measure                how long a line takes, on the graphics chip and on the processor; the
                                                                      quicker one is used from then on
    .venv/bin/python tools/voices/voice_box.py check                  whether it is whole
    .venv/bin/python tools/voices/voice_box.py remove [--yes]         takes it off this Mac again
It lives in voice-box/ in the app's own folder (HARNESS_VOICE_BOX: another place): a Python 3.11 of its own, every
part by its checksum, and the model, one safetensors file. The studio's own Python is not touched. The converter is a part that can
be swapped: tools/voicebox/<converter>/ has its say.py, requirements.txt and model.json, each voice in tools/voicebox/voices/ names its own."""
import argparse, atexit, contextlib, fcntl, hashlib, json, os, platform, select, shutil, subprocess, sys, tempfile, time, urllib.request
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import film

BOX = os.path.join(os.path.dirname(HERE), 'voicebox'); VOICES = os.path.join(BOX, 'voices')
CONVERTER = 'chatterbox'                 # what turns one voice into another: its folder here, and in home()
PARTS, SAY = (os.path.join(BOX, CONVERTER, n) for n in ('requirements.txt', 'say.py'))
VERSION = 1                              # of how a line sounds in a voice: a new one makes the previews again
with open(os.path.join(BOX, CONVERTER, 'model.json'), encoding='utf-8') as fh: MODEL = json.load(fh)      # name, size, sha256, url
TAKES, SPARE = 2.5, 5                    # GB: what it takes, and what has to be left on the disk after it
PYTHON = '3.11.13'                       # uv's own, not the one of this Mac: an upgrade of that would break the box
START_S, LINE_S = 300, 900               # s: the longest it may take to load, and to say one line
SEED, GOES = 7, 2                        # the first go at a line, and how many a run has: a line that came out with other words is tried once
                                         # more, and with the seeds after those the next time somebody asks


class BoxError(Exception): pass


def home(): return os.environ.get('HARNESS_VOICE_BOX') or os.path.join(film.harness_dir(), 'voice-box')
def env(): return os.path.join(home(), CONVERTER, 'env')
def python(): return os.path.join(env(), 'bin', 'python')
def model(): return os.path.join(home(), CONVERTER, MODEL['name'])


def voices():
    """{id: {name, file, licence, source, converter, steps: how often the converter goes over a line (more takes longer)}}"""
    with open(os.path.join(VOICES, 'voices.json'), encoding='utf-8') as fh: return json.load(fh)


def sample(voice):
    """The file a voice is taken from."""
    v = voices().get(voice)
    if not v: raise BoxError(f'{voice} is no voice of the voice box: {", ".join(voices())}')
    if v['converter'] != CONVERTER: raise BoxError(f'{voice} needs the converter {v["converter"]}, and this voice box has {CONVERTER}')
    return os.path.join(VOICES, v['file'])


def key(voice):
    """What a line in this voice depends on besides the line."""
    with open(sample(voice), 'rb') as fh: return VERSION, CONVERTER, MODEL['sha256'][:12], hashlib.sha1(fh.read()).hexdigest()[:12], voices()[voice]['steps']


def _parts():
    with open(PARTS, 'rb') as fh: return hashlib.sha256(fh.read()).hexdigest()


def _json(name):
    try:
        with open(os.path.join(home(), name), encoding='utf-8') as fh: got = json.load(fh)
        return got if isinstance(got, dict) else {}
    except (OSError, ValueError): return {}


def _keep(name, got):
    p = os.path.join(home(), name)
    with open(p + '.tmp', 'w', encoding='utf-8') as fh: json.dump(got, fh, indent=1)
    os.replace(p + '.tmp', p)


def missing():
    """Why it can't be used, in words; None when it can."""
    got = _json('installed.json')
    if not got or not os.path.exists(python()): return 'the voice box is not on this Mac yet: tools/voices/voice_box.py install'
    if got.get('converter') != CONVERTER or got.get('model') != MODEL['sha256'] or got.get('parts') != _parts() or not os.path.isfile(model()) or os.path.getsize(model()) != MODEL['size']:
        return 'the voice box is from before, or not whole: tools/voices/voice_box.py install puts it right'
    return None


def device(): return os.environ.get('HARNESS_VOICE_BOX_DEVICE') or _json('speed.json').get('use') or 'cpu'


def about(seconds, on=None):
    """About how many s a line of so many s takes, its loading left out, as measured here; None before that."""
    m = (_json('speed.json').get('devices') or {}).get(on or device()); return round(m['a_line'] + m['a_second'] * seconds) if m else None


@contextlib.contextmanager
def alone():
    """One at a time on this Mac: it takes gigabytes of memory, and all of the processor. Waits for the one that runs."""
    os.makedirs(home(), exist_ok=True)
    with open(os.path.join(home(), 'lock'), 'a') as fh:                        # the changer has it too (Box): it is held until both are gone
        try: fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print('the voice box is at work for another run: waiting for it', file=sys.stderr, flush=True); fcntl.flock(fh, fcntl.LOCK_EX)
        yield fh


class Box:
    """The changer, loaded once for as many lines as there are: with Box() as b: b.say(line, out, 'warm-girl')"""
    def __init__(self, on=None):
        why = missing(); self.dead = None
        if why: raise BoxError(why)
        self.on, self.held, self.p = on or device(), alone(), None; lock = self.held.__enter__(); self.log = tempfile.TemporaryFile()
        try:
            self.p = subprocess.Popen([python(), '-I', SAY, model(), '--device', self.on], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=self.log, pass_fds=[lock.fileno()])
            self.loaded = self._answer(START_S)['loaded']
        except BaseException:
            self.close(); raise

    def __enter__(self): return self
    def __exit__(self, *_): self.close()

    def _answer(self, longest):
        end, text = time.time() + longest, b''
        while not text.endswith(b'\n'):
            if not select.select([self.p.stdout], [], [], max(0, end - time.time()))[0]: self.dead = f'the voice box did not answer in {longest} s'; raise BoxError(self.dead)
            more = os.read(self.p.stdout.fileno(), 65536)
            if not more:
                self.log.seek(0); last = self.log.read().decode('utf-8', 'replace').strip().split('\n')[-1]
                killed = self.p.wait() == -9                                   # the system does that; its last words are about something else
                self.dead = 'the voice box was killed, probably because this Mac ran out of memory' if killed else f'the voice box stopped: {last[:300] or "it said nothing"}'
                raise BoxError(self.dead)
            text += more
        got = json.loads(text)
        if 'error' in got: raise BoxError(f'the voice box could not do it: {got["error"]}')
        return got

    def say(self, line, out, voice, seed=SEED):
        """line's acting in the voice, into the WAV out, as long as the line: {seconds, moved (ms), took (s)}."""
        if self.dead: raise BoxError(self.dead)
        try:
            self.p.stdin.write((json.dumps(dict(line=os.path.abspath(line), out=os.path.abspath(out), voice=sample(voice), seed=seed, steps=voices()[voice]['steps'])) + '\n').encode()); self.p.stdin.flush()
        except OSError: pass                                                   # it is gone: _answer() says why
        return self._answer(LINE_S)

    def close(self):
        if self.p:
            with contextlib.suppress(OSError): self.p.stdin.close()
            self.p.kill(); self.p.wait(); self.p.stdout.close(); self.p = None
        if self.held: self.held.__exit__(None, None, None); self.held = None
        self.log.close()


OPEN = []


def shared():
    """The one this run uses for all its lines, closed when the run ends. One that did not start is not tried again for each."""
    if not OPEN:
        try: OPEN.append(Box()); atexit.register(close)
        except BoxError as e: OPEN.append(e)
    if isinstance(OPEN[0], BoxError): raise OPEN[0]
    return OPEN[0]


def close():
    while OPEN:
        b = OPEN.pop()
        if isinstance(b, Box): b.close()


# ---- on this Mac, and off it

def _uv():
    import stt; return stt.uv_bin()


def _fetch(dst):
    """The model, whole and with its checksum; one that was broken off goes on where it was."""
    part = dst + '.part'; had = os.path.getsize(part) if os.path.exists(part) else 0
    if had < MODEL['size']:
        ask = urllib.request.Request(MODEL['url'], headers={'Range': f'bytes={had}-'} if had else {})
        with urllib.request.urlopen(ask, timeout=60) as r, open(part, 'ab' if r.status == 206 else 'wb') as fh:
            said = time.time()
            for b in iter(lambda: r.read(1 << 20), b''):
                fh.write(b)
                if time.time() - said > 5: said = time.time(); print(f'  {fh.tell() / 1e9:.2f} of {MODEL["size"] / 1e9:.2f} GB', flush=True)
    if os.path.getsize(part) < MODEL['size']: raise BoxError('the download broke off: run install again, it goes on from there')
    if _sum(part) != MODEL['sha256']: os.remove(part); raise BoxError('the model that came is not the one it should be (its checksum is another): it was deleted. Try again')
    os.replace(part, dst)


def _sum(path):
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''): h.update(b)
    return h.hexdigest()


def _yes(words):
    if not sys.stdin.isatty(): sys.exit(words + '\nNothing was done: run it in a terminal, or with --yes when the owner of this Mac has said so.')
    return input(words + ' [y/N] ').strip().lower() in ('y', 'yes')


def install(yes):
    if not missing(): print('the voice box is here already, in ' + home()); return
    if (platform.system(), platform.machine()) != ('Darwin', 'arm64'): raise BoxError('the voice box needs a Mac with Apple silicon (M1 or newer)')
    at = home(); os.makedirs(at, exist_ok=True); free = shutil.disk_usage(at).free / 1e9
    if free < TAKES + SPARE: raise BoxError(f'the voice box takes about {TAKES} GB, and {free:.0f} GB are free: make room first, so that {SPARE} GB stay free')
    if not yes and not _yes(f'The voice box takes about {TAKES} GB of this Mac ({free:.0f} GB are free), in {at}. It is downloaded once, from pypi.org, huggingface.co and (Python 3.11) github.com. Go on?'):
        print('nothing was done'); return
    with alone():
        with contextlib.suppress(OSError): os.remove(os.path.join(at, 'installed.json'))
        shutil.rmtree(env(), ignore_errors=True); os.makedirs(os.path.dirname(env()), exist_ok=True); print('1 of 3: its own Python', flush=True)
        for args in (['venv', '--quiet', '--managed-python', '--python', PYTHON, env()],
                     ['pip', 'install', '--quiet', '--python', python(), '--no-deps', '--require-hashes', '--only-binary', ':all:', '--no-cache', '-r', PARTS]):
            r = subprocess.run([_uv(), *args], stderr=subprocess.PIPE, text=True)
            if r.returncode: raise BoxError('its own Python could not be made: ' + r.stderr.strip()[-600:])
        print('2 of 3: the model', flush=True)
        if not (os.path.isfile(model()) and _sum(model()) == MODEL['sha256']): _fetch(model())
        _keep('installed.json', dict(converter=CONVERTER, model=MODEL['sha256'], parts=_parts(), made=time.strftime('%Y-%m-%d')))
    print('3 of 3: a first line', flush=True)
    try: measure()
    except BaseException:
        os.remove(os.path.join(at, 'installed.json')); raise
    print('the voice box is ready. Taking it off again: voice_box.py remove')


def remove(yes):
    at = home()
    if not os.path.isdir(at): print('the voice box is not on this Mac'); return
    if not yes and not _yes(f'Take the voice box off this Mac ({at})? The lines it made stay in their films.'): print('nothing was done'); return
    with alone():
        for n in ('installed.json', 'speed.json'):
            with contextlib.suppress(OSError): os.remove(os.path.join(at, n))
        shutil.rmtree(os.path.dirname(env()), ignore_errors=True)
    print('the voice box is off this Mac')


def measure():
    """How long a line of 2 and of 4 s takes, the second time (the first one warms it up), on each device there is."""
    import numpy as np, speech
    from measure import samples
    names = list(voices()); got, first = {}, None
    with tempfile.TemporaryDirectory() as d:
        for s in (2, 4): film.ff('-i', sample(names[0]), '-t', str(s), '-ac', '1', os.path.join(d, f'{s}.wav'))
        for on in ('cpu', 'mps'):
            try:
                with Box(on) as b:
                    out = os.path.join(d, f'{on}.wav'); b.say(os.path.join(d, '2.wav'), out, names[-1])
                    two, four = (b.say(os.path.join(d, f'{s}.wav'), out, names[-1])['took'] for s in (2, 4)); loaded = b.loaded
            except BoxError as e:
                if on == 'cpu': raise
                print(f'the graphics chip: not used ({e})'); continue
            e = speech.level(samples(out)); first = e if first is None else first; n = min(len(e), len(first)); alike = float(np.corrcoef(e[:n], first[:n])[0, 1])
            word = {'cpu': 'the processor', 'mps': 'the graphics chip'}[on]
            if not alike > 0.9: print(f'{word}: not used, what it says is not the same line ({alike:.2f})'); continue
            per = max(0.0, (four - two) / 2); got[on] = dict(load=loaded, a_line=round(max(0.0, two - 2 * per), 1), a_second=round(per, 2)); print(f'{word}: {loaded:.0f} s to load, then a line of 2 s in {two:.0f} s, one of 4 s in {four:.0f} s')
    try: t = time.time(); film.stt_words(sample(names[0])); t = time.time(); film.stt_words(sample(names[0])); listen = round(time.time() - t, 1)      # Whisper checks each line
    except (SystemExit, OSError, ValueError, subprocess.SubprocessError): listen = 0
    use = min(got, key=lambda on: got[on]['a_line'] + 3 * got[on]['a_second']); _keep('speed.json', dict(use=use, devices=got, listen=listen, made=time.strftime('%Y-%m-%d')))
    print('used from now on: ' + {'cpu': 'the processor', 'mps': 'the graphics chip'}[use])


def check():
    why = missing()
    if not why and _sum(model()) != MODEL['sha256']: why = 'its model is damaged: remove it and install it again'
    gone = [v['file'] for v in voices().values() if not os.path.isfile(os.path.join(VOICES, v['file']))]
    if gone: why = 'these voices have no file: ' + ', '.join(gone)
    if why: raise BoxError(why)
    print(f'the voice box is whole, in {home()}; it uses ' + ('the graphics chip' if device() == 'mps' else 'the processor'))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sub = ap.add_subparsers(dest='do', required=True)
    for n in ('install', 'remove'): sub.add_parser(n).add_argument('--yes', action='store_true', help='without asking')
    for n in ('voices', 'measure', 'check'): sub.add_parser(n)
    p = sub.add_parser('say'); p.add_argument('line'); p.add_argument('out'); p.add_argument('--as', dest='voice', required=True, metavar='VOICE'); p.add_argument('--device', choices=('cpu', 'mps'))
    A = ap.parse_args()
    try:
        if A.do in ('install', 'remove'): globals()[A.do](A.yes)
        elif A.do == 'voices':
            for k, v in voices().items(): print(f'{k:<14} {v["name"]:<16} {v["licence"]}, {v["source"]}')
        elif A.do == 'say':
            if not os.path.isfile(A.line): sys.exit(f'no such file: {A.line}')
            if os.path.exists(A.out): sys.exit(f'{A.out} is there already, and nothing is written over: give another name')
            sample(A.voice)
            with Box(A.device) as b: got = b.say(A.line, A.out, A.voice)
            print(f'{A.out}: {got["seconds"]:.2f} s as {A.voice}, moved by {got["moved"]} ms, in {got["took"]:.0f} s')
        else: globals()[A.do]()
    except (BoxError, OSError) as e: sys.exit(str(e))


if __name__ == '__main__': main()
