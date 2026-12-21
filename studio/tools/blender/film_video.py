"""A film's video route, as the Hitchcock Harness reads it (its src/lib/video.ts): Higgsfield, or Blender with a style.

The brief says it in one line next to "- Aspect ratio:", "- Video: Blender, style blocky"; a scene that differs has its own,
"- Video for S3: Higgsfield" (read and kept; v1 films are whole-film Blender). No Video line: Higgsfield, as every film
was before. A bad line is a warning and leaves the film (or the scene) on Higgsfield; "Video: Blender" with no style stays
Blender, with a warning.

    python tools/blender/film_video.py <film-folder | brief-file> [--scene <G>] [--json]

prints the route of the film, or of scene G ("blender, style blocky" or "higgsfield"); the warnings go to stderr.
--json prints {"video": <the film's route or null>, "of": <G's route>, "warnings": [...]}, the app's own answer field for
field. Exit 0 on a readable brief, 2 when there is none.

    FILM_VIDEO_LINE, SCENE_VIDEO_LINE   the lines as regex sources (the app's, character for character)
    brief_video(markdown) -> (video or None, [warnings])   None: the brief has no Video line at all
    video_of(video, scene=None) -> {backend, style?}       scene G's line, else its parent's (S2.1b, S2.1, S2), else the film's
    scene_key(g) -> "S3b" for "s03B": an id as its folder is named, or None
    read_film(film_dir) -> (brief path, markdown) or None   brief.md, story.md, then a README.md that is not the scaffold's
Standard library only. Tested by tools/blender/test_film_video.py and the app's scripts/video-backend-test.ts."""
import argparse, json, os, re, sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'lib'))
import scene_id

BACKENDS = ('higgsfield', 'blender')
FILM_VIDEO_LINE = r'^[ \t>*-]*\**[ \t]*video\**[ \t]*[:=][ \t]*\**[ \t]*([A-Za-z][A-Za-z0-9_-]*)\**(?:[ \t]*,[ \t]*style[ \t]+([^*\n]+))?'
SCENE_VIDEO_LINE = r'^[ \t>*-]*\**[ \t]*video[ \t]+for[ \t]+(S\d+(?:\.\d+)?[A-Za-z]?)\**[ \t]*[:=][ \t]*\**[ \t]*([A-Za-z][A-Za-z0-9_-]*)\**(?:[ \t]*,[ \t]*style[ \t]+([^*\n]+))?'
STYLE_ID = re.compile(r'^[a-z0-9][a-z0-9-]*$')
_FILM = re.compile(FILM_VIDEO_LINE, re.I | re.M)
_SCENE = re.compile(SCENE_VIDEO_LINE, re.I | re.M)


def _style_words(raw):
    """The style as written: the rest of the line, without its spaces and one full stop at the end."""
    if raw is None:
        return None
    s = raw.strip()
    return (s[:-1] if s.endswith('.') else s).strip()


def _route_of(word, raw_style):
    """One line's route, or the problem with it (the words after "<label>: ")."""
    backend = word.lower()
    if backend not in BACKENDS:
        return None, f'"{word}" is not a video route (Higgsfield or Blender)'
    style = _style_words(raw_style)
    if style is not None and not STYLE_ID.match(style):
        return None, f'style "{style}" is not a style id (lower case, digits and hyphens)'
    return ({'backend': backend, 'style': style} if style is not None else {'backend': backend}), None


def scene_key(g):
    """A scene id as its folder is named: "S", the numbers without leading zeros, a lower-case letter ("s03B" -> "S3b");
    None for anything that is not a scene id."""
    p = scene_id.parse_scene_id('S' + g[1:]) if isinstance(g, str) and g[:1] in ('s', 'S') else None
    if not p:
        return None
    n, part, letter = p
    return f'S{n}' + (f'.{part}' if part is not None else '') + (letter.lower() if letter else '')


