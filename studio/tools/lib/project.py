"""The project a film belongs to: one line of its brief, "- Project: Night Shift", above the first "## " heading (what stands below
is free text, where "Project: ..." may be a line of dialogue). Read and written here for the studio's tools; the app reads it with
src/lib/project.ts, and tools/blender/fixtures/universe-cases.json holds both to the same answers.

    PROJECT_MAX                    the longest name, in letters
    project_name(raw) -> str       a name as it is kept: one line, single spaces, no invisible characters, no stars round it; ''
                                   for "none" or the template's "<name>"
    same_key(name) -> str          what the spellings of one project have in common: capitals do not make another one
    brief_project(markdown)        the brief's project: its first line that has a name; None without one
    with_project(markdown, name)   the brief with that name in its line, or in a new line where new_film.py puts it; None takes every
                                   line with a name away. All the rest stays as it was, the line ends too. ValueError
Read a brief with newline='', so that its line ends are its own. Standard library only. Used by film/new_film.py and
blender/universe.py; tested by blender/test_universe.py."""
import re, unicodedata

PROJECT_MAX = 80
_ENDS = '\n\r' + chr(0x2028) + chr(0x2029)                          # what the app's ^ takes for the end of a line
_JOINERS = chr(0x200c) + chr(0x200d)                                # some scripts and emoji need them
_START = rf'(?:\A|(?<=[{_ENDS}]))'
_LINE = re.compile(_START + r'[ \t>*-]*project\**[ \t]*[:=]([^\n]*)', re.I | re.A)
_STORY = re.compile(_START + '## ')


def project_name(raw):
    """The name as the app keeps it (projectName in src/lib/project.ts)"""
    kinds = [(c, unicodedata.category(c)) for c in raw]
    shown = [' ' if k == 'Cc' or k[0] == 'Z' else c for c, k in kinds if k != 'Cf' or c in _JOINERS]
    name = ' '.join(''.join(shown).split()).strip(' *')
    return '' if name.lower() in ('none', '<name>') else name


def same_key(name):
    return unicodedata.normalize('NFKC', name).upper()


def _head(markdown):
    """What stands above the story"""
    m = _STORY.search(markdown)
    return markdown[:m.start()] if m else markdown


def _named(markdown):
    """The Project lines that have a name, as (match, name); the first one counts"""
    lines = [(m, project_name(m.group(1))) for m in _LINE.finditer(_head(markdown))]
    return [(m, n) for m, n in lines if n and len(n) <= PROJECT_MAX]


def brief_project(markdown):
    return next((n for _, n in _named(markdown)), None)


def _place(head):
    """Where a new line goes: above "- Budget:", else below the ratio and the video route, else above the first "- " line, else last"""
    line = lambda what: re.search(_START + what, head, re.I)
    above, below = line('- budget:'), [m.end() for m in (line(r'- aspect ratio:[^\n]*\n?'), line(r'- video:[^\n]*\n?')) if m]
    first = line('- ')
    return above.start() if above else max(below) if below else first.start() if first else len(head)


def with_project(markdown, name):
    named = [m for m, _ in _named(markdown)]
    blank = [m for m in _LINE.finditer(_head(markdown)) if not project_name(m.group(1))]      # "- Project:", waiting for a name
    lines = named if name is None else (named or blank)[:1]
    if any(c in m.group(1).removesuffix('\r') for m in lines for c in _ENDS):                 # another line stands in it for the app
        raise ValueError('its lines end in a way this cannot keep; change its Project line by hand')
    if name is None:
        for m in reversed(named):
            markdown = markdown[:m.start()] + markdown[m.end():].removeprefix('\n')
        return markdown
    line = f'- Project: {name}'
    if lines:
        m = lines[0]
        return markdown[:m.start()] + line + '\r' * m.group(1).endswith('\r') + markdown[m.end():]
    head, eol = _head(markdown), '\r\n' if '\r\n' in markdown else '\n'
    at = _place(head)
    return markdown[:at] + eol * (at > 0 and head[at - 1] not in _ENDS) + line + eol + markdown[at:]
