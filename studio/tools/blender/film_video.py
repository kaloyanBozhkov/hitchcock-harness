"""A film's video route, as the Hitchcock Harness reads it (its src/lib/video.ts): Higgsfield, or Blender with a style.

The brief says it in one line next to "- Aspect ratio:", "- Video: Blender, style blocky"; a scene that differs has its own,
"- Video for S3: Higgsfield" (read and kept; v1 films are whole-film Blender). No Video line: Higgsfield, as every film
was before. A bad line is a warning and leaves the film (or the scene) on Higgsfield; "Video: Blender" with no style stays
Blender, with a warning.

    python tools/blender/film_video.py <film-folder | brief-file> [--scene <G>] [--json]

prints the route of the film, or of scene G ("blender, style blocky" or "higgsfield"); the warnings go to stderr.
--json prints {"video": <the film's route or null>, "of": <G's route>, "warnings": [...]}, the app's own answer field for
field. Exit 0 on a readable brief, 2 when there is none.

    FILM_VIDEO_LINE, SCENE_VIDEO_LINE   the lines as regex sources (the app's, character for character); the route word
                                        may be bold, "**Video:** **Blender**, style blocky"
    ANY_VIDEO_LINE                      any line that starts as one does (":", "=", "for ", or a dash: "—", "–", " - ");
                                        neither line: a warning, never a silent Higgsfield
    FILM_LINE, SCENE_LINE, ANY_LINE     the same, compiled (case-blind, a line at a time; ASCII only, as the app's: no
                                        "ſtyle" for style, no "S٣" for S3)
    STYLE_ID, NOT_STYLE_ID, NO_BRIEF    the style id rule, its words when a name breaks it, the words for a film with no brief
    BLENDER_JOB, not_blender_job(job)   a Blender take's job id, a lower-case UUID v4 (take.py's uuid4()); the words when
                                        a job id is not one, None when it is (record_sent.py and land.py --backend blender)
    brief_video(markdown) -> (video or None, [warnings])   None: the brief has no Video line that reads
    video_of(video, scene=None) -> {backend, style?}       scene G's line, else its parent's (S2.1b, S2.1, S2), else the film's
    default_video() -> {backend: higgsfield, scenes: {}}  a film with no Video line (a new dict each time)
    read_film(film_dir) -> (brief path, markdown) or None   brief.md, story.md, then a README.md that is not the scaffold's
Standard library only. Tested by tools/blender/test_film_video.py and the app's scripts/video-backend-test.ts."""
import argparse, json, os, re, sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'lib'))
import scene_id

BACKENDS = ('higgsfield', 'blender')
FILM_VIDEO_LINE = r'^[ \t>*-]*video\**[ \t]*[:=][ \t*]*([A-Za-z][A-Za-z0-9_-]*)\**(?:[ \t]*,[ \t]*style[ \t]+([^*\n]+))?'
SCENE_VIDEO_LINE = r'^[ \t>*-]*video[ \t]+for[ \t]+(' + scene_id.SCENE_NUM + r'[A-Za-z]?)\**[ \t]*[:=][ \t*]*([A-Za-z][A-Za-z0-9_-]*)\**(?:[ \t]*,[ \t]*style[ \t]+([^*\n]+))?'
STYLE_ID = re.compile(r'^[a-z0-9][a-z0-9-]*$')
STYLE_ID_RULE = 'lower case, digits and hyphens'
NOT_STYLE_ID = f'is not a style id ({STYLE_ID_RULE})'
BLENDER_JOB = re.compile(r'^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$')
NO_BRIEF = 'no brief found at {} (brief.md, story.md or README.md with a "# Title" heading)'
ANY_VIDEO_LINE = r'^[ \t>*-]*video(?:\**[ \t]*[:=–—]|\**[ \t]+-[ \t]|[ \t]+for[ \t])[^\n]*'
NOT_A_LINE = 'does not read as a Video line ("- Video: Blender, style <id>" or "- Video for S3: Higgsfield"); the line is ignored'
FILM_LINE = re.compile(FILM_VIDEO_LINE, re.I | re.M | re.A)
SCENE_LINE = re.compile(SCENE_VIDEO_LINE, re.I | re.M | re.A)
ANY_LINE = re.compile(ANY_VIDEO_LINE, re.I | re.M | re.A)
_EDGES = re.compile(r'^[ \t]+|[ \t\r]+$')                  # a line's spaces at its ends (the app's, as written)


def default_video():
    """A film whose brief has no Video line: Higgsfield, no style, no scene of its own (a new dict each time)."""
    return {'backend': 'higgsfield', 'scenes': {}}


def _route(backend, style=None):
    """A route, its style only when it has one."""
    return {'backend': backend, 'style': style} if style is not None else {'backend': backend}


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
        return None, f'style "{style}" {NOT_STYLE_ID}'
    return _route(backend, style), None


def brief_video(markdown):
    """The film's video route from its brief and the warnings; None when the brief has no Video line that reads. A line
    that starts as a Video line but reads as neither is a warning, and ignored. The first film line counts, and the first
    line of each scene (its id as its folder is named), good or bad; a later one is only a warning."""
    films = list(FILM_LINE.finditer(markdown))
    scenes = list(SCENE_LINE.finditer(markdown))
    read = {m.start() for m in films + scenes}
    warnings = [f'Video: "{_EDGES.sub("", m.group(0))}" {NOT_A_LINE}' for m in ANY_LINE.finditer(markdown) if m.start() not in read]
    if not films and not scenes:
        return None, warnings
    video = default_video()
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
        g = scene_id.scene_id_key(m.group(1)) or m.group(1)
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


def video_of(video, scene=None):
    """Which route scene G is on: its own line, else its parent's, else the film's. A Blender scene line with no style
    takes the film's style. No G: the film's route. video None: Higgsfield."""
    v = video or default_video()
    own = next((g for g in scene_id.scene_lineage(scene) if g in v['scenes']), None) if scene else None
    r = v['scenes'][own] if own else _route(v['backend'], v.get('style'))
    # a Blender scene line with no style of its own takes the film's
    return _route(r['backend'], v.get('style') if r['backend'] == 'blender' and 'style' not in r else r.get('style'))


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


def not_blender_job(job):
    """The words when job is not a Blender take's job id (a lower-case UUID v4), None when it is."""
    return None if BLENDER_JOB.fullmatch(job) else f"--job: a Blender take's job id is a UUID v4 (got {job!r})"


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
        print(NO_BRIEF.format(A.path), file=sys.stderr)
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
