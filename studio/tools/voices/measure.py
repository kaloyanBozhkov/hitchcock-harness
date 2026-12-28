"""Audio measurements for the voice scripts (numpy + ffmpeg, no service calls): pcm, f0 (median pitch), speech_edges (the
first and last word, by tools/lib/speech.py), line_edges (the same for a line in lines.json, by the rule it was made with),
speech_level (how loud the voice is), loud (the whole file's mean level), dur.
    .venv/bin/python tools/voices/measure.py FILE ...   prints seconds, speech edges, median pitch and mean level of each file"""
import os, re, subprocess, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'lib'))
import speech


def pcm(p, sr=16000):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', p, '-ac', '1', '-ar', str(sr), '-f', 'f32le', '-'], capture_output=True).stdout
    return np.frombuffer(raw, np.float32)


def f0(p, sr=16000):
    """Median pitch of the voiced 40 ms frames (normalised autocorrelation, 60-320 Hz). Unreliable on clips under ~1 s."""
    x, n, out = pcm(p, sr), 640, []
    for i in range(0, len(x) - n, n // 2):
        f = x[i:i + n] - x[i:i + n].mean()
        if np.sqrt((f ** 2).mean()) < 0.01: continue
        c = np.correlate(f, f, 'full')[n - 1:]; c /= c[0] + 1e-9
        lo, hi = sr // 320, sr // 60; k = lo + np.argmax(c[lo:hi])
        if c[k] > 0.5: out.append(sr / k)
    return round(float(np.median(out)), 1) if out else 0.0


def samples(p):
    """A file as tools/lib/speech.py measures it: 16-bit mono at its RATE, as numbers."""
    return pcm(p, speech.RATE).astype(float) * 32768


def speech_edges(p, cut=False):
    """(first, last) speech time in seconds, by the recording's own loudness and room (tools/lib/speech.py); the whole file
    when there is no voice in it. cut: for a cut (film.trim), from any soft sound right before the first word, which may
    belong to it."""
    x = samples(p); ab = speech.edges(x)
    if ab is None: return 0.0, round(len(x) / speech.RATE, 3)
    return round((speech.cut_from(x, ab[0]) if cut else ab[0]) / 1000, 3), round(ab[1] / 1000, 3)


def fixed_edges(path, thr_db=-38.0, min_run=4):
    """The rule lines were measured by before (#147): 10 ms frames above thr_db dBFS, runs shorter than min_run x 10 ms (a
    click) ignored. Late on a soft first sound; only for a line that has it on record (line_edges)."""
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-ac', '1', '-ar', '16000', '-f', 's16le', '-'], capture_output=True).stdout
    x = np.frombuffer(raw, np.int16).astype(float) / 32768; n = 160
    e = np.array([np.sqrt((x[i:i + n] ** 2).mean()) for i in range(0, len(x) - n, n)])
    on = 20 * np.log10(e + 1e-9) > thr_db
    idx = np.where(on)[0]
    if not len(idx): return 0.0, len(x) / 16000
    runs, start, prev = [], idx[0], idx[0]
    for i in idx[1:]:
        if i != prev + 1: runs.append((start, prev)); start = i
        prev = i
    runs.append((start, prev)); runs = [r for r in runs if r[1] - r[0] + 1 >= min_run] or runs
    return round(runs[0][0] * 0.01, 3), round((runs[-1][1] + 1) * 0.01, 3)


def line_edges(l, p):
    """A line's speech edges by the rule its record was made with ("edges": "heard" since #147), so an old film keeps its timing."""
    return speech_edges(p) if l.get('edges') == 'heard' else fixed_edges(p)


def speech_level(p):
    """level_of() a file."""
    return level_of(samples(p))


def level_of(x):
    """How loud the voice itself is in samples(), in dBFS: the mean over its sound, without the pauses, the breaths and the
    room; None when there is no voice."""
    if speech.empty(x): return None
    e = speech.level(x) - speech.FULL; hush = speech.silences(e - np.percentile(e, 95))
    on = [v for k, v in enumerate(e) if not any(a <= k * speech.HOP < b for a, b in hush)]
    return round(float(10 * np.log10(np.mean(10 ** (np.array(on) / 10)))), 1) if on else None


def loud(p):
    """Mean level in dB (ffmpeg volumedetect)."""
    o = subprocess.run(['ffmpeg', '-v', 'info', '-i', p, '-af', 'volumedetect', '-f', 'null', '-'], capture_output=True, text=True).stderr
    return float(re.search(r'mean_volume: (-?[\d.]+) dB', o).group(1))


def dur(p):
    return float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', p],
                                capture_output=True, text=True).stdout.strip())


if __name__ == '__main__':
    if len(sys.argv) < 2 or sys.argv[1] in ('-h', '--help'):
        print(__doc__); sys.exit(0)
    for p in sys.argv[1:]:
        a, b = speech_edges(p)
        print(f'{p}: {dur(p):.2f} s, speech {a:.2f}-{b:.2f} s, f0 {f0(p)} Hz, mean {loud(p)} dB')
