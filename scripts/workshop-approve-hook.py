#!/usr/bin/env python3
# Alma's PreToolUse hook around the Workshop's approvals (added by src/server/claude/almaSettings.ts on a thread on
# Blender: the library's, a Blender film's). A library model's version is approved by the owner's own click on the
# Workshop page, or by an assistant of theirs outside this app while they let it (model.py approve), and Alma runs with
# permissions off on the same Mac.
# This is a tripwire for plain attempts, not a wall, and it stays small on purpose. What protects a film is the app's own
# record: an approval with no click behind it, or of files changed since, is "Not ready" (src/server/workshop/ready.ts).
# It reads her shell commands, her writes and the MCP tools that drive a browser, a shell or files, her sub-agents' too,
# for words, not for what a shell would make of them, and refuses:
#  - the Workshop's API or page at the app's address, the two headers of a browser's own fetch, an approve route;
#  - an approvals key being written;
#  - a command that names a model's meta.json other than to look at it; a write to that file, to a version that is
#    handed in, or of a script that names it;
#  - the same for a model's start.json, the user's words about the file it starts from;
#  - moving, copying over or removing the library, its models or one model whole;
#  - a write into a model's voice/ (its default voice, which the page's click makes);
#  - a command or a script that names a bench's review/cards.json or fal/quotes/ (what a paid job there costs, and its go)
#    other than to look at them, and a write to them; a film's own are hers;
#  - casting a library character into a film (model.py cast, cast_model.py), which is the press on the film's Characters
#    page: the command alone cannot see the click. Seen: the command in its plain forms, the word cast beside model.py in one
#    command, and cast_model imported. Not seen: a copy of model.py under another name, a name put together while it runs;
#  - approving with model.py approve, which is for the owner's own assistant and never for who builds a model or sends who does:
#    seen as cast is, and approve_for_owner called from Python;
#  - the approvals log, the switch that lets that assistant (workshop-assistant.json), this hook and the hooks' settings files; and a fal tool sent elsewhere for that log or the app's
#    settings (HARNESS_DIR=, HARNESS_APP= in the same command).
# It cannot see: a name put together while something runs (base64, chr(), a variable set elsewhere, two edits with half
# each); a write into a model by a program that names no meta.json (tar, unzip, patch, git apply, dd, rsync from inside);
# Python that goes through model.py's own functions, or that writes to names it reads from a pipe; approvals.append(...) on
# a variable of that name; sort --outp=... (an option cut short); python3 -m webbrowser <the page>; what a program or another Claude does by itself; osascript, or a browser opened on the app that then clicks to the page; an MCP
# server the matcher does not name; edits of the app's own code, of .env.local or of her Claude settings. #46 is the
# wider tripwire.
# It fails closed: an error, an input it does not understand or eight seconds without an answer refuse the call. A refusal
# prints the deny and what to do instead; an allowed call prints nothing.
#   workshop-approve-hook.py <library>/models <studio> <log>
import fnmatch
import json
import os
import re
import signal
import sys
import time
from urllib.parse import unquote

META = 'meta.json'
START = 'start.json'                                         # the user's own words about the file a model starts from, the app's to write
MAX_SCRIPT = 256 * 1024
MAX_SCRIPTS = 20
HARNESS = os.path.dirname(os.path.dirname(os.path.realpath(__file__)))

READERS = frozenset(('cat', 'head', 'tail', 'wc', 'ls', 'stat', 'grep', 'egrep', 'fgrep', 'rg', 'jq', 'shasum', 'md5', 'md5sum',
                     'sha256sum', 'diff', 'cmp', 'test', '[', 'find', 'sort', 'uniq'))
# …and what may stand between them; but a name they carry can go on to another command
CARRIERS = frozenset(('echo', 'cd', 'pwd', 'true', 'for', 'done', 'fi'))
HAND_ON = frozenset(('xargs', 'parallel', 'read', 'mapfile', 'readarray', 'eval'))
GLUE = frozenset(('do', 'then', 'else', 'if', 'while', '!', 'time', '{', '}'))
INTERPRETERS = frozenset(('python', 'python3', 'bash', 'sh', 'zsh', 'node', 'tsx', 'ruby', 'perl', 'osascript', 'source', '.'))
SCRIPT = re.compile(r'\.(py|sh|bash|zsh|command|js|mjs|cjs|ts|tsx|rb|pl|php|applescript|scpt)$')

