# Previz kit (`kit/`)

A grey Blender previz for any film: rooms built from each location's plan, plain grey mannequins at the cast's heights, props,
the lighting, and cameras by shot. One scene script per generation writes the previz take, the storyboard panels and their
board, and the generation's shots file for the pre-submit check.

## Rules
- Blender is `/Applications/Blender.app`, or the program named in `BLENDER_BIN`.
- Run Blender **only** through the slot wrapper (at most three renders at once on this Mac, shared with other agents, two when memory is
  short; the limit is `SLOTS` in `blender_run.py`, and nothing raises it past three), from the studio folder:
  `.venv/bin/python tools/previz/blender_run.py <script>.py -- --film $FILM [flags]`. The kit refuses a headless run that
  did not come through it. Waiting runs are served first come, first served (a numbered ticket each). Runs that render
  nothing (`--project`, `--shots-file`, `--build`, `--facts`, `build_location.py`) never wait behind renders: they have their own fast
  lane (`FAST_SLOTS`, 3). A Blender film's beauty renders (`--beauty`) have a lane of their own too (`BEAUTY_SLOTS`, 2, and
  their own memory need; the rules are in `blender_run.py`'s docstring). Every run ends with
  `blender_run: <lane> slot N, waited W s, ran R s, exit E`.
  Three is the ceiling, not a promise: a render also waits while the Mac has no room for one more
  (the first ones always start; a further one needs normal memory pressure and about 3 GB free, `MEM_NEED_GB`). A waiting
  run says `waiting for memory...`; that is the wrapper doing its job, not a hang. Each render prints the memory free at
  its start and its peak, and every run is logged in `scratch.nosync/previz-blender/blender-runs.log` in the studio folder.
- A scene in a location that has a people file starts with `R = location('<LID>')`, not `room(...)`, and builds no one
  the file already holds (below). Write new scene scripts with `setup(..., reuse=True)`.
- Use `--res 540 --samples 16` for everything until told otherwise.
- Panels render through **each shot's own camera** with the timeline markers removed (bound markers override the scene camera
  at render time). `run()` does this; never render a panel through another camera.
- Compare every panel with the film frame at the same moment (`--check`, or the take's frames) before showing it.
- Before the critic: `precheck.py` (below), free and in seconds; fix every WARN or say in the scene file why the shot wants it.
- Look at every render yourself before you hand it on.

## Units and conventions
- Metres, seconds, degrees. +Z up. **Compass** angles: 0 = east (+X), 90 = north (+Y), 180 = west, 270 = south.
- **Frames vs seconds:** the low-level keyers `k`, `pose_bone`, `tgt`, `place` take FRAMES (write `F(t)`); every other helper takes SECONDS.
- A figure's **local body coords** (for `tgt`): rest pose facing -Y, its left = +X, feet on z 0, 1.70 m body units (a taller
  figure is the same rig scaled, so local numbers stay the same). The hand target is where the **fingertips** go; the foot
  target is the **ankle** (z 0.09 standing). Poles: `elbow.L/R` (default behind, `(±0.45, 0.35, 1.05)`), `knee.L/R` (in front).
- Root rotation: `rot z = facing + 90`. Spine/neck/head bones: `rx +` bends forward / nods down, `ry +` turns to the figure's left.
- Key the root first (`stand`/`walk`/`sit`/`place`), then `look_at`/`reach` (they read the pose at t). A key holds until the
  next key on the same channel. Blender 5.2 in the background ignores the "new key" interpolation setting: use `k(..., interp=)`
  or `set_interp(obj, 'CONSTANT', t0=, t1=)` on the keys.

## The film config: `<film>/previz/film.json`
```json
{"title": "Kitchen Test", "prefix": "KT", "ratio": "16:9", "fps": 24, "res": 540,
 "cast": {"ANNA": {"height": 1.68}, "BEN": {"height": 1.84}},
 "locations": {"L01": {"name": "the kitchen", "room": {"floor": [0, 0, 4, 3], "height": 2.6}},
               "L02": {"name": "the hall", "room": "previz/rooms/L02-hall.json"}}}
```
- `ratio` is `9:16` or `16:9`; `res` the short side of the draft frame (540 -> 540x960 or 960x540). Every key is optional:
  without film.json the ratio comes from `brief.md` ("Aspect ratio 9:16"), the title from its first heading, the prefix from the
  folder name's initials, fps 24, res 540.
- The ratio sets the frame, the lens maths, the storyboard page layout (`storyboard.py`) and the assembly (`assemble_film.py`).
- **Cast:** one entry per character, keyed by the tag the prompts use (`ANNA`, `GUARD`); `height` in metres. Every figure is
  the same neutral grey mannequin scaled to that height (no costume, hair or colour: the looks come from the reference images).
- **Locations:** a room plan inline, or a path (relative to the film folder) to a plan json.

## Describing a room from its plan and views
1. On the location's plan drawing, pick the origin (a corner or the room's centre, on the floor) and keep +X east, +Y north as
   drawn. Read the floor outline in metres: a rectangle is two corners `[x0, y0, x1, y1]`; an L (any right-angled outline) is its
   corners `[[x, y], ...]` in order.
2. From the views: the ceiling height (a person in a view is about 1.7 m) and the wall thickness. Walls stand outside the outline.
3. Openings: the wall they are in (`N` = the wall along the north edge), their centre along it in world coordinates (x on N/S
   walls, y on E/W walls), width, height, sill. A door gets `"door": {"hinge": "W"}` (the jamb it hangs on).
4. Levels: raised floors (`platforms`) and flights (`steps`: each step `going` further along `up`, `inset` narrower each side).
5. Large furniture only, as boxes, cylinders, tables, chairs and cables, placed from the plan with heights from the views. Leave
   small dressing and designed detail out: the boards stay grey and simple (detail on a board gets copied into the video).
6. The location's own light sources (windows, lamps, candles, screens) go in `lights`, placed where the views show them: the
   boards carry the lighting.
7. Check it: `--plate <shot> <t>` through a camera matching one of the location's views, side by side with the view.

```json
{"floor": [0, 0, 4, 3], "height": 2.6, "wall": 0.15, "ceiling": 0.2,
 "exposure": 0.0, "world": [0.01, 0.01, 0.01], "haze": 0.0, "rough": {"floor": 0.3},
 "openings": [{"name": "door", "wall": "S", "at": 0.8, "w": 0.9, "h": 2.05, "door": {"hinge": "W"}},
              {"name": "window", "wall": "E", "at": 1.5, "w": 1.2, "h": 1.1, "sill": 0.95}],
 "platforms": [{"name": "dais", "rect": [3.0, 2.0, 4.0, 3.0], "top": 0.3}],
 "steps": [{"name": "stairs", "rect": [2.8, 0, 4.0, 0.9], "n": 3, "rise": 0.18, "going": 0.3, "up": "E"}],
 "furniture": [{"name": "table", "kind": "table", "at": [2.4, 1.6], "size": [1.2, 0.8, 0.75], "rot": 0},
               {"name": "chair", "kind": "chair", "at": [2.4, 2.25], "size": [0.45, 0.45, 0.46], "facing": 270, "back": 0.95},
               {"name": "fridge", "kind": "box", "at": [0.4, 2.6], "size": [0.6, 0.65, 1.8]},
               {"name": "pillar", "kind": "cyl", "at": [[1.2, 1.2], [1.2, 2.2]], "size": [0.12, 2.6]},
               {"name": "lamp-shade", "kind": "cyl", "at": [2, 1.5, 2.2], "size": [0.2, 0.2], "glow": 3, "rgb": [1, 0.8, 0.6]},
               {"name": "hose", "kind": "cable", "points": [[0, 0, 0.02], [1, 0.5, 0.02]], "r": 0.02}],
 "lights": [{"kind": "window", "opening": "window", "power": 600, "target": [2.4, 1.6, 0.75], "cone": 70},
            {"kind": "point", "name": "lamp", "at": [2.0, 1.5, 2.1], "power": 40}]}
```
- An open place (`"ceiling": 0`): `haze` is a box volume round the place (300 m each way, 60 m high), not a world volume, which
  in Blender 5.2 EEVEE is endless and blacks out the open sky.
- `box`: `at` = centre of its footprint (+ base z), `size` = width along x, depth along y (before `rot`), height. `cyl`: `at` = centre
  of its base, `size` = radius, height. `table`: top + four legs. `chair`: `facing` = where the sitter faces, `back` = top of its back.
  `cable`: a tube through points. Any entry: `at` as a list of points makes numbered copies (`pillar-1`, `pillar-2`; `size` may be a
  matching list); `glow` (+ `rgb`) makes it emit light; `alpha` < 1 see-through; `rough` its roughness.
- `rough` per class (`floor wall ceiling furniture`): 0.75 matte by default; a polished floor about 0.3 (its sheen is part of the
  lighting, so it stays in `--grey`).
- Light entries take the arguments of the light helpers below (`at` may be a list of points).

`R = room('L01')` (or `room({...plan...})`) returns the Room:

| handle | gives |
|---|---|
| `R.seat('chair', up=0)` | `(x, y, seat top, facing)` for `sit()` |
| `R.top('table')`, `R.at('table')`, `R.obj('table')` | top surface height, base point, the object (an empty with parts for tables/chairs) |
| `R.open_door('door', t, deg)` | keys the door open `deg` at t (+ swings into the room, 0 shut) |
| `R.opening('window')` | `centre`, `inward` normal, `w`, `h`, `sill`, `shape` |
| `R.glow('lamp-shade')` | the emissive material, for `key_glow` |
| `R.lights[name]`, `R.bounds` | the location's lights; `(lo, hi)` for `haze_to_box` |

## What a scene agent does
1. Before any scene of a location starts, its people file exists: `previz/rooms/<LID>-people.json` (the principals at their
   heights on their marks, every crowd and standing group, the props that live there, the marks), built once with
   `build_location.py` (below). A scene agent never writes it; if it needs a change, it says so.
2. The scene script starts with `setup('<G>', <seconds>, title=..., reuse=True)` and `R = location('<LID>')`, not `room(...)`.
3. It builds no one the people file holds: `figure('X')` gives the shared figure, `group('CROWD')` the crowd, `prop('LANTERN')`
   the prop, `R.marks['DOOR']` a mark, `R.cast['X']` a height. It moves, poses or keys any of them by name, and takes out
   anyone the scene does not show with `remove_figure('X')`.
4. It stages only its own action: poses, walks, looks, the props' places, the cameras.
5. In `in_frame` a crowd is named by its tag (`CROWD`, `QUEUE`), not figure by figure; `--check` counts it that way.
6. `points` for `--project` are world points or specs (`('bone', 'ANNA', 'hand.R')`, `('eyes', 'X')`, `('prop', 'LANTERN')`),
   not functions, so a camera question is answered from the saved build in about a second.
7. Everything a run needs goes through `run()`: no modes of the script's own, nothing after `run()`.

## A location's shared scene: built once, loaded by every scene there
What every scene of one location has in common (the room, its lights, the principals at their heights, the crowd and any
standing group, the props that live there, the marks) is described once, in `<film>/previz/rooms/<LID>-people.json`, and built
once into `<film>/previz/rooms/<LID>.blend`. Each scene opens that file and stages only its own action, so every scene of the
place has the same people at the same heights in the same places, and no run spends time building a crowd.

**Who writes it:** one job, after the location's room is built and before the scene agents start, from the scene files' marks
and the brief's cast: the people every scene of the place shows, where they stand, how tall and how built.

