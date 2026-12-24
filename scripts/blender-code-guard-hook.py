#!/usr/bin/env python3
# Alma's PreToolUse hook on Blender MCP's tools (src/server/claude/blenderGuard.ts; added by almaSettings.ts to every
# Alma start unless HARNESS_BLENDER_GUARD=off). execute_blender_code runs any Python inside the owner's live Blender and
# Alma runs with permissions off, so on a Blender film (and the library thread) each code call is read first, with ast.
# MCP code is for building scenes only, so the check is an allow-list of what scene building needs, never a list of
# what to refuse: imports of bpy, bmesh, mathutils, math and random only; no _names, module names, frames or code
# objects; none of the builtins that reach code or files; bpy.ops only in the scene categories, called in full where
# it is written, its arguments literals (never settings, which Blender evaluates), each path (an argument or attribute
# named like one, a file loaded into bpy.data) one literal string inside the folders Blender may use
# (HARNESS_BLENDER_ROOTS, a JSON list of absolute paths; a "*" segment is one folder; a root that is itself a link
# counts for nothing); no cache bakes, no orphans purge, no clipboard writes; no bpy.utils, no bpy.app but a few
# reads, no preferences, no text blocks, drivers or file writers of bpy data. Files, renders and scripts go through the
# studio tools and the headless blender_run.py. Blender MCP's paid generators and
# its cloud render are always refused (paid models go through fal), and so is a look at the scene that would render
# (its shading left out, or "rendered"): the log keeps each look's shading. A thread whose film is not on Blender has no
# HARNESS_BLENDER_ROOTS: every Blender tool is refused there. The tool is told by the end of its name, so a server
# under another name (a plugin's, an alias) is guarded the same. Her own calls and her sub-agents' are checked alike.
# A refusal prints the deny with every problem and its line; an allowed call prints nothing (never "allow").
# Unlike the other hooks it fails closed: any error, and anything it does not understand, is a refusal (and the
# command line in almaSettings.ts refuses when this script cannot run at all). Each decision is one JSON line in the log
# named by the first argument (<harnessDir>/blender-guard.log, kept under 5 MB with one older file): a hash of the
# code, never the code.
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
# Blender MCP's look at the scene: with no shading named it makes a real render, so it is allowed only with one of these
LOOK = 'look'
LOOK_SHADING = ('solid', 'material', 'wireframe', 'xray')
MAX_CODE = 200000
MAX_SHOWN = 10
CUT = 80
LOG_MAX = 5 * 1024 * 1024
OFF = 'HARNESS_BLENDER_GUARD=off in .env.local switches the guard off.'
SHOWN_ROOTS = '<film>/blender/, <film>/cast/<character>/model/, studio/scratch.nosync/, <library>/models/'

# --- the allow-list
# the modules MCP code may import (and their parts, "from mathutils import Vector"; never "from bpy import ...")
IMPORTS = ('bpy', 'bmesh', 'mathutils', 'math', 'random')
# the bpy.ops categories of scene building
OPS = ('object', 'mesh', 'transform', 'material', 'armature', 'pose', 'anim', 'curve', 'node', 'uv', 'view3d',
       'outliner', 'collection', 'scene', 'constraint', 'geometry', 'paint', 'sculpt', 'screen', 'import_scene',
       'import_mesh', 'export_scene', 'wm')
