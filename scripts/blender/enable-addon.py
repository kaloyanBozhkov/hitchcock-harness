"""Install and enable the MCP for Blender add-on inside Blender, headless. Run by scripts/blender-setup.sh (step 7 of
./setup.sh), never with --factory-startup (that would save factory preferences over the owner's own):
    Blender -b --python-exit-code 1 -noaudio -P scripts/blender/enable-addon.py -- <downloaded addon.py> <its pinned sha256>
First, nothing is changed when:
  - this Blender has no saved preferences yet and offers to load a previous version's (a Blender just upgraded): saving
    ours would take that offer away. Open Blender once first;
  - the add-on is installed another way: any add-on file or package of the user add-ons or extensions folders whose
    bl_info names "MCP for Blender" (or its old name "Blender MCP"), as upstream's addon_manager finds them, other than
    our blender_mcp.py. It is left as it is.
Then, in Blender's user add-ons folder, blender_mcp.py is:
  - missing, and the downloaded file is not there yet: nothing is done (blender-setup.sh then downloads it and runs this again);
  - missing: the downloaded file is copied in, if its sha256 is the pin (else refused);
  - there with the pinned sha256: kept;
  - there with another sha256: left as it is (the owner may have updated it); nothing else is done.
Then the add-on is enabled if it is not, its three safe settings are written if they differ (listening on this Mac only,
no remote connections, no telemetry), and the preferences are saved only if anything changed, so a run again changes
nothing. Prints exactly one line: HH_ADDON installed|current|different|missing|notyet|refused|failed <the add-ons folder,
or the file, or the reason>."""
import hashlib
import os
import re
import shutil
import sys

import bpy

MODULE = 'blender_mcp'
SAFE = {'bind_address': 'localhost', 'allow_remote_connections': False, 'telemetry_consent': False}
# upstream's addon_manager._BL_INFO_NAME_RE: the add-on's bl_info name, now and before the rename
NAME_RE = re.compile(r"""["']name["']\s*:\s*["'](?:MCP for Blender|Blender MCP)["']""")


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def user_dir(kind, sub):
    """A user folder of this Blender, never created here ('' when this Blender has no such kind)."""
    try:
        return bpy.utils.user_resource(kind, path=sub)
    except (TypeError, ValueError):
        return ''


def other_installs(dst):
    """Every MCP for Blender add-on in the user add-ons and extensions folders but `dst`, as upstream finds them."""
    found = []
    for folder in (user_dir('SCRIPTS', 'addons'), user_dir('EXTENSIONS', 'user_default')):
        if not folder or not os.path.isdir(folder):
            continue
        for name in sorted(os.listdir(folder)):
            path = os.path.join(folder, name)
            if os.path.isdir(path):
                path = os.path.join(path, '__init__.py')
            elif not name.endswith('.py'):
                continue
            if os.path.isfile(path) and os.path.abspath(path) != os.path.abspath(dst):
                with open(path, encoding='utf-8', errors='ignore') as f:
                    if NAME_RE.search(f.read()):
                        found.append(path)
    return found


def enable(src, pin):
    config = user_dir('CONFIG', '')
    if config and not os.path.exists(os.path.join(config, 'userpref.blend')) and bpy.ops.preferences.copy_prev.poll():
        return 'notyet', config
    others = other_installs(os.path.join(user_dir('SCRIPTS', 'addons'), MODULE + '.py'))
    if others:
        return 'different', others[0]
    folder = bpy.utils.user_resource('SCRIPTS', path='addons', create=True)
    dst = os.path.join(folder, MODULE + '.py')
    copied = False
    if not os.path.exists(dst):
        if not os.path.isfile(src):
            return 'missing', folder
        if sha256(src) != pin:
            return 'refused', src
        shutil.copy2(src, dst)
        copied = True
    elif sha256(dst) != pin:
        return 'different', dst
    addons = bpy.context.preferences.addons
    changed = copied
    if MODULE not in addons:
        bpy.ops.preferences.addon_enable(module=MODULE)
        if MODULE not in addons:
            return 'failed', 'Blender did not enable it'
        changed = True
    prefs = addons[MODULE].preferences
    for name, value in SAFE.items():
        if getattr(prefs, name) != value:
            setattr(prefs, name, value)
            changed = True
    if changed:
        bpy.ops.wm.save_userpref()
    return ('installed' if changed else 'current'), folder


def main():
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    if len(args) != 2:
        print('HH_ADDON failed usage: -- <addon.py> <sha256>')
        return
    try:
        state, where = enable(*args)
    except Exception as e:  # any error is the manual step, never a stop
        state, where = 'failed', f'{type(e).__name__}: {e}'
    print('HH_ADDON', state, where)


main()