**The file** (`.json`, or `.py` plain Python that sets `PEOPLE` to the same dict). Every key is optional.
```json
{"location": "L01",
 "cast":   {"ANNA": {"height": 1.68, "at": [2.0, 1.0, 0.3], "facing": 90},
            "BEN":  {"height": 1.84, "at": [2.0, 3.1], "facing": 270}},
 "groups": {"QUEUE": [{"name": "QUEUE01", "at": [1.55, -1.15], "height": 1.40, "build": [0.85, 0.85],
                       "facing": 90, "hands": "front"}],
            "CROWD": [{"name": "CROWD01", "at": [-6.6, 2.7], "height": 1.77, "facing": 309, "hands": "crossed"},
                      {"name": "CROWD02", "at": [4.25, 3.0], "height": 1.76, "facing": 165, "hands": "front"}]},
 "props":  [{"name": "LANTERN", "kind": "box", "size": [0.15, 0.15, 0.3], "at": [2.4, 3.26, 0.98], "owner": "BEN"},
            {"name": "STAFF", "kind": "rod", "length": 1.85, "r": 0.018, "at": [0, 0, 0], "owner": "ANNA"}],
 "marks":  {"STAGE_TOP": [0, 0, 0.3], "BEN": [2.0, 3.1], "DOOR": [3.25, 3.35]}}
```
- `cast`: the principals. Built at `height` (else film.json's cast, else 1.70 m), standing at `at` facing `facing`, **not keyed**:
  the scene places and poses them. A scene that does not show one calls `remove_figure('X')`.
- `groups`: crowds and standing groups, by the tag the prompts use. Each figure is keyed standing at frame 1 (`stand()` with its
  `hands` preset); `build` widens or narrows a stand-in (x and y scale on top of the height). In `--check` a crowd figure counts as
  its group's tag (`IN_FRAME shot 4 sees CROWD(45), QUEUE(3), ANNA`), so `in_frame` lists `CROWD`, not 45 names. `--project`
  and `--mannequin` cover the principals only.
- `props`: `box` (size), `cyl` (r, h), `rod` (length, r, grip), `blade` (length, width, grip, guard), at `at`, `rot` in degrees,
  not keyed; `owner` = who holds it (plates hide it with the figures). The scene takes it with `prop('LANTERN')`.
- `marks`: named points; `R.marks['DOOR']` is a Vector (z 0 when only x, y are given).

**Built and loaded by itself.** `R = location('L01')`, right after `setup()`, builds the file if it is missing or out of date,
then opens it as the scene. Its stamp (`L01.blend.json`) holds the hashes of the people file, the room plan, film.json, the kit's
building code and the Blender version; any change and the next run that needs the file rebuilds it once and says why
(`L01 shared file out of date (L01-people.json changed): building it once`). Two runs that need it at the same moment build it
once: the second waits on a lock (`previz/rooms/L01.blend.lock`) and loads what the first built. To have it ready before the
scene agents start (it renders nothing, so it runs in the fast lane):
`.venv/bin/python tools/previz/blender_run.py tools/previz/build_location.py -- --film $FILM --location L01 [--force]`.
A place with about 66 figures builds in under half a minute and opens in under a second.

**Opened, not appended or linked.** The file is opened as the scene (fast); `PREVIZ_SHARED_LOAD=append` appends its objects into
the empty scene instead (several times slower, kept to compare). A linked figure could not be posed or keyed without a library
override for each, so linking is not used. After `location()` the scene owns its copy: it may move, pose, hide or remove any
figure by name.

## A scene's own build, reused between its runs
`setup('S4', 17.0, title=..., reuse=True)`: the first run saves the scene as the script built it, just before the mode's work
(`previz/S4/built/S4-built.blend`), with a stamp of everything it was built from: the script, every file the script and the kit
read while building, helper modules it imported from the film, the figures' bodies' files (`blender/cast.json`, each pinned
`model.json` and its version's `check/extents.json`, there or not: measuring a version with `rig.py --extents` builds
again), the location's shared file, film.json, the kit's code, the
Blender version and the build flags (`--film`, `--exposure`). A later run whose stamp still matches opens that file and does only
its own mode (`previz kit: reused the saved build of S4 ... nothing it was built from has changed`), and prints the script's own
check lines again, marked `[build hh:mm:ss]`. Change one number in the script and the next run builds again and says which file
changed. `--build` only builds (and saves); `PREVIZ_NO_REUSE=1` builds every time. A reused `--project` answers in a second or
two; a `--check` saves the build and the render is what is left.

What reuse asks of a script (scripts without `reuse=True` build every time):
- everything a run's mode needs goes through `run()`: no mode of the script's own (an unknown flag such as `--stills` turns reuse
  off for that run and says so), no changes to the kit's functions, nothing after `run()`;
- the building does not depend on the mode or on `--res`, `--samples`, `--grey` (applied after the saved point);
- `points` for `--project` as world points or specs: `('bone', 'ANNA', 'hand.R')`, `('tail', 'ANNA', 'hand.R')`,
  `('eyes', 'X')`, `('head', 'X')`, `('prop', 'LANTERN')`. A function (`lambda t: ...`) still works, but a `--project` run then builds.
  An own rig's points are its own bones (`('bone', 'DOG', 'Head')`); its `eyes` and `head` are its named points (Own rigs, below).

## Pose questions ask one figure, not the whole scene
`eyes_world`, `head_world`, `bone_world`, `to_local`, `look_at`, `reach` and `turn` read one figure, not the whole scene: each
figure asked about gets a small side scene (`probe-<NAME>`) holding only its armature and its IK targets and poles; the question
sets that scene's frame and reads the figure as Blender evaluated it there (the same keys, constraints and IK solver, so the same
answer). The side scenes are removed before anything is saved, checked or rendered. A figure with a parent, an object constraint
or an IK target outside its own rig is asked by setting the scene's frame. `PREVIZ_FRAME_SET=1` does that for every question.
A pose question does not move the scene's frame, so a script that reads an object's place right after one sets the frame itself
(`S.sc.frame_set(F(t))`).

## A scene script with a shared location
```python
setup('S4', 17.0, title='The stranger at the door', reuse=True)
R = location('L01')
TOP = R.marks['STAGE_TOP'].z
anna, ben = figure('ANNA'), figure('BEN')                      # already there, at their heights
B_MARK = tuple(R.marks['BEN'])[:2]
queue = group('QUEUE')                                         # standing on their marks
for f_ in queue: look_at(f_, 0.0, eyes_world(anna, 0.0)); idle(f_, 0.0, 17.0, amount=0.4, head=False)
for i_, f_ in enumerate(group('CROWD')):                       # standing on their spots
    look_at(f_, 0.0, eyes_world(anna, 0.0)); idle(f_, 0.0, 17.0, amount=0.6, head=False, seed=i_ + 3)
...                                                            # the scene's own action and its shots
run(..., points={'ben_wrist_R': ('bone', 'BEN', 'hand.R')})
```
Helpers: `group(tag)` (the group's figures in file order), `remove_figure(fig)`, `figure('X')` (the shared one; a different
height asked is ignored and said), `R.marks`, `R.cast`, `R.groups`.

## Figures
`arm, T = figure('ANNA')` builds the cast member's mannequin (height from the cast; `figure('X', height=1.8)` for someone not in
it). Every helper takes the figure as its name, the armature or the `(arm, T)` tuple. The mannequin has two dark eyes, a nose and a
brow, so where it looks reads in every panel, and its limbs are capsules, round at both ends, so no flat cap shows at a shoulder,
elbow, hip or knee in a close shot. `figure('X', build=(1.1, 1.05))` (or a people file's `"build"`) makes a broader or slighter body
in its torso and limbs; never scale an armature in x or y for this (the limbs shear): `run()` turns such a scale into a build, keeps
the hands where they were and says so.

**A character's own body.** `figure('ANNA', proportions=rec)` builds the figure on the character's skeleton: `rec` is a
model.json `"proportions"` record (metres, the schema in `tools/blender/README.md`, Models) or `body.from_record(rec)`. The grey
parts take its shape (each moved onto its fitted bone, stretched along it, its thickness kept) and every helper its lengths:
the hip height a seat puts under the hips, the feet under the hip joints, the leg's reach, the arms' reach for each hand preset
(a fingertip past it is kept at its reach), the eyes `eyes_world` and the shots aim at, the head the facts measure. `body.map()`
moves the mannequin's numbers (a pole, a preset) onto the figure. Which body a figure gets, first match wins (`kit/cast.py`):
1. `proportions=` in the script;
2. the film's `blender/cast.json` pins the tag to a model version whose `model.json` has `"proportions"`: the grey previz takes
   the character's shape too, so blocking and framing are approved on the body that is rendered;
3. the mannequin's.

Height: `height=` wins (with proportions it scales the whole fitted body evenly), else the model's height, else the cast's in
film.json, else 1.70 m; when the model's and film.json's differ by more than 1 cm the kit says `WARN` and uses the model's. A pinned version's
`check/extents.json` (`tools/blender/rig.py --extents`, once per rigged version: each bone's thickness on its mesh in the
rest pose, a path C version's too) goes into its proportions, in the grey previz and the beauty pass alike; without it
the kit takes the grey parts' radii and says `previz kit: <TAG>: model <CID> v<N> has no check/extents.json: the grey parts' radii (...)`. A
figure without proportions builds and keys as before, apart from the moves #66 fixed (look_at, turn, walk's feet, lie): `golden.py` checks its
keys, rest bones, parts, sampled pose, cameras, facts and printed lines (WARN lines too) against the captures in
`fixtures/golden/`, made at the #66 commits, at tolerance 0 (and `g_dog.json`, an own rig's, #93: its film from
`examples/own-rig/g_dog.py`'s recipe, the quad fixture built and imported afresh); `--report <out.json>` lists every difference, grouped (a channel's changed key count, float noise of 1e-6 or less apart). That is the guarantee; the
rendered stills are not (EEVEE on the Mac does not render the same pixels from run to run, so a still's hash is no test). On a fitted figure `sit()` lets the feet
hang when the floor is out of the legs' reach, `walk()`'s default step and lift follow its leg, and `reach()` past the arm's
reach prints `previz kit: WARN <FIG> reach at <t>s is <d> m past its <side> arm's reach` (the key is still the asked point).
On a fitted figure the `lap` hands land on the seated thighs' top (the thighs' front: the extents', else the grey radius),
slid back toward the hip when the knee end is past the arm's reach; a figure whose arms reach no point of its thighs'
top (a chibi whose hanging hands are at its belly) keys them as low as the arms go and prints `previz kit: WARN <FIG> lap
at <t>s is <d> m past its <side> arm's reach`. Its grey thighs are as thick as the body's (`thigh_r` behind, `thigh_top`
in front), so it rests on the cushion; the mannequin's keep 0.062. Where a round belly (the extents') covers the lap of short
legs, the hands lie before it, to its sides (`body.beside()`). With a version's extents, the presets whose hands pass
the torso clear it (`front`, `wrists_front` and `crossed` in front, `behind` at the back): the fingertips and the elbow
poles move by as much as the torso and the arms are thicker than the grey parts, and a short arm's hands stop toward
their own side (within 0.85 of the arm, the elbow bent and out); `crossed` folds the forearms on the torso's front, as
far below the shoulder as the mannequin's by the arm. Every figure's `lie` rests its lowest point on the floor: the lowest of its grey parts, posed, and
with extents of each bone's box (a big head or a thick arm no longer sinks). The grey previz and the beauty pass key
exactly the same.

