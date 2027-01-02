"""What somebody chose for a film's own recordings, <film>/voices/polish.json: how a line or a character sounds, and whose voice a character has.
    {"C01": "studio", "C02": {"how": "clean", "voice": "warm-girl"}, "V05": "raw"}
A line's own edit comes before its character's. A character with an edit and no voice speaks in the person's own, by choice; one that is not in
the file has no choice yet, and gets its universe's voice (tools/voices/record_page.py make).
    settings(F) -> ({line or character: how}, {character: voice})      ValueError for a file that does not read
    keep(F, hows, voices)                                              writes both, whole or not at all
    box_voices() -> {id: name}                                         the voices of the voice box (tools/voicebox/), installed or not
Standard library only. The app reads and writes the same file (src/server/record/hear.ts)."""
import json, os, re

HOW = ('raw', 'clean', 'studio')         # the edits of tools/voices/polish.py
DEFAULT = 'clean'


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


def keep(F, hows, voices):
    got = {k: {**({'how': hows[k]} if k in hows else {}), 'voice': voices[k]} if k in voices else hows[k] for k in {**hows, **voices}}
    p = os.path.join(F, 'voices', 'polish.json'); os.makedirs(os.path.dirname(p), exist_ok=True)
    part = f'{p}.{os.getpid()}.tmp'
    with open(part, 'w', encoding='utf-8') as fh: json.dump(dict(sorted(got.items())), fh, indent=1)
    os.replace(part, p)


def box_voices():
    with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'voicebox', 'voices', 'voices.json'), encoding='utf-8') as fh:
        return {i: v['name'] for i, v in json.load(fh).items()}