def brief_video(markdown):
    """The film's video route from its brief and the warnings; (None, []) when the brief has no Video line at all.
    The first film line counts, and the first line of each scene (its id as its folder is named), good or bad; a later
    one is only a warning."""
    films = list(_FILM.finditer(markdown))
    scenes = list(_SCENE.finditer(markdown))
    if not films and not scenes:
        return None, []
    warnings = []
    video = {'backend': 'higgsfield', 'scenes': {}}
    if films:
        route, problem = _route_of(films[0].group(1), films[0].group(2))
        if problem:
            warnings.append(f'Video: {problem}; the film stays on Higgsfield')
        else:
            video['backend'] = route['backend']
            if 'style' in route:
                video['style'] = route['style']
            elif route['backend'] == 'blender':
                warnings.append('Video: Blender names no style; add ", style <id>"')
        if len(films) > 1:
            warnings.append('Video: more than one line; the first one counts')
    seen = set()
    for m in scenes:
        g = scene_key(m.group(1)) or m.group(1)
        if g in seen:
            warnings.append(f'Video for {g}: more than one line; the first one counts')
            continue
        seen.add(g)
        route, problem = _route_of(m.group(2), m.group(3))
        if problem:
            warnings.append(f'Video for {g}: {problem}; the line is ignored')
        else:
            video['scenes'][g] = route
    return video, warnings


def _scene_chain(scene):
    """The ids a scene's route is looked up under, nearest first: S2.1b -> S2.1b, S2.1, S2; S2b -> S2b, S2."""
    key = scene_key(scene)
    if not key:
        return []
    n, part, letter = scene_id.parse_scene_id(key)
    chain = [key]
    if letter and part is not None:
        chain.append(f'S{n}.{part}')
    if letter or part is not None:
        chain.append(f'S{n}')
    return chain


def video_of(video, scene=None):
    """Which route scene G is on: its own line, else its parent's, else the film's. A Blender scene line with no style
    takes the film's style. No G: the film's route. video None: Higgsfield."""
    v = video or {'backend': 'higgsfield', 'scenes': {}}
    own = next((g for g in _scene_chain(scene) if g in v['scenes']), None) if scene else None
    route = v['scenes'][own] if own else {k: v[k] for k in ('backend', 'style') if k in v}
    if route['backend'] == 'blender' and 'style' not in route and 'style' in v:
        return {'backend': 'blender', 'style': v['style']}
    return dict(route)


def read_film(film_dir):
    """The brief the app reads for a film, as (path, markdown): brief.md, story.md, then README.md unless it is the
    scaffold's; a file with no "# " heading is skipped. None when there is none."""
    for rel in ('brief.md', 'story.md', 'README.md'):
        p = os.path.join(film_dir, rel)
        if not os.path.isfile(p):
            continue
        with open(p, encoding='utf-8', errors='replace') as fh:
            markdown = fh.read()
        head = next((l for l in markdown.split('\n') if re.match(r'^#\s', l)), None)
        if head is None:
            continue
        if rel == 'README.md' and re.match(r'^#\s*New film: start here', head, re.I):
            continue
        return p, markdown
    return None


def words(route):
    """"blender, style blocky" or "higgsfield"."""
    return f'{route["backend"]}, style {route["style"]}' if 'style' in route else route['backend']


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__.split('\n\n', 1)[1])
    ap.add_argument('path', help='the film folder, or its brief file')
    ap.add_argument('--scene', help='a scene id (S3, S2.1): its route instead of the film\'s')
    ap.add_argument('--json', action='store_true', help='print the route, the scene\'s route and the warnings as JSON')
    A = ap.parse_args()

    if os.path.isdir(A.path):
        found = read_film(A.path)
    elif os.path.isfile(A.path):
        with open(A.path, encoding='utf-8', errors='replace') as fh:
            found = (A.path, fh.read())
    else:
        found = None
    if not found:
        print(f'no brief found at {A.path} (brief.md, story.md or README.md with a "# Title" heading)', file=sys.stderr)
        sys.exit(2)
    video, warnings = brief_video(found[1])
    of = video_of(video, A.scene)
    if A.json:
        print(json.dumps({'video': video, 'of': of, 'warnings': warnings}, sort_keys=True, ensure_ascii=False))
        return
    for w in warnings:
        print(f'warning: {os.path.basename(found[0])}: {w}', file=sys.stderr)
    print(words(of))


if __name__ == '__main__':
    main()
