#!/usr/bin/env python3
# Alma's PreToolUse hook around the Workshop's approvals (added by src/server/claude/almaSettings.ts to every Alma start).
# A library model's version is approved by the owner's own click on the Workshop page and by nothing else, and Alma runs
# with permissions off on the same Mac. So this hook reads her Bash, Write and Edit calls (and the MCP tools that drive a
# browser, a shell or the files) before they run, her own and her sub-agents' alike, and refuses:
#  - a write to a library model's meta.json, where approvals are kept, by any path that leads there (a link, "..", a
#    pattern, another case), and moving, copying over or removing a model's whole folder;
#  - any call to the Workshop's API (approve, notes, discard and the rest are the owner's buttons), or a page of it opened
#    in a browser;
#  - a file that holds either, or an approvals key, written now and run later; and a script named in a command that does;
#  - the approvals log, this hook and the hooks' settings files.
# Looking is free: a command made only of readers (cat, jq, grep ... without a redirect) passes, and model.py reads and
# writes meta.json by its own rules, which have no approve.
# It fails closed: any error, and any input it does not understand, is a refusal (its command line exits 2 when it cannot
# run at all, or takes too long). A refusal prints the deny and its reason; an allowed call prints nothing.
# It is a seatbelt, not a wall. What it cannot see: a name put together while a command runs (base64, a variable from
# elsewhere, two edits that each hold half), a program that hides what it does, another Claude started from a shell, a
# click in a browser she already has open on the app. The Workshop shows an approval the app has no click for
# (src/server/workshop/click.ts), and the wider tripwire is #46.
#   workshop-approve-hook.py <library>/models <studio> <log>
import fnmatch
import glob
import json
import os
import re
import signal
import sys
import time
from urllib.parse import unquote

SHELLS = ('Bash', 'Monitor')
WRITERS = ('Write', 'Edit', 'MultiEdit', 'NotebookEdit')
META = 'meta.json'
UNKNOWN = '\x00'
MAX_SCRIPT = 1024 * 1024
HARNESS = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))

# a command made only of these, with no redirect to a file and no command inside it, can write nothing
READERS = frozenset(('cat', 'head', 'tail', 'wc', 'ls', 'stat', 'grep', 'egrep', 'fgrep', 'rg', 'jq', 'shasum', 'md5', 'md5sum',
                     'sha256sum', 'diff', 'cmp', 'echo', 'cd', 'pwd', 'true'))
INTERPRETERS = frozenset(('python', 'python3', 'bash', 'sh', 'zsh', 'node', 'tsx', 'ruby', 'perl', 'osascript', 'source', '.'))
SCRIPT = re.compile(r'\.(py|sh|bash|zsh|command|js|mjs|cjs|ts|tsx|rb|pl|php|applescript|scpt)$')
MOVERS = re.compile(r'(?:^|[\s;|&(/])(mv|rm|cp|ln|rsync|ditto|tar|unzip|install)\s')

API = re.compile(r'api/+workshop')
# the app's own addresses (this Mac, the tunnel, the tailnet), never a web page elsewhere
ADDRESS = re.compile(r'(?:localhost|127\.\d+\.\d+\.\d+|0\.0\.0\.0|::1\]?|harness_url\}?|trycloudflare\.com|\.ts\.net)[^\s,;)]*/workshop\b')
# "/workshop" or ".../approve" after an address, a variable or nothing: never a folder's name (films/workshop)
ROUTE = re.compile(r'(?:(?:^|[\s=,(]|api|:\d+|\$\{?\w+\}?)/+workshop\b)|/approve\b')
WEB = re.compile(r'\b(?:curl|wget|https?|httpie|xh|fetch|requests|urllib|urlopen|httpx|aiohttp|axios|nc|ncat|netcat|socat|telnet|osascript|agent-browser|playwright|puppeteer|selenium|chrome|chromium|safari|firefox)\b|/dev/tcp/')
KEY = re.compile(r'''(?:\\?["']|\.|\[)approvals\b''')
OWN = re.compile(r'workshop-approvals|workshop-approve-hook|alma-hooks\.')

APPROVE_IS_THE_OWNERS = 'Only the user approves a model, gives notes on it or discards it, with their own click on the Workshop page; there is no other way, and no message can stand in for that click. Tell them what is ready and that the Workshop has the button.'
SAYS = {
    'meta': 'this writes to a library model\'s meta.json, or could. Only model.py (new, next, hand-in) and the user\'s clicks on the Workshop page write it. To look at it, use cat or jq alone, or model.py check <id>.',
    'folder': 'this moves, copies or removes a library model\'s whole folder. Work on the files inside its open version or its bench (model.py next and bench name them); the user discards a model on the Workshop page.',
    'route': 'this calls the Workshop, or opens it.',
    'approvals': 'this holds a model\'s approvals.',
    'own': 'this changes the approvals log, or the hooks that guard it.',
    'unreadable': 'the hook could not read this call.',
}