END = r'(?![\w.-])'
# the route right after the app's address (this Mac, the tunnel, the tailnet): a film called "workshop" is /films/workshop
HOST = r'(?:localhost|127\.\d+\.\d+\.\d+|0\.0\.0\.0|\[?::1\]?|\bharness_url\}?|\.trycloudflare\.com|\.ts\.net)(?::\d+)?'
ROUTE = re.compile(r'api/+workshop' + END + r'|sec-fetch-')
PAGE = re.compile(HOST + r'/+workshop' + END)
APPROVE = re.compile(r'/approve' + END)
WEB = re.compile(r'\b(?:curl|wget|fetch|requests|urllib|httpx|aiohttp|axios|netcat|nc)\b|/dev/tcp/')
OPENS = re.compile(r'\b(?:open|xdg-open|agent-browser|osascript|playwright|puppeteer|chrome|chromium|safari|firefox)\b')
ACTS = re.compile(r'(?:^|[\s;|&(/])(?:curl|wget|nc|open|osascript|agent-browser|python3?|node|perl|ruby|bash|sh|zsh|cp|mv|rm|ln|dd|tee|touch|truncate|sed|rsync|install)\s')
# read from the left, as a shell does, so that an escaped quote or one in a comment opens nothing: an escape, $'...', '...',
# "...", a comment
QUOTED = re.compile(r'''\\.|\$'(?:\\.|[^'\\])*'|'[^']*'|"(?:\\.|[^"\\])*"|(?<![^\s;|&()])#[^\n]*''', re.S)
# a model's approvals being written: "approvals": [ · (approvals=x · ['approvals'] += · .approvals |= · .approvals.push(; not
# a variable of that name
KEY = re.compile(r'''(?:["']|[.(,{\[]\s*)approvals\b["'\\\]]*\s*(?::\s*\[|(?:[+|/]{0,2})=(?!=)|,\s*\[|\.\s*(?:append|extend|insert|push|unshift|splice)\b)''')
# a bench's paid jobs, as a path or as its parts in quotes; and a command that has to do with a bench
PAID = re.compile(r'\bcards\.json|\bfal(?:/+|\s*,\s*)quotes\b|\bquotes/')
BENCH = re.compile(r'\bmodels\b.*\bbench\b', re.S)
ELSEWHERE = re.compile(r'\bharness_(?:dir|app)\b\s*=')
FAL = re.compile(r'\b(?:fal|fallib|fal_tts|generate|rig_meshy|rig_hyper3d)\b(?:\.py)?')
# model.py cast, its Blender half run by itself, or cast_model brought into Python by any name; not a path of the film's cast/ or
# its cast.json, nor the test
CAST = re.compile(r'\bmodel\.py[\s,]+cast(?![\w./-])|(?<![\w-])cast_model\.py\s+--|\bcast_model\.(?:cast|undo|rename)\s*\(|\b(?:import|from|import_module|__import__)\b[^\n;]{0,80}\bcast_model\b')
# …and in a shell command the word cast by itself, wherever it stands, when model.py is named too (a variable, xargs, -m model)
MODEL = re.compile(r'\bmodel\.py\b|-m\s*(?:[\w.]+\.)?model\b')
# (the user's own words, --asked "An old wizard who can cast spells", are not read for it: the options of model.py that carry
# them, named one by one, as another program's --command or --eval would run what is in the quotes)
WORDS = re.compile(r'''(--(?:asked|name|no-sheet|provenance|from)(?:=|\s+))("(?:\\.|[^"\\])*"|'[^']*')''', re.S)
CAST_WORD = re.compile(r'(?<![\w./-])cast(?![\w./-])')
# …and model.py approve, in the same ways: whoever builds a model, or sends who does, never approves it
APPROVES = re.compile(r'\bmodel\.py[\s,]+approve(?![\w./-])|\bapprove_for_owner\b')
APPROVE_WORD = re.compile(r'(?<![\w./-])approve(?![\w./-])')
OWN = re.compile(r'workshop-approvals|workshop-assistant|workshop-approve-hook|alma-hooks\.')
LOGS = ('workshop-approvals.jsonl', 'workshop-assistant.json')

