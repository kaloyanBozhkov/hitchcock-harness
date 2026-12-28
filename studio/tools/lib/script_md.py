"""The spoken lines of a video-driven film's script.md: the "### S<n> · <title> · <location>" sections (S2, S2b, S2.1) under "## Script"
(the whole file when it has no such heading), one entry per dialogue row in film order. A dialogue row is
    **NAME:** "words"      or      **NAME** *(direction):* "words"
and only the words in quotes are spoken; rows without quotes, action lines and "[N s]" timings are skipped.
    lines(path) -> [{"gen": "S1", "n": 1, "who": "Maren", "name": "MAREN", "line": "Is the lamp lit?", "at": 31}, ...]
"at" is the row's line in the file, from 1. "who" is the name as the captions spell it (who_of()): as the ID table does, else a capitalised name title-cased (MAREN -> Maren, AI stays).
    scenes(path) -> [{"gen": "S1", "title": "The lamp", "place": "L01", "placed": "the shore", "action": ["Rain on the glass."]}, ...]
every such section in film order, also one nobody speaks in: its heading, and what the frame shows, line by line without the timings.
Shared by tools/release/make_script_json.py, tools/takes/verify_clip.py and tools/voices/record_page.py."""
import os, re, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import person, scene_id

GEN = re.compile(r'^###\s+(' + scene_id.SCENE_WORD_L + '|' + scene_id.FIX_NAME + r')\b')   # S2, S2b, S2.1, FIX-door-S2.1
ROW = re.compile(r'^\*\*(?P<name>[^*:]+?):?\*\*\s*(?:\*\((?P<dir>[^)]*)\):?\*)?\s*:?\s*(?P<rest>.*)$')
QUOTE = re.compile(r'"([^"]+)"|“([^”]+)”')


def names_in(text):
    """{ID: name} of the characters in script.md's ID table ("| character | … | C01 Maren, the keeper · C02 Tobias |"), as the app reads it"""
    out, on = {}, False
    for l in text:
        if l.startswith('## '): on = bool(re.match(r'^##\s+IDs\b', l))
        cell = [c.strip() for c in l.strip().strip('|').split('|')]
        if on and l.strip().startswith('|') and re.match(r'character', cell[0], re.I):
            for part in re.split(r'\s*[,·;]\s*(?=[CLP]\d)', cell[-1]):
                m = re.match(r'^(C\d+[a-z]?)\s+(.+)$', part)
                if m: out[m.group(1)] = re.split(r',|\s+[·;]\s+|\s*\(', m.group(2))[0].strip()
    return out


def who_of(name, names=None):
    """a speaker as the captions spell it: as the ID table does (names: names_in()), when the row has it in capitals; else a capitalised
    name in small letters after each first one (D'ARCY -> D'Arcy, two letters stay: AI)"""
    name = name.strip()
    if not name.isupper():
        return name
    cid = person.find(name, names or {})
    if cid and not names[cid].isupper():
        return names[cid]
    return re.sub(r"[^\W\d_]+(?:['’][^\W\d_](?![^\W\d_]))?", lambda m: m.group(0)[:1] + m.group(0)[1:].lower(), name) if len(name.replace(' ', '')) > 2 else name


def _script(path):
    """script.md's lines, those under "## Script" alone (all of them without that heading), and how many stand before those"""
    with open(path, encoding='utf-8') as fh:
        text = fh.read().splitlines()
    start = next((i for i, l in enumerate(text) if re.match(r'^##\s+Script\b', l)), None)
    end = next((i for i in range((start or 0) + 1, len(text)) if re.match(r'^##\s', text[i])), len(text))
    return text, text if start is None else text[start + 1:end], 0 if start is None else start + 1


def scenes(path):
    out, on = [], False
    for l in _script(path)[1]:
        s = l.strip()
        if s.startswith('### '):
            m = GEN.match(s); on = bool(m)
            if on:
                parts = [p for p in re.split(r'\s*·\s*', s[m.end():].lstrip(' ·:—–-')) if p]
                at = next((p for p in parts if re.match(r'L[0-9]+\b', p)), '')
                lid = re.match(r'L[0-9]+|', at).group(0)
                out.append(dict(gen=m.group(1), title=next((p for p in parts if p != at), ''), place=lid, placed=at[len(lid):].strip(), action=[]))
        elif on and s and not re.match(r'\*\*|\*(?:\w+ )*card\b|\*v\d|\||#|>|<!--|-{3,}', s, re.I):     # no spoken row, title card, note or table
            said = re.sub(r'\s+', ' ', re.sub(r'`?\[[^\]]*\]`?|[*`]', ' ', s)).strip()
            if said and not re.fullmatch(r'\(?(?:a )?beat\)?\.?', said, re.I): out[-1]['action'].append(said)
    return out


def lines(path):
    whole, text, before = _script(path); names = names_in(whole)
    out, gen, n = [], None, 0
    for at, l in enumerate(text, before + 1):
        s = l.strip()
        if s.startswith('### '):
            m = GEN.match(s); gen = m.group(1) if m else None; n = 0
            continue
        if not gen:
            continue
        m = ROW.match(s)
        if not m:
            continue
        said = ' '.join(a or b for a, b in QUOTE.findall(m.group('rest'))).strip()
        if not said:
            continue
        n += 1
        out.append(dict(gen=gen, n=n, who=who_of(m.group('name'), names), name=m.group('name').strip(), line=said, at=at))
    return out


if __name__ == '__main__':
    import json, sys
    for r in lines(sys.argv[1]):
        print(json.dumps(r, ensure_ascii=False))
