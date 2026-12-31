# Model · the recipe

How a character is made, by hand in the user's Blender, from a generated model or from a file, and becomes a version of a library model: one background sub-agent, `modeler · <name> · <id>`, builds it, takes it through the checks and hands it in. Alma reads "Before you dispatch"; the Modeler reads the rest. The commands run from the studio folder, and the tools' own pages are in `tools/blender/README.md` there (Library models, The bench, Import, Rigging, Faces); this file says the order and the rules.

**What it makes today:** a character with a mouth, on two legs. A prop, or a character with no mouth, cannot be published yet: say so and stop. There is no sculpting and no painting: one built by hand has shapes and flat colours, and one that starts from another model keeps the colours it came with.

**Three starts**, in round 1's `start`:

| Start | What it is | Costs | Read |
|---|---|---|---|
| `build` | built by hand from shapes | nothing | A round |
| `generate` | a service makes the whole figure from words or a picture | each try is paid, €0.19 from words and €0.28 from a picture when this was written, and only after the user's press | A generated start |
| `refine` | from a file of the user's, or from another library model | nothing | A start from a file |

Say plainly what each is good for when they ask: by hand is clean and simple, passes the checks nearly every time and can be changed part by part; a generated one is richer to look at, comes out in a shape the checks refuse now and then, and cannot be taken apart later.

## Before you dispatch (Alma)

