"""Build the film's lines from the raw takes in audio/raw/ (spoken on Higgsfield, or on fal.ai by fal_tts.py): verify each take by
its transcript (Whisper on this Mac), cut the line out of a take that also speaks the line before it, join the parts of a
line with a written (beat), trim to the speech edges, speed up by TEMPO (pitch kept), and assemble a numbered table read at
the planned timing: GAP s word to word between lines, longer (or negative, for an interruption) only where the script
writes it (GAP_BEFORE). Calls no service.
    FILM=<film> .venv/bin/python tools/voices/record.py                    build every line that has a take and no record yet
    FILM=<film> .venv/bin/python tools/voices/record.py --redo V05 V07     rebuild these from their newest raw takes (old kept)
    … --redo V05 --no-wait     does nothing, and exits 75, while another run writes audio/lines.json (the app, which asks again)
    … --redo V05 --no-read     without a new table read: more lines come right after it (the app, which builds them one by one)
    FILM=<film> .venv/bin/python tools/voices/record.py --changed          rebuild every line whose text or voice changed
    FILM=<film> .venv/bin/python tools/voices/record.py --read [--take N]  only rebuild the table read and the 'start' times
    FILM=<film> .venv/bin/python tools/voices/record.py --todo             list the takes still to speak, with their text
The tables (LINES, GAP, BEAT, GAP_BEFORE, TEMPO, EQUIV, ALLOW_EVENTS) come from <film>/voices/spec.py.
Raw takes: audio/raw/<VID>-<name>-<n>.mp3 (or .wav), where <n> is the part number, 1 for a line without a (beat); the
newest file of each part is used. A take may also speak the line before it (sent as the turn before in the same dialogue):
the part's words are found in its transcript and cut out by their word times. A take whose words are not the line is
used whole and the line is marked to check (verified false). Every raw take stays in audio/raw/; a replaced line file is
kept in audio/takes/ and lines.json is snapshotted in audio/history/. Picks (note, chosen_take, alternates) survive.
A character who speaks with a person's own recordings (pick.py --own): its lines are built from the takes own_voice.py cut
from them (audio/raw/<VID>-<name>-<n>.own.wav), the whole line at its natural speed with its own pauses (no TEMPO, no
BEAT), edited by polish.py from the recording itself (raw, clean or studio: voices/polish.json) and made as loud as the other
characters' lines. When a voice was chosen for the character (polish.py voice), the voice box says each line again in it after
the edit, on this Mac, and Whisper checks its words: with other words twice, or when the voice box fails, the line is in the
person's own voice, marked to check, and the next --redo has other goes at it. A line that is in that voice already, from the same
recording, is not lost to either: it stays as it was, with the edit it had, marked to check ("not_built" in its polish: the edit that was
wanted, and why not), until --redo. The line as it was before that is audio/plain/<VID>-<name>.wav ("plain" in lines.json): the mouth cues are made from it
(tools/blender/lipsync.py). A take filed before there was a choice is built as it was then. A recording whose words
are not the line's is never built: the run says what was said and what the script says, and the line stays as it was.
Writes audio/lines/<VID>-<name>.wav, audio/lines.json, audio/table-read-vN.wav/.mp3."""
import json, os, re, shutil, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import film, polish
from measure import f0, speech_edges, speech_level

TAKEN = 75                    # --no-wait: try again
F = film.film_root(); LOCK = None
if '--no-wait' in sys.argv:   # before the film's own Python is loaded: the app asks every second
    LOCK = film.lock_lines(F, wait=False)
    if LOCK is None: print('audio/lines.json is being written by another run', file=sys.stderr); sys.exit(TAKEN)
S_ = film.load_spec(F)
LINES = S_.LINES; GAP = getattr(S_, 'GAP', 0.5); BEAT = getattr(S_, 'BEAT', 0.8); GAP_BEFORE = getattr(S_, 'GAP_BEFORE', {})
TEMPO = getattr(S_, 'TEMPO', 1.2); EQ = getattr(S_, 'EQUIV', {}); ALLOW = set(getattr(S_, 'ALLOW_EVENTS', ()))
LD = os.path.join(F, 'audio', 'lines'); TMP = os.path.join(F, 'audio', '.tmp')


