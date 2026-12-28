"""Start a new film: the folder tree, brief.md, spend.md, regeneration-log.md, the cards file the Hitchcock Harness reads
(review/cards.json), the Higgsfield and element records, the upload registry; and the film's line in the studio's
films.txt. Flow v3.5 - 1 Setup and story, done in one command. Never overwrites a file. Calls no service.

    .venv/bin/python tools/film/new_film.py assets/films/<film> --title "<Public Title>" --code <ABC> [--ratio 9:16|16:9|21:9|1:1]
                                            [--budget-credits N] [--date YYYY-MM-DD] [--video blender --style <id>]
                                            [--project "<name>"]

--code is the film's short code (2 to 6 capitals or digits, e.g. LHK): the prefix of its Higgsfield element and upload
names. --ratio defaults to 9:16 and --budget-credits to 2000 (the setup defaults). The ratio goes into brief.md as its
"- Aspect ratio:" line, which the Hitchcock Harness reads for the frame of the film's cut (9:16 1080x1920, 16:9 1920x1080,
21:9 2520x1080, 1:1 1080x1080), and into higgsfield.json for every Seedance job.
--date is the day the film starts (default today); it dates the delivery folder assets/final-cuts/<date> <Title>.
--project puts the film in a project, up to 80 characters: brief.md gets "- Project: <name>" above its "- Budget:" line,
which the app reads (src/lib/project.ts); capitals do not make another project. No --project: no line, as every film before.
--video blender --style <id> makes a film rendered in Blender: brief.md gets "- Video: Blender, style <id>" after its
"- Aspect ratio:" line (the line the app and tools/blender/film_video.py read for the film's route) and the folder gets
blender/ with the style frozen in it, blender/style.json (tools/blender/style.py copy). An unknown or broken style is
refused before anything is made. A Blender film's brief also gets "- fal budget: €<cap> (the setup default)" under its
"- Budget:" line: the most its paid models, rigs and voices on fal.ai may cost (HARNESS_FAL_BUDGET_EUR, else €10;
tools/fal/README.md), which the user may change in the brief. No --video, or --video higgsfield, is a Higgsfield film: no
Video line and no fal budget line, as every film before."""
import argparse, datetime, json, os, re, sys, unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLS = os.path.dirname(HERE)
STUDIO = os.path.dirname(TOOLS)
sys.path.insert(0, os.path.join(TOOLS, 'blender'))
sys.path.insert(0, os.path.join(TOOLS, 'fal'))
import film_video, style, fallib
DEFAULT_BUDGET = 2000
PROJECT_MAX = 80   # as in the app's src/lib/project.ts

# The tree of Flow v3.5 - 1 Setup and story, step 3, with generations/ in place of blocks/ (script.md, refs/README.md,
# refs/characters/SOURCES.md and video/ come with the steps that fill them).
TREE = [
    'story',           # story/v1.md, v2.md...: the short story, one file per version
    'refs/characters', 'refs/analysis', 'refs/research',
    'cast',            # cast/C0N-<name>/: face rounds, the pick, the sheet
    'elements',        # elements/<CID>/: the element clips, a folder per take
    'voices', 'audio',
    'locations',       # locations/L0N-<name>/
    'props',           # props/P0N-<name>/
    'previz',          # previz/S<n>/
    'generations',     # generations/<G>/ (scene text, prompt versions, media lists, takes/take<N>/); generations/FIX-<what>/
    'cut', 'social', 'subtitles',
    'review',          # cards.json, the cards the app shows
]


def write_new(path, text, made, kept):
    """Create a file only if it does not exist yet."""
    try:
        with open(path, 'x', encoding='utf-8') as f:
            f.write(text)
        made.append(path)
    except FileExistsError:
        kept.append(path)