# the wm operators allowed (open_mainfile only with load_ui=False and use_scripts=False, both written out)
WM_OPS = ('save_mainfile', 'save_as_mainfile', 'append', 'link', 'open_mainfile')
# operators of allowed categories that are refused, by category: their names, or the start of their names. Bakes to
# a cache folder set elsewhere (ocean, geometry nodes, simulations), screenshots, purging the file's unused data
REFUSED_OPS = {
    'object': ('ocean_bake', 'geometry_node_bake_', 'simulation_nodes_cache_'),
    'screen': ('screenshot', 'screenshot_area', 'screen_full_area_save'),
    'outliner': ('orphans_purge',),
}
# the reads of bpy.app allowed (handlers: a function of this same code, run after a scene change)
APP_READS = ('version', 'version_string', 'version_file', 'handlers', 'background')
# an operator's arguments that are paths (these, and any ending in _dir, _directory, _path or filepath): each one
# literal string, absolute, in a root. filename and export_texture_dir may be a bare name; filter_* a constant bool
PATH_KEYS = ('filepath', 'filename', 'directory', 'filter_folder', 'export_texture_dir')
PATH_KEY_ENDS = ('_dir', '_directory', '_path', 'filepath')
BARE_KEYS = ('filename', 'export_texture_dir')
# attributes that are paths (these, and any ending in _dir, _directory or _path): set only to a literal path in a root
PATH_ATTRS = ('filepath', 'filepath_raw', 'directory')
PATH_ATTR_ENDS = ('_dir', '_directory', '_path')
# operator arguments refused: node.add_node evaluates settings[].value as Python
CODE_KEYS = ('settings',)
# endings a path may not have: scripts and archives
BAD_ENDINGS = ('.py', '.pyc', '.pth', '.zip', '.whl', '.tar', '.tar.gz', '.tgz', '.tar.bz2', '.tar.xz')

# --- what is refused wherever it appears
BUILTINS = ('open', 'exec', 'eval', 'compile', '__import__', 'vars', 'dir', 'globals', 'locals', 'input', 'breakpoint',
            'help', 'memoryview')
REACH = ('getattr', 'setattr', 'delattr')     # only with a constant name, read as an attribute
QUIT = ('exit', 'quit')                        # when called
MODULE_ATTRS = ('os', 'sys', 'subprocess', 'builtins', 'posix', 'nt', 'modules', 'shutil', 'pathlib', 'importlib',
                'socket', 'ctypes', 'inspect', 'gc', 'runpy', 'marshal', 'pickle', 'tempfile', 'threading',
                'multiprocessing', 'signal', 'urllib', 'http', 'zipfile', 'tarfile', 'codecs')
FRAME_ATTRS = ('gi_frame', 'gi_code', 'gi_yieldfrom', 'f_builtins', 'f_globals', 'f_locals', 'f_back', 'f_code',
               'co_code', 'tb_frame', 'tb_next', 'cr_frame', 'cr_code', 'ag_frame', 'ag_code')
# code in data: text blocks, drivers, key maps, preferences (scripts folders, auto-run)
CODE_ATTRS = ('texts', 'as_module', 'use_module', 'driver_namespace', 'expression', 'keyconfigs', 'keyconfig_set',
              'preferences', 'script_directories', 'load_scripts', 'use_scripts_auto_execute')
# file writers of bpy data, outside the checked operators
WRITER_ATTRS = ('save', 'save_as', 'save_render', 'write', 'filepath_raw', 'libraries', 'unpack')
# a string that looks like code
CODE_TEXT = ('import ', 'exec(', '__')
# attributes never written: the clipboard (pasted and run outside Blender)
NO_WRITE = ('clipboard',)

REASONS = {
    'import': 'importing %s is not allowed. MCP code builds scenes and may import only bpy, bmesh, mathutils, math and random; files, renders and scripts go through the studio tools.',
    'name': 'the name %s is not allowed (no _names, module names, frames or code objects).',
    'builtin': '%s is not allowed in MCP code.',
    'value': '%s cannot be kept or passed on as a value. Write the whole call where it is used, e.g. bpy.ops.mesh.primitive_cube_add().',
    'ops': '%s is not allowed. MCP code builds scenes (bpy.ops object, mesh, material, armature, anim, node, import_scene, export_scene, wm saves and the like); renders, scripts, preferences and file tools go through the studio tools (render with tools/previz/blender_run.py).',
    'bpy': '%s is not allowed: bpy.utils, bpy.app (but its version and handlers) and the preferences are off for MCP code.',
    'path': '%s: write the path out as one literal string, absolute, inside the folders Blender may use: ' + SHOWN_ROOTS + ', with no ".." and no script or archive ending.',
    'writer': '%s writes files outside the checked operators. Save with bpy.ops.wm.save_as_mainfile or an export operator and a literal path.',
    'code': 'code that builds or runs other code cannot be checked (%s). Write the code out plainly.',
    'quit': 'quitting Blender is not allowed (%s).',
    'args': '%s: an operator takes its arguments by name, as literals (text, numbers, True, False, None, or lists, tuples and dicts of them, or a name set once to one); only an execution context such as \'EXEC_DEFAULT\' may come first, unnamed.',
    'clipboard': 'writing %s is not allowed: what it holds could be pasted and run outside Blender.',
    'unreadable': 'the guard could not read this code (%s).',
}