def tempo_of(cid):
    """TEMPO is one factor for every line, or a dict per character ({'C01': 1.25, 'default': 1.2})."""
    return float(TEMPO.get(cid, TEMPO.get('default', 1.2))) if isinstance(TEMPO, dict) else float(TEMPO)


KEEP = ('note', 'chosen_take', 'alternates', 'previous')     # user picks and history survive a re-record


clean = film.clean


def parts_of(tags, parts): return film.parts_of(tags, parts, BEAT)


def raw_take(lid, k, nparts): return film.raw_take(F, lid, k, nparts)


def take(lid, k, text, nparts, language='en'):
    """Part k of a line from its raw take: (file to trim, transcript, verified, info). The part's words are cut out of a
    take that speaks more than the line (the line before it as context), 0.1 s before the first word to the middle of the
    pause after the last."""
    fn = raw_take(lid, k + 1, nparts)
    if not fn: return None
    W = [w for w in film.words_of(fn, language=language) if w.get('type', 'word') == 'word']
    heard = ' '.join(w['text'] for w in W)
    W = film.as_written(W, [text], EQ); toks = [(i, t) for i, w in enumerate(W) for t in film.canon(w['text'], EQ)]
    want = film.canon(text, EQ)
    info = dict(raw=os.path.relpath(fn, F))
    if [t for _, t in toks] == want:
        ok = lid in ALLOW or ('[' not in heard and '(' not in heard)
        return fn, heard, ok, info
    j = film.whole_words(toks, want)
    if j is None:
        return fn, heard, False, info
    i0, i1 = toks[j][0], toks[j + len(want) - 1][0]
    t0 = max(0.0, W[i0]['start'] - 0.1) if i0 == 0 else (W[i0 - 1]['end'] + W[i0]['start']) / 2
    t1 = (W[i1]['end'] + W[i1 + 1]['start']) / 2 if i1 + 1 < len(W) else film.dur(fn)
    cut = os.path.join(TMP, f'{lid}-{k}-cut.wav')
    film.ff('-i', fn, '-ss', f'{t0:.3f}', '-to', f'{t1:.3f}', '-ac', '1', '-ar', '44100', cut)
    info.update(cut_from=round(t0, 3), cut_to=round(t1, 3))
    return cut, ' '.join(w['text'] for w in W[i0:i1 + 1]), True, info


def own_take(lid, text):
    """A line's newest own recording, as take(): the whole of it, verified when its words are the line's, or when the person
    said so of exactly this text (own_voice.py --said)."""
    fn = film.own_take(F, lid)
    if not fn: return None
    note = film.take_note(fn); heard = ' '.join(w['text'] for w in note.pop('words')); want = film.canon(text, EQ)
    ok = note.get('said') == text or (bool(want) and film.says(heard, text, EQ))
    return fn, heard, ok, dict(raw=os.path.relpath(fn, F), **note)


def wanted(lid, cid, old):
    """The edit an own line is to have: the one chosen, else polish.DEFAULT, or None (as it was made then) for a take filed before
    there was a choice, unless its character has another voice, which comes after an edit."""
    then = not polish.voice_of(F, cid) and any('clean' in t for t in old.get('takes') or [])
    return polish.chosen(F, lid, cid) or (None if then else polish.DEFAULT)


def settled(lid, cid, old):
    """Whether an own line is as it is to be, or was tried: one that the voice box could not build again waits for --redo."""
    p = polish.polished(old); tried = [p.get('how'), *([p['not_built']['how']] if 'not_built' in p else [])]
    return p.get('said_as') == polish.voice_of(F, cid) and wanted(lid, cid, old) in tried


