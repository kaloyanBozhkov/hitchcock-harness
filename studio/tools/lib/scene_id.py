"""Scene ids, as the Hitchcock Harness reads them (its src/lib/scene-id.ts).

A scene id is its folder's name under generations/: "S2", a lettered one "S2b", and a part "S2.1" (a scene split off S2 is
named after it with a part number). File names put the id first as it is: S2.1-prompt-v3.txt, S2.1-lines.json,
takes/take1/S2.1-take1-480p.mp4, generations/S2.1/. Strip an extension with os.path.splitext or rsplit('.', 1), never
split('.'), or "S2.1-take1-480p.mp4" is cut at the part's dot.

    SCENE_NUM        the id body as a regex source, S, a number, at most one part: "S2", "S2.1" (no letter)
    SCENE_ID         a whole scene id: "S2", "S2b", "S2.1", "S2.1b"
    SCENE_WORD       a scene id without a letter standing as a word inside a text ("S2.1 · take 1"; never the "S2" of "S2.1")
    FIX_NAME         a pick-up's name, a part kept whole: "FIX-door-S4", "FIX-door-S2.1"
    is_scene_id(s), parse_scene_id(s) -> (n, part or None, letter or None) or None
    scene_id_key(s): the id as its folder is named, "s03B" -> "S3b" (None for anything else)
    scene_lineage(s): the scene and the scenes it came from, nearest first: S2.1b -> [S2.1b, S2.1, S2]
    scene_sort_key(s): film order S2 < S2.1 < S2.2 < S2.10 < S2b < S3 < S10, anything else after, by name
Shared by tools/blender/film_video.py, tools/blender/dialogue.py, tools/film/land.py, tools/takes/record_sent.py, tools/prompts/check.py, tools/lib/script_md.py,
tools/edit/first_cut.py and tools/previz/timing.py. Tested by tools/lib/test_scene_id.py."""
import re
# the patterns are ASCII only (re.A), as the app's JavaScript ones: "S٣" is not S3

SCENE_NUM = r'S\d+(?:\.\d+)?'
SCENE_ID = re.compile(r'^S\d+(?:\.\d+)?[A-Za-z]?$', re.A)
SCENE_PLAIN = re.compile(r'^S\d+(?:\.\d+)?$', re.A)
_END = r'(?![A-Za-z0-9_]|\.\d)'                # the id ends here: no letter, digit or further ".<digit>" follows
SCENE_WORD = SCENE_NUM + _END
SCENE_WORD_L = SCENE_NUM + r'[A-Za-z]?' + _END   # the same, a letter allowed ("S2b")
FIX_NAME = r'FIX-[\w-]+(?:\.\d+[\w-]*)*'
_PARSE = re.compile(r'^S(\d+)(?:\.(\d+))?([A-Za-z])?$', re.A)


def is_scene_id(s):
    return isinstance(s, str) and bool(SCENE_ID.match(s))


def parse_scene_id(s):
    """'S2.1b' -> (2, 1, 'b'); 'S2' -> (2, None, None); None for anything that is not a scene id."""
    m = _PARSE.match(s) if isinstance(s, str) else None
    return (int(m.group(1)), int(m.group(2)) if m.group(2) is not None else None, m.group(3)) if m else None


def scene_id_key(s):
    """A scene id as its folder is named: "S", the numbers without leading zeros, a lower-case letter ("s03B" -> "S3b");
    None for anything that is not a scene id."""
    p = parse_scene_id('S' + s[1:]) if isinstance(s, str) and s[:1] in ('s', 'S') else None
    if not p:
        return None
    n, part, letter = p
    return f'S{n}' + (f'.{part}' if part is not None else '') + (letter.lower() if letter else '')


def scene_lineage(s):
    """The scene and the scenes it came from, nearest first, as their folders are named: S2.1b -> [S2.1b, S2.1, S2];
    S2b -> [S2b, S2]; S2 -> [S2]; [] for anything that is not a scene id."""
    key = scene_id_key(s)
    if not key:
        return []
    n, part, letter = parse_scene_id(key)
    return [key] + ([f'S{n}.{part}'] if letter and part is not None else []) + ([f'S{n}'] if letter or part is not None else [])


def _natural(s):
    return tuple((0, int(c), '') if c.isdigit() else (1, 0, c.lower()) for c in re.findall(r'\d+|\D+', s))


def scene_sort_key(s):
    """Film order, as the app's compareSceneIds: the number, then the natural order of the whole id (so S2 < S2.1 < S2.10
    < S2b, the dot sorting before a letter). Anything that is not a scene id sorts after the ids, by name."""
    p = parse_scene_id(s)
    return (0, p[0], _natural(s), s) if p else (1, 0, _natural(s), s)