def short(s):
    s = ' '.join(str(s).split())
    return s if len(s) <= CUT else s[:CUT - 1] + '…'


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
    """True when the absolute path, resolved, is a root or under one."""
    real = [p for p in os.path.realpath(os.path.normpath(path)).split(os.sep) if p]
    for root in roots:
        want = split_root(root)
        if want is None:
            continue
        want = [p for p in want if p]
        if len(real) >= len(want) and all(w == r if w != '*' else bool(r) for w, r in zip(want, real)):
            return True
    return False


def path_ok(value, key, roots):
    """A path argument or attribute: one literal string, absolute, no "..", no script or archive ending, in a root.
    filename and export_texture_dir may also be a bare name (wm.append's "Cube"); filter_* may be a constant bool."""
    if isinstance(value, ast.Constant) and isinstance(value.value, bool) and key.startswith('filter_'):
        return True
    if not (isinstance(value, ast.Constant) and isinstance(value.value, str)):
        return False
    s = value.value
    if key in BARE_KEYS and s and '/' not in s and '\\' not in s and s not in ('.', '..'):
        return not s.lower().endswith(BAD_ENDINGS)
    if not s.startswith('/') or s.startswith('//') or '..' in re.split(r'[\\/]', s):
        return False
    if s.lower().rstrip('/').endswith(BAD_ENDINGS):
        return False
    return inside(s, roots)


def is_path_key(name):
    return name in PATH_KEYS or name.endswith(PATH_KEY_ENDS)


def is_path_attr(name):
    return name in PATH_ATTRS or name.endswith(PATH_ATTR_ENDS)


def literal(node, names=()):
    """A literal: text, a number, True, False, None (a minus sign allowed), lists, tuples, sets and dicts of them; or a
    name in names (bound once, to a literal)."""
    if isinstance(node, ast.Constant):
        return isinstance(node.value, (str, int, float, bool, type(None)))
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        return isinstance(node.operand, ast.Constant) and isinstance(node.operand.value, (int, float))
    if isinstance(node, (ast.Tuple, ast.List, ast.Set)):
        return all(literal(e, names) for e in node.elts)
    if isinstance(node, ast.Dict):
        return all(k is not None and literal(k, names) for k in node.keys) and all(literal(v, names) for v in node.values)
    return isinstance(node, ast.Name) and node.id in names


