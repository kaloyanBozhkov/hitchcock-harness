#!/usr/bin/env python3
# Alma's PreToolUse hook on Blender MCP's tools (src/server/claude/blenderGuard.ts; added by almaSettings.ts to every
# Alma start unless HARNESS_BLENDER_GUARD=off). execute_blender_code runs any Python inside the owner's live Blender and
# Alma runs with permissions off, so on a Blender film (and the library thread) each code call is read first, with ast,
# never by substrings, and refused when it renders, starts or stops programs, reaches the network, deletes or moves
# files, makes links, quits Blender, imports a module outside a short list, builds or reaches code the guard cannot
# read, or names a path outside the folders Blender may use (HARNESS_BLENDER_ROOTS, a JSON list of absolute paths; a
# "*" segment is one folder; a root that is itself a link counts for nothing). Blender MCP's paid generators and its
# cloud render are always refused (paid models go through fal). A thread whose film is not on Blender has no
# HARNESS_BLENDER_ROOTS: every Blender tool is refused there. The tool is told by the end of its name, so a server
# under another name (a plugin's, an alias) is guarded the same. Her own calls and her sub-agents' are checked alike.
# A refusal prints the deny with every problem and its line; an allowed call prints nothing (never "allow").
# Unlike the other hooks it fails closed: any error is a refusal (and the command line in almaSettings.ts refuses when
# this script cannot run at all). Each decision is one JSON line in the log named by the first argument
# (<harnessDir>/blender-guard.log, kept under 5 MB with one older file): a hash of the code, never the code.
import ast
import hashlib
import json
import os
import re
import sys
import time

CODE_TOOL = 'execute_blender_code'
# paid tools refused from any server: names only Blender MCP uses
PAID_ANY = ('generate_3d', 'generate_gaussian_world')
# paid tools refused only from a server named for Blender: Higgsfield's MCP has tools of the same names
PAID_BLENDER = ('generate_image', 'generate_video')
CLOUD = 'render_cloud'
MAX_CODE = 200000
MAX_SHOWN = 10
CUT = 80
LOG_MAX = 5 * 1024 * 1024
OFF = 'HARNESS_BLENDER_GUARD=off in .env.local switches the guard off.'
SHOWN_ROOTS = '<film>/blender/, <film>/cast/<character>/model/, studio/scratch.nosync/, <library>/models/'

# the modules Blender code may import (and anything inside them); any other import is refused
IMPORTS = ('bpy', 'bmesh', 'mathutils', 'bpy_extras', 'math', 'random', 'json', 'os', 'shutil', 'pathlib', 're', 'time',
           'datetime', 'collections', 'itertools', 'functools', 'typing', 'dataclasses', 'colorsys', 'statistics',
           'string', 'copy', 'enum', 'uuid', 'hashlib')

REASONS = {
    'render': 'renders never go through Blender MCP (%s). The GUI Blender is outside the render slots; render with the kit through tools/previz/blender_run.py.',
    'process': 'starting or stopping other programs is not allowed (%s).',
    'network': 'network access is not allowed from Blender (%s).',
    'delete': 'deleting or moving files is not allowed (%s); nothing is ever overwritten: save a new version beside it.',
    'link': 'making links is not allowed (%s): a link inside a folder Blender may use can point outside it.',
    'quit': 'quitting Blender is not allowed (%s).',
    'import': 'importing %s is not allowed. Blender code may import only ' + ', '.join(IMPORTS) + '.',
    'dynamic': 'code that builds or reaches other code cannot be checked (%s). Write the code out plainly.',
    'paths': '"%s" is outside the folders Blender may use: ' + SHOWN_ROOTS + '. Save under one of them.',
    'relative': '"%s" is a relative path, which lands wherever Blender was started. Write the full path, under ' + SHOWN_ROOTS + ' (or a "//" path beside the open file).',
    'unseen': 'builds a path the guard cannot see (%s). Write the path out in full, under ' + SHOWN_ROOTS + '.',
    'unreadable': 'the guard could not read this code (%s).',
}