def as_it_was(rec):
    """A line that was wanted with another edit and could not be built, wanted as it is again: nothing is left to check."""
    p = polish.polished(rec); no = p.get('not_built')
    if not no or wanted(rec['id'], rec['character'], rec) != p['how'] or no['how'] == p['how']: return rec
    return dict(rec, verified=no['verified'], takes=[dict(t, polish={k: v for k, v in t['polish'].items() if k != 'not_built'}) if t.get('polish') else t for t in rec['takes']])


def keeps(old, info):
    """Whether the film's line is in the voice wanted already and from this very recording, when it can't be made
    now, or comes out with other words."""
    now, p = info['polish'], polish.polished(old or {})
    return bool({'other_words', 'no_voice'} & set(now)) and polish.same_take(old, info) and p.get('said_as') == now['said_as'] and not {'other_words', 'no_voice'} & set(p)


def build_own(fn, info, wav, how, level, voice=None, words=(), language='en', plain=None, old=None):
    """An own line's file from its take, as loud as level: (its first and last sound). The edit starts from the recording and
    not from the take, as the room is heard best in all of it. voice: the voice box's, that says it after the edit; words: what
    may be heard then; plain: the file for the line before that; old: the line's record, which knows the goes it had."""
    src, cut = os.path.join(F, info.get('recording') or ''), (info.get('cut_from'), info.get('cut_to'))
    make = lambda **k: polish.polish(src, wav, how, *cut, level, **k) if os.path.isfile(src) else polish.polish(fn, wav, how, level=level, **k)
    try: info['polish'] = polish.said_in(lambda voice=None, seed=None: (make(voice=voice, seed=seed, plain=plain), wav), how, voice, words, language, polish.polished(old or {}) if polish.same_take(old, info) else {}, EQ) if voice else make()
    except ValueError as e: sys.exit(f'{info["raw"]}: {e}')
    return tuple(info['polish']['speech'])


def starts(out):
    """Each line's place in the table read."""
    # GAP is word to word: each file is placed so its first word falls GAP s after the previous line's last word, so the
    # room the trim leaves either side of the speech (film.trim) does not lengthen the gaps. Lines without speech edges
    # (older records) count their whole file as speech.
    t = 0.0      # where the previous line's speech ended
    for i, l in enumerate(out):
        s0, s1 = l.get('speech_start') or 0.0, l.get('speech_end') or l['seconds']
        l['start'] = round(max(0.0, (t + GAP_BEFORE.get(l['id'], GAP)) - s0 if i else 0.0), 3); t = l['start'] + s1


def table_read(out, take_n):
    import numpy as np
    starts(out); A = os.path.join(F, 'audio')
    if take_n is None:
        nums = [int(m.group(1)) for f in os.listdir(A) for m in [re.match(r'table-read-v(\d+)\.(wav|mp3)$', f)] if m]
        take_n = max(nums or [0]) + 1
    tr = os.path.join(A, f'table-read-v{take_n}.wav')
    clips = [np.frombuffer(subprocess.run(['ffmpeg', '-v', 'error', '-i', film.path_of(F, l['file']), '-ac', '1', '-ar', '44100', '-f', 'f32le', '-'],
                                          capture_output=True, check=True).stdout, np.float32) for l in out]
    buf = np.zeros(int((max(l['start'] for l in out) + 1) * 44100) + max(len(c) for c in clips), np.float32)
    for l, c in zip(out, clips):
        i0 = int(round(l['start'] * 44100)); buf[i0:i0 + len(c)] += c
    buf = buf[:int(round(max(l['start'] + l['seconds'] for l in out) * 44100))]
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-f', 'f32le', '-ar', '44100', '-ac', '1', '-i', '-', tr], input=np.clip(buf, -1, 1).tobytes(), check=True)
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', tr, '-b:a', '192k', tr.replace('.wav', '.mp3')], check=True)
    return tr.replace('.wav', '.mp3')