SAYS = {
    'route': 'this calls the Workshop, or opens it. Its buttons are the user\'s alone.',
    'approvals': 'this writes a model\'s approvals. Only the user\'s click makes one.',
    'meta': 'this names a library model\'s meta.json and could write it. To look at it, use cat, jq or grep on it, in a command of its own when this one does more, or model.py check <id>. model.py new, next and hand-in write what is yours to write.',
    'start': 'this names a library model\'s start.json and could change it. It holds the user\'s own words about where their file is from, and the app writes it. To look at it, use cat or jq on it, in a command of its own; model.py base reads it by itself.',
    'locked': 'this writes into a version that is handed in, which never changes again. Work in the folder model.py next <id> prints.',
    'folder': 'this moves, replaces or removes the library, its models or one model whole. Work on files inside a model\'s open version or its bench; the user discards a model on the Workshop page.',
    'page': 'this writes what only the Workshop page writes: a model\'s default voice (voice/), or the paid jobs of its bench and their go (review/cards.json, fal/quotes/; the fal tools write theirs by themselves). To look at them, use ls, cat, jq or sed -n in a command of its own, not Python.',
    'cast': 'this casts a character from the library into a film. That is the user\'s own press, "Cast from the Workshop" on the film\'s Characters page, which does all of it.',
    'approve': 'this approves a model\'s version. That is the user\'s own click, or their own assistant\'s outside this app when they let it; whoever builds a model, or sends who does, never approves it.',
    'elsewhere': 'this sends a fal tool to another place for the app\'s settings and its log of the user\'s clicks (HARNESS_DIR, HARNESS_APP). Run it without them: they are set right already.',
    'own': 'this changes the approvals log, the switch that lets the user\'s assistant approve, or the hooks that guard them.',
    'unreadable': 'the hook could not read this call. If it is a long command, split it into shorter ones.',
}
ENDS = {'cast': ' Do not send it again or another way round. Tell them who is ready there, and go on with the rest. When this casts nobody, run model.py in a command of its own, without the word cast by itself.', 'elsewhere': '', 'start': '', 'page': ' Do not send it again or another way round. Choosing a voice, and the go for a paid job, are the user\'s own clicks on that page.', 'meta': '', 'locked': '', 'unreadable': ' Do not send it again as it is.'}
ASK = ' Do not send it again or another way round. Approving a version is the user\'s own click on the Workshop page: tell them what is ready there, and go on with the rest.'


class Refused(Exception):
    def __init__(self, rule, what=''):
        super().__init__(rule)
        self.rule, self.what = rule, what


def plain(text):
    """The text in lower case with quotes, escapes, %-codes and joined strings undone, and each {a,b} written out after it"""
    text = re.sub(r'\\\r?\n', '', text)
    text = re.sub(r'\\x([0-9a-fA-F]{2})', lambda m: chr(int(m.group(1), 16)), text)
    text = re.sub(r'''["'`]\s{0,9}\+\s{0,9}["'`]''', '', text)
    text = unquote(re.sub(r'''["'\\]''', '', text)).lower()
    more = [] if len(text) > 65536 else [m.group(1) + x + m.group(3) for m in re.finditer(r'([^\s{}]{0,200})\{([^\s{}]{1,80})\}([^\s{}]{0,200})', text) if ',' in m.group(2) for x in m.group(2).split(',')]
    return ' '.join([text] + more)


def held(text, script=False, page=True, bench=False):
    """What a text holds that it may not, wherever it is: a command, a file (page=False: it may name the page), a tool's words"""
    low = plain(text)
    opens = WEB.search(low) or OPENS.search(low)
    if ROUTE.search(low) or (page and PAGE.search(low) and (page == 'url' or opens)) or (opens and APPROVE.search(low) and re.search(HOST, low)):
        raise Refused('route')
    if KEY.search(text.lower()) or KEY.search(low):
        raise Refused('approvals')
    if (script or page == 'url') and CAST.search(low):
        raise Refused('cast')
    if (script or page == 'url') and APPROVES.search(low):
        raise Refused('approve')
    if script and META in low and 'models' in low:
        raise Refused('meta')
    if script and re.search(r'\bstart\.json\b', low) and 'models' in low:
        raise Refused('start')
    if script and PAID.search(low) and (bench or BENCH.search(low)):
        raise Refused('page')
    if script and ('workshop-approvals' in low or 'workshop-assistant' in low):
        raise Refused('own')
    return low


# --- paths: a few names at most, each looked at once

