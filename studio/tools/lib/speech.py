"""Where the voice is in a recording, by its own loudness: told from the room's noise, a breath and a click. One home for
the rule: a recorded line's first and last word (voices/measure.py, record.py), the pauses a recording is split at
(voices/own_voice.py) and what the mouth follows (blender/lipsync.py).

    level(x) -> dB every HOP            x: 16-bit mono samples at RATE, as numbers
    quiet(e) -> [(from, to, True)]      the silences, from the levels e (0 is the voice's loud parts)
    edges(x) -> (first, last) or None   the voice's first and last sound; None when there is no voice
    cut_from(x, first) -> ms            where a cut before that first sound may begin
    empty(x), heard(silences, speech, length)

Times are whole milliseconds; the levels were set on 90 lines of three speakers with phone times. After a change to any of
them, run blender/fixtures/mouth-cues/measure_cues.py: the tests do not hold them all (blender/README.md, How well it is
timed). numpy only."""
import numpy as np

RATE = 48000                             # samples a second, as blender/dialogue.py's track
HOP, WINDOW = 10, 30                     # the loudness is measured over WINDOW, every HOP
PAUSE = 150                              # the shortest silence that rests the mouth: a p, t or k is shut for less
SILENT = -35                             # dB under the line's loud parts, and at least FLOOR over its background
FLOOR, SILENT_MOST = 6, -25              # (a noisy recording), but never nearer the loud parts than SILENT_MOST
SURE = -22                               # dB: a sound this loud, FLOOR over the background and in no silence, is surely speech
BREATH = -14                             # dB: sound on its own that never gets this loud is a breath or a click, no word
REACH = 100                              # how far a line's sound may go past its speech
NEAR = 150                               # how long the shut part of an "sk" or "st" may last
FADED = 40                               # a line file fades in and out (voices/film.py's trim): nothing starts in there
FULL = 90.3                              # level() of the loudest sound there is, 0 dBFS
NOTHING = -62                            # dBFS: a recording whose loud parts are under this has no voice in it,
HISS, FLAT = -50, 10                     # nor one under HISS whose loud parts are less than FLAT dB over its background


def joined(pieces):
    """Pieces that touch and show the same letter as one."""
    out = []
    for a, b, v in pieces:
        if out and out[-1][1] == a and out[-1][2] == v: out[-1] = (out[-1][0], b, v)
        else: out.append((a, b, v))
    return out


def runs(letters):
    """One letter each HOP as pieces, each hop's time in the middle of its share."""
    half = HOP // 2
    return joined([(max(0, k * HOP - half), k * HOP + half, v) for k, v in enumerate(letters)])


def level(x):
    """The loudness in dB over WINDOW, around every HOP."""
    n, h = RATE * WINDOW // 1000, RATE * HOP // 1000
    total = np.concatenate([[0.0], np.cumsum(np.pad(x, (n // 2, n)) ** 2)])
    at = np.arange(0, len(x), h)
    return 10 * np.log10((total[at + n] - total[at]) / n + 1e-3)


def empty(x):
    """Whether there is no voice in the line's samples: nothing at all, or only the room (a voice turned far down is one)."""
    if not len(x): return True
    loud, low = np.percentile(level(x) - FULL, (95, 3))
    return loud < NOTHING or (loud < HISS and loud - low < FLAT)


def room(e):
    """The background in the levels e: their quietest part, without a line file's fades, which are quieter than the room."""
    n = FADED // HOP
    return np.percentile(e[n:-n] if len(e) > 4 * n else e, 3)


def hushed(e):
    """The levels e (0 is the line's loud parts) as pieces, True under the line's own threshold."""
    return runs((e < min(max(SILENT, room(e) + FLOOR), SILENT_MOST)).tolist())


def quiet(e):
    """The silences, as pieces, from the levels e: under the line's own threshold, or in a breath or a click, a sound
    between two silences, one of them a PAUSE or the file's edge, that never gets as loud as BREATH (every word has a
    vowel, and a vowel does)."""
    sounds = hushed(e)
    wide = lambda k: not 0 <= k < len(sounds) or sounds[k][1] - sounds[k][0] >= PAUSE or k in (0, len(sounds) - 1)
    return [(a, b, True) for k, (a, b, hush) in enumerate(sounds)
            if hush or ((wide(k - 1) or wide(k + 1)) and max(e[(a + HOP - 1) // HOP:b // HOP + 1]) < BREATH)]


def silences(e):
    """quiet(e) as plain spans, those that touch made one."""
    return [p[:2] for p in joined(quiet(e))]


def heard(silences, speech, length):
    """The line's sound: its speech, moved to where the sound that is there at its start began and the one at its end stops.
    Up to REACH further out: a sound that goes on past that, or into the file's fade, is a breath or the room, and moves
    nothing. Further in when the speech starts or ends in silence (the record took a breath for a word)."""
    a, b = speech
    start = next((q for p, q in silences if p <= a < q), None)
    stop = next((p for p, q in silences if p < b <= q), None)
    if start is None:
        start = max((q for _, q in silences if q <= a), default=0)
        start = start if start >= max(a - REACH, FADED) else a
    if stop is None:
        stop = min((p for p, _ in silences if p >= b), default=length)
        stop = stop if stop <= min(b + REACH, length - FADED) else b
    return (start, stop) if start < stop else (a, b)


def edges(x):
    """The voice's first and last sound in the samples: from the first and the last moment that is surely speech (SURE), out
    to where the sound that is there began and stops (heard()). A soft first h, f or th is in it; a breath on its own is not."""
    if empty(x): return None
    e = level(x); e -= np.percentile(e, 95)
    hush = silences(e)
    sure = [k * HOP for k in np.where(e > max(SURE, room(e) + FLOOR))[0] if not any(a <= k * HOP < b for a, b in hush)]
    return tuple(map(int, heard(hush, (sure[0], sure[-1] + HOP), len(x) * 1000 // RATE))) if sure else None


def cut_from(x, start):
    """Where a cut before the first word (start) may begin without losing any of it: a soft sound that ends less than NEAR
    before it is kept, as it may be the "s" of "school" and not a breath."""
    e = level(x); e -= np.percentile(e, 95)
    return min([a for a, b, hush in hushed(e) if not hush and a < start <= b + NEAR], default=start)