def project_name(raw):
    """The name as the app keeps it (projectName in src/lib/project.ts): one line, single spaces, no invisible characters,
    no stars round it; '' for "none" or the template's "<name>"."""
    kinds = [(c, unicodedata.category(c)) for c in raw]
    shown = [' ' if k == 'Cc' or k[0] == 'Z' else c for c, k in kinds if k != 'Cf' or c in '\u200c\u200d']
    name = ' '.join(''.join(shown).split()).strip(' *')
    return '' if name.lower() in ('none', '<name>') else name


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0], formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__.split('\n\n', 1)[1])
    ap.add_argument('film', help='the film folder to create (or complete)')
    ap.add_argument('--title', required=True, help='the public title, e.g. "The Lighthouse Keeper"')
    ap.add_argument('--code', required=True, help='short code, 2 to 6 capitals or digits, e.g. LHK')
    ap.add_argument('--ratio', default='9:16', choices=['9:16', '16:9', '21:9', '1:1'],
                    help='the film\'s frame, which the app sizes the cut from (default 9:16)')
    ap.add_argument('--budget-credits', type=int, help=f'the Higgsfield credit budget the user set (default {DEFAULT_BUDGET})')
    ap.add_argument('--date', help='the day the film starts, YYYY-MM-DD (default today)')
    ap.add_argument('--video', choices=['higgsfield', 'blender'], help='the film\'s video route (default: Higgsfield, no Video line)')
    ap.add_argument('--style', help='the Blender style id, lower case with hyphens, e.g. blocky (only with --video blender)')
    ap.add_argument('--project', help=f'the project the film belongs to, up to {PROJECT_MAX} characters (default none, no Project line)')
    A = ap.parse_args()
    blender = A.video == 'blender'

    if A.style is not None and not blender:
        sys.exit('--style goes with --video blender only')
    if blender and A.style is None:
        sys.exit('--video blender needs --style <id>, e.g. --style blocky')
    if blender and not film_video.STYLE_ID.fullmatch(A.style):
        sys.exit(f'--style must be a style id in lower case with hyphens (got {A.style!r}), e.g. blocky')
    usable = style.usable(A.style) if blender else None  # the style's file, checked before anything is made
    if isinstance(usable, tuple):
        sys.exit(f'--style {A.style}: {usable[1]}')
    try:
        fal_cap = fallib.settings()['budget_eur'] if blender else None   # the fal budget a Blender film starts with
    except fallib.FalError as e:
        sys.exit(f'the fal settings cannot be read: {e}')

    if not re.fullmatch(r'[A-Z0-9]{2,6}', A.code):
        sys.exit(f'--code must be 2 to 6 capitals or digits (got {A.code!r})')
    title = A.title.strip()
    if not title or '/' in title:
        sys.exit('--title must be a plain title (no "/"; it names the delivery folder)')
    project = project_name(A.project or '')
    if A.project is not None and not project:
        sys.exit('--project needs a name (leave it out for a film with no project)')
    if len(project) > PROJECT_MAX:
        sys.exit(f'--project is longer than {PROJECT_MAX} characters')
    day = A.date or datetime.date.today().isoformat()
    try:
        d = datetime.date.fromisoformat(day)
    except ValueError:
        sys.exit(f'--date must be YYYY-MM-DD (got {day!r})')
    day_long = f'{d.day} {d.strftime("%b %Y")}'
    film = A.film if os.path.isabs(os.path.expanduser(A.film)) else os.path.join(STUDIO, A.film)
    film = os.path.abspath(os.path.expanduser(film))
    name = os.path.basename(film)
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]*', name):
        sys.exit(f'name the film folder in lower case with hyphens (got {name!r}), e.g. the-lighthouse-keeper')
    parent = os.path.dirname(film)
    if not os.path.isdir(parent):
        sys.exit(f'the parent folder does not exist: {parent} (run the app\'s setup.sh, which makes assets/films)')

    made, kept = [], []
    os.makedirs(film, exist_ok=True)
    for sub in TREE + (['blender'] if blender else []):
        p = os.path.join(film, sub)
        if not os.path.isdir(p):
            os.makedirs(p)
            made.append(p + '/')

    delivery = f'{day} {title}'
    video_line = f'- Video: Blender, style {A.style}' if blender else ''     # the brief's line, the film's route
    video_row = video_line + '\n' if video_line else ''
    project_line = f'- Project: {project}' if project else ''
    project_row = project_line + '\n' if project_line else ''
    budget = f'{A.budget_credits} credits (the user\'s figure)' if A.budget_credits else f'{DEFAULT_BUDGET} credits (the setup default)'
    fal_row = f'- fal budget: €{fallib.money(fal_cap)} (the setup default)\n' if blender else ''

    write_new(os.path.join(film, 'brief.md'), f"""# {title}

Started {day_long}. Folder `{name}`.

- Title: {title}
- Code: {A.code} (Higgsfield element and upload names start with `{A.code}-`)
- Aspect ratio: {A.ratio}
{video_row}{project_row}- Budget: {budget}
{fal_row}- Delivery folder: `assets/final-cuts/{delivery}`
- Setup defaults: {A.ratio}; voices from Higgsfield; video elements 1920x1080, 5 s; 1080p by Seedance 2.5 finalize

## Premise

## Decisions
- **Aspect ratio {A.ratio}.**

## Cast

## Locations

## Props

## Look
""", made, kept)

    write_new(os.path.join(film, 'spend.md'), f"""# Spend · {title}

Budget: {budget}. One line per paid job, written when it is submitted; a blocked job at 0.

| date | stage | service | job id | units | rate | cost | version or take | purpose | the user's go |
|---|---|---|---|---|---|---|---|---|---|
""", made, kept)

    write_new(os.path.join(film, 'regeneration-log.md'), f"""# Regeneration log · {title}

Every miss in a landed take, by category (camera/geography, blocking/count, prop/scale, performance/lines, audio, effect),
each with what fixes it: the previz, the prompt, a reference, or the edit with no new take.
""", made, kept)

    cards = dict(title=title, subtitle=f'Setup · the film folder is made · {day_long}', delivery_folder=delivery, sections=[])
    write_new(os.path.join(film, 'review', 'cards.json'), json.dumps(cards, indent=1, ensure_ascii=False) + '\n', made, kept)

    write_new(os.path.join(film, 'higgsfield.json'), json.dumps({
        'title': title, 'code': A.code, 'aspect_ratio': A.ratio,
        'project_id': None, 'project_name': f'{A.code} {title}', 'workspace_id': None,
        'folders': {'cast': None, 'locations': None, 'prompts': None, 'generations': {}},
        'note': 'create_project once, create_folder per generation (S1, S2, ... and FIX-<what>) and for cast, locations, '
                'prompts; write each id here and pass the folder_id with every job.'}, indent=1) + '\n', made, kept)

    write_new(os.path.join(film, 'elements.json'), json.dumps({
        'elements': {},
        'note': 'elements: image elements by ID (C01, L01, P01): {name, id, media_id, job_id, source}; in prompts <<<id>>>. '
                'clips: video elements E-<CID>: {file, media_id, job_id, take}; passed to scenes as video_references.'},
        indent=1) + '\n', made, kept)

    write_new(os.path.join(film, 'generations', 'upload-registry.json'), '{}\n', made, kept)

    # films.txt at the studio root: the films the app shows
    films_txt = os.path.join(STUDIO, 'films.txt')
    entry = os.path.relpath(film, os.path.join(STUDIO, 'assets', 'films'))
    if entry.startswith('..') or os.sep in entry:
        listed = 'films.txt not touched: the folder is not in assets/films/'
    else:
        txt = open(films_txt).read() if os.path.exists(films_txt) else ''
        if entry in [l.strip() for l in txt.splitlines()]:
            listed = f'{entry} already in films.txt'
        else:
            with open(films_txt, 'a') as f:
                f.write(('' if txt.endswith('\n') or not txt else '\n') + entry + '\n')
            listed = f'{entry} added to films.txt'

    rel = lambda p: os.path.relpath(p, film)
    route_ok = True                                      # the film's brief says what --video says (a new brief does)
    brief_p = os.path.join(film, 'brief.md')
    if brief_p in kept:                                  # an existing film: report what its files hold, not the arguments
        b = open(brief_p, errors='replace').read()
        mt = re.search(r'^- Title: (.+)$', b, re.M)
        if mt and mt.group(1).strip() != title:
            print(f'note: brief.md keeps the title "{mt.group(1).strip()}"; the new title was not applied anywhere')
            title = mt.group(1).strip()
        if project and project_line not in b.splitlines():
            print(f'note: brief.md is kept as it was; write "{project_line}" in it by hand')
        cj = os.path.join(film, 'review', 'cards.json')
        if os.path.exists(cj):
            cd = json.load(open(cj, encoding='utf-8'))
            delivery = cd.get('delivery_folder') or delivery
        if blender:                                      # the film's route is its brief's, which is not edited here
            route = film_video.video_of(film_video.brief_video(b)[0])
            route_ok = route == {'backend': 'blender', 'style': A.style}
            if not route_ok:
                print(f'note: brief.md is kept as it was (its route: {film_video.words(route)}); '
                      f'write "{video_line}" in it by hand')
                if 'style' in route:                         # a Blender film on another style: the supported change
                    print(f'note: or change the film\'s style with tools/blender/style.py copy {A.style} '
                          f'--film {os.path.relpath(film, STUDIO)} --replace (it keeps the one before)')
    frozen = None                                        # what blender/style.json holds once the style is copied
    if blender and route_ok:
        status, message = style.copy(film, A.style)
        (made if status == 'written' else kept).append(style.frozen(film))
        if status in ('written', 'same'):
            frozen = style.load(None, film)
        else:
            print(f'note: {message}')
    print(f'{os.path.relpath(film, STUDIO)}')
    print(f'  made: {", ".join(rel(p) for p in made) or "nothing (all there)"}')
    if kept:
        print(f'  kept as they were: {", ".join(rel(p) for p in kept)}')
    print(f'  {listed}')
    print(f'  delivery folder: assets/final-cuts/{delivery} (made at the first delivery)')
    print(f"""next:
  Higgsfield: balance; create_project "{A.code} {title}"; create_folder for cast, locations, prompts and each generation;
  write the ids into higgsfield.json and pass folder_id with every job.""")
    if frozen:
        print(f'  Blender: the film renders in Blender, style {A.style}; blender/style.json holds {A.style} '
              f'v{frozen["version"]}, frozen for this film.')


if __name__ == '__main__':
    main()