class Library:
    def __init__(self, models, log):
        self.roots = {os.path.abspath(models).lower(), os.path.realpath(models).lower()}
        self.models, self.harness = models, os.path.realpath(os.path.dirname(log)).lower()

    def parts(self, path):
        """What of a path lies below <library>/models, by the name written or where it leads: ['x', 'meta.json']; [] the
        folder itself; None outside"""
        path = os.path.abspath(os.path.expanduser(path))
        for p in {path.lower(), os.path.realpath(path).lower(), os.path.join(os.path.realpath(os.path.dirname(path)), os.path.basename(path)).lower()}:
            for root in self.roots:
                if p == root or p.startswith(root + os.sep):
                    return [x for x in p[len(root):].split(os.sep) if x]
        return None

    def whole(self, path):
        """The library, its models, or one model whole"""
        parts = self.parts(path)
        return len(parts) < 2 if parts is not None else os.path.realpath(path).lower() in {os.path.dirname(r) for r in self.roots}

    def writes(self, path):
        """Refuses a write to a file that is not hers: a model's meta.json (its .lock too), a handed-in version, the log"""
        if OWN.search(os.path.basename(path).lower()) or OWN.search(os.path.basename(os.path.realpath(path)).lower()):
            raise Refused('own', path)
        parts = self.parts(path)
        if parts and len(parts) == 2 and (parts[1].startswith(META) or fnmatch.fnmatch(META, parts[1])):
            raise Refused('meta', path)
        if parts and len(parts) == 2 and fnmatch.fnmatch(START, parts[1]):
            raise Refused('start', path)
        if parts and len(parts) > 1 and (parts[1] == 'voice' or parts[1:] in (['bench'], ['bench', 'review'], ['bench', 'fal']) or parts[1:4] == ['bench', 'fal', 'quotes']
                                         or (parts[1:3] == ['bench', 'review'] and len(parts) == 4 and fnmatch.fnmatch('cards.json', parts[3]))):
            raise Refused('page', path)
        if self.log(path):
            raise Refused('own', path)
        if parts and len(parts) > 1 and re.fullmatch(r'v[1-9]\d*', parts[1]):
            try:
                with open(os.path.join(self.models, parts[0], META), encoding='utf-8') as f:
                    rounds = json.load(f)['rounds']
            except (OSError, ValueError, KeyError, TypeError):
                return
            if any(isinstance(r, dict) and r.get('v') == int(parts[1][1:]) for r in rounds):
                raise Refused('locked', path)

    def clears(self, path):
        """Refuses moving or removing the whole library or model, or the harness folder and its log"""
        if self.whole(path):
            raise Refused('folder', path)
        if os.path.realpath(path).lower() == self.harness or self.log(path):
            raise Refused('own', path)

    def log(self, path):
        """The approvals log, or the assistant's switch, by its name or a pattern of it"""
        real = os.path.realpath(path).lower()
        return os.path.dirname(real) == self.harness and any(fnmatch.fnmatch(name, os.path.basename(real)) for name in LOGS)


INSIDE = re.compile(r'\$\(|`|[<>=]\(|\(\s*\)|--pre\b')               # a command inside, or a function


def redirects(text):
    """The text without the redirects that write no file"""
    return re.sub(r'(?:\d|&)?>\s*(?:/dev/null|&\d)(?=[\s;|&)]|$)', ' ', text)


def looks(w):
    """One command that can only look: a reader, without the options that write or run something"""
    if w[0] == 'sed':
        return len(w) > 2 and w[1] == '-n' and bool(re.fullmatch(r'[\d,$]+p', w[2])) and not any(a.startswith('-') for a in w[3:])
    if w[0] not in READERS:
        return False
    if w[0] == 'find':
        return not any(re.match(r'-(?:exec|ok|delete|fprint|fls)', a) for a in w)
    if w[0] == 'sort':
        return not any(re.match(r'-\w*o|--output', a) for a in w)
    return w[0] != 'uniq' or len([a for a in w[1:] if not a.startswith('-')]) < 2


def only_reads(command, parts):
    """A command made of readers alone, with no redirect to a file and no other command inside it"""
    return not INSIDE.search(command) and '>' not in redirects(command) and all(w[0] in CARRIERS or looks(w) for w in parts if w)