# modules refused by a rule of their own (the rest of the modules outside IMPORTS are refused as "import")
MODULES = {
    'process': ('subprocess', 'multiprocessing', 'pty', 'posix', '_posixsubprocess', 'concurrent.futures.process',
                'concurrent.futures.ProcessPoolExecutor'),
    'network': ('socket', '_socket', 'ssl', 'urllib', 'urllib3', 'requests', 'http', 'httpx', 'aiohttp', 'ftplib',
                'smtplib', 'poplib', 'imaplib', 'nntplib', 'telnetlib', 'xmlrpc', 'webbrowser', 'asyncio'),
    'dynamic': ('importlib', 'imp', 'ctypes', '_ctypes', 'cffi', 'marshal', 'pickle', 'runpy', 'code', 'codeop', 'timeit',
                'pdb', 'bdb', 'profile', 'cProfile', 'trace', 'doctest', 'pydoc', 'zipimport', 'pkgutil', 'addon_utils',
                'operator', 'builtins', 'sys'),
    'unseen': ('tempfile',),
}
# dotted names (after the imports' aliases are undone), by rule: the name itself or anything under it
NAMES = {
    'process': ('os.system', 'os.popen', 'os.startfile', 'os.kill', 'os.killpg'),
    'delete': ('os.remove', 'os.unlink', 'os.rmdir', 'os.removedirs', 'os.truncate', 'os.rename', 'os.renames',
               'os.replace', 'shutil.rmtree', 'shutil.move'),
    'link': ('os.symlink', 'os.link'),
    'quit': ('sys.exit', 'os._exit', 'os.abort'),
    'dynamic': ('sys.modules', 'sys.path', 'builtins.exec', 'builtins.eval', 'builtins.compile', 'builtins.__import__'),
    'unseen': ('os.path.expanduser', 'os.path.expandvars', 'os.getenv', 'os.environ', 'os.chdir', 'os.getcwd'),
}
# os functions refused by their start (os.execv, os.spawnl, os.posix_spawnp, os.forkpty, ...)
PROCESS_PREFIXES = ('exec', 'spawn', 'posix_spawn', 'fork')
# the end of an attribute chain, whatever it starts from (an alias of bpy.ops is still bpy.ops)
TAILS = {
    'render': (('render', 'render'), ('render', 'opengl'), ('render', 'play_rendered_anim'), ('ops', 'render')),
    'network': (('wm', 'url_open'),),
    'quit': (('wm', 'quit_blender'),),
    'dynamic': (('utils', 'execfile'), ('script', 'python_file_run'), ('text', 'run_script'),
                ('script', 'execute_preset'), ('preferences', 'addon_install')),
    'unseen': (('app', 'tempdir'), ('app', 'binary_path'), ('Path', 'home'), ('Path', 'cwd'), ('utils', 'user_resource'),
               ('utils', 'script_path_user'), ('utils', 'script_paths'), ('utils', 'resource_path'),
               ('utils', 'system_resource')),
}
DYNAMIC_NAMES = ('exec', 'eval', 'compile', '__import__', 'breakpoint', 'globals', 'locals')
QUIT_NAMES = ('quit', 'exit')                       # refused when called
DUNDERS_OK = ('__init__', '__name__', '__doc__')     # every other __x__ name or attribute is refused
DUNDER = re.compile(r'__\w+__')
REACH = ('getattr', 'setattr', 'delattr', 'vars')
REACHED = ('os', 'shutil', 'sys', 'subprocess', 'builtins')
DELETE_METHODS = ('unlink', 'rmdir')
LINK_METHODS = ('symlink_to', 'hardlink_to', 'link_to')
# attributes that run code (a text block as a module, a key map file, a driver's expression) or switch on scripts in
# files, refused wherever they appear (an attribute, a keyword, a string)
CODE_ATTRS = ('as_module', 'use_module', 'keyconfig_set', 'load_scripts', 'driver_namespace', 'expression')
SETTINGS = ('use_scripts_auto_execute', 'use_scripts')
# a call's argument that is a path: open()'s first, and these keywords of any call
PATH_KEYWORDS = ('filepath', 'filename', 'directory')
# calls that build a path from their first argument
JOINS = ('os.path.join', 'pathlib.Path', 'pathlib.PurePath', 'pathlib.PosixPath')