def literal_names(tree):
    """The names bound exactly once in the code, by a plain "name = <literal>", and by nothing else (no loop, argument,
    import, def, with or except of the same name)."""
    bound, once = {}, {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            bound[node.id] = bound.get(node.id, 0) + 1
        elif isinstance(node, ast.arg):
            bound[node.arg] = bound.get(node.arg, 0) + 2
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            bound[node.name] = bound.get(node.name, 0) + 2
        elif isinstance(node, ast.ExceptHandler) and node.name:
            bound[node.name] = bound.get(node.name, 0) + 2
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for a in node.names:
                n = (a.asname or a.name).split('.')[0]
                bound[n] = bound.get(n, 0) + 2
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            for n in node.names:
                bound[n] = bound.get(n, 0) + 2
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and literal(node.value):
            once[node.targets[0].id] = True
    return {n for n in once if bound.get(n) == 1}


def problems(code, roots):
    """Every problem of the code, as (line, rule, what), in the order of the code."""
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return [(e.lineno or 0, 'unreadable', 'not valid Python: %s' % (e.msg or 'syntax error'))]
    found = []

    def add(node, rule, what):
        found.append((getattr(node, 'lineno', 0) or 0, rule, short(what)))

    # the names bound to a module by an import ("import bmesh as bm": bm is bmesh)
    alias = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                alias[(a.asname or a.name).split('.')[0]] = a.name if a.asname else a.name.split('.')[0]

    # names bound once to a literal, usable as an operator's argument
    names = literal_names(tree)
    # the value given to an attribute: "x.filepath = v" (a target among several, or "+=", has none: refused)
    given_to = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and len(node.targets) == 1:
            given_to[id(node.targets[0])] = node.value
        elif isinstance(node, ast.AnnAssign) and node.value is not None:
            given_to[id(node.target)] = node.value

    # an attribute or a name inside a longer chain is read with the whole chain, once; a call's function, by its call
    inner, calls = set(), {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            inner.add(id(node.value))
        elif isinstance(node, ast.Call):
            calls[id(node.func)] = node
            g = getattr_const(node)
            if g:
                inner.add(id(g[0]))

    def check_attr(node, name):
        if name.startswith('_') or name in MODULE_ATTRS or name in FRAME_ATTRS:
            add(node, 'name', name)
        elif name in CODE_ATTRS:
            add(node, 'code', name)
        elif name in WRITER_ATTRS:
            add(node, 'writer', '.' + name)

    def check_set(node, name, value):
        """An attribute written (x.name = value, setattr): a path only to a literal path in a root; never the clipboard."""
        if name in NO_WRITE:
            add(node, 'clipboard', name)
        elif is_path_attr(name) and (value is None or not path_ok(value, 'filepath', roots)):
            t = value.value if isinstance(value, ast.Constant) else 'a path built in code'
            add(node, 'path', '%s = %s' % (name, t))

    def check_path_args(call, shown, keywords, first=None):
        if first is not None and not path_ok(first, 'filepath', roots):
            add(first, 'path', '%s(%s)' % (shown, first.value if isinstance(first, ast.Constant) else 'a path built in code'))
        for k in keywords:
            if k.arg and is_path_key(k.arg) and not path_ok(k.value, k.arg, roots):
                t = k.value.value if isinstance(k.value, ast.Constant) else 'a path built in code'
                add(k.value, 'path', '%s=%s' % (k.arg, t))

    def check_ops(node, parts, shown):
        """bpy.ops.<category>.<operator>, called where it is written, its arguments checked."""
        call = calls.get(id(node))
        if len(parts) < 4:
            return add(node, 'value', shown)
        cat, op = parts[2], parts[3]
        if cat not in OPS or (cat == 'wm' and op not in WM_OPS) or any(op == r or (r.endswith('_') and op.startswith(r)) for r in REFUSED_OPS.get(cat, ())):
            return add(node, 'ops', shown)
        if len(parts) == 5 and parts[4] == 'poll' and call is not None:
            return
        if len(parts) != 4 or call is None:
            return add(node, 'value', shown)
        for i, a in enumerate(call.args):
            if i > 0 or not (isinstance(a, ast.Constant) and isinstance(a.value, str) and re.fullmatch(r'[A-Z_]+', a.value)):
                add(a, 'args', '%s with an unnamed argument' % shown)
        given = {}
        for k in call.keywords:
            if k.arg is None:
                add(call, 'args', '%s(**...)' % shown)
                continue
            given[k.arg] = k.value
            if k.arg in CODE_KEYS:
                add(k.value, 'code', '%s(%s=...)' % (shown, k.arg))
            elif not is_path_key(k.arg) and not literal(k.value, names):
                add(k.value, 'args', '%s(%s=...)' % (shown, k.arg))
        check_path_args(call, shown, call.keywords)
        if cat == 'wm' and op == 'open_mainfile':
            ui, sc = given.get('load_ui'), given.get('use_scripts')
            if not (isinstance(ui, ast.Constant) and ui.value is False):
                add(call, 'ops', '%s without load_ui=False' % shown)
            if sc is not None and not (isinstance(sc, ast.Constant) and sc.value is False):
                add(call, 'code', '%s with use_scripts' % shown)
            elif sc is None:
                add(call, 'ops', '%s without use_scripts=False' % shown)

    def check_chain(node):
        parts = dotted(node)
        base = parts[0]
        if base is None:
            return
        if base == '_' and len(parts) == 1:
            return
        if base.startswith('_'):
            add(node, 'name', base)
        if base in BUILTINS:
            return add(node, 'builtin', base)
        if base in REACH and len(parts) == 1:
            call = calls.get(id(node))
            if call is None or len(call.args) < 2 or not (isinstance(call.args[1], ast.Constant) and isinstance(call.args[1].value, str)):
                return add(node, 'builtin', '%s with a name built in code' % base)
            check_attr(node, call.args[1].value)
            return
        if base in QUIT and len(parts) == 1 and id(node) in calls:
            return add(node, 'quit', base)
        if base not in alias:
            return
        full = alias[base].split('.') + parts[1:]
        shown = '.'.join(full)
        if len(full) == 1:
            return add(node, 'value', '%s (a module)' % shown)
        if full[0] != 'bpy':
            return
        if full[1] == 'ops':
            return check_ops(node, full, shown)
        if full[1] == 'utils':
            return add(node, 'bpy', shown)
        if full[1] == 'data' and full[-1] == 'load' and id(node) in calls:
            # a file read into the scene (an image, a font): a literal path in a root, like an operator's
            call = calls[id(node)]
            check_path_args(call, shown, call.keywords, call.args[0] if call.args else None)
        if full[1] == 'app':
            if len(full) < 3 or full[2] not in APP_READS or isinstance(getattr(node, 'ctx', None), (ast.Store, ast.Del)):
                add(node, 'bpy', shown)

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name.split('.')[0] not in IMPORTS or any(p.startswith('_') for p in a.name.split('.')):
                    add(node, 'import', a.name)
        elif isinstance(node, ast.ImportFrom):
            m = node.module or ''
            if node.level or m.split('.')[0] not in IMPORTS or any(p.startswith('_') for p in m.split('.')):
                add(node, 'import', '.' * node.level + m)
            elif m.split('.')[0] == 'bpy':
                add(node, 'import', 'from %s import ... (write bpy.<name> in full)' % m)
            for a in node.names:
                if a.name == '*' or a.name.startswith('_'):
                    add(node, 'import', 'from %s import %s' % (m, a.name))
        elif isinstance(node, ast.Attribute):
            check_attr(node, node.attr)
            if isinstance(node.ctx, ast.Store):
                check_set(node, node.attr, given_to.get(id(node)))
            if id(node) not in inner:
                check_chain(node)
        elif isinstance(node, ast.Name):
            if id(node) not in inner:
                check_chain(node)
        elif isinstance(node, ast.Call):
            g = getattr_const(node)
            if g:
                check_attr(node, g[1])
                if id(node) not in inner:
                    check_chain(node)
            if isinstance(node.func, ast.Name) and node.func.id in ('setattr', 'delattr') and len(node.args) >= 2 \
                    and isinstance(node.args[1], ast.Constant) and isinstance(node.args[1].value, str):
                check_attr(node, node.args[1].value)
                if node.func.id == 'setattr':
                    check_set(node, node.args[1].value, node.args[2] if len(node.args) > 2 else None)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            if any(t in node.value for t in CODE_TEXT):
                add(node, 'code', node.value)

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


def shading_of(data):
    """look's shading as it was sent, for the log: None when it was left out"""
    tool_input = data.get('tool_input') if isinstance(data, dict) else None
    return tool_input.get('shading') if isinstance(tool_input, dict) else None


def renders(tool_input):
    """whether a look renders: any but one of the scene in one of LOOK_SHADING; one that shows an image does not"""
    if not isinstance(tool_input, dict):
        return True
    return tool_input.get('image') is None and tool_input.get('shading') not in LOOK_SHADING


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
    tool_input = data.get('tool_input')
    if tool == LOOK and 'blender' in server.lower() and renders(tool_input):
        return None, [], whole('look', 'look renders unless its shading says otherwise, and nothing is rendered in the open '
                               'Blender. Send it again with shading "material" (or %s).' % ', '.join('"%s"' % s for s in LOOK_SHADING if s != 'material'))
    if tool != CODE_TOOL:
        return None, [], None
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
            **({'shading': short(shading_of(data)) if shading_of(data) is not None else None} if tool == LOOK else {}),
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
