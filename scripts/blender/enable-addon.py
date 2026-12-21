"""Install and enable the MCP for Blender add-on inside Blender, headless. Run by scripts/blender-setup.sh (step 7 of
./setup.sh), never with --factory-startup (that would save factory preferences over the owner's own):
    Blender -b --python-exit-code 1 -noaudio -P scripts/blender/enable-addon.py -- <downloaded addon.py> <its pinned sha256>
In Blender's user add-ons folder, blender_mcp.py is:
  - missing, and the downloaded file is not there yet: nothing is done (blender-setup.sh then downloads it and runs this again);
  - missing: the downloaded file is copied in;
  - there with the pinned sha256: kept;
  - there with another sha256: left as it is (the owner may have updated it); nothing else is done.
Then the add-on is enabled if it is not, its three safe settings are written if they differ (listening on this Mac only,
no remote connections, no telemetry), and the preferences are saved only if anything changed, so a run again changes
nothing. Prints exactly one line: HH_ADDON installed|current|different|missing|failed <the add-ons folder, or the file,
or the reason>."""
import hashlib
import os
import shutil
import sys

import bpy

MODULE = 'blender_mcp'
SAFE = {'bind_address': 'localhost', 'allow_remote_connections': False, 'telemetry_consent': False}


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def enable(src, pin):
    folder = bpy.utils.user_resource('SCRIPTS', path='addons', create=True)
    dst = os.path.join(folder, MODULE + '.py')
    copied = False
    if not os.path.exists(dst):
        if not os.path.isfile(src):
            return 'missing', folder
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
