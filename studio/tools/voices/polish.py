"""The standard edit of a person's own recording, the way a sound editor does it by hand, with ffmpeg's own filters. Runs on
this Mac and calls no service. The recording is only read: the file in audio/own/ is never changed.
    polish(src, dst, how, start=None, end=None, level=LEVEL) -> what was measured, and what was done
how is one of
    raw       as recorded: the ends trimmed, and as loud as the film's lines
    clean     also: overloaded peaks rebuilt, the rumble under LOW Hz cut, clicks and mouth sounds taken out, a hum and the
              room's steady noise taken down, by what is heard of them in the pauses
    studio    also: a little less mud (200 to 400 Hz) and more presence (3 to 5 kHz), hard s sounds softened, loud and soft
              words nearer to each other (3:1), with breaths and pauses held down
All three end as loud as level (measure.py's speech_level()) with their peaks under PEAK dBTP. Every setting follows what is
measured in that recording, and a step with nothing to do is left out. All three are cut at the same place, and no step moves a
word: they have the same length and the same word times. The clicks go before the noise and not after it, as a click in a
pause would count as the room.

    FILM=<film> .venv/bin/python tools/voices/polish.py check <recording>                        is it good enough? (JSON)
    FILM=<film> .venv/bin/python tools/voices/polish.py preview <recording> [--line V05] [--how studio]     (JSON)
        before.wav and after.wav, both as loud as the film's line, kept in the app's harness folder and never in the film.
        after.wav is made by the function that makes the film's line. --line: that line's part of the recording once it is
        filed, and its choice (else the default) when --how is not given
    FILM=<film> .venv/bin/python tools/voices/polish.py choose V05|C01 raw|clean|studio|default
        kept in voices/polish.json, a line's own choice before its character's; then record.py --redo V05 builds it
    FILM=<film> .venv/bin/python tools/voices/polish.py voice C01 <voice>|own
        whose voice a character's lines are in, after that edit: one of the voice box's (voice_box.py voices), or the person's own
How well it works: fixtures/polish/measure_polish.py. Needs numpy and ffmpeg."""
import argparse, hashlib, json, os, re, shutil, subprocess, sys, tempfile, time
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np
import film, speech
from measure import level_of, samples, speech_level

HOW = ('raw', 'clean', 'studio')
DEFAULT = 'clean'
VERSION = 4                              # of what these settings make: a new one makes the previews again
LEVEL = -20.0                            # dBFS over the voice, when no AI line is there to match
RATE = speech.RATE
FULL = 32768                             # samples() are 16-bit numbers; here 1.0 is the loudest
BEFORE, AFTER = 2.0, 0.5                 # s: more of the recording than the line goes through the filters, which need a start

LOW = 80                                 # Hz: under a voice
NOISE = 55                               # dB: noise this far under the voice is left alone,
LEAST, MOST = 6, 16                      # dB: and nearer noise is taken down by this much, never more (it would eat words)
OVER = 3                                 # dB: afftdn takes what is this far over the room's noise as noise too
BANDS = [80, 120, 180, 270, 410, 620, 930, 1400, 2100, 3150, 4750, 7100, 10700, 16000, 24000]     # Hz: afftdn's own (bn)
CLIPPED = 0.0012                         # the share of samples near the top from which it was too loud for the microphone; speech
                                         # has a third of that
CLICKS = 6                               # samples a second that adeclick takes for clicks; speech alone has one or two
HUM = 12                                 # dB: a mains tone stands out this much from the noise beside it
MUD, PRESENCE = 3.2, -11.6               # dB: 200-400 Hz and 3-5 kHz against 500-1250 Hz in speech (Byrne et al. 1994)
FALL, ECHO = 15, 0.25                    # dB, and s: in a dry room a voice falls away this far at 0.1 s for 60 dB or quicker
ESS = -9                                 # dB: s sounds louder than this under the voice are hard
TOO_NEAR = 20                            # dB: with noise nearer than this after the clean-up, the studio steps make words harder to hear
PEAK = -1.0                              # dBTP
APART = 200                              # ms: a sound this far from the speech is a knock when it is shorter than
KNOCK, PITCHLESS = 60, 80                # KNOCK, or than PITCHLESS and has no pitch: an "uh" that Whisper left out is longer, or has one
VOICED = 0.43                            # how alike a sound is to itself a few pitch periods later, for it to have a pitch
SOFT = 250                               # ms: no first sound before a word is longer; what is, is the street


def dbfs(v): return 20 * np.log10(max(float(v), 1e-6))