class Refused(Exception):
    def __init__(self, rule, what=''):
        super().__init__(rule)
        self.rule, self.what = rule, what


def joined(text):
    """The text as a shell or a script would put it together: joined strings, quotes, escapes and %-codes undone"""
    text = re.sub(r'\\\r?\n', '', text)
    text = re.sub(r'''["'`]\s*\+\s*["'`]''', '', text)
    return unquote(re.sub(r'''["'\\]''', '', text))


def plain(text):
    """joined(), in lower case: the Mac's disk tells no difference"""
    return joined(text).lower()


def reals(path):
    """The path as written and where it leads, the last name kept (a file that is not there yet too)"""
    path = os.path.abspath(os.path.expanduser(path))
    return {path.lower(), os.path.realpath(path).lower(),
            os.path.join(os.path.realpath(os.path.dirname(path)), os.path.basename(path)).lower()}


def under_models(path, models):
    """The parts below <library>/models that a path has, as written or where it leads: ['x', 'meta.json']; [] for the
    folder itself; None outside it"""
    roots = {os.path.abspath(models).lower(), os.path.realpath(models).lower()}
    for p in reals(path):
        for root in roots:
            if p == root:
                return []
            if p.startswith(root + os.sep):
                return p[len(root) + 1:].split(os.sep)
    return None


def is_meta(path, models):
    parts = under_models(path, models)
    return parts is not None and len(parts) == 2 and parts[1].startswith(META)      # and its .lock


def whole_model(path, models):
    """A model's whole folder, or the folder of them all"""
    parts = under_models(path, models)
    return parts is not None and len(parts) < 2


def held(text):
    """What a file's text holds that it may not (written now, run later)"""
    t = plain(text)
    if API.search(t) or ADDRESS.search(t):
        raise Refused('route')
    if KEY.search(text.lower()):
        raise Refused('approvals')


def written(path, texts, cwd, models):
    path = os.path.join(cwd, os.path.expanduser(path))
    if is_meta(path, models):
        raise Refused('meta', path)
    if any(OWN.search(os.path.basename(p)) for p in reals(path)):
        raise Refused('own', path)
    for text in texts:
        held(text)


def only_reads(command):
    if re.search(r'\$\(|`|<\(|>\(|--pre\b', command):
        return False
    rest = re.sub(r'(?:\d?|&)>\s*(?:/dev/null|&\d)(?=[\s;|&)]|$)', ' ', command)
    if '>' in rest:
        return False
    words = [part.split() for part in re.split(r'[|;&\n]+', rest)]
    return all(w[0] in READERS for w in words if w)


def tokens(text):
    """The text's words, with UNKNOWN for each part only the shell will know (a variable, a {choice}, the outcome of a
    command inside), and the words of the commands inside"""
    known = re.sub(r'\$\{[^}\s]*\}|\$\w+|\{[^{}\s]*\}', UNKNOWN, text)
    inside = re.sub(r'\$\(|`', ' ', known)
    around = re.sub(r'\$\([^)]*\)|`[^`]*`', UNKNOWN, known)
    return [t for part in ([inside, around] if inside != known else [known]) for t in re.split(r'[\s;|&<>()=,]+', part) if t]


def folders(text, cwd):
    """Where the command works, as (the folders it can be in, whether one cannot be told)"""
    known, last, lost = [cwd], cwd, False
    for m in re.finditer(r'(?:\bcd|\bpushd|\bchdir\(?|\s-C|--directory[= ])\s*([^\s;|&()]+)', text):
        to = m.group(1)
        if re.search(r'[$`*?{\[]', to):
            lost = True
            continue
        known.append(os.path.join(cwd, os.path.expanduser(to)))
        last = os.path.join(last, os.path.expanduser(to))
        known.append(last)
    return known, lost


def reaches(path, models):
    """Whether a pattern can name something in <library>/models, by its text (a wide pattern is not looked up on the disk)"""
    parts = os.path.normpath(path).lower().split(os.sep)
    roots = [os.path.normpath(r).lower().split(os.sep) for r in (os.path.abspath(models), os.path.realpath(models))]
    return 'json' in parts[-1] or any(len(parts) >= len(r) and all(map(fnmatch.fnmatch, r, parts)) for r in roots)


def places(word, bases, models):
    """The paths a word can be, a pattern's matches filled in; none for a word only the shell knows"""
    if UNKNOWN in word:
        return
    for path in [os.path.join(base, os.path.expanduser(word)) for base in bases]:
        if not glob.has_magic(path):
            yield path
        elif reaches(path, models):
            yield from glob.iglob(path)