def short(s):
    s = ' '.join(str(s).split())
    return s if len(s) <= CUT else s[:CUT - 1] + '…'


def under(name, prefixes):
    return any(name == p or name.startswith(p + '.') for p in prefixes)


def text_of(node):
    """A string or bytes constant's text, else None."""
    if isinstance(node, ast.Constant):
        if isinstance(node.value, str):
            return node.value
        if isinstance(node.value, bytes):
            return node.value.decode('utf-8', 'surrogateescape')
    return None


def getattr_const(node):
    """getattr(X, "name") read as X.name: (X, "name"), else None."""
    if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == 'getattr'
            and len(node.args) >= 2 and isinstance(node.args[1], ast.Constant) and isinstance(node.args[1].value, str)):
        return node.args[0], node.args[1].value
    return None


def dotted(node):
    """The names of an attribute chain, outermost last (getattr with a constant name counts as an attribute); the first
    is None when the chain starts from a call, a subscript or anything that is not a plain name."""
    parts = []
    while True:
        if isinstance(node, ast.Attribute):
            parts.append(node.attr)
            node = node.value
            continue
        g = getattr_const(node)
        if g:
            parts.append(g[1])
            node = g[0]
            continue
        break
    parts.append(node.id if isinstance(node, ast.Name) else None)
    return parts[::-1]


def split_root(root):
    """A root's folders, the part before its first "*" resolved (a link on the way and its real folder are the same
    place); None when the root's own folder is a link (a planted link would make it anywhere)."""
    parts = os.path.normpath(root).split(os.sep)
    star = next((i for i, p in enumerate(parts) if p == '*'), len(parts))
    unresolved = os.sep.join(parts[:star]) or os.sep
    if os.path.islink(unresolved):
        return None
    head = os.path.realpath(unresolved)
    return [p for p in head.split(os.sep) if p] + parts[star:]


def inside(path, roots):
    """True when the absolute path, resolved and normalised (".." cannot climb out), is a root or under one."""
    if not path.startswith('/'):
        return False
    real = [p for p in os.path.realpath(os.path.normpath(path)).split(os.sep) if p]
    for root in roots:
        want = split_root(root)
        if want is None:
            continue
        want = [p for p in want if p]
        if len(real) >= len(want) and all(w == r if w != '*' else bool(r) for w, r in zip(want, real)):
            return True
    return False


def path_problem(s, roots):
    """The rule a string breaks as a path, or None. An absolute path ("/" and a name), a home path ("~") and a Blender
    "//" path that climbs with ".." are paths; any other text is not."""
    if s.startswith('//'):
        return 'paths' if '..' in re.split(r'[\\/]', s) else None
    if s.startswith('~'):
        return 'paths'
    if re.match(r'/[^/\s]', s):
        return None if inside(s, roots) else 'paths'
    return None