def main():
    a = sys.argv[1:]
    redo = set()
    if '--redo' in a:
        i = a.index('--redo') + 1
        while i < len(a) and not a[i].startswith('--'): redo.add(a[i]); i += 1
    take_n = int(a[a.index('--take') + 1]) if '--take' in a else None
    changed_ok, read_only, todo = '--changed' in a, '--read' in a, '--todo' in a
    cast = json.load(open(os.path.join(F, 'voices', 'cast.json')))
    missing = sorted({c for _, c, _, _ in LINES} - set(cast))
    if missing and not (redo and not redo & {l for l, c, _, _ in LINES if c in missing}): sys.exit('no voice in voices/cast.json for ' + ' '.join(missing) + ' (pick.py records the approved voice)')
    lock = None if todo else LOCK or film.lock_lines(F)  # held until this run ends
    done = {l['id']: l for l in film.load_lines(F)}
    if any(film.own(r) for r in cast.values()):
        try: polish.choices(F)
        except ValueError as e: sys.exit(str(e))
    os.makedirs(LD, exist_ok=True); os.makedirs(TMP, exist_ok=True)
    out, stale, recorded, prev, snap, waiting, to_record, differs, level = [], [], [], None, None, [], [], [], None
    for lid, cid, tags, parts in LINES:
        old = done.get(lid)
        if cid in missing:                       # --redo of the others' lines: no voice yet, so nothing to build
            if old: out.append(dict(old))
            continue
        own = film.own(cast[cid])
        P = parts_of(tags, parts); sent = ' (beat) '.join(p[0] for p in P)
        text = ' (beat) '.join(clean(p[0]) for p in P); plain = ' '.join(clean(p[0]) for p in P)
        if own: P, sent = [(plain, tags, 0)], text               # a person speaks the line in one go
        vid = cast[cid].get('voice_id'); sig = json.dumps([cid, vid, P], ensure_ascii=False)
        have = bool(old) and os.path.exists(film.path_of(F, old['file']))
        moved = have and bool(old.get('own')) != own             # from an AI voice to own recordings, or back
        if have and (lid not in redo or read_only) and not (own and moved and not read_only):
            same = not moved and (not own or settled(lid, cid, old)) and (old['sig'] == sig if 'sig' in old else (film.canon(old.get('text', ''), EQ) == film.canon(text, EQ) and old.get('character') == cid))
            if same or not changed_ok or read_only:
                rec = dict(old)
                if same: rec = as_it_was(dict(rec, sig=sig)) if own else dict(rec, sig=sig)
                else: stale.append(lid)
                out.append(rec); prev = plain; continue
        if read_only: sys.exit(f'{lid} has no recording yet; run without --read first')
        need = [k for k in range(len(P)) if not (film.own_take(F, lid) if own else raw_take(lid, k + 1, len(P)))]
        if need or todo:
            if own and need: to_record.append(f'  {lid}  {cast[cid]["name"]}: {text}' + ('  (still in the voice from before)' if have else ''))
            for k in [] if own else need:
                waiting.append(f'  audio/raw/{lid}-{cast[cid]["name"].lower()}-{k + 1}.mp3  {cast[cid]["name"]}: '
                               + (f'[{P[k][1]}] ' if P[k][1] else '') + P[k][0])
            if old: out.append(dict(old))
            prev = plain; continue
        spoken = [own_take(lid, plain)] if own else [take(lid, k, clean(p[0]), len(P), film.language_of(S_, cid)) for k, p in enumerate(P)]
        if own and not spoken[0][2]:
            differs.append((lid, cast[cid]['name'], plain, spoken[0]))
            if old: out.append(dict(old))
            prev = plain; continue
        if snap is None: snap = film.snapshot_lines(F, 'before-record') or ''
        wav = os.path.join(LD, f'{lid}-{cast[cid]["name"].lower()}.wav')
        pieces, trs, oks, info = [], [], [], []
        if own and level is None: level = polish.film_level(F, [*out, *done.values()])
        polished = own and ('clean' not in spoken[0][3] or bool(polish.chosen(F, lid, cid) or polish.voice_of(F, cid)))
        if polished: _, tr, ok, inf = spoken[0]; trs, oks, info = [tr], [ok], [inf]
        for k, (t, ptags, before) in enumerate([] if polished else P):
            if k:
                g = os.path.join(TMP, f'{lid}-{k}-gap.wav'); film.silence(before, g); pieces.append(g)
            fn, tr, ok, inf = spoken[k]
            pw = os.path.join(TMP, f'{lid}-{k}.wav'); film.trim(fn, pw); pieces.append(pw); trs.append(tr); oks.append(ok); info.append(inf)
        joined, new = os.path.join(TMP, f'{lid}-joined.wav'), os.path.join(TMP, f'{lid}-new.wav')      # moved to wav when its row is made
        plain_new, plain_wav = os.path.join(TMP, f'{lid}-plain.wav'), os.path.join(F, 'audio', 'plain', os.path.basename(wav)); voiced = False
        if pieces: film.concat(pieces, joined)
        tp = 1.0 if own else tempo_of(cid)
        if polished:
            s0, s1 = build_own(spoken[0][0], info[0], new, polish.chosen(F, lid, cid) or polish.DEFAULT, level, polish.voice_of(F, cid), (plain, trs[0]), film.language_of(S_, cid), plain_new, old)
            not_so = {'other_words', 'no_voice'} & set(info[0]['polish']); voiced = 'said_as' in info[0]['polish'] and not not_so
            if not_so or info[0]['polish'].get('unheard'): oks = [False]
            if have and keeps(old, info[0]):
                t, no = old['takes'][0], info[0]['polish']; had = t['polish']
                why = f'as {no["said_as"]} it said "{no["other_words"]}"' if 'other_words' in no else f'{no["said_as"]} could not be made: {no["no_voice"]}'
                had = dict(had, tries=no['tries'], not_built=dict(how=no['how'], why=why, **{k: no[k] for k in ('other_words',) if k in no}, verified=had.get('not_built', old).get('verified')))
                out.append(dict(old, text=text, tags=tags, sig=sig, verified=False, takes=[dict(t, polish=had), *old['takes'][1:]])); prev = plain
                film.save_lines(F, out + [l for l in done.values() if l['id'] not in {o['id'] for o in out}])
                print(f'{lid} {cast[cid]["name"]} CHECK: NOT BUILT AGAIN, {why}\n  the film keeps the line it had in that voice'
                      + (f', still {had["how"]} and not {no["how"]}' if had['how'] != no['how'] else '') + f'; another go: record.py --redo {lid}', flush=True)
                continue
        elif own:                                # a take from before: as loud as the others' lines, and nothing else done to it
            is_ = speech_level(joined); film.even(joined, new, level - is_ if is_ is not None else 0.0)
        elif abs(tp - 1.0) > 1e-6: film.atempo(joined, new, tp)
        else: shutil.copy(joined, new)
        if not polished: s0, s1 = speech_edges(new)
        kept = film.keep_previous(F, film.path_of(F, old['file'])) if have else None
        rec = {k: old[k] for k in KEEP if old and k in old}
        rec.update(id=lid, character=cid, name=cast[cid]['name'], voice_id=vid, tags=tags, text=text, transcript=' | '.join(str(x) for x in trs),
                   verified=all(oks), seconds=round(film.dur(new), 2), f0=f0(new), file=os.path.relpath(wav, F), tempo=tp,
                   speech_start=s0, speech_end=s1, edges='heard', takes=info, sig=sig,
                   padded_file=None, padded_seconds=None)
        if own: rec.update(own=True, level=level)
        if voiced: rec['plain'] = os.path.relpath(plain_wav, F)
        if len(P) > 1 and any(p[1] != tags for p in P): rec['part_tags'] = [p[1] for p in P]
        if sent != text: rec['tts_text'] = sent          # the text as sent, with its inline [directions] and CAPS
        if kept: rec['previous'] = list(rec.get('previous', [])) + [kept]
        out.append(rec); recorded.append(lid); prev = plain
        print(lid, cast[cid]['name'], 'OK ' if rec['verified'] else 'CHECK', rec['seconds'], 's', rec['f0'], 'Hz', repr(rec['transcript'])[:90], flush=True)
        if polished:
            g = info[0]['polish']; print(f'  {g["how"]}: {", ".join(g["did"]) or "as recorded, its ends trimmed"}; noise {g["before"]:.0f} dB under the voice'
                                         + (f', now {g["after"]:.0f}' if g['how'] != 'raw' else '') + ('' if g['rating'] == 'good' else f'\n  {g["words"]}'), flush=True)
            if g.get('other_words') is not None: print(f'  STILL IN THEIR OWN VOICE: as {g["said_as"]} it said "{g["other_words"]}"', flush=True)
            elif 'no_voice' in g: print(f'  STILL IN THEIR OWN VOICE: {g["said_as"]} could not be made: {g["no_voice"]}', flush=True)
            elif g.get('said_as'): print(f'  said as {g["said_as"]}' + ('; Whisper does not run here, so listen to its words' if g.get('unheard') else ''), flush=True)
        if voiced: os.makedirs(os.path.dirname(plain_wav), exist_ok=True); os.replace(plain_new, plain_wav)
        os.replace(new, wav)                     # a run that is killed leaves the file and the row it had
        film.save_lines(F, out + [l for l in done.values() if l['id'] not in {o['id'] for o in out}])
        if not voiced and os.path.exists(plain_wav): os.remove(plain_wav)
    dropped = [i for i in done if i not in {o['id'] for o in out}]
    if waiting:
        print('takes still to speak (generate_audio elevenlabs_v4 in the voice of voices/cast.json, saved as named):')
        print('\n'.join(waiting))
    if to_record:
        print('lines a person still records (hand them in with own_voice.py; no voice is made for them):')
        print('\n'.join(to_record))
    for lid, name, plain, (_, heard, _, inf) in differs:
        print(f'{lid} {name}: NOT BUILT, the recording has other words than the script\n    script:    "{plain}"\n    recording: "{heard}"  ({inf["raw"]})\n'
              '    change the line in voices/spec.py and script.md to what was said and run this again, or record the line again')
    if dropped and not todo: print('no longer in the spec, dropped from lines.json (kept in audio/history/):', ' '.join(dropped))
    if stale: print('changed (the spec, or the edit chosen) but NOT built again (pass --redo ' + ' '.join(stale) + ', or --changed):', ' '.join(stale))
    if todo:
        shutil.rmtree(TMP, ignore_errors=True); return
    now = polish.film_level(F, out) if recorded else None    # the AI lines may have come after the own recordings, or changed
    for l in [l for l in out if recorded and l.get('own') and abs(l['level'] - now) > 2]:
        wav = film.path_of(F, l['file']); tmp = os.path.join(TMP, 'level.wav')
        film.even(wav, tmp, now - l['level']); shutil.move(tmp, wav); l['level'] = now
        print(l['id'], l['name'], 'made as loud as the AI lines are now,', now, 'dBFS')
    if out and (recorded or read_only or dropped):
        if '--no-read' in a: starts(out)
        else:
            mp3 = table_read(out, take_n)
            print('table read', round(max(l['start'] + l['seconds'] for l in out), 1), 's (last word at',
                  round(out[-1]['start'] + (out[-1].get('speech_end') or out[-1]['seconds']), 1), 's) ->', os.path.relpath(mp3, F))
    film.save_lines(F, out)
    shutil.rmtree(TMP, ignore_errors=True)
    print(len(recorded), 'built,', sum(not l.get('verified') for l in out), 'lines to check,', len(waiting), 'takes still to speak'
          + (f', {len(to_record)} lines still to record' if to_record else ''))
    if differs: sys.exit(1)


if __name__ == '__main__': main()