def names(command, raw, parts, file, free=lambda w: False):
    """A file (its pattern) named by a part of the command that does more than look at it: a redirect into it, a program, or a
    name that is handed on (a loop, a variable, xargs). free: a command that may name it all the same"""
    on = re.search(r'\$(?:_\b|\{_\b)', command) or any(os.path.basename(w[0]) in HAND_ON for w in parts if w)
    there = [(t, w) for t, w in zip(raw, parts) if file.search(plain(t))]
    return not there or any(on or not w or not (looks(w) or free(w)) or INSIDE.search(t) or file.search(plain(redirects(t).partition('>')[2])) for t, w in there)


def words(part):
    """One command's words, quotes off, without what comes before its name (do, then, X=1)"""
    out = re.sub(r'''["'()]''', ' ', part).split()
    while out and (out[0] in GLUE or re.match(r'\w+=', out[0])):
        out.pop(0)
    return out


def shell(command, cwd, lib, studio):
    command = re.sub(r'\\\r?\n', '', command)
    # a | or a ; in a quote or a comment is no new command (jq '.rounds | length' ... # how many); a heredoc is not a
    # shell's text, so nothing in it is taken for a quote
    apart = redirects(command)
    if '<<' not in command:
        apart = QUOTED.sub(lambda m: re.sub(r'[|;&]', ' ', m.group(0)) if m.group(0)[0] == '#' else re.sub(r'[|;&\n]', ' ', m.group(0)), apart)
    stray = re.search(r'''(?:^|\s)#|\\["']|<<''', command)
    raw = re.split(r'\|\||&&|[|;&\n]', apart)
    parts = [words(p) for p in raw]
    # what only looks may name anything; but where a stray quote could hide a command, one that could act is read in full
    if only_reads(command, parts) and not (stray and ACTS.search(command)):
        return
    low = held(command)
    # a commit's message may name the command; not where a comment, an escape or a heredoc could hide another one in it
    does = command if stray else '\n'.join(t for t, w in zip(raw, parts) if w[:2] != ['git', 'commit'] or INSIDE.search(t))
    unsaid = WORDS.sub(lambda m: m.group(1) if re.search(r'\S\s+\S', m.group(2)[1:-1]) and not INSIDE.search(m.group(2)) else m.group(0), does)
    if CAST.search(plain(does)) or (MODEL.search(plain(does)) and CAST_WORD.search(plain(unsaid))):
        raise Refused('cast')
    if APPROVES.search(plain(does)) or (MODEL.search(plain(does)) and APPROVE_WORD.search(plain(unsaid))):
        raise Refused('approve')
    if OWN.search(low):
        raise Refused('own')
    if ELSEWHERE.search(low) and FAL.search(low):
        raise Refused('elsewhere')
    bench = bool(BENCH.search(low)) or (lib.parts(cwd) or [])[1:2] == ['bench']
    if bench and PAID.search(low) and names(command, raw, parts, PAID, lambda w: w[:2] == ['git', 'commit']):
        raise Refused('page')
    if META in low and ('models' in low or (re.search(r'\blibrary\b', low) and not re.search(r'library/(?:faces|voices|characters|locations)\b', low)) or lib.parts(cwd) is not None) \
            and names(command, raw, parts, re.compile(re.escape(META))):
        raise Refused('meta')
    if re.search(r'\bstart\.json\b', low) and ('models' in low or lib.parts(cwd) is not None) and names(command, raw, parts, re.compile(r'\bstart\.json\b'), lambda w: w[:2] == ['git', 'commit']):
        raise Refused('start')
    here, scripts = cwd, []
    for text, w in zip(raw, parts):
        if text.lstrip().startswith('('):
            here = cwd                                      # a ( ... ) of its own starts where the command does
        if not w:
            continue
        name, args = os.path.basename(w[0]), [a for a in w[1:] if not a.startswith('-')]
        known = [a for a in args if not re.search(r'[$`]', a)]
        at = lambda a: os.path.join(here, os.path.expanduser(a))
        if name == 'cd' and known:
            here = at(known[0])
        elif name in ('rm', 'mv', 'rmdir', 'trash'):
            for a in known:
                lib.writes(at(a))
                lib.clears(at(a.rstrip('*').rstrip('/') if a.endswith('/*') else a))
        if name in ('cp', 'mv', 'rsync', 'ditto', 'ln', 'install') and len(args) > 1 and args[-1] in known:
            if lib.whole(at(args[-1])):
                raise Refused('folder', args[-1])
            # a plain file copied into the bench or its review/ by the folder's name lands under its own
            into = (lib.parts(at(args[-1])) or [])[1:] in (['bench'], ['bench', 'review'])
            plain_files = name == 'cp' and args == known and not re.search(r'[*?\[{]', ' '.join(args)) and not any(re.match(r'-(?:\w*[rRaT]|-)', o) for o in w[1:])
            for to in ([os.path.join(at(args[-1]), os.path.basename(a.rstrip('/'))) for a in args[:-1]] if into and plain_files else [at(args[-1])]):
                lib.writes(to)
        if name in ('rm', 'tee', 'touch', 'truncate', 'sed'):
            for a in known:
                if 'models' in a.lower() or META in a.lower() or lib.parts(here) is not None:
                    if name != 'sed' or any(o.startswith('-i') for o in w):
                        lib.writes(at(a))
        # the scripts it runs: by an interpreter, by name, or a script's ending
        for i, a in enumerate(w):
            if (SCRIPT.search(a.lower()) or (i and os.path.basename(w[i - 1]) in INTERPRETERS) or (not i and '/' in a)) and not re.search(r'[$`*]', a):
                scripts.append(at(a))
    inside = lib.parts(cwd) is not None or lib.parts(here) is not None
    for m in re.finditer(r'''>\s*["']?([^\s"';|&<>()$`]+)''', command):
        if 'models' in m.group(1).lower() or META in m.group(1).lower() or inside:
            lib.writes(os.path.join(here, os.path.expanduser(m.group(1))))
    own = [os.path.realpath(p) + os.sep for p in (os.path.join(studio, 'tools'), os.path.join(HARNESS, 'scripts'), os.path.join(HARNESS, 'studio', 'tools'))]
    for path in list(dict.fromkeys(scripts))[:MAX_SCRIPTS]:
        real = os.path.realpath(path)
        if not any(real.startswith(o) for o in own) and os.path.isfile(real) and os.path.getsize(real) <= MAX_SCRIPT:
            with open(real, encoding='utf-8', errors='replace') as f:
                held(f.read(), script=True, bench=bench)


