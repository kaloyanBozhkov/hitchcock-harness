"""An armature fixture (#13, story 13c #86), fixtures/<family>-armature.json, from a path C version's check/import.json
(import_model.py --keep-rig's rig block): each bone's parent, its rest head in metres in the kit's frame, the deform
bones (when not all of them are), and for a .vrm its humanoid table (bonemap.vrm_names) and its node constraints
(bonemap.vrm_constraints). No mesh: the model file stays in its scratch film. Plain Python:
    python3 tools/blender/fixtures/armature_fixture.py <v<N>/check/import.json> <out.json> --about "<where it came from>"
        [--vrm <the .vrm>]
Read by tools/blender/test_bonemap.py."""
import argparse, json, os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bonemap


def fixture(rig, about, vrm=None):
    """The fixture's document from import.json's rig block (its bones: {name: {parent, head, tail, deform}})"""
    b = rig['bones']
    doc = {'_about': [about], 'bones': {n: v['parent'] for n, v in b.items()},
           'heads': {n: [round(x, 5) for x in v['head']] for n, v in b.items()}}
    if not all(v['deform'] for v in b.values()):
        doc['deform'] = sorted(n for n, v in b.items() if v['deform'])
    if vrm:
        doc['humanoid'], doc['constraints'] = bonemap.vrm_names(vrm), bonemap.vrm_constraints(vrm)
    return doc


def main():
    ap = argparse.ArgumentParser(prog='armature_fixture.py', description=__doc__.split('\n')[0])
    ap.add_argument('imported', help='a path C version\'s check/import.json')
    ap.add_argument('out', help='the fixture to write')
    ap.add_argument('--about', required=True, help='where the armature came from (its file, its licence, the import)')
    ap.add_argument('--vrm', help='the .vrm it was imported from: its humanoid table and node constraints')
    A = ap.parse_args()
    with open(A.imported, encoding='utf-8') as fh:
        rig = json.load(fh).get('rig')
    if not rig:
        sys.exit(f'ARMATURE refused: {A.imported} has no rig block (import it with --keep-rig)')
    doc = fixture(rig, A.about + '. No mesh. Written by tools/blender/fixtures/armature_fixture.py, read by '
                  'tools/blender/test_bonemap.py', A.vrm)
    with open(A.out, 'w', encoding='utf-8') as fh:
        json.dump(doc, fh, indent=1, ensure_ascii=False)
        fh.write('\n')
    print(f'ARMATURE {A.out}: {len(doc["bones"])} bones, {len(doc.get("deform", doc["bones"]))} deform'
          + (f', {len(doc["constraints"])} node constraints' if A.vrm else ''))


if __name__ == '__main__':
    main()
