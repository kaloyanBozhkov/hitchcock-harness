"""M0 spike (#4): mouth cues for one line, by Rhubarb or by the RMS fallback, in Rhubarb's JSON shape. Spike code: may be
thrown away. Standard library only.

    python3 tools/blender/spike/lipsync_cues.py rhubarb <line.wav> --text "<the line>" --out <cues.json> [--bin <rhubarb>]
    python3 tools/blender/spike/lipsync_cues.py rms <line.wav> --out <cues.json> [--levels 2|3] [--fps 24]

rhubarb: `rhubarb -f json --extendedShapes GHX -d <the line as a file> <wav>`; the program is --bin, else RHUBARB_BIN
(the environment, else the harness's .env.local), else setup's ~/Library/Application Support/hitchcock-harness/rhubarb/.
Adds to its JSON: `run_s`, `audio_s`, `run_s_per_audio_s`, `bin`, `bin_arch` (what `file` says) and the Mac's arch.
rms: a 16-bit PCM wav's loudness per frame, normalised to its 95th percentile, opened above 0.30 and closed below 0.15
(hysteresis), held at least 2 frames; 2 levels give X/D (closed/open), 3 give X/B/D (closed/half/open)."""
import argparse, array, json, math, os, platform, subprocess, sys, tempfile, time, wave

STUDIO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
SETUP_RHUBARB = os.path.expanduser('~/Library/Application Support/hitchcock-harness/rhubarb/rhubarb')


def env_local(name):
    try:
        with open(os.path.join(os.path.dirname(STUDIO), '.env.local'), encoding='utf-8') as f:
            for ln in f:
                k, _, v = ln.strip().partition('=')
                if k.strip() == name:
                    return v.strip().strip('"\'') or None
    except OSError:
        pass
    return None


def read_wav(path):
    with wave.open(path) as w:
        if w.getsampwidth() != 2:
            sys.exit(f'{path}: 16-bit PCM only (convert: ffmpeg -i in -ac 1 -ar 22050 -c:a pcm_s16le out.wav)')
        n, ch, rate = w.getnframes(), w.getnchannels(), w.getframerate()
        a = array.array('h', w.readframes(n))
    if sys.byteorder == 'big':
        a.byteswap()
    return [a[i] for i in range(0, len(a), ch)], rate


def rhubarb(wav, text, out, bin_=None):
    exe = bin_ or os.environ.get('RHUBARB_BIN') or env_local('RHUBARB_BIN') or SETUP_RHUBARB
    if not os.path.exists(exe):
        sys.exit(f'no Rhubarb at {exe}: set RHUBARB_BIN or run ./setup.sh')
    with tempfile.NamedTemporaryFile('w', suffix='.txt', delete=False) as d:
        d.write(text)
    t0 = time.time()
    r = subprocess.run([exe, '-q', '-f', 'json', '--extendedShapes', 'GHX', '-d', d.name, wav], capture_output=True, text=True)
    run_s = time.time() - t0
    os.unlink(d.name)
    if r.returncode:
        sys.exit(f'rhubarb failed ({r.returncode}): {r.stderr.strip()[-400:]}')
    j = json.loads(r.stdout)
    samples, rate = read_wav(wav)
    audio_s = len(samples) / rate
    arch = subprocess.run(['file', '-b', exe], capture_output=True, text=True).stdout.strip()
    j.update({'tool': 'rhubarb', 'run_s': round(run_s, 2), 'audio_s': round(audio_s, 2),
              'run_s_per_audio_s': round(run_s / audio_s, 2), 'bin': exe, 'bin_arch': arch, 'machine': platform.machine()})
    return j


def rms(wav, levels=3, fps=24):
    samples, rate = read_wav(wav)
    hop = rate / fps
    env = []
    for i in range(int(len(samples) / hop)):
        chunk = samples[int(i * hop):int((i + 1) * hop)]
        env.append(math.sqrt(sum(x * x for x in chunk) / max(1, len(chunk))))
    top = sorted(env)[int(0.95 * (len(env) - 1))] or 1
    env = [e / top for e in env]
    shapes, is_open = [], False
    for e in env:
        is_open = e > 0.30 if not is_open else e > 0.15
        shapes.append('X' if not is_open else ('D' if levels == 2 or e > 0.6 else 'B'))
    for i in range(1, len(shapes) - 1):            # hold every shape at least 2 frames
        if shapes[i] != shapes[i - 1] and shapes[i] != shapes[i + 1]:
            shapes[i] = shapes[i - 1]
    cues = []
    for i, s in enumerate(shapes):
        if cues and cues[-1]['value'] == s:
            cues[-1]['end'] = round((i + 1) / fps, 3)
        else:
            cues.append({'start': round(i / fps, 3), 'end': round((i + 1) / fps, 3), 'value': s})
    return {'tool': f'rms {levels} levels', 'metadata': {'soundFile': wav, 'duration': round(len(samples) / rate, 2)}, 'mouthCues': cues}


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__.split('\n\n', 1)[1])
    sub = ap.add_subparsers(dest='command', required=True)
    p = sub.add_parser('rhubarb')
    p.add_argument('wav')
    p.add_argument('--text', required=True)
    p.add_argument('--out', required=True)
    p.add_argument('--bin')
    p = sub.add_parser('rms')
    p.add_argument('wav')
    p.add_argument('--out', required=True)
    p.add_argument('--levels', type=int, choices=[2, 3], default=3)
    p.add_argument('--fps', type=int, default=24)
    A = ap.parse_args()
    j = rhubarb(A.wav, A.text, A.out, A.bin) if A.command == 'rhubarb' else rms(A.wav, A.levels, A.fps)
    with open(A.out, 'w', encoding='utf-8') as f:
        json.dump(j, f, indent=1)
    print(f'{A.out}: {len(j["mouthCues"])} cues' + (f', {j["run_s"]} s for {j["audio_s"]} s of audio ({j["bin_arch"]})' if 'run_s' in j else ''))


if __name__ == '__main__':
    main()
