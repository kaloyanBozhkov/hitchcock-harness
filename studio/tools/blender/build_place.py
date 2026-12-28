"""Builds a place of a film from its set.py (realset.py says how to write one) into a file that scenes load, kit/places.py: room('<place>').
    <blender> -b --factory-startup --python-exit-code 1 -P tools/blender/build_place.py -- --film F --place living-room [--changes '{"time": "day"}']
Writes $FILM/places/<name>/built/<name>[-<the changes' number>].blend and .json: its pieces, lamps, seats, marks and camera places. One for each
set of changes a scene asks for, and again after set.py changed; room() says when, with this command.

This is the only step that runs a film's own set.py. A scene never does: it reads the built file, with no script in it, as it reads a character's
model. So this tool stands apart from blender_run.py and refuses to start through it, and with that through the Mac's job runner, where nothing git
does not know may choose what runs (scripts/blender-runner/README.md)."""
import json, os, sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path[:0] = [HERE, os.path.join(os.path.dirname(HERE), 'previz'), os.path.join(os.path.dirname(HERE), 'lib')]


def arg(k, d=None):
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    return a[a.index(k) + 1] if k in a and a.index(k) + 1 < len(a) else d


def main():
    if os.environ.get('PREVIZ_SLOT'): sys.exit('build_place: not through blender_run.py or the Mac\'s runner: it runs a film\'s own set.py. Start Blender with it directly, where the film is made')
    from kit import places
    name, film = arg('--place'), arg('--film')
    if not name or not film: sys.exit('build_place: --film <folder> and --place <name>')
    try: changes = json.loads(arg('--changes', '{}')); assert isinstance(changes, dict)
    except (ValueError, AssertionError): sys.exit('build_place: --changes is JSON, as \'{"time": "day"}\'')
    folder = os.path.join(os.path.abspath(film), 'places', name); script = os.path.join(folder, 'set.py')
    if not places.NAME.fullmatch(name) or not os.path.isfile(script): sys.exit('build_place: no %s' % script)
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)
    import realset
    soft = places.soft(film); realset.begin(name, soft, **changes)
    with open(script, encoding='utf-8') as fh: code = fh.read()
    try: exec(compile(code, script, 'exec'), {'__name__': 'set', '__file__': script})
    except ValueError as e: sys.exit('build_place: %s' % e)
    if realset.SET['size'] is None: sys.exit('build_place: %s has no room(): a set begins with its floor and walls' % script)
    realset.finish(); S = realset.SET; out = places.built(folder, name, changes, soft); os.makedirs(os.path.dirname(out), exist_ok=True)
    prints = {p['object'] for p in S['prints'].values()}
    for o in bpy.data.objects: o['hh_place'] = name; o['hh_print'] = o.name in prints
    bpy.data.libraries.write(out, set(bpy.data.objects), compress=True)
    record = dict({k: S[k] for k in ('size', 'seats', 'tops', 'marks', 'hides', 'views', 'prints', 'switches', 'pieces', 'lamps', 'air')}, name=name, soft=soft, changes=changes, sources=places.sources(folder), blend=places.sha(out))
    with open(out[:-6] + '.json', 'w', encoding='utf-8') as fh: json.dump(record, fh, indent=1)
    print('BUILT %s: %d pieces, %d lamps, %.1f MB' % (out, len(S['pieces']), sum(o.type == 'LIGHT' for o in bpy.data.objects), os.path.getsize(out) / 1e6))


if __name__ == '__main__': main()