def problems(code, roots):
    """Every problem of the code, as (line, rule, what), in the order of the code."""
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return [(e.lineno or 0, 'unreadable', 'not valid Python: %s' % (e.msg or 'syntax error'))]
    found = []

    def add(node, rule, what):
        found.append((getattr(node, 'lineno', 0) or 0, rule, short(what)))

    # what each imported name stands for: "import os as o" makes o os; "from os import system" makes system os.system.
    # modules: the names bound to a module (any "import x"; "from os import path" and the like), never passed on as a value
    alias = {}
    modules = set(REACHED)
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                bound = (a.asname or a.name).split('.')[0]
                alias[bound] = a.name if a.asname else a.name.split('.')[0]
                modules.add(bound)
        elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
            for a in node.names:
                alias[a.asname or a.name] = '%s.%s' % (node.module, a.name)
                if node.module.split('.')[0] in REACHED:
                    modules.add(a.asname or a.name)

    def full(parts):
        if parts[0] is None:
            return None
        return '.'.join([alias.get(parts[0], parts[0])] + parts[1:])

    def check_name(node, name, imported=True):
        for rule, names in NAMES.items():
            if under(name, names):
                add(node, rule, name)
        # a module's rule only for a name that is the module: a variable named "code" or "trace" is not one
        for rule, mods in MODULES.items():
            if imported and under(name, mods):
                add(node, rule, name)
        top, _, rest = name.partition('.')
        if top == 'os' and rest and any(rest.split('.')[0].startswith(p) for p in PROCESS_PREFIXES):
            add(node, 'process', name)

    def check_import(node, module):
        if not any(under(module, mods) for mods in MODULES.values()) and module.split('.')[0] not in IMPORTS:
            add(node, 'import', module)

    def check_text(node, text, as_path=True):
        if any(m not in DUNDERS_OK for m in DUNDER.findall(text)):
            add(node, 'dynamic', text)
        elif text in SETTINGS or text in CODE_ATTRS:
            add(node, 'dynamic', text)
        elif as_path:
            rule = path_problem(text, roots)
            if rule:
                add(node, rule, text)

    # an attribute or name inside a longer chain is read with the whole chain, once; a called name is not a value
    inner = set()
    called = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            inner.add(id(node.value))
        elif isinstance(node, ast.Call):
            called.add(id(node.func))
            g = getattr_const(node)
            if g:
                inner.add(id(g[0]))
    # text after a value in an f-string or after "+" goes on a path the guard cannot see the start of
    after = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.JoinedStr):
            after.update(id(v) for prev, v in zip(node.values, node.values[1:]) if not isinstance(prev, ast.Constant))
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add) and not isinstance(node.left, ast.Constant):
            after.add(id(node.right))

    def is_root(node):
        """A bare "/" or os.sep: the start of a path built where the guard cannot see it."""
        return text_of(node) == '/' or (isinstance(node, (ast.Attribute, ast.Name)) and full(dotted(node)) == 'os.sep')

    def check_chain(node):
        parts = dotted(node)
        name = full(parts)
        shown = name or '.'.join(p for p in parts if p)
        if name:
            check_name(node, name, imported=parts[0] in alias)
        names = [p for p in parts if p]
        for rule, tails in TAILS.items():
            if any(tuple(names[-len(t):]) == t for t in tails if len(names) >= len(t)):
                add(node, rule, shown)
        for p in names:
            if DUNDER.fullmatch(p) and p not in DUNDERS_OK:
                add(node, 'dynamic', p)
            elif p in CODE_ATTRS or p in SETTINGS:
                add(node, 'dynamic', p)

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                check_name(node, a.name)
                check_import(node, a.name)
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                add(node, 'dynamic', 'a relative import')
            elif node.module:
                check_name(node, node.module)
                check_import(node, node.module)
                for a in node.names:
                    if a.name == '*' and node.module.split('.')[0] in REACHED:
                        add(node, 'dynamic', 'from %s import *' % node.module)
                    check_name(node, '%s.%s' % (node.module, a.name))
        elif isinstance(node, (ast.Attribute, ast.Name)):
            if id(node) in inner:
                continue
            if isinstance(node, ast.Name):
                if node.id in DYNAMIC_NAMES:
                    add(node, 'dynamic', node.id)
                if node.id in QUIT_NAMES and id(node) in called:
                    add(node, 'quit', node.id)
                if node.id in modules and isinstance(node.ctx, ast.Load) and id(node) not in called:
                    add(node, 'dynamic', '%s passed on as a value' % (alias.get(node.id) or node.id))
            check_chain(node)
        elif isinstance(node, ast.keyword):
            if node.arg in SETTINGS or node.arg in CODE_ATTRS:
                add(node.value, 'dynamic', node.arg)
        elif isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add) and is_root(node.left):
            add(node, 'unseen', '"/" + ...')
        elif isinstance(node, ast.Call):
            f = node.func
            g = getattr_const(node)
            if g and id(node) not in inner:
                check_chain(node)
            if isinstance(f, ast.Attribute) and f.attr in DELETE_METHODS:
                add(node, 'delete', '.%s()' % f.attr)
            if isinstance(f, ast.Attribute) and f.attr in LINK_METHODS:
                add(node, 'link', '.%s()' % f.attr)
            if isinstance(f, ast.Name) and f.id in REACH and node.args:
                first = dotted(node.args[0]) if isinstance(node.args[0], (ast.Attribute, ast.Name)) else [None]
                target = full(first)
                if target and target.split('.')[0] in REACHED:
                    add(node, 'dynamic', '%s(%s, ...)' % (f.id, target))
            fname = full(dotted(f)) if isinstance(f, (ast.Attribute, ast.Name)) else None
            if node.args and (fname in JOINS or (isinstance(f, ast.Attribute) and f.attr == 'join' and is_root(f.value))) and is_root(node.args[0]):
                add(node, 'unseen', '%s("/", ...)' % (fname or 'join'))
            if isinstance(f, ast.Attribute) and f.attr == 'join' and is_root(f.value):
                add(node, 'unseen', '"/".join(...)')
            # a relative path where a file is opened or written: open()'s first argument, a filepath= of any call
            given = ([node.args[0]] if fname == 'open' and node.args else []) + [k.value for k in node.keywords if k.arg in PATH_KEYWORDS]
            for v in given:
                t = text_of(v)
                if t and not t.startswith(('/', '~')):
                    add(v, 'relative', t)
        elif isinstance(node, ast.Constant) and isinstance(node.value, (str, bytes)):
            check_text(node, text_of(node), as_path=id(node) not in after)

    seen = set()
    out = []
    for p in sorted(found, key=lambda x: x[0]):
        if p not in seen:
            seen.add(p)
            out.append(p)
    return out