With extents the grey parts are drawn as thick as the body too (#99): each bone's parts stretch to fill its extents' box
(`body.extent_box`), so a lying grey figure touches the floor where the character does (every lie's lowest point within
0.02 m of it, floats included) and the gaps between arms, torso and head read true. They stay ellipsoids and round
limbs; only a rigid-parts version's (path A, the blocky bodies) skull is a box. What keeps its own size: a bone with 0
vertices in the file (a chibi's hips and neck), the thighs (they already have the body's front and back, above), and the
head below its base (long hair would pull the drawn eyes down). The pelvis and the neck get wider and deeper but never
narrower than they were: on a skinned body few vertices are mostly theirs (cute-v2 v4's hips have 93), and a box around
those few is a sliver. How a part is drawn never changes a key: the lie still
measures the parts as they were before the stretch (each keeps that mesh as `o['plan']`; `figure_check.py --extents`
gates it). The facts do follow the drawn body: a thicker figure can cover another's head or hands (`head_covered`,
`hands.*.covered`), so an existing film with a pinned version can print new `WARN` lines on its next previz build. A
figure without extents is drawn as before.
In beauty mode (`--beauty draft|final`) the pinned model is swapped in: its mesh is bound to the figure's armature and the
grey parts hidden. The model file's contract (`kit/cast.py`): `<cid>-model-v<n>.blend` beside `model.json`, its meshes at an
identity transform, in metres at the model's height, in the kit's rest pose, with vertex groups named by the kit bones, and
`model.json` with its proportions; anything else stops the run with one plain line. An external rig (`rig.kind` external,
path C, #13) keeps its own skeleton: it is appended under the figure and each of its mapped bones copies its kit bone's
turn (`kit/cast.py`: `swap_rig`, `retarget`); `run()` then bakes it to plain keys once per take, before any mode, deletes
the constraints and prints its follow (`previz kit: BAKER: path C baked 192 frames, follow worst 0.03 deg ...`). The grey
mannequin never renders in beauty mode: the bind refuses a figure whose grey parts would, and `show()` and `hide_figure()`
leave them (and a path C rig's internals) hidden. The take's JSON gets `rigs`, each bake's follow and keys digest. What a
beauty run writes, what it refuses and where the look goes: Beauty runs, below.

| helper | does |
|---|---|
| `stand(fig, t, loc=None, facing=None, hands='side', spine=0, head=(0,0))` | standing; with loc/facing also places it |
| `hands(fig, t, preset)` | `side front behind hips lap crossed pockets wrists_front`; `lap` on a fitted figure: on the thighs' top, slid back toward the hip into reach (a `WARN` when no point of it is in reach); with extents, `front`, `behind`, `wrists_front` and `crossed` clear a thick torso and arms |
| `idle(fig, t0, t1, amount=1, head=True)` | breathing + small head drift |
| `talk(fig, lines, t0=0, t1=None, energy=1, idle=None, seed=1, look=None, to=None)` | it says its lines to the lens, or to the others who speak in the scene: nods and gestures on the stressed words, rest in the pauses, breathing (below) |
| `close_eyes(fig, t0, t1)` | its eyes are shut from `t0` to `t1` and stay shut, whatever it says (the lids of its blink); no blink comes within a quarter of a second of it |
| `morph(fig, key, t, value=1, over=0.2)` | a shape of its model's own by name (a shape key that is not the face's), at `value` at `t`, coming to it over the seconds before |
| `hand_shape(fig, side, shape, t0, t1, over=0.15)` | a hand of a model that has the keys `hand_<shape>_<L or R>` (`point`, `two`, `fist`) in that shape from `t0` to `t1`. Asked for again from `t1` on, it stays; another shape from `t1` on comes as this one goes; for a gesture beside it, `play()` or `talk()` |
| `feel(fig, mood, t0, t1, much=1, ease=0.25)` | it feels `'happy'`, `'sad'`, `'angry'`, `'laugh'`, `'cry'` or `'surprised'` from `t0` to `t1`, beside whatever it says and does (The mouth and the blinks, below) |
| `play(fig, t, name, side=None, size=1, speed=1, part=None, until=None, over_head=False)` | a movement by name, over whatever it does then: `play(baker, 2.0, 'wave')` (below); `over_head`: its hands may lie over the head's outline; returns when it ends |
| `walk(fig, [(x,y), ...], t0, t1, step=None, arms=True, settle=True)` | walks the path, feet planted (step 0.6 m, a fitted figure's by its leg) and level (a grey fitted figure's stand 2 to 4 mm above the floor: its foot parts' rest pose): the heel lifts about the toes as the leg goes behind, and the swinging foot eases back to level. The feet blend in from the pose before (its legs' last key) and back out at the next `stand`/`sit`/`kneel`/`lie` or a `turn`'s end, over the legs' frames; `settle=False` still striding at t1 |
| `turn(fig, t0, t1, facing, shuffle=True)` | turns on the spot (standing): the feet stay planted, each stepping in its turn to its stance at the new facing, as wide as it stood; `shuffle=False` turns the feet with the body |
| `sit(fig, t, R.seat('chair'), lean=0, hands='lap')` | seated, thighs on the cushion (or `seat=(x, y, top)` + `facing`) |
| `kneel(fig, t, (x,y), facing, style='both'/'left'/'right')`, `lie(fig, t, (x,y), heading, side='back')` | kneeling; lying (heading = where the head points, side = the side down), lifted so the body's lowest point rests on the floor |
| `look_at(fig, t, point, hold=None)`, `head_turn(fig, t, nod, turn, tilt)` | aim the eyes at a world point (within 0.5°; past the neck's turn, as far as it goes and `previz kit: WARN <FIG> look at <t>s is <d> deg past its neck's turn`); or key the head directly |
| `all_look_at(to, t, until=None, whom=None, spread=0.5)` | everybody turns to one, one after the other (Everybody turns to one, below) |
| `reach(fig, t, 'L'/'R', point, elbow=None)` | fingertips to a world point (a `WARN` past the arm's reach) |
| `eyes_world(fig, t)`, `head_world(fig, t)`, `bone_world(fig, bone, t)`, `to_local(fig, t, p)`, `facing_now(fig, t)` | where things are |
| `hide_figure(fig)` | hidden in stills (not keyed) |
| `part(fig, name)` | a thing the character's model wears as a mesh of its own, by its material's name, for `show()`: `show(part(who, 'glasses'), 3.0, False)` takes the sunglasses off at 3 s, and they are on before. One that comes later: `show(..., 0.0, False)` first; one the model has off (its mesh has `hh_off`) stays off until it is shown, and from then on is hidden and shown again with the character. Never a part of the face. Only a take shows it, so a wrong name is said there, not in the grey previz |
| `place(fig, F(t), loc, rot)`, `pose_bone(fig, bone, F(t), rx, ry, rz)`, `tgt(fig, key, F(t), local)` | the low-level keyers (frames) |
| `act(fig, t0, verb, t1=None, loop=None, layer=None)` | an own rig's clip by its verb (below); refused on a humanoid |

**Talking to the lens (#19: `kit/talk.py`).** Two calls after the figure's pose (`stand` or `sit`; its hands there are the
rest its gestures come from and go back to), the shots first, so the face is on the lens of the shot that is on:
```python
close_up(baker, 'medium', 0.0, 3.55, id='1')                    # 'close-up', 'medium close-up' or 'medium'
close_up(baker, 'medium close-up', 3.55, 7.75, id='2', side=18) # the camera 18 degrees to its left
talk(baker, LINES)                                              # the list run(lines=LINES) gets
```
- **What moves.** Every stressed word gets a nod (a *no* or *never* a small shake) that the chest and hands follow. A line
  gets one or two gestures (one more for every 3 s past six): `open`, `up` (one hand up), `point`, `chest`, `shrug`, each
  landing on a stress, chosen by the words near it (English; in another language by the seed), never the same twice in a
  row, held while the phrase lasts and back to rest in the pause. Each phrase has its own posture, the weight shifts, a
  breath comes before the words, and a pause may bring a glance aside. Nothing is a cycle: no second is like another.
- **Where the stresses are.** A recorded line (`audio/lines.json`, matched as `tools/blender/dialogue.py` matches it) is
  heard between its `speech_start` and `speech_end`: its silences, its loud syllables. Without a recording the words are
  timed over the line's `t` from the text; words in CAPITALS are stressed. A line recorded or changed after the previz makes
  another performance, so the take JSON says which sounds were heard (`heard`), and `take.py` refuses until the previz is
  rendered again.
- **Poses.** Between its `t0` and `t1` the spine, the head, the hips and the hands are `talk()`'s own. Pose the figure before the
  talk starts, or end the talk, pose, and `talk()` again from there; a pose keyed inside the span, before or after the call, is
  lost and prints a `WARN` with its time.
- **To direct it.** `energy`: 0.5 calm, 1, 1.5 excited. `seed`: another performance; the same seed always gives the same keys,
  in the previz and in the beauty pass. A line's `gestures={'flour': 'point'}` (a word of it, or its number) takes the place
  of the chosen ones. `idle`: the breathing and sway (default the style's `idle_amount`, 0.3 without a style). `look`: a world
  point instead of the lens.
- **Bodies.** Places are in arms from the shoulder, then moved out of the torso and the head by the model's extents, so short
  arms and big heads work on rig paths A to D. Arms too short for the chest never pick `chest`; a rigid-parts
  body keeps its wrists straight and leans whole, about the hips (its parts come apart at a bent joint), and its head sinks into the
  neck as it tilts, or a gap would open under the edge that rises. An own rig (an animal) plays its `talk` clip under each line, and is
  refused without one.
- **`close_up()`** works out the lens, the place, the focus and the aperture for any height and head: the head's top at
  least 8 % down, the chin at most 65 % (the subtitles sit under it), no feet, a slow push in (`push=0.06` of the distance). `'close-up'` is the face, for a punchline or a sad moment: about half of
  the frame's height, for a head as wide as it is high fills the width then. A hat counts as head and stays whole: a model is one mesh, and nothing in it
  tells the two apart. When the head sways or nods to an edge, the camera is set to where it goes before it steps back. `'medium close-up'` is the chest. In both, the arms
  hang as they fall and the frame may cut a resting hand; a hand that gestures stays whole. `'medium'` holds the hands, on a big head with the legs. **A scene from before these nearer sizes** (26 Dec 2026)
  gets them when it is rendered again; a take that is made keeps its picture. A hand a `medium` would still cut rests a little off its place while the shot is on, its arm swung out,
  back or forward (a rigid-parts body's never: its arms hang as `stand()` puts them, whole in the frame or cut by it, as a straight arm
  that swings out looks like a scarecrow's), and where `medium` holds no hands without the feet, a `WARN` says they are out. Only a body that is half head
  (a raw Tripo or Meshy one) shows its feet in every size, with a `WARN`. A gesture the shot cannot hold whole is played by the body and head alone; a hand still up at a cut to
  such a shot is down when it starts. `talk()` checks the rule on every close-up and moves the camera back, 2 % at a time, when a
  head on its way would break it; what is left prints a `WARN` with the time.
- **Say it in the scene file:** the shot's text must say the character looks *into the lens*, or `precheck.py` warns about the
  look. Its size words go by how large the face is when the head is a fifth of the height or more (`body.shot_size()`): a `medium close-up`
  of a cute or a blocky character may show it down to the thighs. An adult's go by how much of the body the frame holds.
- **Who says it.** A line's `who` is the character's name as the user writes it, in capitals, or the tag: `lil jimmy jim-jam`, `LIL JIMMY
  JIM-JAM` and `LIL_JIMMY_JIM_JAM` are one, by the names in `film.json`'s cast. So are the names in `figure()`, `in_frame`, `focus` and `to`.
  When a word is one's tag and another's name ("Bobi" beside "Боби", whose tag is `BOBI`), `figure()` and a
  line stop the scene and name both: write the other one's name or tag, or give the line its `character` (`C02`). In `in_frame`, `focus` and `to` the tag of a
  figure in the scene (`BOBI`, just so) is that figure's.
- **Two who talk to each other.** Stand them together, make the shots, then `talk()` for each with the scene's whole list:
  ```python
  stand_together(baker, guest, facing=270)                      # close, turned to each other, one a step in front
  two_shot(baker, guest, 0.0, 3.6, id='1')                      # both faces, down to the thighs
  close_up(guest, 'medium close-up', 3.6, 6.9, id='2')          # the guest alone: the baker is left out of this shot
  for who in (baker, guest): talk(who, LINES)
  ```
  Each looks at whoever speaks, never far off the lens (`CHEAT`: 26 degrees alone, 30 in a shared shot, 14 there with a long head), so the faces stay
  readable and who looks left goes on looking left across a cut. The listener leans in, nods as the phrases end, draws back
  a little at a *no* and tilts its head at a question; one with no line only listens. Gestures go round the other's body.
  `to='GUEST'` picks whom it looks at, `to='LENS'` keeps it on the lens. The mouths and the blinks are the beauty run's.
- **`two_shot()`** is as near as an upright frame lets two faces in: their heads fill its width, so big heads show the body
  down to the shins and small ones to the waist. The pair stands as high in the picture as its legs reach: the picture ends just
  above both's shoes (cut through them it looks like a mistake, and feet seen whole float before a picture background). Both faces
  stay above the subtitles. The heads have a gap between them, and arms and gestures stay on their own side of the picture: `stand_together()`
  puts in front the one whose arms hang closer to its body (`front=` to choose). Two of very unlike heights do not fit (a 1 m baker beside a 1.8 m adult: the smaller head would be 10 % of the
  frame): a `WARN` says so; give each a `close_up()`. `close_up(alone=False)` keeps the others in a single.
- **A long head** (a snout or a beak: deeper, nose to nape, than one and a half times its height, `long_head()`) is measured nose to nape, so it
  stays whole when it looks aside: its sizes are a little farther off than a round head's. Two of them make a wide picture; they stand low in it, under
  much sky, or their feet would show, and look less far aside. The chin is under the snout, not at the throat. Nothing about it needs asking for.
- **A camera that follows the speech (#179: `kit/speech.py`).** One line after the last `talk()`; without it a shot pushes in slowly, as
  its `push=` says:
  ```python
  camera_style('lively')                                        # every close_up() and two_shot(); camera_style('calm', '2') that shot alone
  camera_move('pull back', 12.0)                                # one move by name, at 12.0 s, with a style or without
  ```
  | Style | One character | Two in a shot |
  |---|---|---|
  | `calm` | one slow move in over the shot, 10 % closer, a hint of drift | the same over both, no cuts; without room for it the shot's own slow push |
  | `lively` | a cut 12 to 15 % closer on a strong word or a new sentence, back out on the next | a cut to the one who speaks, that settles softly when there is room, and back, or straight to the other when they speak within about a second |
  | `punchy` | bigger cuts (about a third closer), a quick zoom on the last strong word, a small shake on a shouted one | a cut to the one who speaks, then to the other's face |

  - The moves by name are `zoom`, `quick zoom`, `pan` (from one of two to the other), `pull back` (from close to the whole shot) and
    `shake`; `to='GUEST'` says whom, `s=` how long, `shot=` which shot.
  - It is a real camera: a longer lens, turned a little, never more than the shot itself showed. So it stays sharp, and nothing past the
    backdrop's edge shows.
  - The rules hold in every closer view: the head whole, its top and chin in place, a hand that gestures whole (a hanging one
    may be cut), a hand in a movement (`play()`) in the picture as far as the shot itself has it, and nothing of the other one:
    in a view of one of two the other is hidden, as in a `close_up()`. Not where it stood before much of the one shown (`COVERED`), where the
    cut would show it: the view goes past that part or closer, else the shot stays on both.
    A view that can't keep them is made less close or shorter, else left out: the run says what it did, word by word. A move asked for by
    name is made even when it cuts a hand, or leaves a part of the other one at the edge (a move hides nobody), with a `WARN`.
  - When nobody `talk()`s in the scene, a style has nothing to go by: the shots keep their own cameras, a `WARN` says so, and only the moves
    asked for by name are made.
  - A cut closer is no new shot. The take JSON has it on its shot, as `follow` (`cuts`, `views`, `moves`, in frames); `shot_plan`, a take's
    `cuts.json` and the app's edit stay the scene's own shots. The style and the moves are the same in the previz and in the take.
- **A voice nobody is seen with** (a narrator): a line whose `who` has no `figure()` in the scene. It needs nothing else: `dialogue.py` places it by its
  recording, no mouth moves for it, and a beauty run says `NARRATOR speaks off screen`. No figure looks at it or listens to it, so one that neither speaks nor hears
  anybody else in the scene can't `talk()` (it stops and says so): give it `idle()`, `look_at()` or `play()`. `camera_style()` doesn't follow it either: cut by hand, at its words.
- The examples are `examples/talking/`: `g_talk.py` (one character, 9:16, 15 s, four shots; `--height <m>`), `g_two.py` (two; `--camera lively`), `g_camera.py` (one shot of 10 s, `--camera`) and `g_narrator.py` (a narrator, one who answers and one who only acts, seven shots of 3 s at most); `--behind` stands a colour or a place's picture behind them. `tools/blender/talk_check.py` measures every
  gesture, the hands at rest, the shots and, for two, who is seen and who looks where, on the real mesh of a pinned model.

**A movement by name (#175: `kit/movements.py`).** A movement is a small file in the film, `$FILM/previz/movements/<name>.json`. Copy one in with
`.venv/bin/python tools/blender/movement.py use wave --film $FILM`, or write one there (its file: `tools/blender/README.md`, Movements).
```python
stand(baker, 0.0, loc=(0, 0), facing=270); close_up(baker, 'medium', 0.0, 7.0); talk(baker, LINES)
play(baker, 0.4, 'wave')                                        # last of all: after the poses, the shots and the talk
play(baker, 4.0, 'wave', side='L', size=0.7, until=7.0)         # the left hand, a smaller wave, again and again until about 7 s
```
- **It plays over what is there.** It reads the pose the scene has on each frame, eases the movement in over it and back out, and writes those
  frames again. What the file doesn't name stays: a walk keeps its legs, its path and its other arm. The spine's and the head's angles
  are added to the person's own, so a talking face stays on the lens; the hand is the movement's, over a gesture that falls there.
- **Last.** `talk()` written after a `play()` it would run over stops and says to swap them. A pose keyed into it later, its last frame included, shows for a frame, with a `WARN`: pose half a second after it ends. A later
  `play()` on the same hand takes over; two at once need different hands.
- **`side`:** `L` or `R`; without it a free hand that the shot holds, the right one first. **`size`:** 0.5 to 1.5, how far it goes (its way from side to side, and a little of how high the hand is held); past 1 it also takes longer.
  **`speed`:** 0.5 to 2. A play that would make a hand jump is slowed, and its line says by how much; when that is not enough, a `WARN` says so. One that starts outside the scene stops. **`until`:** for a movement with a loop.
- **In the picture.** Where the shot would cut the hand, or lay it over the head, its place is moved a little: drawn in, out or down, never before the face. When that is not enough, the movement plays as it
  is, and a `WARN` names the `close_up()` size that holds it, or how much farther off a `shot()` does. The same for its head, when the movement takes that past the picture's edge.
- **Bodies.** Places are in arm lengths, and hands go round the head and the body as in `talk()`. A cube body raises a straight arm (an upright `medium` is too narrow for its wave: about 1.4 times as far), since its parts come apart at a bent elbow.
  An own rig (an animal) plays its clip of that name, or stops with the ones it has.
- **A hand on one's own body:** `on` its `brow`, `mouth`, `cheek`, `chest`, `belly`, `side` (the ribs) or `hip`. Places are measured on whoever plays it, those of the face from its eyes, and ride with the head. Arms too short for it play the
  file's `short` moments, in which the head comes to meet the hand; a long head (a snout, a beak) plays its `long` ones, if it has them; when that is not enough either, a `WARN` says how many cm its arm is too short, and the hand stays out of the body.
  The places are measured on the skin of the figure's own model (`kit/skin.py`): `play()` reads its .blend, in the grey previz as in the take, so both play alike. A grey figure without a model has them on its rounded shape.
- **The face goes along.** A movement that says what it feels (`laugh`, `anger`, `cry`, `happy`) calls `feel()` by itself, from its first frame to its last. For another face, call `feel()` after the `play()`: the later one wins.
- **Both hands.** Some movements use both. When the other one holds a thing, it keeps it and stays out.
- **Not yet:** a hand on something else (the other hand, a table), the legs, a prop, two people. The file has room for them; `play()` stops with a line that says which. Of a whole-body movement that allows it, `part='upper'` plays the upper half.
- The take json lists them as `movements`: `who`, `name`, `version`, `from` (`app:wave@v1`, `library:wave@v2`, or `film` for one made or changed there), `sha1`, `t`, `side`, `size`,
  `speed` (as played), `touches`, `air` (when no foot is meant to be on the floor). A movement's file is in `built_from`, so `take.py` asks for a new previz once it changes.
- The example is `examples/movements/g_wave.py`: a wave as someone stands, and one as they talk.

**Own rigs (#76: an animal, a creature, a rig that plays its own clips).** A tag pinned to a version whose `rig.kind` is
`own` (`tools/blender/import_model.py --own`) is no mannequin: `figure('DOG')` appends the version's `<CID>-root`, its
armature and its meshes under a kit Empty named the tag (`kit/cast.py` `own_figure()`, through `swap_rig()`), scaled to
the figure's height, and appends the clip table's actions (copies; the model file is never edited). The kit keys the
Empty's place and turn (facing + 90, as a mannequin's) and plays the clips on the armature's NLA (`kit/clips.py`). In the
previz the model's materials are the kit's grey (`grey('figure')`, an eye material `grey('eye')`), in beauty its own:
the same mesh and the same clips in both, so the previz is the animation that renders. The rig keeps its own
constraints and drivers (an IK rig plays its clips as it was made). The take's JSON gets `clips`:
each own rig's plays (`walk (clip Walk, 1.1x)`) and digests of its strips and its root's keys, the same in both modes.
The same helpers play its clips; a helper whose verb its clip table lacks stops the build with
`previz kit: DOG has no 'lie' clip (its clips: idle, sit, walk, fly, wag): add one with model.py clips, or change the scene`,
in every mode, `--check` too:

| helper | on an own rig |
|---|---|
| `stand(fig, t, loc, facing)` | places it; idle from t (`hands`, `spine` and `head` are a humanoid's: ignored, with one note) |
| `idle(fig, t0, t1, amount)` | idle from t0 to t1, `amount` its influence (at least 0.3; below 1 the rest is the rig's rest pose, which reads as a calmer idle only when that is a neutral stance, as the import saves it) |
| `walk(fig, path, t0, t1, gait='walk', settle=True)` | the Empty along the path at a constant speed, facing along it (the mannequin's path maths); the gait's clip (`walk` or `run`) at the rate the path needs, `(length / seconds) / (stride x height / model height / cycle_seconds)`. Outside 0.6-1.6x `previz kit: WARN DOG walks at 2.3x its walk clip (4.0 m in 3.5 s): use gait='run' or give it longer`; past 2.5x refused with that line. `settle`: into idle over the last 0.25 s |
| `turn(fig, t0, t1, facing)` | the Empty turned, eased; its `turn` clip, else its walk in place at a quarter rate (a shuffle), else idle |
| `sit(fig, t, (x, y), facing)`, `lie(fig, t, (x, y), heading)` | placed there on the floor, its clip played (a `hold_last` one held until the next play). A seat's top is refused (`DOG's sit clip sits on the floor`), and so are a humanoid sit's `hands`, `lean`, `feet_fwd` and `width` |
| `act(fig, t0, verb, t1=None, loop=None, layer=None)` | any clip by its verb, a custom one too: a one-shot its own length unless t1 is given, a loop to t1 or to the next play; an `over` clip (a tail's wag) adds onto the base |
| `kneel`, `reach`, `head_turn`, `hands`, `grip`, `touch` | refused: `previz kit: DOG (own rig) has no kneel: its clips are idle, sit, walk, fly, wag. Add a clip, or use act()` |
| `look_at(fig, t, point, neck=None, max_yaw=None, max_pitch=None, hold=None)` | its look bone (`rig.look.bone`) turned by a Damped Track toward a target riding the figure, its `neck` taking `neck` of the turn (default 0.4), eased in over 0.3 s and out after `hold` (a hold at or before t is refused); aimed from `look.eyes` and corrected on the posed rig until the gaze is within 0.5 deg (at most 6 passes), and with a `hold` again every 6 frames through it, so the clip's own head turns don't carry the gaze off the point. It plays over any clip, and the armature's NLA stays the clips'. A point past `max_yaw` / `max_pitch` (given, else the record's; from the way the clip holds the head) is looked at as far as they go: `previz kit: WARN DOG look at 7.50s is 64.0 deg past its neck's turn`. A look that starts before the one before has eased out takes over from it. Returns the turn `(yaw, pitch)` in degrees from the way it looked without it (+ to its left, + up). Without `rig.look` it is refused |
| `hold(prop, fig, side='R', t=0)` | the prop at the tail of its hold bone (`rig.hold`: a mouth, a claw; `side` is not used); refused without one: `previz kit: DOG (own rig) has no hold bone: hold() needs model.json's rig.hold (a mouth, a claw), added by hand`. On a humanoid `hold()` is `grip()` |
| `head_world`, `eyes_world`, `focus_target`, `attach(prop, fig, bone, ...)`, `bone_world` | its named points (below); `attach` and `bone_world` take its own armature's bones |
| `pose_bone`, `tgt` | stop the run with a line (`previz kit: DOG (own rig): pose_bone() keys a kit bone; an own rig plays its clips (act())`) |

Its named points (`clips.points(fig, t)`), read by the facts, the cameras, `--project`, `--mannequin` and the look:
`eyes` is `look.eyes` carried by the look bone (without `look`, the top front of its box); `head` the look bone's head;
`top` and `chin` the highest and lowest of its head's box (the vertices weighted to the look bone, carried by it); `hips`
the `root` bone's head; `body` the centre of its evaluated meshes' box; `feet` the `feet` bones' tails; `hold` the hold
bone's tail. The facts give it its head, eyes, look, `looks_at` (a humanoid's `looks_at` names it too), `in_frame`,
`head_covered`, its edges, `fill`, what it holds and the furniture on its root and feet, with `kind: "own"` and no hands; a
shot's focus is its eyes (a focus Empty riding its look bone). `look.eyes` is the import's guess (two thirds up the head's
vertices, at the front of those about there: `tools/blender/README.md`, Import; a WARN when it is off the head's
surface): put a close shot on the eyes (the facts' `eyes`, or `--project` with `('eyes', 'DOG')`) and correct them in
`model.json` by hand when the point is off (the Fox's guess, `[0, -0.392, 0.436]`, is on its brow, 3.6 cm from the
`[0, -0.41, 0.405]` found by hand).

Playback: each helper adds a play; the NLA is laid out again from the plays (`clips.layout()`, plain Python, tested in
`test_clips.py`). The base has a track per play, the newer above, each fading in over 0.25 s (its keyed influence) while
the one before goes on under it; a gap, before the first play too, is idle, so the character never stands in its rest
pose; a one-shot is held on its last frame under the next play's fade, and a `hold_last` one until the next play. A
loop with its own end that a one-shot cuts (a base `act()` during a walk) goes on after it, in its own phase, to that
end: the animal never idles while its root glides. A loop whose loop point is a frame after its last (`loop_point:
after`) gets a closing key there on the appended copy (the first frame's value on every curve), so it never holds its
last frame for one at the wrap. Each play is in the take's `moves` too (`walk (clip Walk, 1.1x)`, marked `auto`): a
caption says it only while the scene has no move of its own for that figure, and precheck's on-screen and panel
checks never count it. An
`over` play is a COMBINE strip above every base track, fading in and out over 0.25 s. Every strip plays its action
through the slot `check/import.json` recorded (`OBQuadRig`, `OBroot` for a glTF, `OBSlot` for an FBX), one cycle of a
loop (its first frame to `cycle_frames` on) repeated.

A stand-in: before a model is pinned, `figure('DOG', own=True, size=(length, width, height))` builds a grey box and head
from those bounds; `stand`, `walk` (it glides), `turn` and `look_at` (its head turns) work, and every other helper prints
`previz kit: WARN DOG is a stand-in: sit shows when its model is pinned`. With a pin, `own=True` and `size` are only a
statement (a kit-rigged pin is refused). A take with a stand-in can't reach Go (M5's precheck).

`examples/own-rig/`: `g_dog.py` (the quad fixture: stand, a 4 m walk at its clip's speed with its tail's wag over it, a
turn, a sit, a look, a stand; `--try <refusal>` adds one refused call), `g_fox.py` (the Khronos glTF Fox: a walk round a
corner, a turn, Survey by `act()` with a look at the ground over it, a run), `g_meet.py` (the dog sits and looks up at a
mannequin's eyes while he looks down at its; shot 2 aimed at the dog's eyes; `--try hold` gives the dog a ball to hold),
`feet.py` (their `--feet` measure: each foot's slide per step and its drift against the path's speed), `looks.py` (their
`--looks` measure: each look's gaze off its point), and the yard they play in (`film.json`, copied into a film that has none).

## Props
Each prop is an empty (origin = where a hand holds it, +Z along its length) with grey shapes as children; its upper-case name is
what `in_frame` uses.

| helper | does |
|---|---|
| `prop_box(name, (w, d, h))`, `prop_cyl(name, r, h)` | a box / cylinder centred on its origin (`glow=` for a lit one) |
| `rod(name, length, r=0.012, grip=0.1)` | a staff, a baton, a pole |
| `blade(name, length=0.8, width=0.032, grip=0.2, guard=0.11)` | a sword-like blade (a knife: 0.2, guard 0.04, grip 0.11) |
| `cab, end = cable(name, points, r=0.004)` | a cable through world points; its last points follow the `end` empty |
| `grip(prop, fig, 'R', t, axis=(0,-1,0))`, `touch(prop, fig, 'R', t)` | in the fist / at the fingertips from t |
| `hold(prop, fig, 'R', t)` | held from t: a humanoid's in the fist (`grip()`), an own rig's at the tail of its hold bone (`rig.hold`), refused without one |
| `attach(prop, fig, bone, t, offset)`, `detach(prop, t)`, `place_prop(prop, t, loc, rot)`, `prop_world(prop, t)` | carried on a bone / put down / keyed free / where it is |

## Lights
`point(name, at, W)`, `spot(name, at, target, W, cone=30)`, `area(name, at, target, W, size)`, `sun(name, compass, elevation, W)`,
`candle(name, at, power=12)`, `candles(name, (x, y), n=5, h=1.3, power=35)` (a stand: topple it by keying its rotation),
`screen(name, at, (w, h), facing, strength, power=3)` (a lit panel + its soft light), `window_light(R, 'window', W, target=...)`
(the pane glows, a light shines in). Keys: `key_light(name, t, W)`, `key_glow(mat, t, strength)`, `show(objs, t, on)`;
`haze(density)` (indoors a world volume; in an open place a box volume, so the sky stays), `world(rgb)`, `set_exposure(ev)`,
`haze_to_box(lo, hi)` (before any object volume such as smoke: in Blender 5.2 EEVEE a world volume hides object volumes). Colours
are kept for the normal render; `--grey` makes every light and glow white at the same place and strength, and every surface one
grey, except a material that keeps its own grey: `grey('water')` (0.07, still water darker than the sand), `grey('foam')` (0.80,
foam and breaking water white), the mannequins' eyes, or any `mat(..., grey=0.5)` / `m['previz_grey'] = 0.5`.

## Cameras
`shot(id, t0, t1, diag, pos, pt, in_frame=[...], fx=0, fy=0, focus=None, handheld=False, move=None, exposure=None, board=None)`
declares shot `id` (`'1'`, `'5A'`). `diag` = the diagonal field of view of the film's frame in degrees: 84 wide, 63 medium,
47 close, 30 extreme close (about 24, 35, 50, 80 mm full-frame in either ratio); the vertical and horizontal angles follow
from the ratio (`vfov`, `hfov`, `lens_mm`, `lens_ff`). `pt` lands at `(fx, fy)` (fractions of the half frame, + = right/up).
**`in_frame`** = what the frame shows, as the prompt tags it (cast keys, props, set pieces); it goes into the shots file and
`--check` warns when a camera sees a figure the list leaves out (or never sees one it lists). `move=dict(pos=, pt=, fx=, fy=,
focus=, diag=, t0=, t1=, ease='both'|'in'|'out'|'linear')` travels between t0 and t1. `handheld=True` breathes, `jolts=[t]` bump.
`board=` overrides the storyboard camera line (default written from the scene: `CAM FACING E | close-up of Anna, 47° lens | 1.29 m | locked off`:
the size from how many frame heights the subject's height makes, or with a big head from how large the face is; the lens apart). `focus=`: a world point, or a figure's name (the
point between its eyes, followed as it moves); left out, the camera focuses on the nearest face in frame turned toward the lens
among the shot's `in_frame` figures, else the nearest head, else `pt`.
The cut defaults to one cut per shot at its own times; `shot_plan([(label, shot id, t0, t1), ...])` reuses a camera.
`close_up(fig, size, t0, t1, id=, side=0, push=0.06)` is a `shot()` of one character talking, `two_shot(a, b, t0, t1, id=, side=0)` of two (Talking, above). `stand_together(a, b, t, loc, facing=270)` places them for it.
Helpers: `ring(center, compass, dist, dz)`, `frame_on`, `free_cam`, `cam(id)`.

## A name over the head

```python
nametag(baker, 'bruno', second='night shift')                   # after figure(), before the shots; size='large', colour='#00FF00', font='Comic Sans MS'
```
A name floats above the character, as in an online game, with a smaller `<night shift>` under it (`kit/nametag.py`): bright letters with a
dark edge, as large in every picture, turned to the lens, going softly with the head. It gives off its own colour, so the finished shot
shows the one asked for; the previz has the same tag in its place, a little paler (its view of the colours is softer).

- **Size.** `'small'`, `'normal'`, `'large'`, `'huge'`, or a number (1 is normal). The second line is two thirds of the first.
- **Room.** Say it before the shots: `close_up()` and `two_shot()` then leave some over the head, but not a `'close-up'`: that is the face, and
  the tag shows there only when the head happens to leave room. In every shot it is half a line clear of the head and the line drawn round it from the first frame to the last, whole in the picture, on its own side of another
  one's head and tag, above the subtitles, before a hand that is raised across it, and smaller when it has to be (down to 0.62). A shot with
  `camera_style()` has one size in all its views. Where that does not fit it is left out of the whole shot, and a
  line says which and why: `left out of shot 3 (no room over its head)`. A long name over one of two is the likeliest to go.
- **On a busy wall** a wider dark line holds the letters together: `rim=2`.
- **It turns over** to another one at a second of the scene: `nametag(baker, '???')`, then `nametag(baker, 'bruno', t=4.2)`.
- **The font** is one of this Mac, by its name (or a font file); no font file is in this repo. Without it Blender's own, which is free, takes its
  place and a `NOTE` says so; letters a font lacks come out as empty boxes, and a `WARN` names them. Only the letters' shapes go into the scene, so another machine opens the `.blend` as it is.
- The take json lists them as `nametags`: `who`, `name`, `second`, `font`, `shown` and `left_out` (`shot`, `first` and `last` frame, `size` or `why`).

## A thought over the head
```python
bubble(anna, prop_box('GIFT', (0.3, 0.3, 0.3)), t=1.2)           # after figure(), before the shots: pops up at 1.2 s and holds a thing of the scene
bubble(anna, 'pictures/beach.png', t=3)                          # then a picture of the film's; or 'empty': there, and nothing in it
bubble(anna, None, t=5)                                          # and pops away
```
A thought bubble goes with the head as a name does (`kit/bubble.py`), two dots leading down to it. Its paper gives off its own white; the thing in it is lit, shaded and
outlined in the film's look, scaled to fit whatever its size, its front to -Y, and turns a little.

- **`blur`** 0 to 1: how far out of focus what it holds is (0.4: one can still guess). A blurry thing is one small picture for each shot, taken before the take.
- **`size`** `'small'`, `'normal'`, `'large'` or a number; **`lean`** `'left'` or `'right'` of the head, left out: to the picture's middle.
- **Room.** In every cut it stands over the head and its name tag, off every face, inside the safe part of an upright picture (8 % free at the top, 5 % at the
  sides). Several in one cut are all of one size, one higher than its neighbour. It shrinks to 0.55; where that does not fit it is left out of the whole shot,
  and a line says so. `close_up()` and `two_shot()` leave no room for it: `thinking_shot(anna, 1, 5)`, after her bubbles, is a close view that does, her face in the
  lower two thirds.
- The take json lists them as `bubbles`. In a beauty run the thing needs a material of its own (`mat()`), as every prop does.

A thing of the scene that should have the characters' ink line without a bubble: `o['hh_lined'] = <its height in m>` on its mesh.

## Words in the room
A chapter's title in a picture frame of a place, and a word as large as the wall (`kit/titles.py`):
```python
R.picture('poster', 'pictures/beach.png'); R.fade('poster', 3.2)      # the picture bleaches to its bare paper, in patches; the frame stays
title_in(R, 'poster', 'THE LOST KEYS', number=2, t0=3.7, t1=4.5, font='fonts/hand.ttf')     # its number small, the words as large as they fit; '\n' breaks a line
shot('T2', 3.7, 4.5, in_frame=[], **frame_view(R, 'poster', 3.7, 4.5))                       # a camera that is moving from the first frame
R.fade('poster', 4.5, to='picture')                                   # the paper turns into the picture again; or to='#000000', or another picture's path
word_on('KEYS', (0, 2.2, 1.8), 3.0, tall=1.6)                         # thick letters before the back wall: their middle, how wide; spring=0.6: one by one
```
`font` is a file in the film's folder or a font of this Mac by name, as a name tag's; no font file is in this repo, so check the licence of the one you take.

## Things that pour in
Everybody writes at once: letters, chat bubbles, notifications or parcels come in on the figures, first one, then a few, then many (`kit/pour.py`):
```python
P = pour_in(t0=2.0, t1=5.0)                                       # letters, after the shots and the acting; they lie on the floor, the sofa and in laps
pour_in('chat', many=16, t0=2.0, t1=5.0, stay='air', texts=['hi!', '...', 'where are you?'])     # bubbles that hang round the heads, turned to the lens
pour_in(['parcels', heart], ways=['start'], start=(1.9, 0, 1.0))      # parcels and a thing of the scene, in turn, out of one point: a door slot, a phone
```
- **`what`** `'letters'`, `'chat'`, `'notes'`, `'parcels'`, a thing of the scene (it is copied, and is not there itself), or a list of them. **`who`** they pour in on; left out: everybody.
- **`stay`** `'down'`: they lie where they land. `'air'`: they hang in the picture, each whole and clear of everybody's body, ears and face, so it can be read. One that a later shot can't show like that is hidden in that shot. `'gone'`: each goes again after `hold` seconds. In the air 8 to 16 find room, on the ground 40 to 110.
- **`ways`** `'top'`, `'left'`, `'right'`, `'pop'` (it is just there), `'start'`. **`grow`** 0.5: few at first, then many; 1: evenly. Also `texts`, `font`, `colours`, `size`, `seed`.
- **Faces.** None is before a face in the shot that is on, on its way or where it stays, also after a cut; none flies through another, also of an earlier `pour_in()`. Parcels, things and all that
  hangs go round bodies and furniture; a letter slides past them. One that finds no room is left out, and a line says how many and why. It looks at faces only: a name tag or a thought can be covered. `faces=` and `ground=` say it yourself.
- **Ground** is what stands there at `t1`: a letter in a lap stays where it is when the figure gets up later. A grey take and the finished one may lay them a little differently, as laps differ.
- **Sound.** `P.lands` and the take json's `poured` say at which second each one lands.
- Nothing is simulated, so each frame is right by itself. All of one kind and colour share a mesh with the look's line in it.

`examples/moments/letters-pour-in/scene.py` shows it in 3.6 s.

## Everybody turns to one
```python
all_look_at(odd, 2.0)                           # everybody else turns to it from 2 s on, the nearest first, the last one half a second later, and stays with it
got = all_look_at(odd, 2.0, until=3.6)          # and from 3.6 s each goes on with what it did; got: {'ANNA': 2.4, ...}, when each one's eyes are there
all_look_at((0, 2, 1.4), 1.0, whom=[anna, ben], spread=0.2)     # two of them, nearly together, to a point; or to a thing of the scene
```
Say it after the acting (`kit/looks.py`): it goes over what each one does then, a talk or an idle too, and leaves everything before and after as it was. The shoulders come along with a large turn, so two on one sofa
look at each other; hands, feet and seat stay. Somebody who walks is followed. Past about 100 degrees round a neck ends, and a line names who doesn't get there: `turn()` them first. An animal turns by its own look, aims anew as the one goes on, and one that has no look is named and stays as it is.
`examples/moments/all-turn-to-one/scene.py` shows it in 3.2 s.

## Hooray, with confetti
```python
cheer(2.0)                                      # everybody's arms go up, no two alike, and confetti flies up from both sides and comes down
cheer(2.0, until=6.0, whom=[anna], bits=0)      # one of them, on and on, without confetti;   confetti(2.0, bits=300, ways='top') is the confetti alone, let fall from above
```
After the poses and the shots (`kit/cheer.py`). They play the movement `cheer`: `tools/blender/movement.py use cheer --film $FILM` first. A shot needs room for the hands; a line names the one that cuts them.
They hop a little as they do (`hops=False`: not), and an arm with a neighbour beside it goes up before the body. A head wider than the arms are long keeps the hands at about 30 degrees over the shoulders. No bit is before a face, in no shot, and none goes through anybody: over a crowd they come down behind the heads, and one that finds no way shrinks away before it gets
to a face. The others stay lying on the floor and the furniture. In a wide shot they are larger by themselves; `size` is times that. Also `colours`, `seed`, and `spread` for how nearly together the arms go up.
`examples/moments/hooray/scene.py` shows it in 5 s.

## A phone in the hand
```python
phone(anna, 'pictures/app.png')                                 # there from the first frame to the last, its screen to the lens
phone(anna, [(0, 'pictures/a.png'), (3.2, 'pictures/b.png')], t=2.0, until=5.0)     # the hands come up from 2 s on; at 3.2 s something else is on it; from 5 s they put it away
phone(anna, 'pictures/app.png', to=[(0, 'self'), (2.2, 'us')])  # she reads it, her head bent to it, and shows it to us from 2.2 s on
```
After the pose, the talk and the shots (`kit/phone.py`). The picture is an upright file of the film's; the phone takes its shape, and it shines in its own colours whatever the light. A picture that is cut a lot is named.
- **Who holds it how.** In both hands before the chest when both get behind it. Short or thick arms don't: then in one, clear of the body and the face, the other at rest, and larger, as the hand is. `hands=` says which (`'both'`, `'L'`, `'R'`).
  It is laid on the palm by the figure's own surface: shown, one sees the back of the hand with the phone behind it; read, it stands on the open palm. Two hands reach round its sides. Where no arm can hold it, the run stops with a line: it never floats.
- **Turned** to the lens of the shot that is on as it comes up, 35 degrees at most, and it stays so and goes along with the body: after a cut to another side, `to=[(0, 'us'), (4.0, 'us')]` turns it anew at 4 s.
- `size` 0.5 to 3; `at=(0.1, 0.2)` moves it to the figure's left and up, in arms. A line names a shot that cuts it. It springs up as the hand is up, small for a picture or two; from the first frame on (`t=0`) nobody sees it come. One paw turns far about its arm for it, all in the wrist, and fur can fold there in a pale line.
- The take json's `phones` has who holds one, in which hand, when, what is on it, and to whom it is turned.

`examples/moments/phone-in-hands/scene.py` shows it in 4 s.

## Backgrounds
A talker in a close-up needs no built set: `backdrop()` stands a picture or a plain colour behind the character, sized for every
shot of the scene. Call it once, after the last `shot()`. Two characters with a camera each work too, on a place
(wide as it is made) or a colour:
```python
backdrop(picture='locations/L01-bakery/L01-bakery-pick-r1-1.png')     # a path in the film folder
backdrop(colours='mint')                                         # the fallback: or peach, lilac, sky, butter; or ['#A0D5C4', '#5FA39E', '#E3F9E2']
```
Where the picture comes from, in this order:
1. **A place made here, free, in the film's own style:** a script of 20 to 30 lines with the blocks of `tools/blender/place.py`,
   from one of its examples (`places/bakery.py` indoors, `places/village.py` outdoors). This is the default for a scene.
   It says itself which side its light is on, and is wider than the frame, for cameras from several sides.
   **Look at the picture before you use it.** If the script fails twice, or the picture isn't a place anyone would know, use a colour.
2. **The owner's own photo**, when they give one: through `tools/blender/photo.py`, which turns it upright and leaves the original alone.
3. **A generated picture**, when they ask for one: paid, behind its card (`tools/fal/README.md`, A background picture).
4. **A plain colour**, free and never wrong: the fallback, or the owner's choice.

| Word | Meaning |
|---|---|
| `picture` | a png, jpg or webp in the film |
| `colours` | free: a gradient, a glow beside the head and a few large blurred shapes (square tiles in a style of crisp pixels). A name, or one to three `#rrggbb`: the base, the deep one (the lower edge, the shapes), the glow; what is left out is made from the base. For a blocky character whose cameras are more than some 30 degrees apart take `mint`, `lilac` or `sky`: `peach` and `butter` are close to its skin |
| `blur` | how soft, a share of the frame's height: 0 as it is, 0.005 a little, 0.012 soft, 0.03 only shapes. Left out, the style's: 0.012, or 0.002 where its textures are crisp pixels (`texture_filter` `Closest`). The camera's own depth of field comes on top |
| `flip` | the picture turned left to right, and with it the side the light comes from |
| `across` | which part of a picture wider than the shots need: 0 its left end, 0.5 the middle, 1 its right end |
| `light` | `'left'` or `'right'`: the side the light is on in the picture as the file shows it (`flip` turns it too). A `place.py` picture knows its side. For a photo or a paid picture say it when you can see it; left out, it is measured, and the run says when that was a guess |
| `distance` | metres behind the farthest point a shot aims at (1.8; at least 0.5). Farther is softer, and moves less when the camera does |

The previz shows a plain grey plane; the beauty run paints it. It gives off its own colours: no light, exposure or view
transform changes them, and it casts nothing on anyone. The look reads its light (`background.light` in the beauty json): the key
comes from the cameras' side, 30 to 60 degrees toward the picture's bright side, in a hint of its colour (the look brings it to
at most 36 degrees from where the faces look) (with a plain colour, away
from its glow). So that a pale head stands out, a soft style gets the picture's mid tones at half their brightness; its lights stay.

It is refused, in the previz already, when a shot or a move would show past its edge (`shot 3 at 4.20 s would show past the
backdrop's edge`: that camera is too far round from the others: bring it nearer, render the place wider with `--wide 2.5`, or use a colour) or when the picture is too small (with the size it needs; it may be
stretched to twice its size, and to four times under a blur: render the place larger with `--size 2`, or use a colour). A `shot()`
after `backdrop()` is refused too. A figure that walks, or a camera that goes round it, needs a real set: a place.

## Places
A place is a real 3D set that whole scenes play in, and that another film can use too (#235): characters sit on its sofa and hide behind
it, the cameras look at it from every side, and it can be changed (the time of day, a colour, a party or none).
```python
R = room('living-room', time='evening', sofa='#2f7f86')          # $FILM/places/living-room/, with these changes
sit(anna, 0, R.seat('sofa-2')); stand(ben, 0, *R.mark('middle'))  # its seats, tops (R.top) and marks, by name
shot('1', 0, 2.4, in_frame=['ANNA', 'BEN'], **R.view('wide'))     # its camera places, quick to jump between
close_up(anna, t0=2.4, t1=4, alone=False)                         # alone=False: the others stay in the room behind her
R.picture('poster', 'locations/poster.png')                       # a picture of the film's on the wall
```
- **Making one:** write `$FILM/places/<name>/set.py` with the blocks of `tools/blender/realset.py` (`examples/place/set.py` is a small one
  to copy), then build it, which writes `built/<name>.blend` and `.json`; again for each set of changes and after each change to `set.py`:
  `<blender> -b --factory-startup --python-exit-code 1 -P tools/blender/build_place.py -- --film $FILM --place <name> [--changes '{"time": "day"}']`.
  `room()` names this command when there is something to build.
- **A scene never runs `set.py`.** It loads the built file as data, as it loads a character's model, and takes any driver or text out of it. The file has to be
  the one that was built from the folder as it is now (every file in it but `built/`), or `room()` stops and says how to build it. So the building tool doesn't go through
  `blender_run.py`, nor through the Mac's job runner, where nothing git does not know may choose what runs (`scripts/blender-runner/README.md`).
- **Previz and finished shot load the same file,** so a seat or a mark is in both where it is in one. The previz shows it grey.
- **Light:** the place's lamps light the room, the look's key lights the characters, with a hint of the room's colour in it. They throw their shadows in the
  room. Behind one or two in a close view the room is a little darker (`QUIET`), so the faces are the brightest thing;
  in a `shot()` of your own say so: `R.light(0.6, '3')`.
- **What stands in the way** of a face, or right before the lens, a wall or a lamp, is out of that shot alone, and a line says so; so is another
  character in a `close_up(alone=False)`. What somebody hides behind stays, for who stands at one of the place's hiding marks (`R.hides`).
  `R.keep('sofa', '3')` and `R.hide('plant-1', '3')` decide it by hand. A film's picture goes with the wall it hangs on.
- **Moving a piece:** `R.obj('floor-lamp').location.x -= 0.4` takes all of it along, its light too; its seats and marks stay where `set.py` put them.
- One place a scene, and no `backdrop()` in it. `examples/place/g_place.py` shows a place from every kind of camera. A party room with 33 lamps and three
  characters took under a second a frame at 1080x1920 on the owner's M4 Max. Tested by `test_places.py`.

## A scene script (complete minimal example)
`film.json` holds a kitchen like the one above (door, window, table, chair, fridge, the window light and a lamp) and the cast
`ANNA` 1.68, `BEN` 1.84; the files are `examples/minimal/`.
```python
import os, sys; sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))); from kit import *

setup('G01', 6.0, title="You're late")                     # -> <film>/previz/G01/, 6 s
R = room('L01')                                            # the kitchen from film.json
anna, ben = figure('ANNA'), figure('BEN')                  # heights from the cast

sit(anna, 0.0, R.seat('chair'), hands='lap')               # at the table, facing south (the chair's facing)
look_at(anna, 0.0, (0.8, 0.0, 1.7))                        # watching the door
stand(ben, 0.0, loc=(0.8, -0.7), facing=90)                # outside the door, facing in
R.open_door('door', 0.3, 0); R.open_door('door', 0.9, 95)  # he pushes it open
walk(ben, [(0.8, -0.7), (0.8, 0.7), (1.45, 1.15)], 0.6, 3.2)
turn(ben, 3.2, 3.6, 45)                                    # to face her
look_at(anna, 3.4, eyes_world(ben, 3.4))
look_at(ben, 3.6, eyes_world(anna, 3.6), hold=6.0)
idle(anna, 3.4, 6.0, head=False); idle(ben, 3.6, 6.0, head=False)

eA, eB = eyes_world(anna, 4.2), eyes_world(ben, 5.5)
shot('1', 0.0, 3.4, 84, (3.8, 0.2, 1.6), (1.2, 1.4, 1.0), in_frame=['ANNA', 'BEN', 'DOOR'])
shot('2', 3.4, 5.0, 47, ring(eA, 235, 1.1), eA, in_frame=['ANNA'], fx=0.25)
shot('3', 5.0, 6.0, 63, (3.5, 2.2, 1.55), eB, in_frame=['BEN'], move=dict(pos=(3.2, 2.05, 1.55)))   # a slow push in
run(lines=[dict(who='ANNA', text="You're late.", t=[3.9, 4.6])],
    moves=[dict(who='BEN', what='comes in through the door and stops at the end of the table', t=[0.6, 3.2])])
```
A film's scene script lives in `$FILM/previz/scenes/` and reaches the kit five folders up:
`import os, sys; sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../../../tools/previz'))); from kit import *`
(the example's own first line reaches it from `examples/minimal/`). `run(panels=[(shot id, t, caption), ...])` picks the panels
(default three per cut, captions written from the moves and lines under way); `points={name: point}` feeds `--project`;
`extra={...}` adds keys to the take json; `header=` overrides the board header.

## Modes and flags (one mode per invocation; OUTDIR = `<film>/previz/<G>/`)
| flag | output |
|---|---|
| `--check [--shots 1,2]` | three frames per cut -> `check/shotNN-<id>-<t>.png`, the in_frame check, the sight check (named faces covered or too small, hands in use out of frame or covered: `SIGHT CHECK ok` or WARN lines), `<G>-previz.blend`. Sheet: `.venv/bin/python tools/previz/sheet.py <check dir> <out.jpg>` |
| `--panels [--version v1] [--only 1,3] [--panel-start N] [--panel-times "id:t,..."]` | `storyboard/<version>/panels/NN-shot<id>-<t>.png`, `panels.json`, `board.json` (written unless a hand-made one is there), the shots file |
| `--plate <id> <t>` | the empty set through that shot's camera (figures and what they hold hidden) -> `plates/`, with the camera beside it (`<plate>.json`: position, yaw, pitch, lens) for views.md |
| `--project <id> t1,t2` | prints `PROJECT {...}`: where each figure's head and hips and each `points` entry land (x, y from top-left 0..1, depth); an own rig's are its look bone's head and its root bone |
| `--mannequin [--mq-time t]` | close-ups and full views of every figure at t, the set hidden -> `check/mq-<name>-<view>.png` |
| `--facts` | only the scene's facts -> `<G>-facts.json` (nothing rendered, fast lane; `--check`, `--panels` and the take write them too) |
| `--shots-file` | only the shots file |
| `--build` | only builds the scene (and, with `reuse=True`, saves it for the next runs); prints `BUILD DONE` |
| (none) | the take: `<G>-previz-take-N.mp4` (crf 18, yuv420p, faststart) + `.json` + the .blend + the shots file |

`--project`, `--shots-file` and `--build` render nothing and run in the wrapper's fast lane.

With `--beauty draft|final` a run renders the film's characters and writes to `beauty/` only (Beauty runs, below); it takes
no `--panels`, `--plate`, `--shots-file` or `--grey`.

With any mode: `--grey` (every surface one grey, every light and glow white, the lighting's shape kept: the boards for the
video model), `--res <short side>`, `--samples <n>`, `--exposure <EV>` (beats the room's and the script's).

## Beauty runs (`--beauty draft|final`)
A Blender film's own picture: the same scene script, shots and moves as its previz, with the characters pinned in
`blender/cast.json`. `kit/beauty.py` holds all of it.
```bash
.venv/bin/python tools/previz/blender_run.py $FILM/previz/scenes/S1.py -- --film $FILM --beauty final
```
- **Size and samples:** `draft` is 480p and `final` 1080p (the short side), with the film's style's `samples_draft` or
  `samples_final`. `--res` (an even number) and `--samples` win. The film needs its frozen style (`tools/blender/style.py copy`).
- **What it writes,** all in `previz/<G>/beauty/`: `<G>-beauty-<n>.mp4` (H.264, BT.709, no sound yet) and its `.json`,
  the `.blend`, `<G>-facts.json`, and `check/` for `--check` and `--mannequin`. Its last line is `WROTE <the mp4>`. Each run
  takes the next number, two at the same time too. A final keeps the scene it came from, `<G>-beauty-<n>.blend`; the drafts
  share `<G>-beauty-draft.blend`, and `--check` saves none.
- **The frames** (`frames-<n>/`) are deleted only when the mp4 has every one of them and the record is written. When a frame
  is missing or damaged (a full disk), no take is made: the run stops with one line and exit 1, and the frames stay. A run
  is refused before it renders when the disk hasn't room for its frames, uncompressed. A run that was stopped leaves its
  frames; the next one names the folder and its size.
- **What it leaves alone:** the previz takes, facts, `.blend`, boards and plates, and the generation's shots file. No tool and
  no page takes a beauty render for a previz take: they read `<G>-previz-take-<n>` in `previz/<G>/` itself.
- **The record** has the previz take json's shape, so `tools/blender/dialogue.py --from <beauty json>` reads it, and a
  `beauty` block: `level`, `style` (`id`, `version`), `cast` (`{TAG: {cid, version, rig}}`), `background`, `look`, `lipsync`
  (`{mode, cues}`), `samples`, `size`, `render_s` (the frames' seconds) and `blend` (film-relative). `style`, `cast`,
  `lipsync` and `blend` are as `record_sent.py --settings` takes them. `built_from` holds the scene's files as they were for this run.
- **Nothing grey is rendered.** Before the first picture a run is refused, and the objects named, when something would show
  with one of the kit's greys on its faces or with no material on them: a room, a prop, a figure with no pinned model, a
  grey thing that a collection, particles or geometry nodes repeat. What is hidden for the whole take doesn't count, nor
  does a slot no face uses. It looks at each shot's first and last frame, and at the first frame each thing shows.
  ```
  previz kit: S1: grey stand-ins would show in the beauty render, so nothing is rendered:
    L01-floor
    CASE: CASE-box
    ANNA: ANNA-skull, ANNA-face, ANNA-jaw, ANNA-chin and 42 more
  ```
  `--facts` and `--project` render nothing, so they work on such a scene.
- **Not yet: a scene with `location()`.** A location's shared file brings its figures in grey, pinned or not, so such a scene
  is refused with that reason, and a beauty run never builds the file. Build a scene for a beauty run without it.

`examples/beauty/g_line.py` is the smallest scene that runs both ways, `examples/beauty/g_take.py` one a take can be made of
(`tools/blender/take.py`): a recorded line, two shots.

**The call points.** Before the first picture `prepare()` calls three functions, each in a file of its own, in this order:

| file | puts on | returns, for the record |
|---|---|---|
| `kit/backdrop.py` `apply(B)` | what stands behind the character | `background` |
| `kit/style.py` `apply(B)` | the style's materials, outline, lights and colour | `look` |
| `kit/faces.py` `apply(B)` | the mouth and the blinks | `lipsync` |

One with nothing to do returns `None` (a scene without a `backdrop()`). `B` gives them the level, the style, the size, the samples, the scene's id and generation
folder, the clock, the lines, each character's model with its meshes, and what the ones before returned; one refuses with
`raise Refused('<one plain line>')`. The full list is in `kit/beauty.py`'s doc. A look is changed in these files, never in
`output.py` or `core.py`.

### The look
`kit/style.py` puts the film's frozen style (`tools/blender/README.md`, Styles) on the scene. Its doc has the how; what to know:
- **The light is the style's,** not the script's: the scene's own lamps, suns and candles go out (the record's `look.lights_off`
  names them). One sun as the key, from the backdrop's bright side when `kit/backdrop.py` gives one, else from the lens's
  right, and at most 36° to the side of where every face looks, so a talking face is mostly lit. It stays where it is through
  the cut. **One light can't do that for two who face each other,** in singles or side by side: it then comes from the
  cameras' side, both are lit alike with a shadow side each, and the run names each shot and face with its angle (the
  record's `look.key.far`). Who turns more than 60° away from the light within a shot is named too (`look.key.turns`); the
  light doesn't follow. The view's exposure is left at the script's: leave it at 0 (the run warns, by shot, when it isn't).
- **A face turned to the lens shows its texture's own colours,** a little under white, so skin is not blown out. Before a bright
  backdrop a character with no ink line (`flat`) is lit up to a quarter less, or its lit side would melt into it.
- **White cloth is white.** A generated texture has warm light painted into it: cream whites and orange skin, close to each
  other. `white_balance` takes it out by the whites it finds: bright, cream or grey, and not the colour of the face's own
  skin, so light skin stays as it is. It goes no further than the skin can bear (three quarters of its warmth stay), and a
  character with hardly any white, or whose face has no colour to read, is left alone. A large correction is printed.
- **Faces:** the mouth card and the lids take the skin's colour and its shading, with no outline. On a blink a moulded eye
  sinks behind the skin (the body's shape key `look_shut`, driven by the lids' `hh_blink`) and the lid lies flat on the face.
  A mood's patch over an old brow works the same way, with the drawn brows on it (`tools/blender/README.md`, Faces, The moods).
  With `toon`, a painted eye with no light in it gets two small ones, on the key's side. A face drawn in pixels gets none, and
  its mouth keeps its crisp edges, in a soft style too: a blocky character as a guest in a cute film.
- **The outline** is drawn round the silhouette and at folds deeper than about 1 % of the character's height (the style's `outline.fold`), not round
  see-through faces (a visor, the clear parts of a cut-out): decided face by face, so a small hole costs only its own line.
  The run names what goes without one and how much of it (the record's `unlined`, by character).
  **Drawn by hand** (the style's `outline.uneven`, `outline.redraw`): the width changes along the body, stays with it as it moves, and
  is drawn anew every so many frames, on the outline alone: the body's own mesh never trembles, so what is measured on it stays
  true. The record says it (`look.drawn`), and the judge is told. A character that is a drawing itself names its black materials:
  **`line`** (`line`, `line-arm`) for a stick arm, a leg or a mouth's line, modelled as a tube as thin as you like, which is made as wide as the
  outline and trembles with it; **`ink`** (`ink`, `ink-eye`) for what is black already and gets no line round it: a dot of an eye, the
  inside of a mouth. Only the word
  itself counts (not "Line green shirt"), the run names the parts it took, and in a style with an even line the two names mean nothing.
  Through a hole in a hollow
  body the ink of its far side shows, dark.
- **Drawn, not lit:** a part that should keep its own flat colour in light and shade (a drawn eye, the inside of a mouth) has a material with a black
  base colour and its colour or picture in the emission. The look leaves it as it is, and it doesn't count as skin. A face that is drawn so altogether (a flat
  doodle's) can't be burnt out by any light, and the checks don't ask.
- **A colour is read** from the image behind a material, with a tint on the way. A material whose colour can't be read keeps
  its own shader, and the run names it (`look.unshaded`). A texture whose picture is missing stops the run.
- **A film frozen in an older version of its style** keeps that look. The run says so before it renders, with the keys that
  differ and the command that brings the film up to date, and the record has it (`look.newer_style`).
- **Left alone:** the backdrop, things that glow, a character's own materials with `principled`.
- **What it can't mend** in a generated model: flecks where the texture's pieces meet, and shadows painted into the texture.

Look at it, and measure it, on stills before you render a take:
```bash
.venv/bin/python tools/previz/blender_run.py tools/previz/look_check.py -- --film $FILM --beauty draft --behind mint
```
`previz/LOOK/beauty/check/look.png` shows the character close, turned and chest-up, each at rest, mouth open and eyes closed.
A line a still gives its numbers, and the run ends with exit 1 when one does not hold: face skin blown out at most 1 %; the
head standing off what is behind it (below); less fine detail behind than in the face; the chin above 65 %
and the head's top below 8 % of the frame. `--backdrop` takes a picture in the film folder or a colour of `kit/backdrop.py`,
`--behind` a plain colour (`r,g,b`, or two, top and bottom: `r,g,b:r,g,b`), `--light` where the light comes from.
`--set materials.saturation=0.8` tries a style's key without changing the film's, and `--times 16,64` times a frame.
`--who ANNA,BEN --shots two` puts two in the frame, the first one speaking; each number is then the worse one's.

**How far a head must stand off** is one distance in OKLab, where lightness and colour together are as far apart as they look:
the middle one along the head's left edge, its right edge and its top, each 0.085 at least, so a head that melts on one side
doesn't pass by its other. The colours compared are the head's and the background's own, a little way in from the edge, with
an ink line left out: it is neither's, and a style without one is held to the same.
- **Why 0.085:** brightness alone was the first measure (0.10 of the picture's own scale), and it failed a peach head on a blue
  sky. 0.085 is that same step between two greys, so nothing got easier for a head that differs in brightness only. Stills made
  to fail do: the blocky baker close before its own skin colour, a tan, a pink and a warm grey came to 0.041 to 0.080.
- **The floor for lightness** is 0.04, over the whole edge, for a dim phone and for eyes that see colours otherwise: with the
  stills turned grey, an edge at 0.021 or 0.030 was gone and one at 0.057 still there.
- **What fails here** wants another colour behind the head, or a deeper one. A rim light does not help a flat face seen from
  the front (tried on the blocky one). A pale character needs more care: the Meshy test baker, close on mint, comes to 0.076.
A background counts as too busy only when it has more fine detail than the face and is not calm in itself (`busy`, 0.01: a
picture blurred by 4 pixels of a 1080 frame is under it). The limits and the measuring are in `kit/stills.py`.

**After a change to `kit/style.py`** run the check that reads the look back in Blender: settings, light, nodes, materials and the
outline's real width, on a small scene of its own. It renders nothing, needs no film, and takes some 20 s. The gates have no
Blender, so neither this nor `look_check.py` is in them.
```bash
.venv/bin/python tools/previz/blender_run.py tools/previz/style_check.py
```

Seconds a frame at 1080x1920 on the owner's M4 Max, one character and a plain backdrop, the frames written as PNG:

| samples | cute (toon, outline) | blocky (flat) |
|---|---|---|
| 16 | 0.56 to 0.92 | 0.36 to 0.65 |
| 32 | 0.87 to 1.09 | 0.76 to 1.13 |
| 64 | 1.37 to 1.83 | 1.81 |

The lower numbers are 3 s takes, the rest 12 frames of a still; what else the Mac does counts as much as the samples do, and
0.2 to 0.5 s of each frame is its PNG. The shipped
styles render finals at 16: against 64 the still differs by 0.2 of 255 on average, and nowhere by more than 8 at a phone's
width; a moving take flickers no more. `--samples 64` is there for a still, or for grain in a wide soft shadow. `examples/beauty/g_turn.py` shows the look
in motion.

**The mouth and the blinks** (`kit/faces.py`) need nothing in the scene script. A scene with lines needs its dialogue track
and its mouth cues first, made from its previz take:
```bash
.venv/bin/python tools/blender/dialogue.py --film $FILM --id S1 && .venv/bin/python tools/blender/lipsync.py --film $FILM --id S1
```
- **The mouth** shows, on each frame, the cue at the frame's middle, as the model's own `face.shapes` draws it: an image on
  its mouth card, or a mix of its shape keys. No shape shows for fewer frames than the style's `face.min_hold_frames`: a
  shorter one goes, or takes a frame from its neighbour, whichever stays nearer to the cues, and the pressed lips of an m, b
  or p always stay. Outside a line's `sound`, and on a character without a line, the mouth is at rest.
  Two figures with one model each say the lines that name them (`who`).
- **The blinks** come 3 to 6 s apart and last 3 frames at 24 fps. The scene's id and the character are the seed, so the same
  scene always blinks the same. A blink goes to a pause when there is one near, keeps off a wide-open vowel, a cut and the
  scene's first half second, and two characters never blink within a quarter of a second of each other. A scene of 3 s or
  more has one at least. `face.blink: false` in the style turns them off, and a model with `blink: none` has none.
  Lids that come over the painted brows (a pixel face's brow stands on its eye) have the drawn ones on while they are shut, on a
  face that has them (`face.brows`, `tools/blender/README.md`): else the brows would go with the eyes.
- **Ears and a tail move along by themselves** (`kit/trails.py`) on a model whose record names them (`rig.trails`; `rig.py --path C` finds them:
  `tools/blender/README.md`, Rigging, Path C). A scene does nothing for it. Each bone hangs on a damped spring, so it comes a little late when the body
  speeds up or stops; there is a small sway, and now and then an ear twitches. What is felt (`feel()`) leads them, as strong as it is: sad and crying let the
  ears down and the tail hang, happy and laughing raise the ears and wag the tail, anger lays the ears back, surprise raises them and holds the tail still. Ears that hang already stay down when it is sad, and a short round tail wags only a little. Loose hair that `rig.py --trail hair...` named swings along and feels nothing. Nothing jumps: the spring follows the body's path
  evened out over half a second, and a bone bends only a few degrees off its place however fast the head turns. What stands clear of the head, the torso and the
  thighs at rest does not go into them, and nothing goes under the floor (z 0): the chain is bent only as far as there is room, and gets there slowly, before it is needed. So who
  lies down on the side the tail is curled to has it straighter behind meanwhile. They don't know the furniture or the character's own arms: look at a sit.
  The same scene gives the same movement. The run says which moved, and the take json has it (`rigs.<KEY>.trails`: the chains, the bones, `fastest_deg` from one
  frame to the next, a few degrees, and `deepest_mm` too deep, about 0). The grey previz has no ears and no tail, and a model without `rig.trails` renders as it did.
  How stiff, how far and what each feeling does are the tables at the top of the file (`KINDS`, `FELT`). Tests: `test_trails.py`.
- **What a figure feels** (`feel()`, `kit/moods.py`) shows on its own face, which got its moods from `face.py`
  (`tools/blender/README.md`, Faces):
  ```python
  talk(baker, LINES)
  feel(baker, 'angry', 0.0, 3.0, ease=(0, 0.25))                # there on the first frame
  feel(baker, 'sad', 3.0, 8.0, much=[(3, 0.3), (6, 1)])         # a little at first, all of it at 6 s
  ```
  It is all there from `t0 + ease` to `t1 - ease` and gone outside; `ease` may be a pair, in and out. `much` is 0 to 1, or
  points in scene seconds, eased between them. Two that touch go from mood to mood, not by way of rest; where two overlap, the
  later call wins. The brows follow every strength (in halves in pixel art). From half on, the mood has the mouth and the eyes too
  (on a shape-key face its own expressions follow every strength, all of them):
  its mouth in the pauses, its own shape for each letter (`face.moods`' `shapes`), and in a laugh the shut eyes, where no blink comes.
  `'cry'` weeps: the water gathers on the lower lids, then drop after drop runs down, one eye half a second behind the other (less in a short cry: both weep). When it ends, the drop
  under way runs down and dries, up to two seconds into what comes next; who cries on the first frame already has tears. A face made before
  there were any cries without them, and one line says so; one from before there was a cry looks sad for it, and `face.py --again` gives it both.
  `'surprised'` is high brows and a small round mouth. A shape-key face from before there was a surprise gets it from what it has (`moods.whole()`): the brows of its happy and its laughing
  face at once and its own `oo` in the pauses, with no new version. That is a mild one, without brow shapes it hardly shows (only the `oo`), and one line says which: who has to look shocked needs `mood_surprised_` keys of its own (`_brows`, `_eyes`, `_rest`, `_mouth`). A drawn face gets it from `face.py --again`. It keys no body: that is `talk()`'s and the poses'.
  In a shot in which it feels something the drawn brows stay on from cut to cut, at rest where the old ones were: a moulded brow
  would pop into a drawn one in the middle of it. No blink comes within a quarter of a second of a laugh's shut eyes.
  A previz says that it shows in the finished take; a grey figure and a face without that mood keep the face they have, and one line says so. `examples/beauty/g_feel.py` says one of the
  film's recorded lines in each mood.
- **To check a face on a new model,** `examples/beauty/g_face.py` has it say the film's recorded lines close up, then reads
  the mouth and the eyes back from the scene, frame by frame: `FACE CHECK ok`, or what is wrong. It makes a scene of its own:
  give it an `--id` the film doesn't use (`S99`), and delete `previz/S99` and `generations/S99` after.
- **Refused before anything renders:** a scene with lines and no dialogue track; a track made for other lines, recordings,
  times or length than the scene has now, or before a line was recorded again; a speaker without a cue file, with a broken
  one, with one of an older track or without one of its lines, or whose model has no mouth (a jaw bone isn't played yet). A
  line said by a character with no model in the scene plays off screen, and the run says so.
  ```
  previz kit: S1: BAKER speaks and has no mouth cues (S1-mouth-C01.json): run tools/blender/lipsync.py --id S1
  ```

## What it writes
- **Take json** `<G>-previz-take-N.json`: `generation, take, fps, frames, duration, ratio, res, grey`, `shots` (per cut: `id`,
  `name`, `camera`, `t0`, `t1`, `in_frame`, `diag_fov`, `vfov`, `hfov`, `lens_mm` (24 mm long-side sensor), `lens_ff_mm`, `cam`,
  `yaw`, `pitch`, `handheld`, `board`, `move`), `shot_plan` (`label, cam, t0, t1`), `moves` (`who, what, t`, sorted by start),
  `lines` (`who, text, t`; the pre-submit check compares the words), `script`, plus `extra`.
- **Facts** `<G>-facts.json`: per cut, at its start, middle, end and every panel time, each figure's head (place in frame, size,
  covered or not and by what), its look (the angle between face and lens, screen left / right, whom it looks at), each hand (in
  frame, covered, raised, holding; a held prop's gap), body parts inside furniture, figures cut by the edge; per shot the subject,
  the size, the lens, the camera and its move; the lines, moves and panels; `built_from` (the hashes of what the scene was built
  from). The take json and `storyboard/vN/built-from.json` keep `built_from` too, so a stale take is found. A scene with `feel()` has its calls in its take json, `feels`: `take_check.py` works the mouths out from them, and `judge_pack.py` names the mood over each mouth it shows. A scene with `talk()` has `heard` in its take json: each line it acts,
  and the sound it heard then.
- **Shots file** `<G>-shots.json` in the generation's folder, found as the pre-submit check finds it: `generations/<G>` if it
  exists, else `blocks/<G>` if it exists, else a new folder under `generations/` (or `blocks/` when the film has no `generations/`):
  `{"duration": s, "shots": [{"id": "1", "t0", "t1", "in_frame": [...]}]}`, merged by id into an existing file (its other keys
  kept; ids this previz no longer has move to `retired_shots`). The pre-submit check (`tools/prompts/check.py`) reads it.
- **Storyboard pages:** `.venv/bin/python tools/previz/storyboard.py $FILM/previz/<G>/storyboard/<version>` turns `board.json` +
  `panels.json` into `page-N.png` (3300x2550, three panels a page in one row, sized for the film's ratio).
  `board.json` = `{"header", "ratio", "shots": [{"shot", "camera"}], "captions": [{"n", "caption"}]}`; every panel `n` needs a
  caption and every panel's shot an entry. Edit it by hand freely: once it no longer says `"generated_by": "previz kit"`, the
  kit keeps its words, but writes the camera lines again from the scene (a shot entry with `"camera_by_hand": true` keeps its own).
  A new version starts from the newest earlier hand-edited board (`kit/board.py`, by `--panels` and by `storyboard.py` when the
  folder has no board.json): the layout note and header kept, a caption carried only to the panel of the same shot and time and
  marked `"carried_from"`, which `precheck.py` reports until it is written again from the new frame and the mark deleted.
- **The whole film:** `.venv/bin/python tools/previz/assemble_film.py $FILM --generations G1,G2,...` stamps every generation's latest take
  (shot labels, dialogue captions) into `<film>/previz/film/<PREFIX>-previz-film-vN.mp4` (+ json) and gathers the latest
  storyboard pages into `<PREFIX>-storyboards-vN.pdf`, at the film's ratio. There is no default list.

## A location's views: the worked example
`examples/views/L01_views.py` is a location's views script, with a made-up walled courtyard as its room
(`examples/views/L01-room.json`). Copy it to `$FILM/previz/scenes/L0N_<name>_views.py` and change the cameras, the colour table
and the key points to the location's own; a film's copy builds its room from film.json (`room('L0N')`). It adds what the kit
has no mode for:
- `MASTER`, `TOP`, `FRONT`, `BACK`, `EAST`: the view cameras, every render 16:9 (set after `setup()`, for this location only);
  `TOP` is orthographic, straight down, north at the top. Thin dark outlines on every edge (Freestyle).
- `--plate <id> 0`: the kit's own plate, the empty room through one camera, to `$FILM/previz/L0N/plates/`.
- `--colour`: flat material colours by a table of object-name prefixes (`COLOURS`; an object with no colour is reported), a sky
  seen by the camera only, standard view transform.
- `--iter <name> --cams <ids> [--proj] [--grey] [--outsub <folder>]`: stills through the named cameras into `check/iter-<name>-<cam>.png`
  (or `<folder>/cam<id>-<name>.png`, never overwritten); `--proj` prints `PROJ <cam> <point> <x> <y>`, where each key point
  (`KEYS`) and the horizon land, in pixels at 2560x1440, to compare with the same points on the picture scaled to 2560 wide.
```bash
PY=.venv/bin/python; V=$FILM/previz/scenes/L01_<name>_views.py
$PY tools/previz/blender_run.py $V -- --film $FILM --res 1440 --samples 16 --plate FRONT 0
$PY tools/previz/blender_run.py $V -- --film $FILM --res 1440 --samples 16 --iter fit1 --cams MASTER,TOP --proj
$PY tools/previz/blender_run.py $V -- --film $FILM --res 1440 --samples 16 --colour --iter colour --cams MASTER,FRONT,BACK,TOP --outsub plates-colour
```
Run it only with `--plate` or `--iter`: any other mode writes a take and a shots file under `generations/L0N/`.

## Measuring a stage
`.venv/bin/python tools/previz/timing.py <film's session>.jsonl [--from ISO] [--to ISO] [--split ISO] [--runs] [--json out.json]`
reads the film's main thread and its sub-agents (`<session>/subagents/agent-*.jsonl`) and prints, per scene, every Blender run by
kind with its wait and run (from the wrapper's last line, else from the tool calls and the files' times), agent time, QC rounds
and scores, and the stage's totals; `--split` compares the runs before and after a time. Read-only. The session files are in
`~/.claude/projects/<the studio folder, every / and . turned into ->/`.

## Before the critic: the free checks
After every change, in this order (each takes seconds):
1. `blender_run.py <script> -- --film $FILM --facts` (or the `--check` / `--panels` / take that is due: they write the facts too).
2. `.venv/bin/python tools/previz/precheck.py $FILM <G> --write`: writes the kit's line into every shot of the scene file
   (`*Previz numbers (kit, <time>): size of SUBJECT (n frame heights; of a big head, how much of the frame its face fills) · lens · camera place, height, distance, facing, tilt, move ·
   in frame: who, where · who looks where*`, replaced on every run; the builder writes only what numbers cannot say) and the
   board's camera lines, then prints the checks: `size` (the size against the scene file's word), `sight` (named faces and hands
   in use in frame, big enough, not covered; an unnamed figure cut by the edge), `lens` (a face under 5° off the lens the shot
   does not ask for), `line` (screen sides kept across a cut and across the seam from the scene before; two people who look at each
   other look opposite ways), `reach` (a held prop within 6 cm of the palm), `inside` (no body in furniture), `timing` (each line's
   words at the scene file's "n words a second", else film.json `speech_wps`, default 2.6; a move mostly off screen), `panels`
   (the panels of a shot that show an action differ), `claims` (every screen left / right in the shot text and the captions
   checked by projection; names in "In shot" the camera never sees; film.json `"aliases": {"the captain": "MAREN"}` lets it read
   the text's names), `plate` (a shot off the plate its view was painted over), `stale` (the take or boards older than a change to
   what the scene is built from), `carried` (captions not yet written again), `moments` (a Blender film's scene file has no `Moments:` line: a reminder). Exit 1 with any WARN but that one; `--json <out>` keeps the list.
3. Write the captions again from the new frames (never patch them), run `precheck.py` once more, then the critic.
- `.venv/bin/python tools/previz/views_cams.py $FILM --write [--plates-from <film folder>]`: the camera of every painted view's plate
  in a Camera column of `locations/views.md` (from the plate's own record, else from the take nearest in time, marked "~").
- `.venv/bin/python tools/previz/qc_recheck.py $FILM <G> [--qc-dir <folder>]`: every miss an earlier QC round marked fixed, in
  `<qc-dir>/previz-<G>-fixed-misses.json`; the critic of round 2 and on looks at each first, and a miss that is back keeps its
  id, open and `"reopened": true`.

## Left for later
- **One trip for several modes**: one Blender run doing `--check --mannequin`, or `--take --panels`, on the scene it built. With
  reuse a second trip costs about a second of opening, so this matters less than it did.
- **Colour plates, fitting renders and a plan legend in the kit itself**: today they live in the views example.

## Known limits
Mannequins are blockouts: no finger curl (props ride the fist), no face animation, no hair or clothing; the eyes are dots fixed in
the head (a look is the head's turn). precheck's text reading is a heuristic: it reads "screen left / right" phrases and names,
and says what it found; a claim it misreads is a false alarm to ignore, not a reason to rewrite good text. IK elbows and knees
follow their poles; an extreme reach can flip an elbow (key the pole). Round and arched openings are boolean cuts in a straight
wall; walls must be axis-aligned to be named by compass (a numbered wall works on any outline). Screen-traced reflections only
mirror what is on screen. 16 samples leave soft-shadow grain.
A shot aimed at a hard-coded world point does not follow a figure's height: aim at `eyes_world(fig, t)` (or focus on the figure)
so a short or tall character stays in frame; the facts say when it leaves a hard-coded one. Measured on the mannequin and on
fitted figures (`tools/blender/figure_check.py`): a chibi whose hanging hands are at its belly (the old cute style's fixture) cannot reach its lap: its lap hands
stay that far above the thighs, with a WARN (figure_check calls it `out_of_reach`). A forward lean to reach it is a
possible follow-up.

Arched openings (`"shape": "arch"`) did not cut the wall in a test of the views example (the rectangular and round cuts did):
check an arch in a render, and use a rectangle if it is missing.