def ff(x, *filters):
    """The samples through ffmpeg's filters: as many as before and at the same time, whatever a filter delays them."""
    if not filters or not len(x): return x
    r = subprocess.run([film.FFMPEG, '-v', 'error', '-f', 'f32le', '-ar', str(RATE), '-ac', '1', '-i', '-', '-af', ','.join(filters),
                        '-ac', '1', '-ar', str(RATE), '-f', 'f32le', '-'], input=x.astype('<f4').tobytes(), capture_output=True)
    if r.returncode: raise RuntimeError(f'ffmpeg could not do {",".join(filters)}: {r.stderr.decode(errors="replace").strip()[-300:]}')
    y = np.frombuffer(r.stdout, '<f4').astype(float); y = np.pad(y, (0, max(0, len(x) - len(y))))[:len(x)]
    n = 1 << (2 * len(x)).bit_length(); far = min(RATE // 16, len(x) - 1)                          # looked for within 62 ms
    c = np.fft.irfft(np.fft.rfft(y, n) * np.conj(np.fft.rfft(x, n)), n); c = np.concatenate([c[-far:], c[:far + 1]]) if far else c[:1]
    late = int(np.argmax(c)) - far
    return np.pad(y[late:], (0, late)) if late >= 0 else np.pad(y[:late], (-late, 0))


def clicks_in(x):
    """How many samples of x adeclick takes for a click, a second."""
    r = subprocess.run([film.FFMPEG, '-hide_banner', '-nostats', '-f', 'f32le', '-ar', str(RATE), '-ac', '1', '-i', '-', '-af', 'adeclick=t=8', '-f', 'null', '-'],
                       input=x.astype('<f4').tobytes(), capture_output=True)
    m = re.search(rb'Detected clicks in (\d+) of', r.stderr)
    return int(m[1]) / max(len(x) / RATE, 1) if m else 0.0


def spectrum(x, at, n, size=None):
    """The mean power around the samples at, n of them each: per bin, as white noise of that power everywhere would have it."""
    w = np.hanning(n); at = [i for i in at if i - n // 2 >= 0 and i - n // 2 + n <= len(x)]
    if not at: return None
    return np.mean([np.abs(np.fft.rfft(x[i - n // 2:i - n // 2 + n] * w, size or n)) ** 2 for i in at], 0) / np.sum(w ** 2)


def room_of(x):
    """The room alone in x, heard in its pauses: (its hops, the level of every hop in dBFS, whether there was a pause). Looked for above 300 Hz, where a
    voice stands out from a street. A breath and a click are no room."""
    e = speech.level(ff(x, 'highpass=f=300') * FULL); e -= np.percentile(e, 95); room = np.zeros(len(e), bool)
    for a, b, still in speech.runs((e < max(speech.SILENT_MOST, speech.room(e) + 8)).tolist()):
        if still: room[a // speech.HOP + 6:max(0, b // speech.HOP - 6)] = True
    pause = room.sum() >= 10
    if not pause: room = e <= np.percentile(e, 10)                        # no pause in it: its quietest moments
    e = speech.level(x * FULL) - speech.FULL; return np.where(room & (e < np.median(e[room]) + 8))[0], e, bool(pause)


def hum_of(x, hops):
    """The mains tones in the room, in Hz: 50 or 60 and what is above them, where they stand out."""
    n, size, step = RATE * 2 // 5, RATE * 2, speech.HOP * RATE // 1000
    still = [h * step for h in hops if h - 20 in hops and h + 20 in hops][::5]
    P = spectrum(x, still, n, size)
    if P is None: return []
    d = 10 * np.log10(P + 1e-15); at = lambda f, a, b: d[int((f + a) * size / RATE):int((f + b) * size / RATE) + 1]
    out = lambda f: at(f, -1, 1).max() - np.median(np.concatenate([at(f, -22, -9), at(f, 9, 22)]))
    found = max(([f for f in range(base, 700, base) if out(f) > HUM] for base in (50, 60)), key=len)
    return [f for f in found if f > LOW] if len(found) > 1 else []


def noise_of(x, hops, hum):
    """afftdn's noise profile, from the room in x: (nf, bn), its loudness and its 15 bands against that."""
    n = 2048; P = spectrum(x, hops * (speech.HOP * RATE // 1000), n)
    if P is None: return None
    f = np.fft.rfftfreq(n, 1 / RATE); take = np.ones(len(f), bool)
    for h in hum: take &= np.abs(f - h) > 2 * RATE / n                         # a tone has its own filter
    b = []
    for c in BANDS:
        m = (f >= c / 1.225) & (f <= c * 1.225)
        m = m & take if (m & take).any() else m if m.any() else np.abs(f - c) == np.abs(f - c).min()
        b.append(10 * np.log10(P[m].mean() + 1e-12))
    return float(np.clip(np.mean(b) + OVER, -80, -20)), np.clip(np.array(b) - np.mean(b), -24, 24)


def echo_of(x):
    """How long the room rings, in s (for 60 dB): the fastest that the voice ever falls away in it, by FALL dB. No voice falls
    faster than its room does, so one quick end of a word proves a dry room; a slow one may still be the voice, so this is a
    hint and no more. None when it never falls that far."""
    y = ff(x, 'highpass=f=300', 'lowpass=f=5000'); w = np.hanning(RATE // 25); hop = RATE // 200
    e = 10 * np.log10(np.convolve(y ** 2, w / w.sum(), 'same')[::hop] + 1e-12); low, top = np.percentile(e, 5), np.percentile(e, 95); quick, i = None, 0
    while i < len(e) - 1:
        j = i
        if e[i] > top - 12 and e[i] == e[max(0, i - 8):i + 9].max():
            least = e[i]
            while j + 1 < len(e) and e[j + 1] <= least + 1.5 and e[j] > low + 5: j += 1; least = min(least, e[j])
            fall = e[i] - np.minimum.accumulate(e[i:j + 1])
            took = [np.argmax(fall >= f + FALL) - p for p, f in enumerate(fall) if f + FALL <= fall[-1]]
            if took: quick = min([q for q in (quick, min(took)) if q is not None])
        i = max(j, i + 1)
    return None if quick is None else round(float(60 / FALL * quick * hop / RATE), 2)


def tone_of(x):
    """What the equaliser and the de-esser go by, in the loud half of x: (its 200-400 Hz and its 3-5 kHz against its middle, how
    loud its s sounds are under the voice)."""
    n = 960; at = np.arange(n // 2, len(x) - n // 2, n // 2)
    if not len(at): return MUD, PRESENCE, ESS
    P = np.abs(np.fft.rfft(np.stack([x[i - n // 2:i + n // 2] for i in at]) * np.hanning(n))) ** 2; f = np.fft.rfftfreq(n, 1 / RATE)
    band = lambda a, b: 10 * np.log10(P[:, (f >= a) & (f < b)].sum(1) + 1e-9)
    voice, hiss, whole = band(100, 4500), band(5000, 11000), band(80, 12000); loud = P[voice > np.median(voice)].mean(0)
    third = lambda *c: np.mean([10 * np.log10(np.interp(np.linspace(q / 1.122, q * 1.122, 9), f, loud).mean() * q + 1e-9) for q in c])
    middle = third(500, 630, 800, 1000, 1250); s = (hiss > voice) & (hiss > np.percentile(whole, 95) - 25)
    return third(200, 250, 315, 400) - middle, third(3150, 4000, 5000) - middle, float(np.percentile(hiss[s], 90) - np.percentile(voice, 95)) if s.sum() > 2 else -99.0


def hear(x):
    """What is measured in a whole recording (1.0 is the loudest): voice and noise in dBFS, pause (whether it has one: without,
    noise and hum are not known), clipped (a share), and so on. None when there is no voice in it."""
    if speech.empty(x * FULL): return None
    top = np.abs(x).max(); clipped = float(np.mean(np.abs(x) >= 0.93 * min(top, 1))) if top > 0.2 else 0.0
    low = ff(x, f'highpass=f={LOW}'); hops, e, pause = room_of(low); hum = hum_of(low, hops) if pause else []
    voice = level_of(low * FULL); noise = 10 * np.log10(np.mean(10 ** (e[hops] / 10)))
    return dict(voice=round(voice, 1), pause=pause, noise=round(float(noise), 1), under=round(voice - float(noise), 1), peak=round(dbfs(top), 1),
                clipped=clipped, clicks=round(clicks_in(x)) if clipped < CLIPPED else 0, hum=hum, echo=echo_of(low),
                profile=noise_of(low, hops, hum) if pause else None)


def verdict(m):
    """Is the recording good enough: (good | fine | again, one sentence for the person who made it)."""
    if m is None: return 'again', 'No voice was heard in it.'
    # a voice that comes to a pause has to fall away: when no quick fall is found, the room holds it up. Noise near the voice hides it
    echo = m['pause'] and (m['under'] >= 30 if m['echo'] is None else m['echo'] >= ECHO)
    for bad, words in ((m['clipped'] >= 3 * CLIPPED, 'It was too loud for the microphone and crackles: hold the phone further away and record it again.'),
                       (m['pause'] and m['under'] < 15, 'The noise around you is nearly as loud as your voice: find a quieter place, or hold the phone nearer.'),
                       (m['voice'] < -48, 'It is very quiet: hold the phone nearer and record it again.')):
        if bad: return 'again', words
    for some, words in ((m['clipped'] >= CLIPPED, 'A few words were too loud for the microphone; the clean-up helps, a little more distance helps more.'),
                        (m['pause'] and m['under'] < 30, 'There is noise around you; the clean-up takes it down, a quieter place sounds better.'),
                        (echo, 'It sounds as if the room echoes, which no clean-up takes away: go nearer to the phone, or to a room with soft things in it.'),
                        (m['clicks'] >= CLICKS, 'There are clicks in it; the clean-up takes them out.'),
                        (m['voice'] < -40, 'It is a little quiet; it is made louder, and holding the phone nearer is better.')):
        if some: return 'fine', words
    return 'good', 'A good recording.'


def cleaned(x, m):
    """The clean edit of the samples x, and what was done, in words."""
    did, steps = [], []
    if m['clipped'] >= CLIPPED:
        y = ff(x * 0.5, 'adeclip') * 2
        if np.abs(y - x).max() > 0.05: did.append('peaks that were too loud for the microphone rebuilt'); x = y
    steps.append(f'highpass=f={LOW}'); did.append(f'rumble under {LOW} Hz cut')
    if m['clicks'] >= CLICKS: steps += ['adeclick=t=4:b=6'] * 4; did.append('clicks taken out')     # each round finds what the last left
    if m['hum']: steps += [f'bandreject=f={f}:t=h:w=3' for f in m['hum']]; did.append(f'hum of {m["hum"][0] if len(m["hum"]) == 1 else f"""{m["hum"][0]} to {m["hum"][-1]}"""} Hz taken out')
    if m['under'] < NOISE and m['profile']:
        down = min(max(NOISE - m['under'], LEAST), MOST); nf, bn = m['profile']
        steps.append(f'afftdn=nr={down:.1f}:nf={nf:.1f}:nt=c:bn=' + '|'.join(f'{b:.1f}' for b in bn)); did.append('steady noise taken down')
    return ff(x, *steps), did


def studio(x):
    """What the studio edit adds to the clean one, and what was done."""
    x = x * 10 ** ((LEVEL - (level_of(x * FULL) or LEVEL)) / 20); did = []     # the de-esser and the compressor go by loudness
    hops, e, pause = room_of(x)
    if pause and LEVEL - 10 * np.log10(np.mean(10 ** (e[hops] / 10))) < TOO_NEAR: return x, ['the studio steps left out, as they would bring up the noise']
    mud, presence, ess = tone_of(x); less, more = np.clip(1 + (mud - MUD) / 2, 0, 4), np.clip(1 + (PRESENCE - presence) / 2, 0, 4)
    steps = []
    if less >= 0.5: steps.append(f'equalizer=f=290:t=o:w=1.2:g=-{less:.1f}'); did.append(f'{less:.0f} dB less mud' if less >= 1.5 else 'a little less mud')
    if more >= 0.5: steps.append(f'equalizer=f=3900:t=o:w=1:g={more:.1f}'); did.append(f'{more:.0f} dB more presence' if more >= 1.5 else 'a little more presence')
    x = ff(x, *steps); loud = float(np.percentile(speech.level(x * FULL) - speech.FULL, 95)); at = 10 ** ((loud - 8) / 20)
    # what brings the soft words up brings a breath and the pauses up too: the gate takes most of that back, 6 dB at the most
    x = ff(x, f'agate=threshold={at:.5f}:ratio=2:range=0.5:attack=4:release=180:knee=4:detection=rms', f'acompressor=threshold={at:.5f}:ratio=3:attack=8:release=120:knee=4')
    did.append('loud and soft words brought nearer (3:1)')
    # last, as the vowels came down and the s sounds did not: back to where they were in the clean edit, or lower
    aim = min(max(ess, ESS), ESS + 1.5); x = x * 10 ** ((LEVEL - (level_of(x * FULL) or LEVEL)) / 20); now = first = tone_of(x)[2]
    for _ in range(3):
        if now - aim > 0.7: x = ff(x, f'deesser=i=0.6:f=0.4:m={1 - min(now - aim, 8) / 48:.3f}'); now = tone_of(x)[2]
    if now < first: did.append('hard s sounds softened' if now < ess - 1 else 's sounds kept from getting sharper')
    return x, did


def true_peak(x):
    """The peak between the samples too, in dBTP."""
    x = np.pad(x, (0, (1 << len(x).bit_length()) - len(x))); n = len(x); X = np.fft.rfft(x); return dbfs(np.abs(np.fft.irfft(np.pad(X, (0, 2 * n + 1 - len(X))), 4 * n)).max() * 4) if n else -120.0


def finished(x, level):
    """x as loud as level, its peaks under PEAK."""
    gain, y = 1.0, x
    for _ in range(4):                                                         # the limiter takes a little of the loudness back
        is_ = level_of(y * FULL)
        if is_ is None or abs(level - is_) < 0.15 and y is not x: break
        gain *= 10 ** ((level - is_) / 20)
        y = ff(x * gain, 'aresample=192000', f'alimiter=limit={10 ** ((PEAK - 0.3) / 20):.4f}:level=disabled:latency=1:attack=3:release=60')
    return y


UNREADABLE = 'This file can\'t be read as sound.'
LONG = 30                                # s
HEARD = {}                                                                     # the last recording measured: several lines are in one


def measured(src):
    """A recording's samples, and hear() of them. A long one's measures are kept beside the previews, as they take a while."""
    key = (os.path.realpath(src), os.path.getmtime(src))
    if key in HEARD: return HEARD[key]
    HEARD.clear(); x = samples(src) / FULL; kept = None
    if len(x) > LONG * RATE:
        with open(src, 'rb') as fh: kept = os.path.join(previews(), f'heard-{hashlib.sha1(fh.read() + repr(VERSION).encode()).hexdigest()[:20]}.json')
    try:
        with open(kept or '', encoding='utf-8') as fh: m = json.load(fh)
    except (OSError, ValueError):
        m = hear(x)
        if kept:
            with open(f'{kept}.{os.getpid()}', 'w', encoding='utf-8') as fh: json.dump(m, fh, default=list)
            os.replace(fh.name, kept)
    HEARD[key] = x, m; return HEARD[key]


def words_beside(src):
    """What Whisper heard in a recording, as film.words_of() keeps it beside it; None when it was not asked yet."""
    try:
        with open(os.path.splitext(src)[0] + '.stt.json', encoding='utf-8') as fh: got = json.load(fh)
        return [dict(w, text=w['text'], start=float(w['start']), end=float(w['end'])) for w in (got['words'] if isinstance(got, dict) else got) if w.get('type', 'word') == 'word']
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def word_times(src, x):
    """[(from, to)] in s of the words said in the recording src, x: those Whisper heard, without what it wrote over silence at the end."""
    W = words_beside(src)
    if not W: return []
    from own_voice import invented, silences_of                                # here: own_voice.py needs this module
    n = invented(W, silences_of(x * FULL, W), (), {}); return [(w['start'], w['end']) for w in (W[:-n] if n else W)]


def has_pitch(x):
    """Whether a short sound is a voice's: it still goes on 12 to 25 ms later, a pitch period or a few, where the ring of a knock is over."""
    x = np.convolve(x, np.hanning(RATE // 1000), 'same'); x = x - x.mean(); n = len(x)
    c = np.fft.irfft(np.abs(np.fft.rfft(x, 2 * n)) ** 2)[:n]; far = c[RATE * 12 // 1000:RATE * 25 // 1000]
    return bool(len(far) and far.max() > VOICED * c[0])


def without_knocks(x, words=()):
    """(from, to) in ms: x without a knock before its speech or after it, such as the taps on Record and Stop. A knock is a short
    sound on its own. One that holds a word is none, but no word does not mean no voice: Whisper leaves out an "uh" and a
    stammer. words: word_times(), in ms of x."""
    e = speech.level(x * FULL); e -= np.percentile(e, 95); groups, lo, hi = [], 0, len(x) * 1000 // RATE
    for k in np.where(e > max(speech.SURE, speech.room(e) + speech.FLOOR))[0] * speech.HOP:
        if groups and k - groups[-1][1] < speech.PAUSE: groups[-1][1] = k + speech.HOP
        else: groups.append([k, k + speech.HOP])
    knock = lambda a, b: b - a < KNOCK or b - a < PITCHLESS and not has_pitch(x[a * RATE // 1000:b * RATE // 1000])
    middle = [(a + b) / 2 for a, b in words]                                   # Whisper stretches a word over the silence beside it
    while len(groups) > 1 and groups[-1][0] - groups[-2][1] >= APART and knock(*groups[-1]) and not any(m > groups[-2][1] for m in middle): hi = groups.pop()[0] - 30
    while len(groups) > 1 and groups[1][0] - groups[0][1] >= APART and knock(*groups[0]) and not any(m < groups[1][0] for m in middle): lo = groups.pop(0)[1] + 30
    return lo, hi


class NoVoice(ValueError):
    """The voice box could not say a line, or is not there."""


def in_voice(y, voice, seed=None):
    """y said again in one of the voice box's voices: as many samples, its words where they were. What it made is kept beside the
    previews, as it can take a minute: the film gets what was heard there without another."""
    import voice_box
    seed = voice_box.SEED if seed is None else seed
    try: which = voice_box.key(voice)
    except voice_box.BoxError as e: raise NoVoice(str(e)) from None
    kept = os.path.join(previews(), f'said-{hashlib.sha1(y.astype("<f4").tobytes() + repr((which, seed)).encode()).hexdigest()[:20]}.npy')
    try: z = np.load(kept); os.utime(kept); return z
    except (OSError, ValueError, EOFError): pass
    with tempfile.TemporaryDirectory() as d:
        line, out = os.path.join(d, 'line.wav'), os.path.join(d, 'out.wav')
        subprocess.run([film.FFMPEG, '-y', '-v', 'error', '-f', 'f32le', '-ar', str(RATE), '-ac', '1', '-i', '-', '-c:a', 'pcm_f32le', line], input=y.astype('<f4').tobytes(), check=True)
        try: voice_box.shared().say(line, out, voice, seed)
        except voice_box.BoxError as e: raise NoVoice(str(e)) from None
        z = samples(out) / FULL
    z = np.pad(z, (0, max(0, len(y) - len(z))))[:len(y)].astype('<f4')
    with open(f'{kept}.{os.getpid()}', 'wb') as fh: np.save(fh, z)
    os.replace(fh.name, kept); return z


def said_in(make, how, voice, words, language, was=None, eq=None):
    """A line said in another voice, checked: make(voice=, seed=) builds its file and returns (what polish() does, the file); words: what
    may be heard in it. Two goes; with other words both times, or when the voice box fails, it is in the person's own voice, and says
    so: {said_as, seed} or {said_as, other_words} or {said_as, no_voice}, and unheard when Whisper does not run here. was: what it was
    before. tries: what is known of each edit in this voice, {how: {seed: the one that was right, goes: how many were made}}, since an
    edit makes another sound of the same seed. The one that was right goes first, and none that was wrong is made again."""
    import voice_box
    tries = dict((was or {}).get('tries') or {}) if (was or {}).get('said_as') == voice else {}; mine = tries.get(how, {}); more = mine.get('goes', 0)
    goes = ([mine['seed'] - voice_box.SEED] if 'seed' in mine else []); goes += [n for n in range(more, more + voice_box.GOES) if n not in goes][:voice_box.GOES - len(goes)]
    try:
        for go in goes:
            got, wav = make(voice=voice, seed=voice_box.SEED + go)
            try: heard = film.stt_text(wav, language) if words else None
            except (SystemExit, OSError, ValueError, subprocess.SubprocessError): heard = None
            if heard is None or film.canon(heard, eq) in [film.canon(w, eq) for w in words]:
                return dict(got, seed=voice_box.SEED + go, tries={**tries, how: dict(seed=voice_box.SEED + go, goes=max(more, go + 1))}, **(dict(unheard=True) if heard is None else {}))
        return dict(make()[0], said_as=voice, other_words=heard, tries={**tries, how: dict(mine, goes=max(more, goes[-1] + 1))})
    except NoVoice as e: return dict(make()[0], said_as=voice, no_voice=str(e), tries=tries)


def written(y, dst, level):
    """y with short fades, as loud as level, into the wav dst; as it is there."""
    n = min(int(film.FADE * RATE), len(y) // 2); y = finished(y * np.concatenate([np.linspace(0, 1, n), np.ones(len(y) - 2 * n), np.linspace(1, 0, n)]), level)
    for _ in range(3):                                                         # the file's own peaks count: its rate is another
        subprocess.run([film.FFMPEG, '-y', '-v', 'error', '-f', 'f32le', '-ar', str(RATE), '-ac', '1', '-i', '-', '-ar', '44100', '-c:a', 'pcm_s16le', '-f', 'wav', dst],
                       input=y.astype('<f4').tobytes(), check=True)
        over = true_peak(samples(dst) / FULL) - PEAK
        if over <= 0: break
        y = y * 10 ** (-(over + 0.05) / 20)
    return y


def polish(src, dst, how=DEFAULT, start=None, end=None, level=LEVEL, voice=None, seed=None, plain=None):
    """The recording src, or its part from start to end (s), edited into the wav dst. Returns {how, did, rating, words, before and
    after (noise under the voice, dB), seconds, speech (its first and last sound in dst), level}, and the measures of hear(). voice: one
    of the voice box's, that says it after the edit; then {said_as} too. plain: a wav for the line as it was before
    that, in the person's own voice, for the mouth."""
    if how not in HOW: raise ValueError(f'{how} is no edit of a recording: {", ".join(HOW)}')
    x, m = measured(src)
    if m is None: raise ValueError(f'no voice was heard in {os.path.basename(src)}' if len(x) else f'{os.path.basename(src)}: {UNREADABLE}')
    first, last = int((start or 0) * RATE), min(int(end * RATE) if end else len(x), len(x)); at = max(0, first - int(BEFORE * RATE))
    raw = x[at:min(len(x), last + int(AFTER * RATE))]; y, did = cleaned(raw, m)
    part = ff(y, 'highpass=f=200')[first - at:last - at]                       # what is left of a street is mostly under that
    lo, hi = without_knocks(part, [(1000 * a - first * 1000 / RATE, 1000 * b - first * 1000 / RATE) for a, b in word_times(src, x) if first <= a * RATE < last])
    last = first + int(hi * RATE / 1000); first += int(lo * RATE / 1000); part = part[int(lo * RATE / 1000):int(hi * RATE / 1000)]
    ab = speech.edges(part * FULL)                                             # all three are cut where the clean one's words are
    if ab is None: raise ValueError(f'no voice was heard in {os.path.basename(src)} from {first / RATE:.1f} to {last / RATE:.1f} s')
    a = max(0.0, max(speech.cut_from(part * FULL, ab[0]), ab[0] - SOFT) / 1000 - film.LEAD); b = min(ab[1] / 1000 + film.TAIL, len(part) / RATE)
    if how == 'raw': y, did = raw, []
    elif how == 'studio': y, more = studio(y); did = did + more
    y = y[first - at + int(a * RATE):first - at + int(b * RATE)]
    if voice:
        if plain: written(y, plain, level)
        y = in_voice(finished(y, level), voice, seed)
    y = written(y, dst, level)
    hops, e, _ = room_of(y); rating, words = verdict(m); now = level_of(y * FULL)
    return dict(how=how, did=did, rating=rating, words=words, before=m['under'], after=round(now - float(10 * np.log10(np.mean(10 ** (e[hops] / 10)))), 1),
                seconds=round(len(y) / RATE, 3), speech=[round(ab[0] / 1000 - a, 3), round(ab[1] / 1000 - a, 3)], level=round(now, 1),
                **{k: m[k] for k in ('voice', 'noise', 'peak', 'clicks', 'hum', 'echo')}, clipped=round(m['clipped'], 5), **({'said_as': voice} if voice else {}))


def previews():
    d = os.path.join(film.harness_dir(), 'voice-previews'); os.makedirs(d, exist_ok=True); return d


# ---- the choice, and how loud the film's lines are

def settings(F):
    """voices/polish.json, {line or character: how}, and {character: voice} of those in another voice: {"C01": {"how": "studio", "voice":
    "warm-girl"}}, the how only when one was chosen. ValueError for one that does not read: it holds somebody's choices, so it is
    neither passed over nor written over."""
    p = os.path.join(F, 'voices', 'polish.json')
    try:
        with open(p, encoding='utf-8') as fh: got = json.load(fh)
    except FileNotFoundError:
        return {}, {}
    except (OSError, ValueError) as e:
        raise ValueError(f'voices/polish.json can\'t be read ({e}). It holds the edits chosen: put it right by hand, or delete it to begin again')
    if not isinstance(got, dict): raise ValueError('voices/polish.json has to be a list of choices, {"C01": "studio", "V05": "raw"}: put it right by hand')
    both = {k: v if isinstance(v, dict) and v and not set(v) - {'how', 'voice'} and isinstance(v.get('voice', ''), str) else {'how': v} for k, v in got.items()}
    hows = {k: v['how'].lower() if isinstance(v['how'], str) else v['how'] for k, v in both.items() if 'how' in v}; bad = [f'"{k}": {json.dumps(v)}' for k, v in hows.items() if not isinstance(v, str) or v not in HOW]
    alone = [k for k, v in both.items() if 'voice' in v and not re.match(r'C\d', k)]
    if alone: raise ValueError(f'voices/polish.json has a voice for {", ".join(alone)}: a voice is a character\'s (C01), for all its lines: put it right by hand')
    if bad: raise ValueError(f'voices/polish.json has {", ".join(bad)}, which is none of {", ".join(HOW)}: put it right by hand')
    return hows, {k: v['voice'] for k, v in both.items() if v.get('voice')}


def choices(F): return settings(F)[0]


def chosen(F, lid, cid):
    """The edit somebody chose for a line: its own choice, else its character's; None when nobody did."""
    got = choices(F); return got.get(lid) or got.get(cid)


def voice_of(F, cid):
    """The voice box's voice a character's lines are said in; None for the person's own."""
    return settings(F)[1].get(cid)


def polished(l):
    """What polish() and said_in() said of a line; {} for an AI line, or one from before there was a choice."""
    return next((t['polish'] for t in l.get('takes') or [] if t.get('polish')), {})


def said_as(l):
    """The voice an own line was built in, or was to be (record.py: other words came out); None for the person's own."""
    return polished(l).get('said_as')


def same_take(l, info):
    """Whether a line was built from this very stretch of this recording, whatever its take is called."""
    t = next(iter((l or {}).get('takes') or []), {}); of = ('recording', 'cut_from', 'cut_to') if info.get('recording') else ('raw',)
    return bool(t) and [t.get(k) for k in of] == [info.get(k) for k in of]


def edited(l):
    """How an own line was edited, or None: an AI line, or one from before there was a choice."""
    return polished(l).get('how')


def choose(F, ids, how):
    """Keeps the choice of lines or characters in voices/polish.json; 'default' takes it back."""
    hows, voices = settings(F); hows = {k: v for k, v in hows.items() if k not in ids}
    if how != 'default': hows.update({i: how for i in ids})
    _keep(F, hows, voices)


def choose_voice(F, ids, voice):
    """Keeps whose voice characters speak in; None: the person's own."""
    hows, voices = settings(F); voices = {k: v for k, v in voices.items() if k not in ids}
    if voice: voices.update({i: voice for i in ids})
    _keep(F, hows, voices)


def _keep(F, hows, voices):
    got = {k: {**({'how': hows[k]} if k in hows else {}), 'voice': voices[k]} if k in voices else hows[k] for k in {**hows, **voices}}
    p = os.path.join(F, 'voices', 'polish.json'); os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p + '.tmp', 'w', encoding='utf-8') as fh: json.dump(dict(sorted(got.items())), fh, indent=1)
    os.replace(p + '.tmp', p)


def film_level(F, lines):
    """How loud the AI voices' lines are, in the middle: what own recordings are made as loud as."""
    got = [speech_level(film.path_of(F, l['file'])) for l in lines if not l.get('own') and l.get('file') and os.path.exists(film.path_of(F, l['file']))]
    got = sorted(v for v in got if v is not None)
    return got[len(got) // 2] if got else LEVEL


# ---- the commands

KEEP_DAYS = 14                           # a preview not asked for again in this time goes


def preview(F, src, line=None, how=None, voice=None, words=None, language='en'):
    """before.wav and after.wav of a recording, or of a line's part of it once that is filed, in the harness folder. voice: 'own', or one of
    the voice box's; the one chosen for the line's character when none is named; it is checked as the film's line is. words: the
    script's, which may be heard in it beside those Whisper heard in the recording."""
    import voice_box
    note, line_ = {}, None
    if line:
        take = film.own_take(F, line); note = film.take_note(take) if take else {}
        if os.path.realpath(os.path.join(F, note.get('recording') or '')) != os.path.realpath(src): note = {}
        line_ = next((l for l in film.load_lines(F) if l['id'] == line), None)
    how = how or chosen(F, line, (line_ or {}).get('character')) or DEFAULT; level = film_level(F, film.load_lines(F)); cut = note.get('cut_from'), note.get('cut_to')
    voice = (voice if voice != 'own' else None) if voice else voice_of(F, (line_ or {}).get('character'))
    was = polished(line_) if voice and note and line_ and same_take(line_, dict(note, raw=os.path.relpath(take, F))) else {}; right = (was.get('tries') or {}).get(how, {}).get('seed')
    was = dict(said_as=was['said_as'], tries={how: dict(seed=right, goes=right - voice_box.SEED + 1)}) if right else {}      # the go that the film has, or had
    try: which = voice_box.key(voice) if voice else ()
    except voice_box.BoxError as e: raise ValueError(str(e)) from None
    with open(src, 'rb') as fh: key = hashlib.sha1(fh.read() + repr((VERSION, os.path.basename(F), how, cut, level, words_beside(src), *which, *([words, sorted(was.items())] if voice else []))).encode()).hexdigest()[:20]
    home = previews(); d = os.path.join(home, key); js = os.path.join(d, 'preview.json')
    for old in os.listdir(home):
        p = os.path.join(home, old)
        try:
            if old != key and time.time() - os.path.getmtime(p) > KEEP_DAYS * 86400: shutil.rmtree(p) if os.path.isdir(p) else os.remove(p)
        except OSError: pass                                                   # another run took it
    if not os.path.exists(js):
        tmp = tempfile.mkdtemp(prefix='.making-', dir=home)
        try:
            polish(src, os.path.join(tmp, 'before.wav'), 'raw', *cut, level); after = os.path.join(tmp, 'after.wav')
            make = lambda voice=None, seed=None: (polish(src, after, how, *cut, level, voice, seed), after)
            heard = ' '.join(w['text'] for w in words_beside(src) or [] if (cut[0] or 0) <= (w['start'] + w['end']) / 2 <= (cut[1] or 1e9))
            got = said_in(make, how, voice, [w for w in (words, heard) if w], language, was) if voice else make()[0]
            if 'no_voice' in got: raise NoVoice(got['no_voice'])                # nothing to keep: the next one may work
            with open(os.path.join(tmp, 'preview.json'), 'w', encoding='utf-8') as fh: json.dump(dict(got, film=os.path.basename(F)), fh, indent=1, ensure_ascii=False)     # whose it is: the app gives it for no other
            shutil.rmtree(d, ignore_errors=True); os.replace(tmp, d)           # whole or not at all: the page may be reading it
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    os.utime(d)
    with open(js, encoding='utf-8') as fh: return dict(json.load(fh), in_film=bool(note and line_ and edited(line_) == how and said_as(line_) == voice and not {'other_words', 'no_voice'} & set(line_['takes'][0]['polish'])), before_file=os.path.join(d, 'before.wav'), after_file=os.path.join(d, 'after.wav'))


def main():
    F = film.film_root()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); sub = ap.add_subparsers(dest='do', required=True)
    sub.add_parser('check').add_argument('recording')
    p = sub.add_parser('preview'); p.add_argument('recording'); p.add_argument('--line', metavar='VID'); p.add_argument('--how', type=str.lower, choices=HOW); p.add_argument('--voice', metavar='VOICE|own'); p.add_argument('--words', help='the script\'s, for the check of a line in another voice'); p.add_argument('--language', default='en')
    c = sub.add_parser('choose'); c.add_argument('ids', nargs='+', metavar='VID|CID'); c.add_argument('how', type=str.lower, choices=(*HOW, 'default'))
    c = sub.add_parser('voice'); c.add_argument('ids', nargs='+', metavar='CID'); c.add_argument('voice', metavar='VOICE|own')
    A = ap.parse_args()
    if A.do == 'voice':
        import voice_box
        bad = [i for i in A.ids if not re.fullmatch(r'C\d+[A-Za-z]?', i)]
        if bad: sys.exit(f'{", ".join(bad)}: name characters (C01)')
        try:
            if A.voice != 'own': voice_box.sample(A.voice)
            choose_voice(F, A.ids, None if A.voice == 'own' else A.voice)
        except (ValueError, voice_box.BoxError) as e: sys.exit(str(e))
        print(f'{" ".join(A.ids)}: ' + ('their own voice' if A.voice == 'own' else A.voice) + '.', end=' '); built = [l['id'] for l in film.load_lines(F) if l.get('own') and l.get('character') in A.ids]
        print(f'The lines that are built already change with: record.py --redo {" ".join(built)}' if built else 'No line of theirs is built yet'); return
    if A.do == 'choose':
        bad = [i for i in A.ids if not re.fullmatch(r'[VC]\d+[A-Za-z]?', i)]
        if bad: sys.exit(f'{", ".join(bad)}: name lines (V05) or characters (C01)')
        try: choose(F, A.ids, A.how)
        except ValueError as e: sys.exit(str(e))
        print(f'{" ".join(A.ids)}: {A.how}. A line that is built already changes with: record.py --redo <line>'); return
    if not os.path.isfile(A.recording): sys.exit(f'no such recording: {A.recording}')
    try:
        if A.do == 'preview': got = preview(F, A.recording, A.line, A.how, A.voice, A.words, A.language)
        else:
            x, m = measured(A.recording); rating, words = verdict(m) if len(x) else ('again', UNREADABLE)
            got = dict(rating=rating, words=words, **{k: v for k, v in (m or {}).items() if k != 'profile'})
    except (ValueError, RuntimeError) as e:
        sys.exit(str(e))
    print(json.dumps(got, indent=1, ensure_ascii=False))


if __name__ == '__main__': main()