def reason_of(rule, what):
    return REASONS[rule] % what


def refusal(found):
    lines = ['- %s%s' % ('line %d: ' % line if line else '', reason_of(rule, what)) for line, rule, what in found[:MAX_SHOWN]]
    if len(found) > MAX_SHOWN:
        lines.append('- and %d more.' % (len(found) - MAX_SHOWN))
    head = 'Blender guard: refused, %d problem%s.' % (len(found), '' if len(found) == 1 else 's')
    return '\n'.join([head] + lines + ['Fix these and send the code again. (%s)' % OFF])


def deny(reason):
    json.dump({'hookSpecificOutput': {'hookEventName': 'PreToolUse', 'permissionDecision': 'deny',
                                      'permissionDecisionReason': reason}}, sys.stdout)


def log(file, entry):
    """One line in the log; a log that cannot be written never changes the decision."""
    if not file:
        return
    try:
        try:
            if os.path.getsize(file) > LOG_MAX:
                os.replace(file, file + '.1')
        except OSError:
            pass
        with open(file, 'a', encoding='utf-8') as f:
            f.write(json.dumps(entry) + '\n')
    except Exception:
        pass


def read_roots():
    """The allowed folders: None when the thread's film is not on Blender (no variable), else the list; ValueError when
    the variable is not a JSON list of absolute paths."""
    raw = os.environ.get('HARNESS_BLENDER_ROOTS')
    if raw is None:
        return None
    roots = json.loads(raw)
    if not isinstance(roots, list) or not roots or not all(isinstance(r, str) and r.startswith('/') for r in roots):
        raise ValueError('not a list of absolute paths')
    return roots