def strings(v, key=''):
    """Every text of a tool's input, with the name it is under"""
    if isinstance(v, str):
        yield key, v
    elif isinstance(v, (dict, list)):
        for k, x in (v.items() if isinstance(v, dict) else ((key, x) for x in v)):
            yield from strings(x, k)


def decide(data, lib, studio):
    """Raises Refused when the call may not run"""
    tool, given, cwd = data['tool_name'], data['tool_input'], data.get('cwd') or studio
    if not isinstance(tool, str) or not isinstance(given, dict) or not isinstance(cwd, str):
        raise Refused('unreadable')
    if tool in ('Bash', 'Monitor'):
        if not isinstance(given.get('command'), str):
            raise Refused('unreadable')
        return shell(given['command'], cwd, lib, studio)
    if not tool.startswith('mcp__'):
        path = given.get('file_path') or given.get('notebook_path')
        if not isinstance(path, str):
            raise Refused('unreadable')
        lib.writes(os.path.join(cwd, path))
        for k, s in strings(given):
            if k in ('content', 'new_string', 'new_source'):
                held(s, script=bool(SCRIPT.search(path.lower())) or s.startswith('#!'), page=False)
        return None
    # an MCP server's tool: a command is read as one, a path as one, and every text for its words
    act = tool.rsplit('__', 1)[-1].lower()
    looks = re.search(r'(?:^|[_-])(?:read|list|get|search|info|tree|find|directory)', act)
    changes = re.search(r'move|rename|delete|remove|copy', act)
    for k, s in strings(given):
        held(s, page='url')
        if re.search(r'command|cmd|script|^args$|^input$', k.lower()):
            shell(s, cwd, lib, studio)
        elif not looks and '\n' not in s and len(s) < 1024 and '/' in s and '://' not in s.replace('file://', ''):
            path = os.path.join(cwd, s.replace('file://', ''))
            lib.writes(path)
            if changes:
                lib.clears(path)
    return None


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
        decide(data, Library(models, file), studio)
        return
    except Refused as r:
        rule, what = r.rule, r.what
    except Exception as e:
        rule, what = 'unreadable', type(e).__name__
    deny('Workshop: refused: %s%s%s' % (SAYS[rule], ' (%s)' % what[:120] if what else '', ENDS.get(rule, ASK)))
    log(sys.argv[3] if len(sys.argv) > 3 else os.devnull, data, rule)


signal.alarm(8)                                             # past it Python ends with an error, and the call is refused
main()