1. The model exists. The user made it in the app's Workshop, or you make it: `.venv/bin/python tools/blender/model.py new <id> --name "<name>" --type character --style <style> --asked "<the user's words>" --start build` (or `generate`, `refine`). A model that exists needs an open round. On a version that waits for review only the user opens one, with their notes in the Workshop: when `model.py next <id>` says it waits, tell them so, and never write `meta.json` yourself. A change to an approved model starts with `model.py next <id> --asked "<what changes>"`.
   **Which universe it is in** (a page or a show of the user's, with its own characters): when what you see of the Workshop begins with `Universe: … (<universe>)`, a model you make yourself goes into that one, right after `model.py new`: `.venv/bin/python tools/blender/universe.py set <universe> --in <id>`. **Into a second one only when the user says so.** One the user made in the Workshop is where it belongs already. With no universe there, leave this out.
2. **One user of the open Blender at a time.** It has one file open, and the user, every Modeler and you share it. Tell the user, before you dispatch, to leave Blender alone until you say the round is over, and to change nothing in the character's own file: a call cannot tell their work in it from the Modeler's, and saves over it. When it is over, tell them that this file is still open, and to use File > Open before they start work of their own; name the file they had open. Send one Modeler, and do no Blender work of your own until its report is in, in another thread either. Save your own work in Blender first: Blender does not mark changes made by code as unsaved, so the Modeler cannot see that they would be lost.
3. Describe the sub-agent `modeler · <name> · <id>`, the model's name and its library id (`modeler · Grumpy baker · grumpy-baker`): two models may share a name, and the app finds the job by the id. The brief gives: the idea in the user's words, the library id, the style, the height in metres, reference pictures if there are any (their paths in the model's `source/`), the start (`build`, `generate` or `refine`; for the last two the file it starts from, and whether anything is to be changed on it by hand), and this file's path to read first.
4. **The height.** Unless the user gives one, a blocky character is 0.9 m tall and a cute one 1.0 m (a style of the user's own: as blocky when its `rig.default` is `rigid_parts`, else as cute). A blocky one passes the gates from 0.7 to 1.2 m, a cute one from 0.7 to 1.3 m; the height counts a hat too. When the user wants a taller one, or the model from the Workshop is taller, say before you dispatch: "A character built by hand passes the checks up to 1.2 m (cute: 1.3 m). The checks are measured in metres, and a taller one goes past them. I can build it at 1.2 m with the same look; a grown-up then reads as one next to shorter characters and a set built to match." Then do what they choose. One smaller than 0.7 m walks under the floor: say so, and offer 0.7. A bench keeps its height, so a model made at another one is made anew; the user starts it again in the Workshop when they made it there. If they still want their height, put that in the brief, so that the Modeler does not stop at the guide's warning, and tell them it may end at a gate that no change mends.
5. When it stops because the user's file has unsaved changes, ask the user to save it or close it, then send the Modeler again. When it stops because another file was opened, or Blender does not answer, say so to the user, and send it again once Blender is free: it goes on from its files. When it reports a gate it could not pass, read its numbers and decide with the user; never tell it to go past one.
6. A start that is not `build` has its own part to do before you dispatch: "A generated start", "A start from a file" below. Neither needs the open Blender while nothing is changed by hand: then the user may go on working in it, and points 2 and 5 do not apply.

### A generated start (Alma)

Every try costs money, so the price comes first and only the user's press on it lets the job run.

1. Make the bench if it is not there (`model.py bench <id> --height <h>`; the app has made it for a model from the Workshop). Stay near the style's own height, 0.9 m for blocky and 1.0 m for cute. The range is narrower than for one built by hand: the generated characters that were measured pass from 0.8 to 1.1 m (blocky) and from 0.8 to 1.2 m (cute). Say so before they pay for one of another height.
2. Quote it. From words, one line that says who it is, what they wear and the colours; the tool puts the style's words around it:

   ```sh
   .venv/bin/python tools/blender/generate.py quote <bench> --cid C01 --prompt "a grumpy baker with a flat cap, a white shirt and dark trousers"
   ```

   For a **cute** one leave out an apron, a skirt, a robe, a long coat, a round belly and "a big head", also when the user said them, and tell them so: with those words the figure comes back as an egg or a ball, and the checks refuse it. What is left out can be put on by hand after.

   From a picture, when they gave one that shows the whole character from the front, the arms straight out to the sides, on a plain background. One with the arms down comes back with the arms down, and is refused: say so before they pay, and offer the words instead. The picture has to be in the bench:

   ```sh
   cp -n <model>/source/<picture> <bench>/cast/C01-<id>/model/source/
   .venv/bin/python tools/blender/generate.py quote <bench> --cid C01 --image cast/C01-<id>/model/source/<picture>
   ```

3. The price is on the model's page the moment the quote is made (`[Grumpy baker](/workshop/grumpy-baker)`). Say in one line what it is and that it waits there, and end your turn. **A yes in the thread is not the go**, and you never write an answer on the card: tell them the button is on the page. `--go` changes nothing here.
4. Their press reaches you with the command to run. Run it in the background, it takes a few minutes. Exit 5: it is still being made, run the same command again; it never pays twice. Exit 4: no key. Exit 6: the balance at fal.ai is used up. Exit 1: it failed; say what it said. Another try is another quote, never your own decision.
5. Then dispatch the Modeler with the file the run named.

### A start from a file (Alma)

The user's file is only ever read. What is worked on is a copy.

1. **Where is it from?** The Workshop's form asked them; their words are in the message and in the model's `start.json`, and `base` below writes them into the record. Leave them as they are: `base` refuses other words for that file. For a file named in the thread, ask, and give the words yourself: `--provenance '{"kind": "user", "from": "<their words>"}'`. Their own work needs no more than that. One from a website has a licence: open its page and read it, never guess it. Write it down as the asset it is, and give it to the command below as `--provenance`: `{"kind": "asset", "source": "sketchfab", "id": "<its id>", "url": "https://…", "title": "<title>", "author": "<author>", "licence": "CC-BY-4.0"}` (the sources and the licences there are: `tools/blender/README.md`, `provenance`). A licence with NC or ND in it is refused, because a film may earn money and rigging is a change: tell the user what it says and ask. Only their own words make `"licence_ok": "<date> · <their words>"`. A licence that is not on the list, or none to be found, is a no until they settle it.
2. Make the copy and its record:

   ```sh
   .venv/bin/python tools/blender/model.py base <id> --from "<the file>" [--provenance <json, or a file holding it>]
   ```

   From the Workshop the file is already in the model's `source/`: give that path. For one the user names in the thread, make the model and its bench first, then give the path they said. It takes one whole file (`.glb`, `.vrm`, `.fbx`, `.blend`), with its pictures packed in (in Blender: File > External Data > Pack Resources). It prints the copy's path and what the model is built on.
3. **From another library model** (`--from library:<other id>@v<n>`, a version that is handed in): it brings the file that version was made from, not the rigged version. Keep the other model's style, and make the bench at its height. When what it prints is a `-built-r<n>.blend`, the other one was built by hand and its parts are there: tell the Modeler to go by "A round" from step 2 with that file in place of its newest built file, and with `<source>/<id>-base.json` as the provenance.
4. It has to stand on two legs with its arms straight out to the sides. One with its arms down, or sitting, is refused at the import: ask for the same file saved in a T-pose. A `.vrm`, or a rigged character from Mixamo, usually is in one. Its own bones are dropped and it gets the kit's.
5. Dispatch the Modeler with the copy's path.

### When a generated or received character cannot pass (Alma)

No gate is eased for them, and most of what fails here cannot be mended by hand. Tell the user in one or two sentences which it is, and what you would do:

| The report says | What it means | What to offer |
|---|---|---|
| `not a T-pose`, `head_to_height … is outside` | the figure has the wrong shape | generated: one more try with other words (a new price); a file: the same one in a T-pose. After two generated tries that failed, offer to build it by hand, which is free |
| `open mesh` | it is made of loose sheets | the same |
| path B's `joint_stretch`, `joint_collapse`, `edge_stretch` at the hips | the legs are too short, or an apron or a skirt hangs between them | another try without the garment, or by hand. There is also path D, a bought rig for about €0.19 (its commands are in what `rig.py` prints; its quote shows on the model's page like any other): say that it did not rescue either of the two characters it was tried on |
| `penetration_outside_joint…`, `shoulder_ball`, a leg bent at rest, the walk under the floor | often the height, below 0.8 m or above 1.1 | a model at the style's own height, begun anew; the paid file need not be paid again: start that one from this file |
| `closed lids`, `the card is …`, no eyes found | the painted face stands out of the head, or is not where the tool looks; a tall one fails here first | a lower height, begun anew as above; else another try |

These numbers come from three generated characters (`tools/blender/README.md`, "Received"), so promise nobody that a try will pass. Of the three cute ones that were paid for in this style, two were refused for their shape.

## The rules (the Modeler)

- **Look before you open.** The first call of every stretch of work in Blender is "First look" below, also when you come back to Blender after the headless steps: the user may have used it meanwhile.
- **Every call checks whose file is open.** After "Open", each one starts with the same three lines, as below, also the ones you write yourself. When a call says `another file is open in Blender` or `unsaved work in Blender`, someone else is using it: send nothing more, open nothing, and report.
- **Never save the user's file.** Save only to the full paths below. Never `save_mainfile`: it saves whatever is open.
- **A new built file each time, never one written over.** `ls` the bench's `source/` first and take a name that is not there.
- **Every path is written out in full, as one piece of text**, inside the model's folder. The guard on Blender refuses a path put together in code, and a path outside.
- **Nothing is rendered from the open Blender.** Look with `look`, always with `shading` set to `material` or `solid`: left out, it renders, and the guard refuses it. The turntable and the sheets come from the headless tools.
- **A gate that fails is fixed in the built file, never waived.** No limit is changed, no record is edited by hand, no flag is used to get past it. After three tries on the same gate, stop and report its numbers.
- **You report to Alma and never ask the user.** You write only in the model's folder, and never run git.

## A round

This is the whole of a round by hand. One that starts from a generated model or a file goes by "From a received body" instead, and comes here for the parts it names.

Names: `<id>` the model's id, `<n>` the round. Run these first, and keep the folders they print:

```sh
.venv/bin/python tools/blender/model.py next <id>                        # the open version's folder, v<n>
.venv/bin/python tools/blender/model.py bench <id> --height <h>          # the bench, the model's working film: <bench>
.venv/bin/python tools/blender/build_guide.py <bench>/blender/style.json --height <h> --kind character
.venv/bin/python tools/blender/build_guide.py <bench>/blender/style.json --height <h> --kind character --json
```

The bench keeps the style as it was when the model was begun, so the guide is always read from there. A bench that is there already keeps its height too: `<h>` is then the one in `<bench>/previz/film.json`.

The guide gives the joints, a part to start from for each bone with the thinnest and the thickest it may be, the eyes and the mouth's place, in metres. Built as it is, at a height from 0.7 to 1.2 m (blocky) or 1.3 m (cute), it passes every gate, so change it step by step: a good character starts from its parts and gets its shape from how you change them and what you add. When it prints `WARN … is outside`, stop and report the height, unless the brief says that the user chose it.

`<source>` below is `<bench>/cast/C01-<id>/model/source`, written out in full in every call. `ls` it now. When there is a built file of this round (`-built-r<n>`) and the round has nothing published, an earlier Modeler was stopped here: take its newest built file over (step 2) and go on from there. Its headless steps are done again from the import; that makes the next `v<k>`.

### 1. First look

```python
# first look
import bpy
print('unsaved' if bpy.data.is_dirty else 'saved', repr(bpy.data.filepath), [o.name for o in bpy.data.objects][:20])
```

- `unsaved`: stop. Send nothing more to Blender, and report the file's name. (Only your own work file may be unsaved: its parts are in the newest built file.)
- `saved` and a path: go on. Note the path for your report, so the user can open it again.
- `saved` and no path (`''`): go on when it holds nothing, or only Blender's own `Camera`, `Cube` and `Light`. Anything else was made and never saved: stop, as above.

### 2. Open

When there is no built file yet (`ls <source>`), open the empty work file the bench made:

```python
# open the work file
import bpy
if bpy.data.is_dirty and bpy.data.filepath != '<source>/<id>-work.blend':
    raise RuntimeError('unsaved work in Blender: stop')
if not bpy.data.filepath and not {o.name for o in bpy.data.objects} <= {'Camera', 'Cube', 'Light'}:
    raise RuntimeError('work that was never saved in Blender: stop')
bpy.ops.wm.open_mainfile(filepath='<source>/<id>-work.blend', load_ui=False, use_scripts=False)
```

When there is one (a later round, a gate that failed, a round that was interrupted), open the newest `-built-r<k>` instead. It holds the parts as they were last saved. Then take them over into the work file, so the built file stays as it is:

```python
# open the newest built file
import bpy
if bpy.data.is_dirty and bpy.data.filepath != '<source>/<id>-work.blend':
    raise RuntimeError('unsaved work in Blender: stop')
if not bpy.data.filepath and not {o.name for o in bpy.data.objects} <= {'Camera', 'Cube', 'Light'}:
    raise RuntimeError('work that was never saved in Blender: stop')
bpy.ops.wm.open_mainfile(filepath='<source>/<id>-built-r<k>.blend', load_ui=False, use_scripts=False)
```

```python
# take the parts over
import bpy
if bpy.data.filepath != '<source>/<id>-built-r<k>.blend':
    raise RuntimeError('another file is open in Blender: stop')
bpy.ops.wm.save_as_mainfile(filepath='<source>/<id>-work.blend')
```

### 3. Build

Paste the guide's `--json` line as `GUIDE`. Change the colours and who wears them to the character's.

```python
# build the guide's parts
import bpy
import bmesh
from math import radians
from mathutils import Matrix
if bpy.data.filepath != '<source>/<id>-work.blend':
    raise RuntimeError('another file is open in Blender: stop')

GUIDE = <guide>
COLOURS = {'Skin': (0.80, 0.50, 0.36), 'Shirt': (0.75, 0.16, 0.12), 'Trousers': (0.10, 0.16, 0.36), 'Shoes': (0.12, 0.07, 0.05), 'Eyes': (0.03, 0.02, 0.02)}
WEARS = {'head': 'Skin', 'neck': 'Skin', 'hand': 'Skin', 'spine': 'Shirt', 'uarm': 'Shirt', 'farm': 'Shirt',
         'hips': 'Trousers', 'thigh': 'Trousers', 'shin': 'Trousers', 'foot': 'Shoes'}

def colour(name):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    bsdf.inputs['Base Color'].default_value = (*COLOURS[name], 1.0)
    bsdf.inputs['Roughness'].default_value = 1.0
    mat.diffuse_color = (*COLOURS[name], 1.0)
    return mat

def part(name, shape, centre, size, paint, axis='z', fuse=True, turn=0.0):
    if name in bpy.data.objects:
        bpy.data.objects.remove(bpy.data.objects[name])
    half, long, bm = [s / 2 for s in size], 'xyz'.index(axis), bmesh.new()
    if shape == 'box':
        bmesh.ops.create_cube(bm, size=2.0)
    else:
        bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=1.0)
    cap = min(half) if shape == 'capsule' else half[long]
    for v in bm.verts:
        end = 0 if abs(v.co[long]) < 1e-5 else (1 if v.co[long] > 0 else -1)
        v.co = [c * h for c, h in zip(v.co, half)]
        v.co[long] = v.co[long] / half[long] * cap + end * (half[long] - cap)
    bmesh.ops.transform(bm, matrix=Matrix.Translation(centre) @ Matrix.Rotation(radians(turn), 4, 'Z'), verts=bm.verts)
    for f in bm.faces:
        f.smooth = shape != 'box'
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.data.materials.append(colour(paint))
    obj['fuse'] = fuse
    return obj

for bone, p in GUIDE['parts'].items():
    part(bone, p['shape'], p['centre'], p['size'], WEARS[bone.split('.')[0]], p['axis'])
eyes = GUIDE['eyes']
for side, centre, way in zip('LR', eyes['centres'], (1, -1)):
    part('eye.' + side, 'box' if GUIDE['path'] == 'A' else 'ellipsoid', centre, eyes['size'], 'Eyes', fuse=False, turn=way * eyes['turn'])
print(len(bpy.data.objects), 'parts')
```

Each call starts afresh: a call that adds a part carries the check, `COLOURS`, `colour` and `part` again. A part with a name already there replaces it, so a change is the same call with a new size. Blender's own shapes and modifiers work too, their arguments written as plain numbers, each modifier applied:

```python
# add a detail with a modifier
import bpy
from mathutils import Matrix
if bpy.data.filepath != '<source>/<id>-work.blend':
    raise RuntimeError('another file is open in Blender: stop')
GUIDE = <guide>
tall, chest = GUIDE['height'], GUIDE['parts']['spine']
bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.015, depth=0.055, rotation=(1.5708, 0.0, 0.0))
badge = bpy.context.active_object
badge.name = 'badge'
badge.data.transform(Matrix.Scale(tall, 4))
badge.location = (0.0, chest['centre'][1] - chest['size'][1] / 2 + 0.021 * tall, chest['centre'][2])
badge.data.materials.append(bpy.data.materials['Shoes'])
badge['fuse'] = False
bevel = badge.modifiers.new('Bevel', 'BEVEL')
bevel.width, bevel.segments = 0.003 * tall, 2
bpy.ops.object.modifier_apply(modifier='Bevel')
```

**What makes it look right.** The gates measure how it moves, not how it looks; the user judges the look first.

- **Chunky.** The guide's sizes are the style's: a big head, thick arms and legs, large hands and feet. Go thicker before thinner, and never build a thin limb because it passes.
- **A costume you can read from across the room.** Three to five plain colours far apart from each other, and clothes as pieces of their own that stand out of the body by a few centimetres: a cap that overhangs, an apron, cuffs, boots, a belt.
- **The face:** brows, a nose, hair and ears do more than any detail on the body.
- **Two examples to copy from**, each the guide's parts and one more call: `tools/blender/fixtures/hand-built/baker-blocky.py` and `baker-cute.py`. Their first lines say what to look at.

**What keeps the gates passing:**

- **T-pose, facing -Y, its feet on z 0.** The arms stay straight out along x.
- **Each part between its `thin` and its `thick`.** Those passed at the default height with that one part changed; change several, or build taller, and the gates decide. A foot keeps its underside on the floor. For shorter or longer legs, ask the guide again with `--legs <times>`: the hips, the body and the knees move with them, and the skeleton fits itself to the mesh.
- **The height counts everything.** A hat is part of it: the import scales the whole figure, hat included, to the height, and measures the head from its base to the very top, within a quarter of the style's share. Keep a cap low, and lower the top of the head under it.
- **A round belly grows forward (-Y)**, not past the hips' sides: between the waist and the shoulders, what is out there is cut off with the arm (`shoulder_ball`). Hips past their `thick` pass every gate and look wrong all the same: they move the shoulder joint out along the arm.
- **Clothes sit on one part each.** On boxes, an apron is a bib on the chest and a front on the hips. Nothing hangs between or in front of the legs below the hips, no skirt or long coat: the gap between the legs is how the import finds the hips.
- **The neck stays the narrowest place** between the head and the body: that is where the import finds the head's base.
- **The eyes are yours, the mouth is not.** `face.py` finds the eyes by their colour: two dark shapes level with each other, lying on the face. Move them with the head when you change it, clear of the brows. Leave the mouth zone bare skin; `face.py` puts the mouth there.
- **Nothing else dark in the middle of the face below the eyes:** `face.py` takes it for a painted mouth. A nose is skin-coloured; a moustache is two halves with a gap between them, above the mouth zone.
- **Every material is a Principled BSDF with a plain Base Color**, as `colour()` makes it. That colour is what `face.py` reads; any other shader is read as grey. The style adds its own shading later.
- **A piece of its own gets `fuse=False`** (a hat, a belt, a button), well inside one part's place, all of a hat on the head. It then moves whole with that part.
- **On a rounded character, sink the small pieces deep.** A button is a long peg: a few millimetres out, three centimetres in. And hide no skin inside the head between the face and its middle: hair is lumps on the back. Else the rig finds no way from the piece to its bone and falls back to rougher weights (`RIG weights` says `"route": "heat"` when all is well, `proxy` when not).

Look after each step: `look` with `mode: "angles"`, `views: ["front", "right", "three_quarter"]`, `shading: "material"`.

### 4. Save, then fuse

The built file holds the parts, so a later round can change one of them. The call refuses a name that is taken, and parts that were fused already.

```python
# save the parts
import bpy
if bpy.data.filepath != '<source>/<id>-work.blend':
    raise RuntimeError('another file is open in Blender: stop')
if bpy.context.scene.get('fused'):
    raise RuntimeError('the parts are fused: put them back first')
try:
    bpy.data.images.remove(bpy.data.images.load('<source>/<id>-built-r<n>.blend'))
except RuntimeError:
    bpy.ops.wm.save_as_mainfile(filepath='<source>/<id>-work.blend')
    bpy.ops.wm.save_as_mainfile(filepath='<source>/<id>-built-r<n>.blend', copy=True)
else:
    raise RuntimeError('-built-r<n> is there already: take the next name')
```

(Code in Blender may not look into folders. Reading the file as a picture says whether it is there, and nothing is written.)

Then the parts are made one body, in the file the import takes. Send the one for the guide's path. Boxes (path A), joined clean:

```python
# fuse the boxes
import bpy
if bpy.data.filepath != '<source>/<id>-work.blend':
    raise RuntimeError('another file is open in Blender: stop')
if bpy.context.scene.get('fused'):
    raise RuntimeError('the parts are fused already: send "back to the parts" first')
bpy.context.scene['fused'] = True
parts = [o for o in bpy.data.objects if o.get('fuse')]
body = parts[0]
bpy.context.view_layer.objects.active = body
for o in parts[1:]:
    union = body.modifiers.new('Union', 'BOOLEAN')
    union.operation, union.solver, union.material_mode, union.object = 'UNION', 'EXACT', 'TRANSFER', o
    bpy.ops.object.modifier_apply(modifier='Union')
    bpy.data.objects.remove(o)
body.name = 'body'
bpy.ops.wm.save_as_mainfile(filepath='<source>/<id>-fused-r<n>.blend', copy=True)
```

Rounded parts (path B), one smooth skin for each colour. `VOXEL` is the guide's `voxel`; the colours of the arms, legs and feet get it, so they bend well and stay apart, and the rest a coarser one, so the whole stays under the style's triangles:

```python
# fuse the rounded parts
import bpy
if bpy.data.filepath != '<source>/<id>-work.blend':
    raise RuntimeError('another file is open in Blender: stop')
if bpy.context.scene.get('fused'):
    raise RuntimeError('the parts are fused already: send "back to the parts" first')
bpy.context.scene['fused'] = True
VOXEL = <voxel>
bends = {o.active_material.name for o in bpy.data.objects if o.get('fuse') and o.name.split('.')[0] in ('uarm', 'farm', 'thigh', 'shin', 'foot')}
for paint in sorted({o.active_material.name for o in bpy.data.objects if o.get('fuse')}):
    same = [o for o in bpy.data.objects if o.get('fuse') and o.active_material.name == paint]
    bpy.ops.object.select_all(action='DESELECT')
    for o in same:
        o.select_set(True)
    skin = same[0]
    bpy.context.view_layer.objects.active = skin
    bpy.ops.object.join()
    skin.name = paint
    fuse = skin.modifiers.new('Fuse', 'REMESH')
    fuse.mode, fuse.voxel_size, fuse.use_smooth_shade = 'VOXEL', VOXEL if paint in bends else 1.5 * VOXEL, True
    bpy.ops.object.modifier_apply(modifier='Fuse')
    soft = skin.modifiers.new('Soft', 'SMOOTH')
    soft.factor, soft.iterations = 0.5, 6
    bpy.ops.object.modifier_apply(modifier='Soft')
bpy.ops.wm.save_as_mainfile(filepath='<source>/<id>-fused-r<n>.blend', copy=True)
```

Last, put the parts back, so nothing fused is left open. Send this too when a fuse stopped with an error halfway, before you change anything: some parts are joined by then and some are not.

```python
# back to the parts
import bpy
if bpy.data.filepath != '<source>/<id>-work.blend':
    raise RuntimeError('another file is open in Blender: stop')
bpy.ops.wm.open_mainfile(filepath='<source>/<id>-work.blend', load_ui=False, use_scripts=False)
```

**When a call does not come back.** The server stops waiting after three minutes, while Blender carries on. Never send a save or a fuse again blindly: wait two minutes, send "First look", and `ls <source>` to see what was written. The file is there: go on. It is not, and the parts are listed: send the call again. When "First look" gets no answer either, three times over ten minutes, stop with the verdict `stopped (Blender does not answer)`: the files are safe, and the next Modeler goes on from the newest built one.

### From a received body

For `generate` and `refine`: the brief names the file, `<file>`, in the bench's `source/`. Run the first two commands of "A round" and look for what is there already, as it says: files of this round with nothing published mean that you go on from the newest one. The guide's numbers are not this body's; its own are in the import's `check/import.json` (`landmarks`, `box`, in metres).

**1. The import.** A generated file has its receipt beside it and needs no provenance; any other gets the one `model.py base` wrote:

```sh
blender() { .venv/bin/python tools/previz/blender_run.py "$@"; }
blender tools/blender/import_model.py -- --film <bench> --cid C01 --source <file>                                                 # generated
blender tools/blender/import_model.py -- --film <bench> --cid C01 --source <file> --provenance <source>/<id>-base.json             # a file, a library model
```

Look at `turntable.png` before anything else: does it stand on its feet, face you in the first picture, with its arms out, and is it the character that was asked for? When it only faces another way, or lies down, import again with `--turn <degrees>` or `--up y`. When the shape is wrong, stop here and say so: nothing after this mends it. Stop as well when the import warns that `texture image(s) could not be found`: an `.fbx` or a `.blend` can keep its pictures in other files, and without them the character has lost its colours and its face. Ask, through Alma, for the file with its textures packed in, or as a `.glb`.

**2. Nothing to change by hand?** Go on with the rig ("5. The checks, headless", after its import) and to the end.

**3. Something to change.** Now the open Blender is used, with every rule above. What can be done on a body like this: add pieces (a cap, a belt, a bag, hair), take a loose piece away, change a plain colour, widen or lower a part a little by moving its points. What cannot: repaint what is painted on it, change its pose, open its clothes. Say in your notes what you left. Send "First look" and "open the work file" (step 2; when this start has a `-built-r<k>.blend` already, open that and take it over instead). Then bring in the body of an import that is **not rigged**; when the version has its rig, import `<file>` again first. `<version>` is that import's folder and `<v>` its number:

```python
# bring the body in
import bpy
if bpy.data.filepath != '<source>/<id>-work.blend':
    raise RuntimeError('another file is open in Blender: stop')
if 'body' in bpy.data.objects:
    raise RuntimeError('the body is in already')
bpy.ops.wm.append(directory='<version>/C01-model-v<v>.blend/Object/', filename='C01-model')
body = bpy.data.objects['C01-model']
body.name = 'body'
body['fuse'] = False
print('the body,', len(body.data.vertices), 'points,', [round(x, 3) for x in body.dimensions])
```

**Add little.** A generated cute body passes near the limits as it is: a belt around its hips was enough to fail the kneel (`joint_collapse`), a dark hat to fail the mouth. A blocky one bears more.

Add a piece with `part` (step 3's call, without its last loop), always `fuse=False`, sunk well into the body, all of it on one part; read where it goes off the body's own points, as `tools/blender/fixtures/hand-built/cap-on-a-body.py` does. Look, then "save the parts" (step 4). Nothing is fused. The import takes the built file itself, which stands and faces as it should already, with the same provenance as a file: `<source>/<id>-base.json`. A **generated** body changed by hand is no longer what the service sent, so make that record first, `model.py base <id> --from <source>/<file>`:

```sh
blender tools/blender/import_model.py -- --film <bench> --cid C01 --source <id>-built-r<n>.blend --up z --turn 0 --provenance <source>/<id>-base.json
```

**4. The rest is the same:** the rig on the style's path, the face, the extents, the figure check, publish, the review sheet, the notes and the hand-in (steps 5 and 6). **Here `face.py` can end with `ok` and still be wrong**, and no gate sees it: it covers the mouth that is painted on the body with its own, and lays lids over the painted eyes, so it has to find them. Its last line must say `blink texture`, and in `face-front.png` the green frame must lie over the whole painted mouth and the blue ones over the eyes. When it says `no painted mouth found` or `no painted eyes found`, or a frame is off, read the places off that picture and run it again with `--again --mouth X,Z --mouth-w W --eyes XL,ZL,XR,ZR`. The usual cause is a piece you added on the head, a hat above all: it changes what the tool takes for skin, and it then takes the brows for the eyes, or the chin for the mouth. Raise it clear of the brows, give the places by hand, and try a light colour in place of a dark one. When the mouth still fails, take the piece off again and say so in your notes. In the notes, **Asked** also says what it started from.

**When a gate fails** you may try, at most three times on the same one: a face measured by hand, a piece you added made smaller, a small change to the body. A shape that is wrong, a leg too short, a skirt between the legs, a garment welded to an arm: stop and report the gate, its number and its limit. Alma and the user decide what is paid for next; you never quote, and never run a paid job.

### 5. The checks, headless

Write the provenance once, as a file, `<source>/<id>-built.json`: `{"kind": "built", "by": "modeler", "base": null}`. Then, one after the other, reading the last lines of each:

```sh
blender() { .venv/bin/python tools/previz/blender_run.py "$@"; }      # this line and the next again in every new shell
V=<bench>/cast/C01-<id>/model/v<k>
blender tools/blender/import_model.py -- --film <bench> --cid C01 --source <id>-fused-r<n>.blend --provenance <source>/<id>-built.json   # IMPORT C01 v<k> ok
```

`<k>` is the version the import made. Look at `$V/turntable.png`: it stands, faces you in the first picture, and is the character you built. Then the rig, on the style's path. Boxes:

```sh
blender tools/blender/rig.py -- --film <bench> --cid C01 --version <k>                     # RIG C01 v<k> ok
```

Rounded parts take three runs; the first two make the grey control the weights are tested against:

```sh
blender tools/blender/rig.py -- --film <bench> --cid C01 --version <k>                     # writes $V/path-b/proportions.json
blender tools/blender/figure_check.py -- --film <bench> --proportions $V/path-b/proportions.json --height <h> --name b-C01-v<k>
blender tools/blender/rig.py -- --film <bench> --cid C01 --version <k> --bends <bench>/previz/FIGCHK-b-C01-v<k>/figure-check.json   # RIG C01 v<k> ok
```

And for both:

```sh
blender tools/blender/face.py -- --film <bench> --cid C01 --version <k>                    # FACE C01 v<k> ok texture; blink texture
blender tools/blender/rig.py -- --film <bench> --cid C01 --version <k> --extents
blender tools/blender/figure_check.py -- --film <bench> --model C01@<k>                    # FIGURE CHECK PASS
```

`face.py` says two things to leave alone here: that it found no painted mouth (you left it bare), and that the grey control is stale and should be made again (nothing after it uses the control). Look at `$V/check/face-front.png`, `mouth-sheet.png` and `rig-sheet.png` all the same. A `WARN` is read and put in your notes; it is not a failure.

### 6. Publish and hand in

```sh
.venv/bin/python tools/blender/model.py publish <id> --bench-version <k>
```

Make the review sheet, two to three minutes; it ends `REVIEW <id> v<n> ok`. Hand-in refuses without it. Read every `REVIEW gate` line, and put it in your notes.

```sh
blender tools/blender/review_sheet.py -- <id> --beauty draft
```

If `model.json` or the `.blend` changes after that, make it again. Use `--no-sheet "<why>"` only when Alma says so. Look at `review/turntable.mp4` and the pictures beside it, in the version's folder: it is what the user judges, and after the hand-in it cannot be made again.

Write `notes-v<n>.md` in the version's folder: **Asked** (the brief, or each note in the user's words with what you did about it), **Changed**, **Open** (what you would still change), and **Gates** (each step's last line, the numbers near a limit, every `WARN`, and the gates that failed on the way with what fixed them). Then lock it:

```sh
.venv/bin/python tools/blender/model.py hand-in <id>
.venv/bin/python tools/blender/model.py check <id>
```

## When a gate fails

Read the measure that failed and its number, then go again from "First look": open the newest built file, take the parts over and change them. The next files are `<id>-built-r<n>b.blend` and `-fused-r<n>b.blend`, then `c`, and the import makes the next `v<k>`. One change at a time, so you know what fixed it.

| It says | Look at |
|---|---|
| `not a T-pose` | the arms straight out along x, both the same height |
| `head_to_height … is outside` | a hat or hair that is too tall, a thick or missing neck |
| `head_flaps`, `head_rigid` | an arm so thick, or so high, that it reaches the neck; a chest or a belly far wider than the shoulders |
| `leg … bent … degrees at rest` | a foot too high or too far forward, legs too short |
| `shoulder_ball` | the chest, the belly or something on them is as wide as the shoulders, so its sides are cut off with the arms and swing with them. The line says how far from the middle it may reach, and between which heights. Make it narrower there; let a belly grow forward |
| `rig.penetration_outside_joint` at an arm | the chest or the arm too thick, or something past the chest's sides |
| `rig.penetration_outside_joint` at a thigh | the hips thinner than their `thin` |
| `joint_collapse` at an elbow or a knee (path B) | `RIG weights`: on `proxy`, a detail or an eye that is not sunk in; else thicker arms or legs, or a voxel a tenth coarser |
| `edge_stretch`, `joint_stretch` (path B) | a sharp step or a thin fold near that joint |
| `the closed lids are … from the face` | the eyes too thick, or not lying on the face |
| `the card is … from the face`, `cells of the painted mouth show` | something dark in the middle of the face (above), or a feature in the mouth zone |
| `the card covers the lowest … of the eyes` | the eyes too low, or a mouth painted right under them: move the eyes up, or the painted mouth down |
| no eyes found | their colour too near the skin's, or not level |

After the third try on the same gate, stop: leave the files, hand nothing in, and report the gate, its number and its limit at each try, and what you changed.

## A later round

**A note about the mouth's size or shapes alone** ("a bigger mouth", "the new mouth") needs no Blender window: `tools/blender/README.md`, Faces, "A newer mouth for a character", then step 6. Any other round keeps the style the bench was made with, its mouth too, unless `style.py copy --film <bench> --replace` brings the style up to date first.

**On a model that started from a generated one or a file** it goes by "From a received body": `model.py base <id> --from library:<id>@v<the last version>` makes the provenance (it hands on what the first version started from), then the newest `<id>-built-r<k>.blend` is opened and taken over, or, when nothing was ever changed by hand, the file is imported again and its body brought in. Notes that need another figure altogether are a new try: stop and say so.

The user's notes open it, and `model.py next <id>` gives the new version's folder. Open the newest `<id>-built-r<k>.blend` and take the parts over (step 2), change only what the notes ask for, and save as the new round's `-built-r<n>.blend`. A note about a part is that part again with a new size; what the notes do not name stays as it was. The versions before are locked: nothing in them is touched. `notes-v<n>.md` answers each note under its own words. For a round on the same model the provenance stays `"base": null`.

## What Blender takes from you

Every piece of code is read by a guard before it runs, and the log keeps what was refused and why. What this recipe sends is allowed. Beyond it: import only `bpy`, `bmesh`, `mathutils`, `math` and `random`; write each `bpy.ops` call in full where it is used, its arguments by name as plain numbers, text and lists (a computed place goes on the object afterwards, or through `bmesh`); no name that starts with `_`. A refusal says the line and the rule: write it another way, once, and put the refusal in your notes. The whole list is in `tools/blender/README.md`, "Blender MCP". Never use Blender's own generators (`generate_3d` and the like): a paid model goes through fal, on a quote card.

## The report

The four headings of the dispatch recipe, about a dozen lines:

- **Verdict:** `done`, `stopped (unsaved work in Blender)`, `stopped (another file was opened)`, `stopped (Blender does not answer)`, `stopped (the shape)` or `stopped (a gate)`, and one sentence why.
- **Frames:** the version's `review/`: the turntable, the mouth sheet and the rig sheet.
- **Faults:** the gates' last lines, the numbers close to a limit, what failed on the way, any refusal by the guard.
- **Files:** the version's folder, the built and fused files, `notes-v<n>.md`, and the file that was open in Blender when you came, so the user can open it again.