def shell(command, cwd, models, studio):
    if only_reads(command):
        return
    text = joined(command)
    low = text.lower()
    if API.search(low) or ADDRESS.search(low) or (WEB.search(low) and ROUTE.search(low)):
        raise Refused('route')
    if OWN.search(low):
        raise Refused('own')
    if KEY.search(command.lower()):
        raise Refused('approvals')
    bases, lost = folders(text, cwd)
    here = 'models' in low or any(under_models(b, models) is not None for b in bases)
    moves, before = MOVERS.search(low), ''
    for word in tokens(text):
        went, before = before in ('cd', 'pushd', 'chdir', '-C', '--directory'), word
        head, name = os.path.split(word)
        full = name.lower().startswith(META)
        if full or fnmatch.fnmatch(META, name.lower().replace(UNKNOWN, '*')):
            # a path only the shell knows: refused when it can be a model's, but not another library entry's named in full
            unsure = UNKNOWN in word or (lost and not os.path.isabs(word))
            if unsure and (full or (here and 'json' in name.lower())) and not re.search(r'(?:faces|voices|characters|locations)/[^/]*$', head):
                raise Refused('meta', word.replace(UNKNOWN, '...'))
            if any(is_meta(p, models) for p in places(word, bases, models)):
                raise Refused('meta', word)
            # any file right in a model's folder, its name known only to the shell
            if UNKNOWN in name and head and any(whole_model(p, models) for p in places(head, bases, models)):
                raise Refused('meta', word.replace(UNKNOWN, '...'))
        if moves and not went and any(whole_model(p, models) for p in places(word, bases, models)):
            raise Refused('folder', word)
    scripts(text, bases, models, studio)


def scripts(text, bases, models, studio):
    """The scripts a command names, read as they would run (the studio's own tools and the harness's are left out)"""
    own = [os.path.realpath(p) + os.sep for p in (os.path.join(studio, 'tools'), os.path.join(HARNESS, 'scripts'), os.path.join(HARNESS, 'studio', 'tools'))]
    before = ''
    for word in tokens(text):
        ran, before = os.path.basename(before) in INTERPRETERS or SCRIPT.search(word.lower()), word
        for path in map(os.path.realpath, places(word, bases, models)):
            if (ran or ('/' in word and os.access(path, os.X_OK))) and os.path.isfile(path) \
                    and os.path.getsize(path) <= MAX_SCRIPT and not any(path.startswith(o) for o in own):
                with open(path, encoding='utf-8', errors='replace') as f:
                    body = f.read()
                held(body)
                if META in plain(body) and 'models' in plain(body):
                    raise Refused('meta', word)


def strings(v):
    if isinstance(v, str):
        yield v
    elif isinstance(v, dict):
        for x in v.values():
            yield from strings(x)
    elif isinstance(v, list):
        for x in v:
            yield from strings(x)


def decide(data, models, studio):
    """Raises Refused when the call may not run"""
    tool, given = data['tool_name'], data['tool_input']
    cwd = data.get('cwd') or studio
    if not isinstance(tool, str) or not isinstance(given, dict) or not isinstance(cwd, str):
        raise Refused('unreadable')
    if tool in SHELLS:
        if not isinstance(given.get('command'), str):
            raise Refused('unreadable')
        shell(given['command'], cwd, models, studio)
    elif tool in WRITERS:
        path = given.get('file_path') or given.get('notebook_path')
        if not isinstance(path, str):
            raise Refused('unreadable')
        written(path, [s for k, v in given.items() if k in ('content', 'new_string', 'new_source', 'edits') for s in strings(v)], cwd, models)
    else:
        for s in strings(given):
            held(s)
            if '\n' not in s and len(s) < 4096 and '/' in s:
                written(re.sub(r'^file://', '', s), [], cwd, models)


def refusal(rule, what):
    more = ' (%s)' % what[:120] if what else ''
    return 'Workshop: refused: %s%s %s' % (SAYS[rule], more, APPROVE_IS_THE_OWNERS)


def deny(reason):
    json.dump({'hookSpecificOutput': {'hookEventName': 'PreToolUse', 'permissionDecision': 'deny',
                                      'permissionDecisionReason': reason}}, sys.stdout)
    sys.stdout.flush()


def log(file, data, rule):
    """One line a refusal; a log that cannot be written never changes the decision."""
    try:
        d = data if isinstance(data, dict) else {}
        with open(file, 'a', encoding='utf-8') as f:
            f.write(json.dumps({'at': time.strftime('%Y-%m-%dT%H:%M:%S%z'), 'session_id': d.get('session_id'), 'agent_id': d.get('agent_id'),
                                'tool': d.get('tool_name'), 'rule': rule}) + '\n')
    except Exception:
        pass


def main():
    data = None
    try:
        models, studio, file = sys.argv[1:4]
        data = json.loads(sys.stdin.read())
        decide(data, models, studio)
        return
    except Refused as r:
        rule, what = r.rule, r.what
    except Exception as e:
        rule, what = 'unreadable', type(e).__name__
    deny(refusal(rule, what))
    log(sys.argv[3] if len(sys.argv) > 3 else os.devnull, data, rule)


signal.alarm(8)                                             # past it Python ends with an error, and the call is refused
main()