def whole(rule, reason):
    """A refusal of the whole call, whatever its input: (rule, reason)."""
    return rule, 'Blender guard: refused: %s (%s)' % (reason, OFF)


def tool_of(data):
    """The tool's own name, after the server's ("mcp__<server>__<tool>"), and the server's."""
    name = data.get('tool_name') if isinstance(data, dict) else None
    if not isinstance(name, str):
        return '', ''
    server, _, tool = name[len('mcp__'):].rpartition('__') if name.startswith('mcp__') else ('', '', name)
    return tool, server


def decide(data):
    """(the code or None, the code's problems, a refusal of the whole call or None). The tool is told by the end of its
    name, so a server under another name is guarded the same."""
    if not isinstance(data, dict):
        return None, [(0, 'unreadable', 'the hook input is not an object')], None
    tool, server = tool_of(data)
    try:
        roots = read_roots()
    except Exception:
        return None, [], whole('no-roots', 'the guard has no allowed folders; start Alma again.')
    if roots is None:
        return None, [], whole('not-blender', 'this film is not on Blender, so Blender tools are off for it. If it should be, '
                               'set its brief\'s line "- Video: Blender, style <id>" and start Alma again.')
    if tool in PAID_ANY or (tool in PAID_BLENDER and 'blender' in server.lower()):
        return None, [], whole('paid', '%s spends money outside fal and the quote cards. Paid models go through fal (one '
                               'FAL_KEY, a quote card and the film\'s budget), and renders through the kit.' % tool)
    if tool == CLOUD:
        return None, [], whole('paid', 'render_cloud spends money outside fal and the quote cards; renders go through the '
                               'kit\'s render lane, never a paid cloud render.')
    if tool != CODE_TOOL:
        return None, [], None
    tool_input = data.get('tool_input')
    code = tool_input.get('code') if isinstance(tool_input, dict) else None
    if not isinstance(code, str):
        return None, [(0, 'unreadable', 'no code to read')], None
    if len(code) > MAX_CODE:
        return code, [(0, 'unreadable', 'too long to check; send it in parts')], None
    return code, problems(code, roots), None


def error_text(e):
    """An exception in words: its message, or its type when it has none."""
    return short(e) or type(e).__name__


def main():
    file = sys.argv[1] if len(sys.argv) > 1 else ''
    data, tool, code, found, fixed = None, '', None, [], None
    try:
        data = json.loads(sys.stdin.read())
        tool = tool_of(data)[0]
        code, found, fixed = decide(data)
    except Exception as e:
        found = [(0, 'unreadable', 'an error in the guard: %s' % error_text(e))]
    reason = fixed[1] if fixed else (refusal(found) if found else None)
    if reason:
        deny(reason)
    try:
        d = data if isinstance(data, dict) else {}
        text = code if isinstance(code, str) else None
        log(file, {
            'at': time.strftime('%Y-%m-%dT%H:%M:%S%z'),
            'session_id': d.get('session_id'),
            'agent_id': d.get('agent_id'),
            'tool': tool,
            'decision': 'deny' if reason else 'allow',
            'rules': [fixed[0]] if fixed else sorted({rule for _, rule, _ in found}),
            'reasons': [fixed[1]] if fixed else [reason_of(rule, what) for _, rule, what in found[:MAX_SHOWN]],
            'code_chars': len(text) if text is not None else 0,
            'code_sha256': hashlib.sha256(text.encode('utf-8', 'surrogatepass')).hexdigest() if text is not None else None,
            'first_line': short(text.strip().split('\n')[0]) if text and text.strip() else None,
        })
    except Exception:
        pass


try:
    main()
except BaseException as e:
    # only reached before anything was printed (main prints once, last but for the log, which never raises)
    try:
        deny('Blender guard: refused: the guard could not read this code (an error in the guard: %s). (%s)' % (error_text(e), OFF))
    except BaseException:
        pass
