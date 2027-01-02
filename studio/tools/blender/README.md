# tools/blender

The Blender route of a film: which films render in Blender, and the look they render in. Standard library only; run
from the studio folder with `.venv/bin/python`.

- `film_video.py`: a film's video route from its brief's `- Video:` lines, as the app reads it (`src/lib/video.ts`).
  `film_video.py <film-folder | brief-file> [--scene <G>] [--json]` prints `blender, style blocky` or `higgsfield`.
  Tested by `test_film_video.py` and the app's `scripts/video-backend-test.ts`.
- `style.py`: the styles (below). `style.py list [--json]`, `style.py check <id | path>`,
  `style.py copy [<id>] --film <film> [--replace]`. Later tools read a style with `style.load(id)` or
  `style.load(None, film)`, which returns it complete (every default filled in) or raises `StyleError`.
- `movement.py`: movements by name that any person can play (Movements, below). `movement.py check <name | path>`,
  `movement.py use <name> --film <film> [--replace]`. Tested by `test_movement.py` and the app's `scripts/blender-movements-test.ts`.
- `moment.py`: things that worked in a film, found by what they say (Moments, below). `moment.py find "messages pouring in" [--universe <id>]`, `list`, `show <id>`, `check`,
  `clip <id> --from <video> --at 40.9 --to 45.2`. Tested by `test_moment.py` and the app's `scripts/blender-moments-test.ts`.
- `universe.py`: which characters, films and moments belong together, with their usual style and brand (Universes, below). `universe.py list`,
  `show <id> | --film <film>`, `new`, `set`, `brand`, `voice`, `film`, `remove`, `check`. Tested by `test_universe.py` and the app's `scripts/blender-universe-test.ts`
  and `scripts/universes-test.ts`.
- `post.py`: a finished video with its cover, caption and 3 tags, ready for Instagram (Posts, below). `post.py list`, `show <id>`, `new`, `set`, `remove`,
  `check`. Tested by `test_post.py` and the app's `scripts/blender-post-test.ts` and `scripts/posts-test.ts`.
- `movement_check.py`: a movement tried on a cute, a blocky and an adult body before it goes into the library (Movements, below).
  `movement_check.py <name | path> [--on cute,blocky] [--no-clips]`, and `movement_check.py body <cute | blocky | adult> --film <film> --tag <TAG>`. Tested by `test_movement_check.py`.
- `prompt.py`: the prompt for a model in a style, or for the picture behind it.
  `prompt.py <id | path> "<description>" [--kind character|creature|prop|backdrop] [--film <film>] [--json]`. A creature (a
  four-legged animal for an own rig, #76; `generate.py quote --prompt` only, and a bird or a dragon has no words yet) gets "four-legged, standing on all fours, side on, legs apart, full body, plain background"
  in place of the style's character words, which describe a person in a T-pose. A backdrop (#16; the description is the place,
  "a small bakery in the morning") gets words for an empty, upright place with light from one side and no text, and no avoid
  words, and `--json` gives the `"input"` of its FLUX.2 quote (`tools/fal/README.md`, A background picture).
- `place.py`: a place made of simple blocks in the film's own style, rendered once as the picture behind a talking character
  (#16): free, and the default background (`tools/previz/README.md`, Backgrounds). A place is a script kept as
  `$FILM/locations/<LID>-<name>/<name>.py`; start from `places/bakery.py` or `places/village.py` and run it with
  `.venv/bin/python tools/previz/blender_run.py <script> -- --film <film> --location L01`. The same script gives round shapes in a
  soft style and cubes in a style of crisp pixels. Each run writes a new round (`r1/L01-r1-1.png`) that the Locations page shows.
  It is 1.6 times as wide as the film's frame (`--wide`, up to 3) and as many pixels as its short side needs (`--size`, up to 3; both together at most 21 megapixels, as 2.5 with 2), and
  keeps the side of its `light()` in the file, for the character's key light.
  Look at the picture before using it; if two tries don't make a place anyone would know, use a plain colour. Tested by `test_place.py`.
- `realset.py` and `build_place.py`: a place as a real 3D set that scenes play in (`tools/previz/README.md`, Places). `realset.py` has the blocks
  (walls on four sides, a sofa, lamps, string lights, pictures a film can fill) beside `place.py`'s; `build_place.py` runs a place's `set.py` once and
  writes the file that scenes load. Start Blender with it directly: it refuses to run through `blender_run.py`. Tested by `tools/previz/test_places.py`.
- `photo.py`: the owner's own photo as a film's background. `photo.py <photo> --film <film> --location L01 [--name bakery]`
  writes a clean copy as a new round of the location (`r1/L01-r1-1.jpg`), which the Locations page shows to be picked, and prints
  the `backdrop()` line for the scene script; the photo itself is only read. The copy is upright, sRGB, at most 3840 px long and
  says nothing of where it was taken; HEIC goes
  through the Mac's `sips`. Tested by `test_photo.py` and the app's `scripts/blender-backdrop-test.ts`.
- `model.py`: the model records and the film's cast list (Models, below). `model.py check <model.json | v<N> folder | cast.json>`,
  `model.py check --film <film>`, `model.py credits --film <film> [--json]`, `model.py clips <film> <CID> <N>
  [--set <verb>=<action>] [--drop <verb>] [--stride <verb>=<m>] [--loop <verb>=yes|no]` (an own rig's clip table, #76). Later tools read a record with
  `model.load(path)`, which returns it or raises `ModelError`. Library models (Library models, below):
  `model.py new|next|hand-in|check <id>`.
- `cast_model.py`: a library character cast into a film (Casting into a film, below); run by the app as `model.py cast`, never by
  Alma. Tested by `test_cast_model.py` and the app's `scripts/blender-cast-model-test.ts` and `scripts/workshop-cast-test.ts`.
- `review_sheet.py <id | models/<id> folder> --beauty draft`: a library version's review sheet (Library models, The review
  sheet, below): its turntable mp4, the pictures the other tools made of it, its stats and the index the app reads, in
  `v<n>/review/`. A Blender script, in the wrapper's beauty lane only. Tested by `test_review_sheet.py` and the app's
  `scripts/blender-review-sheet-test.ts`.
- `generate.py`: a character's model generated on fal.ai in the film's style (tools/fal/README.md).
  `generate.py quote <film> --cid C01 (--prompt "<character line>" | --image <film file>) [--kind character|creature] [--style <id | path>] [--endpoint <id>] [--go "<words>"]`
  writes the quote and its go card; after the go, `generate.py run <film> --quote <QID>` puts the file in
  `cast/<CID>-<name>/model/source/` with its receipt and prints the `generated` provenance for `model.json`. The style's
  `poly_budget` and `avoid` words go to the inputs the endpoint takes for them (its catalogue `style_fields`), and the
  quote's words name the faces sent (`C01 Baker model · 15,000 faces`). A film keeps its frozen style: `--style` may name
  it, and naming another is refused; a Blender film whose frozen copy is missing takes only its brief's style. A film without one (an experiment, `new_film.py` without `--video blender`) needs
  `--style`, so one film can try several styles, each quote named by its style (`C01 Baker model · style cute v1`).
  An endpoint the catalogue marks `"characters": false` (TRELLIS 2: open meshes in pieces) is refused for a character,
  and passed over, with a warning, as a style's generator; a prop may still use it through `tools/fal/fal.py`.
- `build_guide.py`: the measures a character is built to by hand (By hand, below).
  `build_guide.py <style> --height <m> --kind character [--legs <times>] [--json]` prints the T-pose joints, a part for each bone, the
  eyes, the mouth zone and the limits; tested by `test_build_guide.py` and the app's `scripts/blender-build-guide-test.ts`.
- `import_model.py`: a model file in `cast/<CID>-<name>/model/source/` made into the character's next version (Models,
  Import, below). A Blender script, run through `tools/previz/blender_run.py`. `meshfit.py` is its numpy core (which way
  is up, which way it faces, the landmarks, the arm line, the head), tested by `test_meshfit.py` and the app's
  `scripts/blender-meshfit-test.ts`; `import_check.py` checks it on the Mac with one model in five other forms.
- `rig.py`: an imported version rigged to the kit's skeleton (Models, Rigging, below), path A rigid parts, path B
  automatic weights, path D Meshy's weights, or path C, a model's own humanoid rig by its bone map; a Blender script.
  `bonemap.py` (the bone maps in `bonemaps/<id>.json`, `meshy`, `mixamo`, `vrm` and `rigify`: the family check, the
  joints) is its plain-Python core, tested by
  `test_bonemap.py` and the app's `scripts/blender-bonemap-test.ts`. `figure_check.py --model C01@<N>` measures it in the kit.
- `talk_check.py --name <TAG>`: a pinned character's talking gestures (#19, the kit's `talk()`) on its real mesh: no hand in
  the body or the head, in reach, the arms hanging at rest, no jump, no loop, the face on the lens, and `close_up()`'s framing (the head, whole hands, no feet). `--with <TAG>`: two in a
  `two_shot()`, judged in the picture (whose arm lies over whom, the heads, the feet), who is seen in each shot and who looks where. Any rig path but an own rig.
- `clip_check.py --model C01@<N>`: an own rig's gate (#76). It plays every clip of its table and measures the floor, the
  drift, the loop seams, the slide, the stretch and the look against `meshfit.LIMITS['own']` (Models, Import, The clip
  check, below); a Blender script.
- `face.py`: a rigged version's face, its mouth card and mouth images, or its own shape keys mapped (Models, Faces,
  below); a Blender script. `face_find.py` (the features on its face map) and `mouths.py` (the mouth art) are its numpy
  core, tested by `test_face.py` and the app's `scripts/blender-face-test.ts`; `facemaps/<id>.json` (`oculus`,
  `vrchat`, `vroid`, `arkit`) are its shape-key maps, `facemaps/moods/<id>.json` (`vroid`, `arkit`) those of its expressions.
- `rig_meshy.py`: path D's paid step on fal.ai, `rig_meshy.py quote <film> --cid C01 [--version N] [--go "<words>"]`
  and, after the go, `rig_meshy.py run <film> --quote <QID>`; and the bone map's code (`bonemaps/meshy.json`). Tested
  by `test_rig_meshy.py` and the app's `scripts/blender-rig-meshy-test.ts`, on the fal stand-in.
- `rig_hyper3d.py`: an own rig's paid rig on fal.ai, Hyper3D (#76): `rig_hyper3d.py clips [--category canine]` lists
  its stock clips (free), `rig_hyper3d.py quote <film> --cid C02 [--version N] --template quadruped|bird|dragon|kaiju|auto
  --clip idle=<clip id> [--clip walk=<clip id> ...] [--go "<words>"]` and, after the go, `rig_hyper3d.py run <film>
  --quote <QID>` (Import, Hyper3D, below). `rig_in.py` writes the file it rigs (a Blender script). Tested by
  `test_rig_hyper3d.py` and the app's `scripts/blender-rig-hyper3d-test.ts`, on the fal stand-in.
- `dialogue.py`: a scene's dialogue track, the film's recorded lines at the previz times (Dialogue track, below).
  `dialogue.py --film <film> --id <G> [--take N | --from <take json>] [--json]`. Tested by `test_dialogue.py` and the
  app's `scripts/blender-dialogue-test.ts`.
- `lipsync.py`: each speaking character's mouth cues, from the dialogue track (Mouth cues, below).
  `lipsync.py --film <film> --id <G> [--method rhubarb|loudness] [--phonetic] [--json]`. Tested by `test_lipsync.py` and the app's
  `scripts/blender-lipsync-test.ts`; `fixtures/mouth-cues/measure_cues.py` measures its timing.
- `take.py`: a scene's take in one command: its sound and mouth cues, the 1080p render, the clip, and the landing in the app
  (Takes, below). `take.py --film <film> --id <G> [--quote | --look]`. Tested by `test_take.py` and the app's
  `scripts/blender-take-test.ts`.
- `take_check.py`: a finished take measured on the scene file it was rendered from (The take's own numbers, below). `take.py` runs it after the
  landing; by hand, through the slot wrapper: `take_check.py -- --film <film> --id <G> --take <N>`. `measures.py` holds what it shares with
  `talk_check.py`. Tested by `test_take_check.py` in the app's `scripts/blender-judge-pack-test.ts`.
- `judge_pack.py`: the pictures the judge of a finished take looks at (The judge's pictures, below).
  `judge_pack.py --film <film> --id <G> --take <N> [--frames 81,82 [--crop face:<TAG> | x,y,w,h]]`. Tested by
  `test_judge_pack.py` and the app's `scripts/blender-judge-pack-test.ts`.
- `judge_report.py`: the judge's answers checked, graded and written where the app reads them (The judge's report, below).
  `judge_report.py --film <film> --id <G> --take <N>`, and `judge_report.py --faults` checks the fault list. Tested by
  `test_judge_report.py` and the app's `scripts/blender-judge-report-test.ts`, which reads the same two reports
  (`fixtures/judge-report/`; `WRITE_FIXTURES=1` writes them again when their shape changes on purpose).
- `judge_word.py`: what the user said about a judged take, written beside its report as `qc/word-<G>-take<N>-<hash>.json`: agreed, disagreed, or neither (small
  things alone), each fault with the judge's grade and theirs, their words. Silence is written nowhere and is no yes. What counts is the studio's own list, `harness/judge-words.jsonl`: a line for each
  remark, by the clip's hash, never changed and never in the repo, so that no copied film counts twice and nothing deleted takes a word back. `judge_score.py --real` counts it, prints the user's words on
  every take, and names a word file or a line that can't be read. When Alma writes it is the recipe's (`recipes/qc-critic.md`, "The user's word on a judged take"). Tested by `test_judge_word.py`.
- `judge_redo.py`: what comes next for a judged take, the switch for redos nobody asked for, and the paperwork of making one again (Made again after the judge, below).
  `judge_redo.py next --film <film> [--id <G>]`, `start --id <G> --change "..."`, `hold --id <G> --words "..."`. Tested by
  `test_judge_redo.py`, and the redo itself by `test_take.py`, both in the app's `scripts/blender-take-test.ts`.
- `spike/`: the M0 spike's throw-away scripts, its findings and the Mac runbook (spike/README.md); not part of the flow.
- `schema.py`: the schema builders `style.py` and `model.py` share (a key's rule, and the walk that names every problem).
- `fixtures/model-states.json`: a library model's derived state, row by row, read by `test_model.py` and the app's
  `scripts/library-model-test.ts`.
- `fixtures/meshy-armature.json`: Meshy's armature from the first real rig (#34; names, parents, joint heads, no mesh),
  read by `test_rig_meshy.py`. `fixtures/mixamo-armature.json`, `vrm-armature.json`, `rigify-armature.json` and
  `rigify-human-armature.json`: the armatures path C's other maps were captured from (#13 story 13c: three.js's
  Xbot.glb, pixiv's VRM1_Constraint_Twist_Sample.vrm, and the Rigify fixtures; names, parents, heads, the deform
  bones, a `.vrm`'s table and node constraints, no mesh; written from a version's `check/import.json` by
  `fixtures/armature_fixture.py`), read by `test_bonemap.py`. The model files stay in scratch films, never in git.
- `fixtures/make_rigify.py`: the Rigify fixture (#13 story 13c), a Blender script that fits Rigify's Basic Human
  meta-rig to a T-pose import's mesh at a version's proportions, generates the rig, weights the mesh to its DEF bones
  by bone heat and writes a `.blend` for `import_model.py --keep-rig` (`--blend <v.blend> --record <model.json> --out
  <film>/cast/C01-<name>/model/source/<name>.blend [--metarig basic_human|human]`; Human's palms, fingers and face
  carried with the hand and the head).
- `fixtures/hand_built.py`: the Modeler's calls to Blender, taken from `recipes/model.md` and run headless with the build
  guide's numbers in a bench (By hand, below); `fixtures/hand-built/`: what it adds for two bakers (`--extra`).
- `fixtures/face_keys.py`: the shape-key fixture (#89), a Blender script that writes a 1 m chibi as a GLB whose face
  carries oculus and arkit keys (`--set full`) or a few that no face map matches (`--set partial`), for
  `import_model.py`, `rig.py` and `face.py` (Faces, below). `--rig` puts it on a Mixamo-named armature, for path C, and
  `--clip` adds the file's only clip, on the face's keys, as a talking GLB has (#106). `fixtures/key_clips.py` prints the
  clips on a version's shape keys and their digest: the same before and after `face.py`.
- `test_style.py`, `test_build_guide.py`, `test_film_video.py`, `test_model.py`, `test_generate.py`, `test_rig_meshy.py`, `test_rig_hyper3d.py`, `test_dialogue.py`, `test_names.py`, `test_lipsync.py`, `test_take.py`, `test_take_check.py`, `test_judge_pack.py`, `test_judge_report.py`, `test_judge_redo.py`, `test_meshfit.py`, `test_face.py`, `test_review_sheet.py`: `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_style.py`.

## Blender MCP: building scenes in the GUI Blender

Alma (and the Modeler, `recipes/model.md` in the app) build sets and models in the owner's open Blender through Blender MCP's `execute_blender_code`.
Every piece of that code is checked first by the app's guard (`scripts/blender-code-guard-hook.py`), and MCP code is for
building scenes only:

- **Imports:** `bpy`, `bmesh`, `mathutils`, `math` and `random`, nothing else.
- **Operators:** the scene categories of `bpy.ops` (object, mesh, transform, material, armature, pose, anim, curve,
  node, uv, view3d, outliner, collection, scene, constraint, geometry, paint, sculpt, screen, import_scene,
  import_mesh, export_scene), called in full where they are written (`bpy.ops.mesh.primitive_cube_add()`, never
  `ops = bpy.ops`), their arguments by name and as literals (text, numbers, `True`/`False`/`None`, lists, tuples and
  dicts of them, or a name set once to one); never `settings=`. From `wm`: `save_mainfile`, `save_as_mainfile`,
  `append`, `link`, and `open_mainfile` with `load_ui=False, use_scripts=False` written out. No cache bakes (ocean,
  geometry nodes, simulations; `object.bake` is fine) and no `outliner.orphans_purge`.
- **Literal paths:** every `filepath=`, `directory=`, `filename=` or other path argument (`…_dir`, `…_path`), every
  path attribute set (`m.bake_directory = …`) and every file loaded (`bpy.data.images.load(…)`) is one literal
  string, absolute, inside
  `$FILM/blender/`, `$FILM/cast/<character>/model/`, `studio/scratch.nosync/` or `<library>/models/`, with no `..`.
  Write the path out in full; a path built in code (`root + "/x.blend"`, `os.path.join`) is refused.
- **Renders, scripts and files go through the studio tools:** never render, run a script, write a file with `open()`,
  save an image, touch the preferences or the clipboard, or make text blocks or drivers through MCP. Renders run headless through
  `tools/previz/blender_run.py`. The server's `look` renders too when its `shading` is left out (its default is
  `rendered`), so the guard refuses that: send `look` with `shading` `material`, `solid`, `wireframe` or `xray` (a look
  at an `image` needs none). The guard's log keeps each look's shading.
- **Blender does not mark code's changes as unsaved.** After edits made through MCP `bpy.data.is_dirty` stays `False`
  (it is the user's own edits, through the interface, that set it), so save your work before another job opens a file.
  What does tell whose work is open is `bpy.data.filepath`: the Modeler's calls each check it before they change or save
  anything (`recipes/model.md`), and a set built over several calls should do the same.

A refusal names the rule and the line; rewrite the code and send it again.

## Styles

A film's look is data. A style is one JSON file that says how its models are prompted, how their surfaces, light and
render look, how they move, which rig path a new model tries first, and how mouths speak. `materials`, `lighting` and
`render` are put on a scene by a beauty run (`tools/previz/README.md`, The look), and `lipsync.py` reads `face`;
`animation` comes in later milestones.

### Where styles live

- Shipped: `styles/<id>/style.json` in this studio (`blocky`, `cute`), each with a README.
- Your own: `<library>/styles/<id>/style.json`, in a folder named as the style's id (`check` names one that is not). The library is `HARNESS_LIBRARY`, else
  `<HARNESS_DRIVE_ROOT or assets>/library`, as the app reads it. A tool run by hand from a terminal does not read the
  app's `.env.local`, so a library set only there is seen when Alma runs the tool, not from a bare shell (as `upload.py`).
- **The library wins by id**: a library style named `cute` is the `cute` every tool uses, and `list` shows it as
  `library (over the shipped one)`.
- **Frozen per film**: a film that picks a style gets it once, complete, as `$FILM/blender/style.json`
  (`new_film.py --video blender --style <id>` does it, or `style.py copy --film <film>`). An edit to the preset, or to
  a default here, never changes a film already started: `copy` refuses a copy that differs.
- **Changing a film's style**: `style.py copy [<id>] --film <film> --replace`. It keeps the copy before as
  `blender/style-v<n>.json` (n = 1, 2, …), writes the new one, and changes the brief's Video line to
  `- Video: Blender, style <id>`; only the style on that line changes (the brief's other bytes and line ends are kept),
  and a `- Video for <G>:` line that still names the old style is named for you to change by hand. When the tool may
  not write the brief (or it is not UTF-8), it changes nothing and says what to write. Each file is written whole or
  not at all. Takes made before were made in the old look.

### Make your own

1. Copy `templates/blender/style.json` to `assets/library/styles/<id>/style.json` (or your library's `styles/<id>/`).
2. Set `id` (the folder's name), `version` and `name`, change what you want and delete the rest: a style may be just
   `{id, version, name}`.
3. Run `.venv/bin/python tools/blender/style.py check <id>` until it says `ok`. Raise `version` whenever you change it.

### Rules

- A style is a JSON object. Unknown keys are refused at every level, except a top-level `_about` (a string or a list
  of strings, as in every JSON template), which is ignored and not copied into a film.
- `id`, `version` and `name` are required. Every other key is optional and takes the default below; a block left out
  takes all its defaults, and a block missing keys takes the defaults for those keys.
- Types are strict: `true` is not a number; `1.0` is accepted where an integer is wanted (it is a whole number), and an
  integer where a number is wanted.
- A finished model depends on a few keys only: `modelling.head_to_height` (its proportions), `rig.default` (its rig) and
  `face`'s `lipsync`, `mouth`, `shapes` and `blink` (`MODEL_KEYS` in `style.py`). A model fits every version of its style that
  has the same ones, so a new look never sets a model aside. Other `shapes` don't either: a model has its own copy, with the
  images, and is played by it. They are kept with the rest so that `face.py --again` can tell a map an earlier version than
  the film's gave, which it replaces with the style's, from a newer one or one made for that model, which stays (without the
  file below it stays too, and a WARN says so). `style.py fits --film <film> cute@1` says it for a film.
  `styles/<id>/models.json` keeps those keys for the versions before this one; **raise `version` and change one of them, and the
  version before must be in it**. A style without the file: the owner is asked for each version.
- Colours are `[r, g, b]`, three numbers from 0 to 1, in linear RGB.
- `face.mouth_width` is not one of them: a character keeps the mouth it was made with, and plays in a film of any version.
  To give it the style's newer mouth, see Faces, A newer mouth for a character.
- `check` names every problem in one run, one `<file>: <key>: <problem>` line each. Bad JSON is one line with its line
  and column.
- "Resolved" is the complete style, every default filled in; `copy` writes it and `load` returns it.

### Top level

| Key | Type / allowed | Default | Meaning |
|---|---|---|---|
| `_about` | string or list of strings | — | A header note. Ignored and not copied |
| `id` | lower case, digits and hyphens | **required** | The name the brief uses (`- Video: Blender, style <id>`). It must be its folder's name in `…/styles/<id>/style.json` |
| `version` | integer ≥ 1 | **required** | Raise it when the preset changes |
| `name` | string, 1–40 characters | **required** | What the user sees ("Blocky") |
| `about` | string | `""` | One or two lines on the look, for `list` and the README |
| `modelling` | object | below | What goes into making a model |
| `materials` | object | below | Surfaces and outline |
| `lighting` | object | below | The light rig |
| `render` | object | below | EEVEE and colour settings |
| `animation` | object | below | Motion feel, applied after the scene's keys |
| `rig` | object | below | Which rig path a new model tries first |
| `face` | object | below | Lip-sync mode and mouth set-up |

### `modelling`

| Key | Type / allowed | Default | Meaning |
|---|---|---|---|
| `prompt_prefix` | string | `""` | Look words before the description, for characters and props alike |
| `character_suffix` | string | `"T-pose, full body, plain background"` | Words after a character's description |
| `prop_suffix` | string | `"single object, plain background"` | Words after a prop's description |
| `avoid` | string | `""` | Words the generator should avoid, printed on their own `avoid:` line; `generate.py` sends them as the endpoint's negative prompt where it has one (Tripo H3.1 `negative_prompt`) |
| `generator` | a fal endpoint id in lower case (`owner/model`, more `/parts` allowed), or `null` | `null` | The preferred fal endpoint for this style; `null` uses the settings default. `check` validates only its shape |
| `poly_budget` | integer 500–500000 | `30000` | The most triangles a character may have; `generate.py` sends it to the endpoint's face or polygon field (Tripo `face_limit`, TRELLIS `decimation_target`, Meshy `target_polycount`), clamped to that field's range with a warning |
| `head_to_height` | number 0.1–0.7, or `null` | `null` | Head height divided by total height; import warns outside ±25 % of it. `null`: no check |

**Prompt assembly** (`prompt.py`): `prompt_prefix`, the description, then `character_suffix` (or `prop_suffix` with
`--kind prop`). Each part is stripped of spaces and of commas at its ends, and the description also of a full stop at
its end; an empty part is left out, and the rest are joined with `", "`. `blocky` and "a grumpy baker in an apron":

```
prompt: low-poly blocky voxel style, pixel-art textures, a grumpy baker in an apron, cube head, rectangular box limbs, T-pose, full body, plain background, game asset
avoid: realistic, photoreal, smooth skin, rounded shapes, detailed fingers
```

`--json` prints `{"style", "version", "kind", "prompt", "avoid", "generator"}` (a backdrop's: `"input"` in place of the last two); `--film` uses the film's frozen copy.

### `materials`

| Key | Type / allowed | Default | Meaning |
|---|---|---|---|
| `shader` | `flat` \| `toon` \| `principled` | `principled` | `flat`: matte diffuse, no gloss. `toon`: hard light bands. `principled`: the model's own materials as they are |
| `toon.bands` | integer 2–4 | `2` | The number of light bands (with `shader` `toon`) |
| `toon.shadow_tint` | colour | `[0.6, 0.6, 0.75]` | The colour multiplied into the shadow band |
| `toon.rim` | number 0–1 | `0` | Rim-light strength; 0 is off |
| `toon.rim_color` | colour | `[1, 1, 1]` | The rim's colour, on top of the light's own: `[1, 0.7, 0.32]` is a warm edge |
| `toon.shadow_edge` | number 0–0.5 | `0` | How softly a shadow ends: `0.25` is painted, `0.01` cut out. `0`: as `lighting.shadows` says (`soft` 0.1, `hard` 0.012) |
| `outline.on` | boolean | `false` | Draw an ink outline |
| `outline.width_px` | number 0.5–40 | `2` | Line width in pixels at a 1080 short side, the same near and far; a 480p draft scales it down. With `of_height` it is the most a close-up gets: a wide one there and a small share here make a line that grows with the character, as if drawn on it |
| `outline.color` | colour | `[0.05, 0.05, 0.05]` | The line colour |
| `outline.uneven` | number 0–1 | `0` | A line drawn by hand: wider here, thinner there. `0` is even; at `1` it goes from about half its width to one and a half |
| `outline.redraw` | integer 0–24 | `0` | The hand-drawn line drawn anew every so many frames (`3` at 24 fps trembles like a cartoon on paper); `0` keeps one drawing. The same frame has the same line in every render. No effect without `uneven` |
| `outline.of_height` | number 0–0.1 | `0` | Never wider than this share of the character's height, its widest places too, so a small figure far away isn't all line; `0` for no such limit. A modelled face wants one of about `0.005`: a wider line scratches it at the nose and the lids. A flat doodle can bear `0.018` |
| `outline.fold` | number 0.001–0.5 | `0.012` | A fold of the body shallower than this share of its height draws no line. At `0.15` only its silhouette is drawn, which a flat doodle wants: an open jaw or a turned neck then leaves no scratches |
| `texture_filter` | `Closest` \| `Linear` | `Linear` | Image-texture interpolation; `Closest` keeps pixel art crisp. In a beauty run a texture wider than 1024 px is `Linear` all the same: its own pixels are finer than the art's, and show as teeth |
| `saturation` | number 0–2 | `1.0` | Multiplies the saturation of base colours; 1 leaves them as they are |
| `white_balance` | number 0–1 | `0` | How far a character's cream whites go to white, its other colours with them: it takes out the warm light a generator paints into a texture. 0 leaves the texture as it is |

### `lighting`

| Key | Type / allowed | Default | Meaning |
|---|---|---|---|
| `rig` | `sun_sky` \| `three_point` \| `soft_key` | `three_point` | `sun_sky`: one sun and a sky-coloured world. `three_point`: key, fill and rim suns. `soft_key`: one large soft key and a bright world. With `toon` the shader draws the fill and the rim itself, and the rig gives the key's direction and size |
| `key_power` | number 0.1–10 | `1.0` | Multiplies the rig's normal key strength (not watts) |
| `fill_ratio` | number 0–1 | `0.5` | Fill strength as a share of the key |
| `backdrop_tint` | number 0–1 | `1.0` | How much the light on the characters takes the colour of what stands behind them (`backdrop()`). `1`: a warm room makes them warm, a blue sky cool. `0`: no colour from the backdrop, so a character with much white in it keeps its own white |
| `world` | colour | `[0.05, 0.05, 0.05]` | The world's colour: half of it tints the fill (its brightness does not count), and it is what shows where nothing stands behind |
| `shadows` | `hard` \| `soft` | `soft` | Small or large light radius |

### `render` (EEVEE always)

| Key | Type / allowed | Default | Meaning |
|---|---|---|---|
| `samples_draft` | integer 1–256 | `16` | Render samples for a 480p draft |
| `samples_final` | integer 1–1024, and ≥ `samples_draft` | `64` | Samples for the 1080p final. The shipped styles use 16: `tools/previz/README.md`, The look, has the times and what the difference is |
| `motion_blur` | boolean | `false` | Render motion blur |
| `filter_px` | number 0–3 | `1.5` | The pixel filter width (Blender's default 1.5); lower is crisper |
| `view_transform` | `Standard` \| `AgX` | `Standard` | `Standard` keeps flat toon colours exact; `AgX` is the grey previz's |
| `look` | string | `"None"` | Blender's look for the view transform, e.g. `"AgX - Medium High Contrast"`. `Standard` takes only `"None"`: a beauty run refuses the rest |

Resolution and fps are not style keys: they come from the film and the take names (`-480p`, `-1080p`).

### `animation`

| Key | Type / allowed | Default | Meaning |
|---|---|---|---|
| `interp` | `CONSTANT` \| `BEZIER` | `BEZIER` | Key interpolation; `CONSTANT` gives stepped, stop-motion movement |
| `on_twos` | boolean | `false` | Snap keys to even frames |
| `idle_amount` | number 0–1 | `0.3` | The strength of idle breathing and sway; 0 is still |
| `walk_bounce` | number 0–0.2 (metres) | `0.02` | How far the hips rise and fall in each walk step |
| `head_follow` | number 0–1 | `0.6` | The share of a look turn the head takes (the spine takes the rest) |

### `rig`

| Key | Type / allowed | Default | Meaning |
|---|---|---|---|
| `default` | `rigid_parts` \| `auto_weights` \| `external` | `auto_weights` | The path a model of this style tries first when it has no rig. A model with a rig of its own goes `external` whatever this says: a version imported with `--keep-rig` is rigged by path C when `rig.py` is given no `--path` |

### `face`

| Key | Type / allowed | Default | Meaning |
|---|---|---|---|
| `lipsync` | `open_close` \| `shapes` \| `visemes` | `open_close` | How many mouth states: 2, 3 to 5, or all 9 Rhubarb shapes. The cues are always full Rhubarb (A–H, X); the style maps them down |
| `mouth` | `texture` \| `shape_keys` \| `bone` | `texture` | `texture`: a mouth image swapped on a mouth card or face region. `shape_keys`: the model's own keys, mapped in its `model.json`. `bone`: a jaw bone |
| `shapes` | object with exactly the keys `A B C D E F G H X`; each an image name: lower case, letters, digits, `_` and `-`, up to 24 characters | by `lipsync`, below | Which mouth image shows for each cue. The different names are the images the mouth atlas holds |
| `mouth_width` | number 0.1–0.5 | `0.22` | `mouth: texture`: the mouth card's width, as a share of the head's width with its ears, hair or hat (a wider painted mouth makes it wider). The widest mouth drawn on it is about two thirds of the card. `face.py` reads it (Faces, The card) |
| `min_hold_frames` | integer 1–12 | `2` | The fewest frames a mouth shape is held |
| `moods` | an object with any of `happy`, `sad`, `angry`, `laugh`, `cry`, `surprised`, each `{rise, tilt, arch, eyes}` | `DEFAULT_MOODS` in `style.py` | How a mood looks on every character (Faces, The moods): its brows' `rise` and `arch` (-0.5 to 0.5, shares of a brow's length), their `tilt` (-45 to 45 degrees, more: the inner end lower), and `eyes`, `open` or `up` (shut and curved up, a laugh's). What a key leaves out keeps its default |
| `blink` | boolean | `true` | Random blinks every 3–6 s, by the same mechanism as the mouth |

**Combination rules** (`check`):
- `mouth: texture`: `shapes` may be given; its number of different names must be 2 for `open_close`, 3 to 5 for
  `shapes`, and 9 for `visemes`.
- `mouth: shape_keys`: any `lipsync`; no `shapes` (the cue-to-key map is the model's, in `model.json`).
- `mouth: bone`: `lipsync` `open_close` only; no `shapes`.
- The `shapes` a `texture` mouth gets when it gives none: `open_close`: A, X `closed`, the rest `open`. `shapes`: A, X
  `closed`; C, D `open`; B, E, F, G, H `half`. `visemes`: each letter its lower-case self (A `a` … X `x`).
- The style's `face` is the default for its models; a model's own `model.json` may differ (a VRM with viseme keys uses
  `shape_keys` in a `cute` film).

## Movements

A movement (a wave, a jump) is a small JSON file that says where the hands, the body, the head and the feet go, measured on the body that plays it, so one
file fits short arms, blocks and an adult. A scene plays it with `play()` (`tools/previz/README.md`, A movement by name).

| Home | What |
|---|---|
| `movements/<name>/<name>.json` in this studio | shipped with the app, which is public: made here or CC0, nothing else |
| `<library>/movements/<name>/v<n>/<name>.json` | your own; the newest version counts, and wins over a shipped one of the same name |
| `$FILM/previz/movements/<name>.json` | the film's own copy, and movements made for this film. `play()` reads only here |

`movement.py use wave --film $FILM` copies one in and notes in it where it came from (`copied`). The film keeps that copy: a later version changes nothing in
it, and `use` refuses one that differs (`--replace` takes it; then render the previz again).

```json
{
 "format": 1, "name": "wave", "version": 1, "words": ["hello", "bye"],
 "length": 2.2, "loop": [0.6, 1.1], "in": 0.6, "out": 0.6, "body": "upper",
 "moments": [
  {"t": 0.6, "hand": {"at": [0.36, 0.22, 0.42], "elbow": [0.4, 0.1, -1], "palm": [0, 1, 0]}, "head": {"tilt": 4}},
  {"t": 0.85, "hand": {"at": [0.08, 0.26, 0.48]}},
  {"t": 1.1, "hand": {"at": [0.36, 0.22, 0.42]}}
 ],
 "provenance": {"kind": "built", "by": "alma"}
}
```

| Key | What it says |
|---|---|
| `format`, `version` | 1: the kind of file this is, which only the app changes; and the movement's own version |
| `length`, `loop` | seconds; the stretch that may repeat, from one moment to another that leaves the body in the same place |
| `in`, `out` | how long a part takes to its first moment and back at the end (0.25 and 0.35). A part starts that long before its first moment |
| `body` | `upper`, `whole`, or `either`: a whole one that can also be played as its upper half |
| `moments` | in order of time, what each part does then. A part goes smoothly through the moments that name it and stands still only where it turns; a key that is left out is as it was; a part no moment names is left to the scene; `null` lets go of one |
| `short` | other moments, for a body that can't reach |
| `long` | other moments, for a long head: a snout or a beak (`talk.py`'s `long_head()`), whose face a deep nod hides |
| `holds` | `[{"hand": "hand", "from": 0.5, "to": 3.4}]`: when a hand takes the prop and lets it go; without `from` it has it already, without `to` it keeps it |
| `air` | `[[0.5, 0.9]]`: when no foot is on the floor |
| `partner` | what the second person does: its own `moments`, `short`, `long`, `holds`, `air`, `feel` |
| `feel` | what the face shows meanwhile: `{"mood": "laugh"}`, one of `feel()`'s moods, and `much` (0 to 1). It comes with `in` and goes with `out` |
| `needs` | `chair`, `table`, `prop`, `partner`, `floor` |
| `provenance` | `built` (made here), or `asset` with a clip's title, author, link and licence, as in `model.json` |

The parts of a moment. Left and right are written as *outward* (away from the middle, on that hand's own side), so a movement plays on either side. Angles are degrees.

| Part | Keys |
|---|---|
| `hand`, `other` | the hand that `side=` picks, and the other one. `at`: the fingertips, `[outward, forward, up]` in arm lengths from the shoulder; or `on`: what it touches (`mouth`, `brow`, `cheek`, `chest`, `belly`, `side`, `hip`, `thigh`, `other hand`, `floor`, `prop`, `partner's hand`, `partner's back`), with `off` beside it in arm lengths and `with` what touches (`palm`, `fingers`, or the `prop` it holds). `elbow`: where the elbow points, from the shoulder. `palm`: the way the palm faces, `[outward, forward, up]`, as far as the hand turns on its arm (80 degrees); left out, it stays as the arm turns it. `wrist`: 0 as the arm bends it, 1 the fingers up. `tip`: how far a held thing is tipped to the face; it stays upright otherwise |
| `spine` | `lean` (+ forward), `turn` (+ toward the hand), `tilt` (+ toward the hand) |
| `head` | `nod` (+ down), `turn`, `tilt`; `own`: true lets go of what the person looks at |
| `hips` | `at` in leg lengths from where they were, and `lean`, `turn`, `tilt` of the whole body |
| `foot`, `other foot` | `at` in leg lengths from where it stood; `pitch` (+ the heel up); `turn` (+ the toes outward); `knee`: where the knee points, leg lengths from the hip |

A touch isn't said twice: a hand `on` a place with no `off` touches it, from the first moment that says so to the last. `movement.py check` names what is wrong with a file, a line each.
`play()` does `at`, `on` a place of one's own face or torso, `short`, `spine`, `head`, `in`, `out` and `loop` today, and stops with a line at the rest.

### The check

```bash
.venv/bin/python tools/blender/movement_check.py facepalm
```

It plays the movement on three bodies, six ways each (standing, the other side, small, large, over a walk, over a talk), and measures every frame with `take_check.py`,
whose limits it takes as they are. The same scene without the movement is measured too: what the same hand or foot does anyway on that frame isn't held against it, and while the movement takes a hand or lets it go, what it does within a quarter of a second. For each body it says `suits`,
`suits in its short way` or `doesn't suit`, with the number, the way of playing and the frame. A hand over the head is a fault here on any frame, where a take lets half a second pass.
It writes `scratch.nosync/movement-check/<name>/check.json` and a small clip a body. Numbers don't say whether it reads as a wave: look at the clips.

- **The three bodies** live in `tools/blender/test-bodies.nosync/<cute | blocky | adult>/`, each a small film with one rigged character, so that the check doesn't hang on a film that
  may go. `movement_check.py body cute --film <film> --tag BAKER` makes one from any film that has it; without one the check says so. They stay on this Mac, ignored by git (they are
  models, and the repo is public), and out of the owner's library. In a git worktree without its own the check takes the main checkout's.
- **How long:** 130 to 165 s a body without clips in the sandbox, on a busy machine (26 Dec 2026). Not timed on a Mac yet.
- **What it has found:** a facepalm played small went 2 cm into the cheek, as the head came only part of the way to the hand. A movement that lays a hand on the body now keeps its
  head and spine at full size, whatever `size` is.
- **On 28 Dec 2026** `wave`, `anger`, `cry` and `happy` suit all three as written; `facepalm` suits the adult as written, and the cute and the blocky baker in its short way; `laugh` suits the cute baker and the adult as written, and the blocky one in its short way.

## Moments

A moment is something that worked in a film and can be used again: letters that pour in, a word that springs up letter by letter. It is a card, which says what it
means, when it fits and when not, and shows the call. The code stays in the kit (`tools/previz/kit/`). **Look here before you make an effect anew:**

```bash
python3 tools/blender/moment.py find "something is lost piece by piece"
```

| Home | What |
|---|---|
| `moments/<id>/card.json` in this studio | shipped with the app, which is public: nobody's own characters, names or pictures in it |
| `<library>/moments/<id>/card.json` | your own; it wins over a shipped one of the same id |
| `<library>/moments/<id>/clip.mp4`, `clip.json` | how it looks, for shipped ones, too: 4:5, 432 x 540, 6 s at most. Only here, as it shows your characters |

```json
{"format": 1, "id": "name-turns-up", "name": "??? becomes a name", "kind": "effect",
 "means": "Now I know who you are.", "says": ["remembering a name", "a stranger becomes a friend"],
 "when": "Somebody is a stranger to the one who looks, and then is not.", "not": "For everybody in a crowd at once.",
 "use": "nametag(HER, '???')\nnametag(HER, 'Agnes', t=2.0)", "knobs": [{"name": "t", "does": "when it turns over"}],
 "build": "Both calls come after figure() and before the shots.",
 "seconds": [2, 4], "sound": "a small bright note", "needs": ["a character"], "goes_with": ["thought-bubble"]}
```

- **In a film,** the plan of a reel from a talk and each scene file say in one line what was taken and what is new, and why: `Moments: thought-bubble (V02); new: …, as …`, or
  `Moments: none`. `precheck.py` reminds of a line that is missing.
- `says`: six to ten phrases in the words somebody would look for it with; `find` goes by them and by `means` first, then the name, then `when`. A phrase that finds the wrong
  one, or nothing, goes on the card and into `moments/search-cases.json`, which holds the tool and the app's page to the same answers.
- `use` is the real call, to be copied. It has no defaults on it: `show` reads them from the code. An effect with no `use` was made for one film so far.
- The owner reads the card on the page: every sentence in plain words, and each knob's `does` a phrase that stands alone ("how blurry it is"). `check` finds code in them. Values, and
  which call to take, go into `build`, for whoever builds it.
- A `story` is a way to tell something, an order of shots and no function: `beats` in place of `use` and `knobs`, `[{"what": "three who can, one after the other", "seconds": [1, 2],
  "moment": "thought-bubble"}]`. `moment` is the effect that goes with the beat; its clip stands beside it on the page, so a story needs none of its own. Say only what worked in a film,
  and in `build` where it is from and what nobody has measured.
- **Only for one universe:** a moment of your own can be on a universe's list (`universe.py set <id> --moment <m>`, or as its outro). `find`, `list` and `show` then say
  `only for: Sunny Bakery`, and so does the app's page. `find` and `list` take `--universe <id>`, which leaves out what is only for another one: use it whenever you know which page
  a film is for, so that somebody else's outro doesn't come first. It hides nothing else.
- `moment.py check` holds every card against the kit: a function that isn't there, a knob that nothing in `use` has, a moment in `goes_with` or `beats` that doesn't exist.
  And a shipped card against your own library, since the app is public: a name of one of your characters, universes or films in it is a fault. It knows a character by its whole name, a
  universe by each name it has or had, and a film by its folder; it looks for names of three letters and more. A name of one word can be an ordinary word, so the fault says
  "(one word: when the card only means the word, leave it)". What else is yours goes into `<library>/moments/private.txt`, a line each: a short name, a nickname, a film's title.
  Only a Mac with your library can find them, so run `check` there before a card is pushed. The names of a universe that can't be read are not looked for, and `check` says so.
- `moment.py clip` cuts from the frame at `--at` up to the one at `--to`, which is the first that is not in it: give it two cuts and no frame of another shot is in it. `--top` takes the
  top of an upright film, without its captions; `--down 0.14` begins a little lower. Look at the clip afterwards.

## Universes

A universe is a page or a show with its own characters and their voices, films, usual style, brand and private moments. "We're in Sunny Bakery" is enough to know who may play:

```bash
.venv/bin/python tools/blender/universe.py show sunny-bakery          # or --film the-last-bun: the one that film is in; --json for a program
```

```
Sunny Bakery (sunny-bakery)
  usual style: cute
  characters:
    grumpy-baker · Grumpy Baker · cute · approved v2, 1.1 m · <…>/v2/turntable.png
    tired-cat · Tired Cat · blocky · v1 waits for approval · also in Moon Radio · another style than cute: not in one film with the others
  voices:
    grumpy-baker · Gentleman, studio
    narrator · the person's own voice, clean
  films:
    the-last-bun · The Last Bun · Blender, cute · assets/films/the-last-bun · places: bakery
  brand: sunnybakery.example · crust #C98B3C · logo <path> · outro bakery-outro · "Friendly, never loud."
  moments: bakery-outro
```

"Approved" is `model.py`'s word; whether a film may use the version is the app's (Library models, below).

| Command | Does |
|---|---|
| `list` | a line each: how many characters and films |
| `new <id> --name "Sunny Bakery" [--style cute] [--in <model> …]` | makes one |
| `set <id> [--name …] [--style cute\|none] [--in <model> …] [--out <model> …] [--moment <m> …] [--no-moment <m> …]` | changes it, all in one write or nothing |
| `brand <id> [--web …] [--colour "crust=#C98B3C" …] [--logo <file>] [--outro <m>] [--note …]` | only what is given; `none` takes that part away, and `--colour` gives all the colours at once. A logo (png, jpg, webp, up to 5 MB) is copied in, never over another; `--outro` puts the moment on the list, too |
| `voice <id> <character\|narrator> <voice\|own\|none> [--how raw\|clean\|studio]` | whose voice the lines are in that a person records for one of its characters, or for the narrator: their own, or one of the voice box's (`tools/voices/voice_box.py voices`), with its edit (left out: as it was before, at first clean). `none` takes it away. Every film made from then on starts with it |
| `film <film> --in <id> \| --out [--replace]` | writes, changes or takes away the brief's `- Project:` line, all else as it was. A film with another project is refused without `--replace` |
| `remove <id>` | puts its folder aside as `universes/.removed-<id>-<time>/`; characters and films stay |
| `check [<id>]` | `ok: 2 universes`, or every fault, a line each |

Exit 0 ok (a film in no universe too), 1 refused or faults, 2 no such universe, film, model or moment.

**The file** is `<library>/universes/<id>/universe.json`, with `brand/` beside it for pictures. `universe.py` alone writes it, one writer at a time; the app reads it
(`src/server/library/universes.ts`) and runs the tool for its form in the Workshop.

```json
{"format": 1, "id": "sunny-bakery", "name": "Sunny Bakery", "was": ["The Bakery"], "style": "cute",
 "characters": ["grumpy-baker", "tired-cat"], "moments": ["bakery-outro"],
 "voices": {"grumpy-baker": {"voice": "gentleman", "how": "studio"}, "narrator": {"voice": "own"}},
 "brand": {"web": "sunnybakery.example", "colours": [{"name": "crust", "hex": "#C98B3C"}], "logo": "logo.png", "outro": "bakery-outro", "note": "Friendly, never loud."}}
```

| Key | Rule |
|---|---|
| `id` | the folder's name, as a model's id; it never changes |
| `name` | 1 to 60 characters on one line. No other universe has it, or had it before; other capitals are the same name |
| `was` | its names before. Taking an old one back takes it off the list |
| `style` | its usual style; left out: not yet. A new character made there, and a Blender film whose idea names none, start in it; both may have any other |
| `characters` | ids of library models. **A universe lists its characters; nothing about it is written into the model.** One may be on two lists |
| `voices` | by a character's id, or `narrator`: `voice` (`own`, or a voice of the voice box) and `how` (`raw`, `clean`, `studio`; left out: clean). One for somebody who is not in it, or that is not there any more, is passed over, and named by `check`. Who is taken out of the universe takes theirs along |
| `moments` | private ones (with a card in the library), each in one universe only |
| `brand` | every part may be left out; up to 8 colours, `outro` one of `moments`, `note` up to 400 characters |

- **A film's universe is its brief's `- Project:` line:** the name of a universe, or one it had before, so a renamed one keeps its films. A project that is no universe's name stays what
  it was. The New film form writes it, `new_film.py --project` and `universe.py film`. The line's rules are `tools/lib/project.py`, and the app's `src/lib/project.ts`.
- A character or a moment that is gone is skipped when a universe is read, and named by `check`. A file that can't be read,
  or a folder that is a link to another place, is left out, and named.
- `fixtures/universe-cases.json` holds the tool and the app to the same answers: a brief's project, whose film that is, and which file can be read.
- Casting a character on a film's page offers the universe's own first, and any other behind one line. It puts nobody into a universe.
- **A film starts with the voices** when its record page is made (`tools/voices/record_page.py make`): a character by the library model its cast has pinned, else by its name, when only one character of the universe has it; one called Narrator has the narrator's. What was
  chosen in the film stays, and nothing that is recorded changes its voice by itself.
- A character goes only into films of its own style, so one in two universes of different styles can be cast in one of them only. `show` says so.
- Nothing in a universe is approved, and each change is undone by another.

## Posts

A post is a finished video with a cover, a caption and 3 tags, ready for Instagram. The app's page Posts shows them by universe; the user saves the files and copies the
text on the phone, posts by hand, and says that it is posted. Nothing is published from here.

```bash
.venv/bin/python tools/blender/post.py new the-last-bun --title "The Last Bun" --video bun.mp4 --cover cover.png --caption-file text.txt \
    --tags "baking smallshop cartoon" --universe sunny-bakery
```

A post is whole or it is not there: all of these but the universe are needed. It is on the page within 15 seconds.

| Command | Does |
|---|---|
| `list [--universe <id>\|none] [--json]` | a line each: id, title, universe, `to post` or the day. Still to post first, the newest first; then the posted ones, the latest day first |
| `show <id> [--json]` | all of it, with its files' paths, its `rev` and the text as it is copied |
| `new <id> --title … --video <mp4> --cover <png\|jpg> --caption … \| --caption-file <txt> --tags "a b c" [--universe <id>] [--posted <day>]` | makes one; everything is checked before a folder is there |
| `set <id>` with any of these, `--universe none`, `--posted today\|<day>\|none`, `[--rev <r>]` | all in one write, or nothing. With `--rev` only while the post is still that one |
| `remove <id>` | puts its folder aside as `posts/.removed-<id>-<time>/` |
| `check [<id>]` | `ok: 3 posts`, or every fault, a line each: a missing file, a universe that is gone, a folder left over from a post that was not finished |

Exit 0 ok, 1 refused or faults, 2 no such post or universe.

**The file** is `<library>/posts/<id>/post.json`, with the video and the cover beside it, copied in. `post.py` alone writes it, one writer at a time; the app reads it
(`src/server/library/posts.ts`) and runs the tool for the page's form and for **I posted it**.

```json
{"format": 1, "id": "the-last-bun", "title": "The Last Bun", "universe": "sunny-bakery", "video": "the-last-bun.mp4", "cover": "the-last-bun-cover.png",
 "caption": "One bun. Two bakers.\n\nWho gets it?", "tags": ["baking", "smallshop", "cartoon"], "created": "2027-01-01T18:40:00+02:00", "posted": "2027-01-02"}
```

| Key | Rule |
|---|---|
| `id` | the folder's name, as a universe's id; it never changes |
| `title` | 1 to 80 characters on one line |
| `universe` | its id; left out: in none. One that is gone counts as none |
| `video` | an mp4 of up to 300 MB. It should start with its index, so that it plays at once over a phone's line: `ffmpeg -i in.mp4 -c copy -movflags +faststart out.mp4` |
| `cover` | a png or jpg of up to 10 MB; no webp, which Instagram may refuse |
| `caption` | 1 to 2,000 characters, line breaks kept, and no hashtag in it, so that the post has its 3 and no more, also not right after an emoji, a bracket or a full stop. "#1" and "C#" are fine |
| `tags` | exactly 3, without the `#`: letters of any alphabet, digits and `_`, with a letter in it, up to 60. Other capitals are the same tag |
| `created` | when it was made |
| `posted` | the day; left out: still to post |

- The text that is copied is the caption, an empty line, and `#baking #smallshop #cartoon`.
- Nothing is deleted or overwritten: a new video or cover gets a free name (`the-last-bun-2.mp4`), and the old file stays beside it.
- A file that can't be read, or a folder that is a link to another place, is left out, and named.
- `fixtures/post-cases.json` holds the tool and the app to the same answers.

## Models

Every 3D character (and prop) has one small JSON record per version, `model.json`: what the model is, where it came
from (and under which licence, or at what cost), how tall it is, how it is rigged, how its mouth works, which style it
was made in, and which checks it has passed. Nothing in Blender reads it yet: import, rigging, the face set-up, the
beauty pass and the Model Workshop do, in later milestones.

### Where models live

- In a film: `$FILM/cast/<CID>-<name>/model/`, in a folder of one character (a pair folder, `C01-C02-…`, holds no
  model).
  - `source/`: the files as received or generated (`.glb`, `.fbx`, `.blend`), untouched, for every version.
  - `v<N>/<CID>-model-v<N>.blend` and `v<N>/model.json`: version N. A new version is a new folder; nothing is
    overwritten. An imported version also has `v<N>/turntable.png` (its four views) and `v<N>/check/`, the checks'
    facts (`check/import.json`: Import, below). An import builds in `model/.v<N>.part-<pid>/`, which is never a version.
    A rigged version also gets `v<N>/check/extents.json` once (`rig.py --extents`; `### extents.json`, below), and its
    face (`face.py`, Faces, below): `v<N>/face/` (the mouth images), the face meshes in its `.blend`, `face` in its
    record and `check/face.json`, `face-front.png` and `mouth-sheet.png`. `--again` redoes the face in place.
  - `pick-model.png` beside `model/` (the character's folder): the turntable picked, `model.py pick <film> <CID> <N>`;
    a later pick is the next `pick-model-v<k>.png`, never over one. The 2D sheet's `pick.png` and `pick-v<k>.png` (2
    Characters; the app and `generate.py --image` read them) are never touched.
- In the library (the Model Workshop): `<library>/models/<id>/v<N>/`, the same files with the library id in place of
  the CID, and `models/<id>/source/`, with the model's `meta.json` beside them (Library models, below). Casting a
  library model into a film copies one approved version folder.
- The film's cast list, `$FILM/blender/cast.json`, pins each previz tag (`figure('ANNA')`) to a character and one model
  version: the version a render uses.

### Make one

1. Copy `templates/blender/model.json` to `cast/<CID>-<name>/model/v<N>/model.json`, beside `<CID>-model-v<N>.blend`.
2. Set `id`, `name`, `version`, `made`, `height` and `style`, and write the `provenance` of its kind (below).
3. Run `.venv/bin/python tools/blender/model.py check <that file>` until it says `ok`, then
   `model.py check --film <film>` once `blender/cast.json` pins it.

### Import

```
.venv/bin/python tools/previz/blender_run.py tools/blender/import_model.py -- --film <film> --cid C01 \
    --source <file in model/source/> [--height <m>] [--style <id>] [--kind character|creature] [--turn <deg>] [--up y|z] \
    [--provenance <json>] [--keep-rig] [--own [--clip <verb>=<action> ...] [--stride <verb>=<m> ...] [--lift] [--keep-strays]]
.venv/bin/python tools/blender/model.py pick <film> <CID> <N>
.venv/bin/python tools/blender/model.py clips <film> <CID> <N> [--set <verb>=<action>] [--drop <verb>] [--stride <verb>=<m>]
```

`import_model.py` turns what arrives in `model/source/` (`.glb`, `.gltf`, `.vrm`, `.fbx`, `.obj`, `.blend`) into the next
version, in the normal form every later step (rig, face, beauty) starts from:

1. imported (FBX and OBJ with their importers' axis handling) and its meshes joined, transforms applied; every
   mesh's shape keys kept through the join, by name, each at 0 (a lost key is refused), and never decimated;
2. stood up and turned to face -Y. The first rule that applies wins, and `check/import.json` says which, with its
   evidence: `--up` and `--turn`; else the receipt's endpoint's `turn` in `tools/fal/endpoints.json` (Tripo H3.1
   text-to-3D -90, the others 0), with the geometric check beside it and a WARN when they disagree; else the geometric
   check (`meshfit.py`): Z the smallest extent is a figure lying along Y (a Y-up `.blend`), turned about X so the end
   where its legs split goes down; X the smallest is a figure facing sideways, turned 90 degrees about Z; the toes,
   where the feet reach past the ankles, say which way. A figure with no ankle to read (a chibi's round feet, a
   symmetric blob) is "facing unsure", a WARN that asks for `--turn`. An animal's mesh needs `--kind creature` (below):
   these are a person's rules;
3. seams merged by distance (0.1 mm at the final scale, sharp edges kept from the custom normals), then decimated
   (collapse) to the style's `modelling.poly_budget` when above it;
4. scaled so its height is the height, feet on z 0, x centred, the ankles on y 0 (where the kit's root is);
5. every Image Texture node set to the style's `materials.texture_filter`, every image packed;
6. measured: the landmarks of the T-pose (the head base where the cross-section narrows at the neck, or steps at the
   bottom of a head box; the crotch the lowest point of the back's middle, or, for legs closer together than 0.03 of
   the height, where the gap between them closes), the arm line's angle and `head_to_height`. Within 25 degrees of a T-pose it writes the
   `proportions` record (`kit/body.py` `from_landmarks`); `checks.proportions` is `pass` when the record passes and
   `head_to_height` is within 25 % of the style's, else `fail`, with the reason. Past 25 degrees `proportions` is
   `null` and the check fails: "not a T-pose (arms N° down): the rig paths need one; remake it with the style's
   prompt, or use path D (#34) or a rig of your own (path C, #13)". The `.blend` and the turntable are written either
   way.

The height is `--height`, else the `film.json` cast height of the tag `blender/cast.json` pins to the CID; else it is
refused. The style is the film's frozen one, or `--style` for a film without one. The provenance is the receipt beside
the file (`<stem>.fal.json`, `generated`; a WARN when the catalogue marks its endpoint `"characters": false`, as
TRELLIS 2), else `--provenance`, else `user` with the file's name. A rigging job's receipt (Meshy rigging, path D's) is
not a generation: the provenance is that of the version whose rig-in file it rigged (`<CID>-v<N>-rig-in.glb` in its
inputs; the `.blend` holds the same mesh), its turn 0 (rule `rig-in`: that file faces -Y), and its cost becomes
`rig.paid` at `rig.py --path C`. `rig` and `face` are `null`; `weights` and `mouth` stay `not_run`.

**`--kind creature`** (#118) is for an animal's or a creature's mesh with no bones, such as `generate.py --kind creature`
makes. The rules above read a person: a stocky dog standing at 45 degrees is widest across, so they lay it on its side.
Its own rules read the mesh too (`meshfit.py`, numpy only), after `--up` and `--turn`:

- up (`creature_up`): the up that stands it on its feet. Separate patches touch the floor (4 or more, the lowest 4 % of
  the height), on every side of its middle. On its side, its back or its nose it touches the floor in a patch or two. It is
  sure when one up alone fits; else the importer's is kept, unsure. Three feet are not enough: a lying dog's paws and
  hip are three too;
- facing (`creature_facing`), first the axis: the vertical plane it mirrors itself about, at any angle (within 3 degrees
  of a multiple of 45, that multiple: a turned head or a stride tilts the measure a degree or two). The longest way
  across would be wrong for a bird with its wings out, and not exact for a dog as wide at the ears as it is long;
- then the front: the end its toes point to. Every foot must agree by 1 % of the height, reaching past its leg by a median
  of 5 % or more, and be longer than its leg (by 0.5 %): a leg that leans back carries its hoof with it, and that is no
  toe. Real animals (the Tripo dog, the Fox, the fixture quad) reach 6 to 13 %. Its head, what rises above its back at
  one end, must not contradict them. A head alone is only a guess, since a bushy tail held up rises too. The facing is
  never sure while the up is not.
  Limits: a tuft or a dewclaw that lies on the floor behind each hoof, 5 % of the height long or more, reads as toes
  pointing back, and with a level head it is sure and wrong. So do short toes on legs that all lean back 25 degrees or
  more, and hooves wider than their legs (1.2 times) on legs that all lean back 17 degrees or more. Hooves no wider than
  their legs stayed unsure up to 40;
- the catalogue's `turn` was measured on people in a T-pose, so it is recorded (`turn.catalogue`) and not used. A rig-in
  file's 0 is used, with a WARN when the mesh is sure of another facing.

`up` and `turn` in `check/import.json` have the rule `creature`, their evidence, and `sure`. When `sure` is false, a WARN
says why and which flag to give:

| Unsure | Used | Typical |
|---|---|---|
| "up unsure: no up stands it on separate feet" (or two do) | the importer's up; `--up y` if it lies. Settle it first: the facing is read standing up so | two legs, a snake, one lying down, a raised paw ("only three feet"), a base under it, a file lying along X |
| "faced by its raised head (no toes to confirm it)" | the head's end; the WARN gives the `--turn` for the other end if the front view shows the tail | hooves under a raised head (a horse, a deer) |
| "facing unsure" with an end guessed | the toes' end when the head contradicts them, else the smaller turn; the WARN gives the `--turn` for the other end | a pig (hooves, its head level with its back), a low lizard |
| "facing unsure: it mirrors itself about more than one way across" | left as it is; `--turn` | a table, a very wide stride |

Check the turntable's front view when it warns, before a paid rig (`rig_in.py` repeats what the import was not sure of).
A flat mesh is refused. Its box is centred in x and y, as `--own`'s. It has no
T-pose, so there are no landmarks, `proportions` is `null` and `checks.proportions` is `n/a` (paths A, B and D refuse it;
`rig.py` names Hyper3D). `--kind creature` is refused with `--keep-rig` or `--own`: `--own` reads the up and the facing from the bones.
A plain import without it, of a file whose receipt's prompt is a creature's, is a WARN.

**`--keep-rig`** (path C, #13; a rig of your own, #76) keeps the file's rig instead of dropping it:

- the file needs exactly one armature and at least one mesh it deforms; no armature, two, or a mesh neither deformed
  by it nor parented to it (it would not follow the rig) is refused by name. A mesh parented to it (a hat on the head
  bone) is kept as it is;
- the armature, the meshes it deforms (their weights, their shape keys, each at 0) and every action are kept; the
  meshes are joined only when none has shape keys, and each is the armature's child at an identity transform;
- nothing is applied: the up, the turn, the scale to the height and the move are measured on the meshes at rest in the
  world, as above, and set as one matrix N on a new top Empty, `<CID>-root`, with the armature under it at its own
  matrix (an FBX's 0.01 and its turn). So the actions' keys stay valid, those that key the armature object too, and the
  rig is the author's;
- seams are merged by distance as above; the mesh is never decimated ("over the style's poly budget, kept: a rigged
  mesh", a WARN);
- `check/import.json` gets a `rig` block: the root's and the armature's names, its bones (parent, rest head and tail in
  metres in the kit's frame, deform), the meshes it deforms (vertices, shape keys, skinning) and those parented to it
  (`riders`, the bone each rides), the actions (frame range, `object_channels`: the channels keying the armature
  object, `bones_keyed`, and the root bone's motion over it in the kit's frame: forward, side and up), `normalise`
  (`scale`, `turn_z`, `up_x`, `offset`, the root's `matrix`, the `armature_matrix` under it, `metres_per_unit`), and
  the rigged file's `receipt`. Without `--keep-rig` it is `rig: null`;
- `model.json` is as any import's: `rig: null`, the landmarks' `proportions` and `checks.proportions` (path C does not
  need them: it makes its own from the rig's joints, so an A-posed rig still goes through; a kept rig that is not a
  T-pose says "no landmark proportions for this kept rig (a creature, or a rig with its own clips, is #76's)"). The
  family is not checked here: a four-legged rig imports the same way, for #76.

Without `--keep-rig` the import is what it always was: the rig dropped, the meshes joined, so a rigged file can still
go through path A or B.

**`--own`** (#76: an animal, a creature, or a rig that plays its own clips) is `--keep-rig` for a character the kit
never maps onto its bones: it keeps its skeleton and plays its own clips (the `.blend`'s actions). The rig is kept as
above, with these differences:

- the file needs at least one action keying its armature ("the file has no animation clips"). The armature is named
  `<CID>-rig`, and its NLA tracks and active action are cleared: the clips are the actions, which the kit plays
  (`tools/previz/README.md`, Figures: Own rigs).
  The `.blend` holds the pose at rest (no clip's last frame is left in it);
- up: never the humanoid rule (a long, low creature would be stood on its end). Its bones say it
  (`meshfit.up_bones`): the turn about X that puts its feet (the foot bones, by name) lowest and its head bone above
  them, the importer's own first. Without feet or a head bone, or when no turn fits, the importer's up is kept, with
  "up unsure", a WARN that asks for `--up`, when Z is its smallest extent;
- facing: the creature faces along its long axis (the larger of the X and Y extents), its head end forward, the end
  where the bone named head is (`meshfit.facing_head`). No head bone, or a head off the long axis, is "facing unsure",
  a WARN that asks for `--turn`. Its box is centred in x and in y (there are no ankles to read);
- each clip is measured (`check/import.json` `rig.actions`, beside #13's facts): its `fps` (a `.blend`'s scene's, else
  the scene's the importer keyed at), `seconds`, the armature's `slot` in it (Blender 4.4+), the `bones` it moves, the
  posed meshes' `lowest` point at each frame, the body bone's `root_motion` (forward, side, up, m), its `seam` (the
  last frame against the first: the most a bone turns, the body's move, and the largest step between two frames in a
  row), its `loop_point` (`last`: its last frame is its first's pose, within 2 degrees; `after`: a frame after its
  last, many clips stop one frame short, its seam within 1.5 times its largest step; `null`: not a cycle),
  `cycle_frames` and `cycle_seconds` (one cycle, to its loop point) and `loops`. The kit's speed matching is `stride` over
  `cycle_seconds`, the same span (`seconds` is first frame to last, a frame short of a cycle that loops after it);
- **root motion is stripped**: a walk or a run (by the table's verb, `--clip` first) that is a cycle (never a sit,
  whose hips move back over its feet) and travels more than 5 % of the height is made in place. A walk or run that is
  not a cycle, or a cycle that is not a walk or run, travelling that far is not stripped: a WARN naming it, how far and
  why (a sit that moves its hips is no WARN). A strip that leaves more than 1 cm is a WARN too. A straight line from the first frame to
  the last is taken off the armature object's location keys when the clip moves them, else off the body bone's, each
  key and its handles at their frame, so the curve is the old one less the line; the up and down stay. `stripped`
  says off what and how far, `root_drift` what is left (0 on the fixtures), and the move over one cycle (to its loop
  point) is the clip's `stride`.
  An in-place cycle's stride is read from its planted feet (`meshfit.planted_stride`: how fast the ground passes under
  a foot on the floor, times the cycle). The file in `source/` keeps the clip as it was; the version holds the
  in-place copy;
- `model.json`: `rig: {kind: own, armature, root, feet, look, hold: null, clips, paid: null}` (`rig`, below) as a
  first guess. `root` is the body bone: from the top bone down, the first that branches or whose location a clip moves.
  `feet` are the leaf bones named foot, paw, hoof or toe, and those named hand whose lower end is within 10 % of the
  height of the floor (a quadruped's front paws; an upright creature's hands are not), else the leaves within 10 % of
  the floor; each is measured at its end nearer the floor at rest (its tail, or a glTF leaf's head). A
  still foot (it moves under 0.01 % of the height a frame) says nothing of the stride.
  `look` is the bone named head, its neck and the eyes two thirds up its vertices, in their middle, at the front of
  those within a tenth of its height and a quarter of its width of there (`meshfit.eyes_guess`: a snout below or ears
  above don't carry them into the air; with none there, the front of them all), a guess to confirm: a WARN says when it
  is more than 5 % of the head's size off its surface. The clip table (`model.draft_clips`): each action under the kit verb its name says (`Survey`, `Idle`,
  `Breath` and `Stand` idle; `Gallop` and `Trot` run; an FBX's `Armature|` prefix dropped), else under its own words
  (`WagTail` `wag_tail`), with `loop` from the seam, walk's and run's `stride`, `hold_last` for a one-shot sit or lie,
  `grounded: false` for a fly, swim, jump or hop, and `layer: over` for a custom clip that moves neither the body nor
  its parents and at most a third of the bones. `--clip <verb>=<action>` comes first, `--stride <verb>=<m>` over the
  measured one. It is refused with no `idle` ("give --clip idle=<action>"), and for a walk or run whose stride could not
  be measured ("give --stride walk=<m>"). `size: {length, width}` is the rest box; `proportions` is `null` and
  `checks.proportions` is `n/a`. The import prints each clip (`IMPORT clip walk Walk (loop, stride 0.5 m)`) and ends
  `IMPORT C01 vN ok`;
- it writes `clips.png` too: each clip side on at 0, 1/4, 1/2 and 3/4 of its frames, 256 px each, a row per clip in
  the table's order (`rig.clips_sheet` lists the rows and their frames).

The clip table is a draft until it is checked: `model.py clips <film> <CID> <N>` prints it, and with `--set
<verb>=<action>` (the clip made afresh from that action's facts), `--drop <verb>`, `--stride <verb>=<m>` or `--loop
<verb>=yes|no` (a loop drops `hold_last`, a one-shot sit or lie gets it back; a walk or run always loops) edits it in
place, the record checked whole before it is written. A changed table sets `checks.weights` back to `not_run`: the
clip check judged the old one. `--set walk=<action>` (or run) is refused when that action
travels and was not made in place at the import: import again with `--own --clip walk=<action>`. Once the version is pinned in `blender/cast.json` it is
refused (a change is then a new version: import again), and so it is while the cast list has problems. Only the table
changes, never the mesh or the rig. `feet`, `look` and `hold` have no command: edit them in `model.json` by hand on an
unpinned version (bone names from `check/import.json`'s `rig.bones`; `look.eyes` in metres at rest, the model's frame),
then `model.py check` it, which names a bone the armature does not have. The look's eyes are the import's guess: a previz
`--project` with `('eyes', '<TAG>')` on a close shot shows where they land (`tools/previz/README.md`, Own rigs).

`fixtures/own-rig/quad.py` builds the test animal, a box dog (20 bones, 3.8k triangles, a collar riding its neck bone)
with five clips: Idle, Walk (each paw planted half the cycle where it was put down while the body moves 0.5 m a cycle
over it; the root motion on the Root bone or, with `--root object`, on the armature object; `--short` ends it a frame
before its loop point), Sit (onto its hind hocks, its paws on the floor within 2 mm
throughout), Wag (the tail alone) and Fly (an ungrounded hop), written as
`.blend`, GLB and FBX; `--turn <deg>` turns it away from -Y and `--lie` lays it as a Y-up file does. The broken copies
for the clip check: `--sink [M]` (Walk 4 cm, or M, lower), `--skate` (its planted paws slide at half the body's speed),
`--seam` (Idle's last frame 10 degrees off) and `--unweighted` (a vertex in no group). `fixtures/own-rig/agree.py`
checks a version against its source file: the rest pose and every clip's posed meshes, every 6 frames, within 1 mm
after normalising and the strip, each rider on its bone, and the `.blend`'s own pose at rest (`AGREE C01 vN ok`). On the Mac (#92):

| Source | Height, up, facing | Clips (the guessed table) | Walk | Agrees |
|---|---|---|---|---|
| quad `.blend`, `.glb`, `.fbx` (`--root bone` and `--root object`) | 0.6 m, up by the bones (0), -Y, all six | idle Idle, sit Sit (held; its 4 cm back is not stripped, no WARN), walk Walk, fly Fly (not grounded), wag Wag (over) | 0.5028 m of root motion stripped (off Root, or off the object), drift 0, stride 0.5028 (0.5 at the file's 0.597 m) | 0.000 mm, the rest and every clip; the collar moves up to 0.25 m with its bone and agrees; the pose saved at rest |
| quad `--short` (Walk frames 1-24 of a 24-frame cycle) | as above | as above | loop point a frame after the last (seam 11.6 degrees, its largest step 11.6), 0.4819 m stripped, stride 0.5028 over the cycle, `cycle_seconds` 1.0 (`seconds` 0.9583) | 0.000 mm |
| quad `--turn 90`; `--lie` (Y-up) | turned back by -90; stood up by 90 (the bones) | as above | as above | 0.000 mm |
| Khronos Fox (`Fox.glb`, CC0 model by PixelMannen, CC-BY 4.0 rig and clips by @tomkranis), 0.5 m | up by the bones (0), -Y, no WARN | idle Survey, walk Walk, run Run; feet the two `Foot02` and the two `Hand` bones (at the floor) | in place: stride 0.5023 m (Run 1.7949 m) from the planted feet | 0.000 mm |

It writes `v<N>/<CID>-model-v<N>.blend` (the mesh only, at an identity transform, in metres; with `--keep-rig` the
armature, its meshes and the actions), `v<N>/model.json`,
`v<N>/check/import.json` (the source's sha256 before and after, the rules used and their evidence, triangles in and
out, vertices merged, the box, the landmarks, the arm angle, `head_to_height` with the style's band, the open edges and
loose parts, the textures filtered, the turntable's views, the seconds) and `v<N>/turntable.png` (front,
three-quarter, side and back, 512 px each, EEVEE, the model's own materials under a neutral light; #17 brings the
style's look). A mesh with more than 0.5 % of its edges open prints "open mesh (holes will show)": remake a character
with Tripo or Meshy. `source/` is only read. A second run makes `v<N+1>`. A failed run leaves no version.

It prints the facts and `IMPORT C01 v<N> ok`, or `IMPORT C01 v<N> fail <why>` (both exit 0); `IMPORT C01 refused:
<why>` exits 1, no such film or file 2.

**The clip check** (#76, story 76d: `clip_check.py`) is an own rig's gate, as `figure_check.py` is a humanoid's. It plays
every clip of a version's table and says pass or fail with numbers. From the sandbox:
`python3 scripts/blender-runner/submit.py blender --script studio/tools/blender/clip_check.py -- --film <film> --model
<CID>@<N> [--res 240]`.

The film needs its `previz/film.json` (the check reads its fps; none is made for it). The version is built as a scene builds it (`cast.own_figure`), at its own height, in `--beauty draft`. Nothing is pinned,
so `model.py clips` can still fix the table after a failure. Each clip is measured **alone**: its action on the
armature with the NLA off, so there is no crossfade, a loop for one cycle to its loop point. Then the walk and the run go
along a 6 m straight path and a 90 degree curve at their own speed (rate 1), there is a 90 degree turn, and, with a
`look`, there are three looks inside its clamps. Every clip is measured before the first `look_at()`, because the
scene's look Damped Tracks are not the clip. None of `figure_check.py`'s humanoid gates run. The limits are
`meshfit.LIMITS['own']`, scaled by `meshfit.own_limits(height)`:

| Measure | Limit | What |
|---|---|---|
| `clips.missing` | 0 | A clip whose action keys none of the armature's bones |
| `<verb>.lowest` | ≥ −0.02 × H/1.70 m; a gait (`walk`, `run`) ≥ −0.045 × H, never past −0.03 m | The lowest vertex over a grounded clip: no sinking. A game clip's paws roll through the floor plane as they push off (the Fox's run −4.3 % of its height, its walk −2.3 %), so a gait has its own floor; the cap keeps a tall character's (−7.65 cm at 1.70 m) from hiding a sink. The Fox's run passes by 1.1 mm (−0.0214 against −0.0225) |
| `<verb>.float` | ≤ +0.03 × H/1.70 m | The same lowest point, and a held one-shot's end too: no hovering. `grounded: false` skips both with a note |
| `<verb>.root_drift` | ≤ 0.05 × H, for a loop | The root bone's move across the floor, first frame to last (the import's `root_drift`). A one-shot's is only reported; `<verb>.root_reach`, the farthest from the first frame, is reported |
| `<verb>.loop_seam_deg`, `_m` | ≤ 2 degrees, ≤ 0.01 m | A loop's first frame against its loop point. For an `after` loop point, it is the wrap step's excess over the steps beside it. The note names the bone nearest the root with the most |
| `walk.slide`, `run.slide` | ≤ 0.03 m, the mean step | `examples/own-rig/feet.py` on the straight 6 m, at each foot's contact point on the mesh. `_worst` and `_curve` are reported: the Fox's walk rolls each paw 2.5 cm on average and 3.5 cm at worst at its exact rate. With no `feet`, it is skipped with a note. A walk with no planted step, or no contact vertex on any skinned mesh, fails; a run with none (a gallop) is reported as not measured, with a WARN |
| `rig.zero_weight` | 0 | Vertices with no weight on a bone a clip moves, or one under it, of every mesh with an Armature modifier (one with no vertex group counts whole). A glTF exporter puts an unweighted vertex on its `neutral_bone`. A bone moved only by IK or a constraint is not keyed by a clip, so its vertices count, falsely: no fixture has one yet |
| `rig.edge_stretch_p99`, `_p999`, `_max`, `rig.joint_stretch_p99`, `rig.joint_collapse` | reported (path B's 1.35, 2.0, 1.8, ≥ 0.70 of the ceiling beside them) | Over the rig's own deform bones, every 12th frame of every clip, against rest; collapse is a share of `collapse_ceiling()` at the child's swing. These are the author's weights, as path C's skin is (#13 Q2), so they are reported, not gated. Each one past path B's limit prints `CLIP CHECK WARN rig.<measure> …` and is marked `past_limit`. The worst max frame's ten edges are named |
| `look.aim` | ≤ 5 degrees | The gaze off each point, at the look and in its hold |
| `speed.walk_rate`, `run_rate`, `turn.slide` | reported | |

It writes `clip-check.json`, `clip-sheet.png` and `clip-<verb>.mp4` to `<film>/previz/CLIPCHK-<name>/check/`, copied
to `v<N>/check/`:
- `clip-sheet.png`: each clip side on at 0, 1/4, 1/2 and 3/4 of its frames, a row a clip. It is the own rig's approval card.
- `clip-<verb>.mp4`: each clip alone at 480 px; a loop for one cycle, so it loops.

It also sets `checks.weights` in `model.json` to `pass` or `fail`, that key alone. It prints a `CLIP` row per clip,
`MEASURE` lines and `CLIP CHECK PASS`, or `CLIP CHECK FAIL <n> failed: …` (exit 1).

The import calls a clip whose seam is past 2 degrees a one-shot. If you mean it to loop, say so with `model.py clips
<film> <CID> <N> --loop <verb>=yes`, and the check then measures its seam. On the Mac (#95):

| Model | Result | Values |
|---|---|---|
| quad, `.glb`, 0.6 m | PASS | lowest: idle −0.0060, sit −0.0018 (it ends −0.0017), walk 0.0000 (gait limit −0.027); walk slide 0.0000 mean, 0.0008 worst. Drift, seams and look all pass. The sit's collapse 0.15 at the hocks is past path B's (WARN) |
| quad `--skate` | FAIL 1: `walk.slide` | 0.1247 mean, 0.1257 worst |
| quad `--sink 0.014` imported at 1.70 m | FAIL 1: `walk.lowest` | −0.0399 against the cap −0.03 (uncapped, −0.0765 would pass it) |
| quad `--sink --seam --unweighted`, then `--loop idle=yes` | FAIL 4: `walk.lowest`, `idle.loop_seam_deg`, `rig.zero_weight`, `idle.lowest` | walk −0.0402; idle seam 10.0 degrees at the Spine; 1 vertex on the exporter's `neutral_bone`; the 10 degree pop also sinks the idle −0.0307 |
| Khronos Fox, 0.5 m | PASS | lowest: Survey −0.0001, walk −0.0117, run −0.0214 (gait limit −0.0225, 1.1 mm to spare). Walk slide 0.025 mean (0.035 worst, 22 steps); the run has no planted step (WARN). Look 0.57 degrees. Reported past path B's (WARN): p99 2.63, p999 4.71, max 5.83 (the shoulder's body-to-arm edges in the gallop), joint p99 2.66, collapse 0.03 (Tail02; the import guesses a glTF bone's tail, so a distance from the bone is a rough measure) |

**Hyper3D** (#76, story 76e: `rig_hyper3d.py`) rigs a generated animal or creature on fal.ai: Hyper3D Rigging
(`hyper3d/rigging`, $0.20 a request) makes its skeleton, its weights and up to 10 stock clips, and the result is
imported as an own rig. Meshy's rigging (path D) is for humanoids only. On fal, a quadruped needs Hyper3D.

```
.venv/bin/python tools/blender/generate.py quote <film> --cid C02 --prompt "a brown dog" --kind creature
.venv/bin/python tools/blender/generate.py run <film> --quote <QID>                       # after the go
.venv/bin/python tools/previz/blender_run.py tools/blender/import_model.py -- --film <film> --cid C02 \
    --source C02-h3-1-text-to-3d-1.glb --height 0.6 --kind creature                         # v1: the mesh, rig null
.venv/bin/python tools/previz/blender_run.py tools/blender/rig_in.py -- --film <film> --cid C02 --version 1
.venv/bin/python tools/blender/rig_hyper3d.py clips --category canine                     # the stock clips' ids
.venv/bin/python tools/blender/rig_hyper3d.py quote <film> --cid C02 --version 1 --template quadruped \
    --clip idle=<clip id> --clip walk=<clip id> [--go "<the owner's words>"]
.venv/bin/python tools/blender/rig_hyper3d.py run <film> --quote <QID>                    # after the go
.venv/bin/python tools/previz/blender_run.py tools/blender/import_model.py -- --film <film> --cid C02 \
    --source C02-hyper3d-rig-v1.glb --height 0.6 --own --clip idle=<action> --clip walk=<action>   # v2: the own rig
```

1. The mesh is a creature's (`--kind creature`: four legs, standing, side on, legs apart, in place of the style's
   T-pose words), and so is its import (`--kind creature` again: stood on its feet and faced front, `checks.proportions`
   `n/a`). Hyper3D does not turn the model, so when the import warns, look at the turntable's front view before the quote.
2. `rig_in.py` writes that version's mesh as `v<N>/hyper3d/<CID>-v<N>-rig-in.glb`. It is glTF binary, +Y up, facing +Z
   (the kit's -Y), with +X the character's left, as Hyper3D asks. Its textures are in the file and its shape keys are
   left out. It is refused for a version rigged already.
3. `rig_hyper3d.py clips` lists Hyper3D's stock clips through fal (`hyper3d/rigging/animations`, free, so there is no
   card and no row; it needs the key): each one's id, name, category (`canine`, `bird`, `leanhooved`, …), loop and
   seconds.
4. `rig_hyper3d.py quote` quotes the rig through the fal client (`tools/fal/README.md`): kind `rig`, stage
   "2 Characters", label "C02 rig v1 hyper3d". The input is the catalogue's pinned defaults (a GLB, `shell` skinning,
   looping clips `in_place`), the file, `--template` as `bone_template` and the `--clip` ids as `animation_presets`.
   The verbs are kept on the quote. The card asks for the go unless `--go` names the owner's words, and over the film's
   cap it asks anyway. The film's open quotes count against the cap. Refused, one line each: a version rigged
   already, no rig-in file (it names `rig_in.py`), a Hyper3D rig of vN already in `model/source/` (it names the
   import), a quote of vN still open, no `idle` clip, more than 10 clips, and a verb or an id given twice.
5. `rig_hyper3d.py run` is `fal.py run`'s, into `model/source/<CID>-hyper3d-rig-v<N>.glb` (fal's `model_mesh`: the rig
   with every clip) with its receipt and its `spend.md` row. The receipt's `result` keeps each clip's action name
   (`animations.*.action_id`). A failed job writes no file, so no version is made. It prints the import: `--own` with
   `--clip <verb>=<action>`, at vN's height. Hyper3D names each action by its clip id and gives them back in its own
   order (#96's run: sorted by id), so each verb gets the action named by its id. When the ids do not come back as the
   actions' names, it gives no `--clip` (the order says nothing) and asks you to name each one on the import, from the
   receipt's actions. Check them on its `clips.png`, and fix the table with `model.py clips` if needed.
6. That import makes the own rig. The receipt names vN's rig-in file, so the record keeps vN's provenance (the
   generated mesh, rule `rig-in`, turn 0), and `rig.paid` comes from the receipt. `clip_check.py` is its gate.

When the file is a paid rigging job's (its receipt beside it: Hyper3D's), the `--own` import does two more things a
generated creature needs. Any other file gets neither, so the clip check's floor gate sees its clips as they are (the
76d fixtures still fail on a sunk clip).
- It drops the small loose pieces away from the body: under 1 % of the vertices and more than 1 % of the largest extent
  off it, the body measured across every deformed mesh (a WARN, `rig.strays_dropped`). `--keep-strays` keeps them.
- When the idle clip stands more than 1 mm under the floor, it lifts the root by that much, the same for every clip,
  and the look's eyes and the box with it (a WARN, `rig.normalise.lift`). The rest pose then stands that much above
  the floor. `--lift` does this for a file without a receipt.

On the Mac (#96, film `scratch.nosync/m76e/dog`, about €0.37: $0.20 for the mesh, $0.20 for the rig, the list prices;
what fal billed is not confirmed, since the key has no BILLING scope for `fal.py settle`):

| Step | Result |
|---|---|
| Tripo H3.1 dog, `--kind creature`, cute style, 0.6 m | 29,314 triangles. The plain import laid it on its side and left it 45 degrees off -Y: it needed `--up z --turn -45`. `--kind creature` (#118) reads both from the file's vertices: 4 feet on the floor, its mirror plane 47 degrees off (45 used), toes and head at one end |
| `rig_in.py` | 3.8 MB GLB, +Y up 0 to 0.6 m, the head at +Z, 3 textures |
| Hyper3D, `quadruped`, clips `canine_000001` idle, `canine_000007` walk, `canine_000002` run | 33 bones (Hips, a spine of 3, a neck, a head, 4 legs with feet and toes, a 4-bone tail). The actions came back named by their ids, sorted by id |
| `--own` import | Up by the bones, faced by its head bone (agrees with the rig-in's turn), feet the four toe bones, the look on Head; walk stride 0.3946 m. One stray piece dropped (81 vertices, 4.7 cm under the belly); idle stood 2.04 cm under the floor, so the root is lifted 0.0204 m |
| `clip_check.py` | **PASS** with idle and walk: lowest idle -0.00003, walk -0.0132 (gait limit -0.027); walk slide 0.013 mean, 0.023 worst; drift at most 0.0004; look 0.48 degrees; no unweighted vertex. Reported past path B's: p99 4.24, p999 11.8, max 28.8, joint p99 8.27, collapse 0.37 (Hyper3D's weights) |
| g_dog's path (`--walk-only`: no wag or sit clip), grey and beauty draft | Builds; the walk plays at 1.6 times its clip (a WARN) |

The run clip (`canine_000002`, "galloping at full speed") sank to -0.0307 against the gait limit of -0.027, even with
the lift, so it was dropped from the table (`model.py clips --drop run`). The limits stay as they are. The success
criterion asks for idle and walk only. A gallop can be rigged again later (`canine_000033` is the other one).
Without the stray piece and the lift, every clip failed: idle -0.0204, walk -0.0411, run -0.0511.
With the lift and the strays only for a paid rigging job's file (#96 review), v9 of the dog passes the same (its eyes
lifted to 0.4997 m with the root; the run's action, guessed as a verb of its own, dropped again), and the 76d fixtures
are as before: the broken quad (`--sink --seam --unweighted`, `--loop idle=yes`) fails its 4, `idle.loop_seam_deg`,
`idle.lowest`, `rig.zero_weight` and `walk.lowest`, with no lift and no WARN, and the clean quad and the Fox pass.

### Rigging

```
.venv/bin/python tools/previz/blender_run.py tools/blender/rig.py -- --film <film> --cid C01 [--version N] [--path A|B|D] \
    [--bends <figure-check.json>] [--skinning lbs|dqs] [--export | --rigged <file in model/source/>]
.venv/bin/python tools/previz/blender_run.py tools/blender/rig.py -- --film <film> --cid C01 --version N --path C [--map <id>]
```

`rig.py` rigs an imported version to the kit's skeleton, in its own folder, and writes the model file the beauty pass
binds (`kit/cast.py`: an identity transform, metres, the kit's rest pose, a vertex group per kit bone). `--version` is
the newest by default, `--path` C for a version imported with `--keep-rig`, else the style's `rig.default`. It refuses,
one line each: a version already rigged (re-import for a new version: the T-pose mesh is gone once a version is rigged),
`checks.proportions` not `pass` (the import's reason; use path D, #34, or a rig of your own, path C, #13; path C does
not need it), a version that kept its rig on paths A, B and D (rig it with `--path C`, or re-import it without
`--keep-rig`), one that kept none on path C ("re-import the rigged file with --keep-rig"), and a mesh whose landmarks
moved more than 1 mm since its import. Path D is never a style's `rig.default`: it is asked for with `--path D`.
A model's own shape keys (visemes, blinks: `face.py`'s shape-key route) are kept by paths A and B, checked on the Mac
(path D shares B's weight transfer and turn, but has not been run with keys; its `--export` leaves the keys out of the
GLB Meshy rigs): the turn to the rest pose deforms each key with the mesh, and `check/rig.json`'s `shape_keys` gives each key's farthest move before and
after; a path that drops or flattens a key is refused ("the rig (path A) dropped the shape keys …").

- **Path A, rigid parts** (`rigid_parts`, the blocky style's): the T-pose mesh cut into one rigid part per kit bone,
  Minecraft-like. The head is everything from the head base up (moved down under the whole head box), the legs
  everything below the hip joint, the arms everything out from the shoulder line (and, above the head base, out past
  the head), cut at the elbow and the wrist, then the neck, the hips and the spine (`meshfit.zone_tree`). A loose piece
  goes whole to its zone unless 20 % or more of it lies in others; the rest is bisected along the zones' planes, split
  on every seam and capped on both sides, so no face spans two bones and a bend never shows the inside. Every vertex
  is 1.0 on its bone. Each joint sits on the middle of its seam (a rigid part turns about it, so the seam stays shut; the hip and knee joints
stay on the landmarks' leg line, since an apron in front of the legs is part of their seams and would pull them off),
  the shoulder moved out by the arm's half thickness so the hung arm clears the torso; the arms are turned to the kit's
  rest pose. The proportions are rewritten from those joints: `source: landmarks`, `fit: "rig A shoulder clearance,
  joints on seams v1"`.
- **Path B, automatic weights** (`auto_weights`, the cute style's): smooth weights for a smooth character, on its
  T-pose mesh. It is a strict tool, suited to humanoid proportions;
  chibis usually route to D (#34, Meshy rigging through fal; below) or C (#13): a short torso's hips stretch the belly and the
  seat past its gates when seated, kneeling or walking (Results, below).
  0. Its proportions: the import's landmarks with the shoulder joint at the arm's root, moved out by the arm's half
     thickness as path A moves it (`meshfit.clearance`; `fit: "rig B shoulder clearance v1"`), so a swung arm turns
     about the arm and not the armpit (#75: at the torso's side, the walk's 35-degree swing folded the armpit,
     collapse 0.26 against 0.68). The first run, without `--bends`, writes them to `vN/path-b/proportions.json` and
     prints the grey control to make from them (`figure_check.py --proportions` that file `--height <h> --name
     b-C01-vN`) and the run to make next (exit 0; nothing else written). A pass writes them into `model.json`; a fail
     keeps the import's.
  1. Welded: vertex pairs that are one point (under 0.1 mm) are merged as the import merges them (a user `.blend` may
     have skipped it).
  2. Step 0's bones are laid out in the T-pose, the arms along the mesh's arm line, and Blender's bone heat weights
     the mesh. A try fails when a vertex has no weight, a kit bone has no vertex at 0.5 or more (`weak_bones`), or a
     face's corners share no bone. Then the proxy: a voxel remesh of a copy (its largest dimension / 90), heat weights
     on it, and a Data Transfer to the mesh (each vertex from the nearest face, groups by name); while it still fails,
     once more at / 60. The try with the fewest faults is kept (heat on a tie); `check/rig.json` says which (`heat`,
     `proxy/90` or `proxy/60`), every try's faults, and `weak_bones_after`, the cleaned weights' (a static gate).
  3. Cleaned (`meshfit.clean`), in this order: the head clamp (a vertex above the head base by 0.15 of the head is the
     head's alone, and from the base up to there it blends linearly, so a chibi's big cheeks take no arm or spine
     weight; a raised hand, out past the shoulder, mostly on its arm and nearer its arm's bones than the head bone, is
     left alone); the leg clamp (no thigh, shin
     or foot weight above halfway from the waist to the shoulder line, fading linearly from the hip joint up to it (the
     waist alone squeezed the blend into the seat, which a swung thigh then stretched), what a vertex
     loses given to its upper-body bones: heat spreads a short-bodied chibi's legs up to its armpits, and a swung thigh
     then drags the shoulders); vertices that are one point (a
     split the import kept for a sharp edge) given their mean weights, so they never crack; the 6 largest weights kept,
     none under 0.01, adding up to 1; a vertex still at zero takes its nearest weighted neighbour's weights (along the
     edges, then by distance), but only when they are at most 0.5 % of the vertices. Six, not the usual 4: with 4,
     neighbours at the crotch kept different 4th bones and a bent knee tore the edge between them. Blender's Armature
     modifier has no limit and the kit renders in Blender; a glTF export would need its own 4-influence pass.
  4. The arms are turned to the kit's rest pose with those weights and the skinning, and the vertex groups kept.
  5. The joint test bends the joints as the kit does, not by a fixed 90 degrees. `--bends` is a grey
     control's `figure-check.json` at step 0's proportions and height (`figure_check.py --proportions
     vN/path-b/proportions.json --height <h>`): its `bends` are the most the kit swings each joint (its twist about the bone left
     out): each knee and hip at the sit and at the kneels, each knee, hip and shoulder in the walk, and each elbow at
     the reaches and in the HANDS presets. Each is swung by that much on both sides, the knee back, the hip, the
     shoulder and the elbow forward, and measured with `joint_stretch_p99` and `joint_collapse` beside the rest. A bend
     path B does not know is refused, one line; two bends the same (bone, degrees and split) are tested once. The
     control must be step 0's: `--bends` is refused for the mannequin's run, or when the control's `hip_h`, `leg`,
     `arm`, `ankle_h`, `thigh_r`, `head_len` or `eyes` differ from them by more than 0.001 (body units); a control
     made from the import's `model.json` has the shoulder on the torso's side, and is refused.

  `--skinning` is the Armature modifier's blend: `lbs` (linear, the default) or `dqs` (preserve volume, dual
  quaternions). It is used for the turn to rest and the joint test, and recorded as `rig.skinning`, which the beauty
  pass's `bind()` follows. LBS is the default: preserve volume keeps a bent elbow or knee fuller, but stretches its
  outside more and tears an apron's hem worse when seated (#12's Mac runs).

  Past any limit nothing is rigged: `rig` stays `null` and the `.blend` keeps the unrigged import, so the beauty pass
  refuses it and nothing torn can be rendered. `model.json` gets `checks.weights: fail`, `check/rig.json` the facts,
  and `rig.py` exits 1 with each measure past its limit and its value, then: "Next: path D, Meshy rigging through fal
  (#34; paid, a quote card first), or a rig of your own (path C, #13)", and path D's three commands for this version
  (`--path D --export`, `rig_meshy.py quote`, then after the go `rig_meshy.py run` and `--path D --rigged` with the
  same `--bends`). It adds "open mesh: remake with Tripo or Meshy" when the import found the mesh open (so does the
  refusal of a version that is not a T-pose).
- **Path D, Meshy's weights through fal** (`auto_weights` with `map: meshy`, #34): the paid fallback for a humanoid
  path B refuses. The same mesh, the same armature, the same bends and the same gates as path B; only the weights come
  from elsewhere, Meshy's auto-rig on fal.ai (`fal-ai/meshy/rigging`, about $0.20 a rig; skeleton `meshyrig`, no
  fingers, no animation clip, as the catalogue's defaults pin). It rigs the version in place and is refused as path B
  is (rigged already, proportions not `pass`, landmarks moved).

  ```
  .venv/bin/python tools/previz/blender_run.py tools/blender/rig.py -- --film <film> --cid C01 --version N --path D --export
  .venv/bin/python tools/blender/rig_meshy.py quote <film> --cid C01 --version N [--go "<the owner's words>"]
  .venv/bin/python tools/blender/rig_meshy.py run <film> --quote <QID>                     # after the go
  .venv/bin/python tools/previz/blender_run.py tools/blender/rig.py -- --film <film> --cid C01 --version N --path D \
      --rigged C01-meshy-rig-vN.glb                                                         # writes vN/meshy/proportions.json
  .venv/bin/python tools/previz/blender_run.py tools/blender/figure_check.py -- --film <film> \
      --proportions <the version>/meshy/proportions.json --height <h> --name meshy-C01-vN    # its grey control
  .venv/bin/python tools/previz/blender_run.py tools/blender/rig.py -- --film <film> --cid C01 --version N --path D \
      --rigged C01-meshy-rig-vN.glb --bends <film>/previz/FIGCHK-meshy-C01-vN/figure-check.json
  ```

  1. `--export` writes the T-pose mesh as `v<N>/meshy/<CID>-v<N>-rig-in.glb`: glTF binary facing +Z (glTF's front,
     the kit's -Y), its textures in the file (Meshy rigs an untextured mesh poorly); refused over Meshy's 380,000
     triangles, which a normalised import never is.
  2. `rig_meshy.py quote` quotes it through the fal client (`tools/fal/README.md`): kind `rig`, stage "2 Characters",
     label "C01 rig vN meshy", the file and the record's height (`height_meters`). The card asks for the go; `--go` is
     only ever the owner's words, never written by the tool, and over the film's cap the card asks anyway. The film's
     open quotes (not run, their cards not closed: `fallib.open_eur`, path D's alone for now) count against the cap. Refused, one line each: a version rigged
     already, `checks.proportions` not `pass`, no export (it names `--export`), a Meshy rig of vN already in
     `model/source/` (nothing to pay for: it names `--rigged`), and a quote of vN still open.
  3. `rig_meshy.py run` is `fal.py run`'s (the job id written before polling, a re-run polls and never sends again,
     exit 5 while it is still running at fal) into `model/source/<CID>-meshy-rig-v<N>.glb` with its receipt (Meshy's
     `rig_task_id` in its `result`) and its `spend.md` row. When Meshy could not finish analysing the pose (fal's
     `service_unavailable`, a 503), the job's row says `about $0 (failed: …, refund unconfirmed)` and it is quoted
     again once, with the same go ("… meshy (retry)", recorded on the first as `retried_by`); it runs at once when
     that go covers it, else its card asks. Running the first again never makes a second retry: "retried once already
     (<QID>): quote it again yourself". Any other failure, a 400 or a 422, is one plain line. Meshy refunds a failed
     task; whether fal does shows in `fal.py settle`, which writes what fal billed. No key: exit 4, the `FAL_KEY` line.
  4. `--rigged` imports Meshy's file (its armature at rest; the bone-shape sphere Blender's importer adds is left out)
     and maps it with `bonemaps/meshy.json`: each kit bone's Meshy bones (the spine chain and the clavicles on `spine`,
     `Head`, `head_end` and `headfront` on `head`, `ToeBase` on `foot.*`, fingers, when there are any, on `hand.*`).
     A skeleton that is not meshyrig's family is refused, naming the kit bones it leaves unmapped. Meshy's mesh is
     fitted to the version's by its box, one scale (Meshy works in centimetres at the height asked, and re-centres
     the depth), and its merged weights are copied onto the version's own mesh by a Data Transfer (each vertex from the
     nearest face, interpolated; groups by name). When the version's vertices lie more than 5 mm (p99) from Meshy's
     surface it is refused, "Meshy changed the mesh" (the two chibis' were 0 mm).
  5. Meshy's joints are mapped to kit bones (each head a named joint; a chain's end tail the bone's extent along the
     hand or the foot; the head's tail straight up to the model's height, since the kit's rest head is upright and
     Meshy's `head_end` leans and stops short), mirrored when a pair is more than 1 cm off (`body.check` needs it),
     and the version's proportions are made from them the way path A makes its own (#72): the arms hung as the kit's,
     `body.from_rest_bones` (`source: rig`, `fit: "rig D Meshy's joints v1"`), the torso's measured half breadths,
     `thigh_r` the back of Meshy's thighs behind its hip joint. So the kit bends the mesh at the joints Meshy's weights
     blend about, and, once it passes, the grey previz gets Meshy's proportions. Each head's distance from the landmarks' joints (the
     import's record, its arms on the mesh's arm line) is reported as `joints_from_landmarks_m`, the raw weights'
     faults (before the cleanup) as `weights.raw`.
  6. Without `--bends`, that is all: the proportions are written to `vN/meshy/proportions.json`, and it prints the
     grey control to make from them (`figure_check.py --proportions` that file) and the run to make next (exit 0;
     nothing else written). The control is new because the bends are the kit's at these proportions: a control at
     the import's proportions is refused, "the control's proportions are not this version's".
  7. With `--bends`, path B's steps 3 to 6 about Meshy's joints: the cleanup, the turn to the new proportions' rest
     pose, the joint test at `--bends`, the contract and the save, with path B's limits. Only a pass writes the new
     proportions into `model.json`.

  A pass writes Meshy's proportions and `rig: {kind: auto_weights, skinning, map: meshy, paid: {service, endpoint,
  job_id, cost}}` (the receipt's) with `checks.weights: pass`, and the beauty pass binds it exactly as path B's (`kit/cast.py`). The
  `provenance` stays the mesh's: the mesh is unchanged. `check/rig.json` has path B's keys and `path: D`, `meshy`
  (the file, its sha256, the fal job id, Meshy's `rig_task_id`, the mirrored pairs, its armature, the kit joints from
  it and the landmarks' joints), `transfer` (`p99_m`, `max_m`), `joints_from_landmarks_m` and `weights.raw`. It prints
  `RIG C01 vN ok (meshy)`. A fail is written as path B's (`rig` null, the `.blend` untouched, `checks.weights: fail`,
  the import's proportions kept; Meshy's stay in `vN/meshy/proportions.json` and `check/rig.json`), with "Next: a rig of your own (path C, #13)".

- **Path C, a rig of the model's own** (`external`, #13): a humanoid that comes with its rig (Meshy's, Mixamo,
  Rigify, VRM, or yours with a bone map) keeps its skeleton, weights, shape keys and actions; the kit drives it at
  render time (#13b). On a version imported with `--keep-rig`, `rig.py --path C [--map <id>] [--trail <ear or tail>=<bone>,...] [--rest <ear or tail>=<turn>:<lift>,...]`, on the Mac:
  1. the family, from the bone names: `bonemap.detect` tries every `bonemaps/<id>.json` (a map's `strip`, Mixamo's
     `^mixamorig[0-9]*[:_]`, taken off the names first; a `.vrm`'s names read through its own humanoid table, refused
     without one), and the one whose bones are all in the rig is it (two that fit are a fault in the maps). `--map`
     forces one. A rig no map fits is refused: "the rig is no family the kit knows (closest: meshy: kit bones … unmapped
     (no …)); add a bone map (bonemaps/<id>.json), or keep it as its own rig: import the file again with --own (#76: animals, creatures, own clips)". The
     rig's bones the map leaves out (extra spine segments, fingers, toes) are kept and ride their parents. **Ears and tails** among them,
     found by the word `ear` or `tail` in a bone's name (`LeftEar1`, `ear_01.L`, `Tail3`; not hair, clothes or jewellery: `EarRing`, `pony_tail`, `CoatTail`; and only bones that carry skin, so no Rigify control), are chains that move along by
     themselves in a finished take (`tools/previz/README.md`, `kit/trails.py`): `rig.trails`, `ear.L`, `ear.R`, `tail`. They are held as the file has them, or
     as `--rest` says, in degrees to the character's left and up for each bone from its root on: `--rest tail=-40:-10,-30:0,-15:15` curls a
     tail that points straight back to its right and up, where the front view shows it. `--trail` has the last word on the names: `--trail ear.L=Lug1,Lug2` for bones called something else,
     `--trail hair.L=Strand1,Strand2` for a loose strand of hair or a bun, which is never found by itself, `--trail tail=` for one that is none, `--trail none` for none at all. A version rigged before this has none: rig a new one. The maps:
     `meshy`, `mixamo` (any `mixamorig[N]:` prefix; the eyes, the head's top and the toes' ends ride their parents),
     `vrm` (`humanoid: vrm`: VRM humanoid names, VRM 0.x and 1.0, through the file's table; VRoid-shaped: the neck and
     the toes, optional in VRM 1.0, required; chest, upperChest and the shoulders riding the spine) and `rigify` (the
     DEF bones Rigify generates from its Basic Human or Human meta-rig). Helpers (`bonemap.helpers`, `check/rig.json`'s
     `helpers`) join a kit bone's bones, so they turn with it: a `.vrm`'s aim bones, read from its own
     `VRMC_node_constraint` (`bonemap.vrm_constraints`; Blender's glTF importer drops them), join the kit bone of
     their source's parent (VRoid's `J_Aim_L_Shoulder` aims at the lower arm: the upper arm's), and a bone that rides
     no bone of the map but by the map's `counterpart` (rigify's `["^ORG-", "DEF-"]`: the Human meta-rig's face bones,
     hung from `ORG-face`, ride the head through `DEF-spine.006`) joins that one. A `.vrm`'s roll bones (`J_Roll_`: a
     share of a twist or a bend) are not helpers and keep riding their parents; their twist share is not applied. A
     weighted deform bone that rides no bone of the map is a WARN (it would stay at rest);
  2. the meshes at rest in the world (a copy, measured and thrown away): the landmarks against `check/import.json`'s,
     and each vertex's kit bone by the map's groups;
  3. the joints, read from the rig by the map's `joints`, and the kit's rest pose made from them: the arms hung as the
     kit's (`body.hang_arms`), the legs straight down (`bonemap.hang_legs`). The proportions come from that pose as
     path D's do (`source: rig`, fit "rig C bone map v1", the head upright to the height); a `.L`/`.R` pair more than
     1 cm off mirrored is mirrored in the record (the kit's figure is) with a WARN, and the rig is left as it is; past
     0.03 of the height it is refused (a joint mapped to the wrong bone). A rig whose left is not on +x is refused
     first: "the rig's left is on -x: it faces +Y; re-import with --turn 180". `body.check` refuses bad proportions;
  4. the rest correction: for each mapped chain, the pose that turns the rig's rest pose (T or A) into the kit's, stored
     per driven bone (the map's `drive`, else its first bone: Meshy's `Spine02`, `Head`, `LeftFoot` …) as a quaternion
     with its degrees in `check/rig.json`'s `rest_correction`, and each of its loose bones (`bonemap.loose`: those its
     kit bone's own bones do not carry, the hips' top bone, a Rigify DEF bone hung from an ORG bone, a helper) turned
     with it, as `loose: {bone: quaternion}`. The rig is still while it is posed: every bone's pose cleared first (a
     clip's last frame), its action, NLA, constraints and drivers off (Rigify's DEF bones follow its controls), all
     put back after. The posed joints must land within 1 mm of the kit's (a refusal names the kit bone farthest
     off). The author's rest pose and weights are never applied or rewritten (shape keys would block it, and the rig
     is theirs);
  5. the joint test, reported and never gated (#13 Q2: the weights are the author's): the copy, weighted to the kit's
     bones by the map, turned to the kit's rest pose and bent as path A bends it, each measure beside path B's limit
     (`past_path_b_limits`), for the owner to compare;
  6. the contract and the save: the `<CID>-root` Empty at the top holding the import's N, the armature under it, each
     mesh it deforms its child at an identity transform (a mesh parented to it kept so), feet on z 0 and the top at the
     height, every deformed vertex weighted to a deform bone. The armature is
     renamed `<CID>-rig` and written with its meshes and actions over the version's `.blend`; `model.json` gets `rig:
     {kind: external, map, armature: <CID>-rig, skinning (dqs when the file's Armature modifier preserves volume, else
     lbs; `--skinning` is refused), paid (the rigging job's receipt, Meshy's)}`, the new proportions and
     `checks.weights: pass`. `checks.proportions` stays the import's landmark check (the style's T-pose and
     `head_to_height`), which path C does not need: both Meshy chibis fail the cute style's `head_to_height` and are
     rigged. Where the import found no T-pose to measure (an animal's tall ears taken for its neck, an A-pose), the rig's
     own joints are judged in its place, by the style's `head_to_height`, so a good rig can be published;
     `check/rig.json` path C, the source file and its sha256, the family, `bones_unmapped`, the rig's joints at its
     rest, `rest_correction`, `mirrored_m`, the joint test and its static measures. It prints `RIG C01 vN ok (external,
     meshy)`.

  **The bind and the bake** (#13b, `kit/cast.py`). In beauty mode (`--beauty draft|final`) a pinned path C version
  keeps its own rig; the grey figure is the hidden mannequin that plays the scene, as in previz:
  1. `swap_rig()` (shared with #76's own rigs; no bone-map logic) appends the `.blend`'s `<CID>-root` Empty, its
     armature (`rig.armature`) and its meshes, as `<KEY>.root`, `<KEY>.rig` and `<KEY>.model.<name>`; the root is
     parented to the figure's armature with the basis `diag(k)` (metres to body units) times the import's N, already
     on the root; only the root's tree is kept (anything else in the file is left out, as the kit's paths' swap
     leaves out what is not a mesh); every constraint on the rig's pose bones and every driver on the rig object whose
     path is `pose.bones[...]` is removed (the count is printed); the grey parts are hidden. **What survives** (for
     13c's Rigify and #76): constraints on the objects themselves (the root, the rig, the meshes), drivers on the
     armature data (`rig.data`, such as a bone's B-Bone or custom properties), drivers on the rig object's own
     channels (its transform, its custom properties), drivers on the meshes and their shape keys (a face's), and the
     meshes' modifiers. A clip of the file's own on its shape keys is not played (`quiet_keys()`, on every path; one
     line names it): the scene plays the character, and it would play over the face's keys. The `.blend` keeps it. None is in the Meshy files; a rig that needs one of them removed or kept working says so in its
     bind;
  2. `retarget()`: the rig's own clip is unassigned (Meshy's one-frame `Armature|clip0|baselayer` keys all 24 bones
     and would fight the constraints; it stays in the file), its NLA turned off (Xbot's seven clips) and its pose
     cleared; with the rig at `check/rig.json`'s
     `rest_correction` and the figure at rest, one Empty per kit bone rides that bone at its driven bone's world
     matrix in that pose (the rig's own, so the Empty takes up the rolls, the rest poses and the rig's 1.5 to 1.6 cm
     unmirrored arm joints); each driven bone gets a Copy Rotation (world to world) from its Empty, the hips' a Copy
     Location too. Each loose bone is posed at its `rest_correction` quaternion and placed from the kit as well: a
     driven one gets the Copy Location too (Rigify's `DEF-upper_arm` and `DEF-thigh`, hung from `ORG-shoulder` and
     `ORG-spine`, which no longer move once their constraints are gone), another one an Empty of its own on its kit
     bone and both (`DEF-shoulder`, `DEF-breast`, `DEF-pelvis`, the Human's face bones; VRoid's `J_Aim_` helpers). The rig's bones the map
     leaves out ride their parents at rest;
  3. `bind()` refuses a figure whose grey parts would render (`cast.mannequin()`). They and the rig's root, armature
     and Empties are marked `beauty_hidden`, which `show()` and `hide_figure()` leave hidden;
  4. `run()` (`kit/output.py`), once per take, after the saved build and before any mode renders or writes facts:
     `cast.bake_all()` bakes each rig over the take (`nla.bake`, visual keys of the pose channels only, never the rig's custom properties; `use_current_action=False`: a new
     action, the file's own untouched), clears the constraints, deletes the Empties and measures the follow
     (`cast.follow()`: each driven bone's turn from its corrected rest against its kit bone's from rest, every 12
     frames; the hips' heads), in one line: `previz kit: BAKER: path C baked 192 frames, follow worst 0.03 deg (hand.L
     at 157), hips 0.0 mm at most (at 49); 0 constraints left, Empties deleted; keys cce3d396cf29` (the keys' digest:
     two runs of a take give the same), also written to the take's JSON as `rigs` (`{KEY: {frames, every, worst_deg,
     bone, frame, hips_m, hips_frame, constraints_left, keys}}`). A bake Blender cannot do stops the run with one line
     (`previz kit: BAKER: path C's bake of BAKER.rig failed (...)`), and an armature with path C's `kit <bone>`
     constraints that no bind registered is a `WARN` (it would play live, unbaked). A beauty run never reuses a saved
     build, so the bind is always fresh. `cast._before_bake()` is the spot for the style's animation feel (#19).

  The previz (grey) is untouched: the goldens are the same. `face.py` gives a path C version its face (#106; Faces,
  below, says how): the card and the lids are meshes of the rig's own, on its mapped head bone, so `swap_rig()` brings
  them with the body, and the author's shape keys come through it untouched.

  `figure_check.py --model C01@<N>` on a path C version needs no control (the hidden mannequin is it, in the same
  run): it gates `follow.worst_deg` <= 3, `follow.hips_m` <= 0.01, `follow.constraints_left` 0 and
  `beauty.mannequin_parts_visible` 0, with the kit's own measures as ever, and reports the author's skin (#13 Q2): its
  edge stretch (`rig.edge_stretch_p99`, `_p999`, `_max`, worst and at each sheet pose, beside path B's limits) and the
  measures on its mesh (`walk.lowest_point`, `sit.thigh_low`, `sit.hanging_foot`, `stand.mesh_top`, and
  `eyes.ray_to_face` until `face.py` has measured the version's eyes on its face, then gated at 0.02 m):
  each one past the kit's limit prints `FIGURE CHECK WARN <measure> <value> is past the kit's limit ...` and is marked
  `past_limit`. Once the version has its extents (`rig.py --extents`, Extents below; #105), what the kit plans from them
  is gated as on paths A, B and D: `lie.*_lowest` >= -0.02 and `hands.lap_*_to_thigh_top` within 0.05, or `out_of_reach`
  with the same proof. A version without the file has those two reported too, past the limit with the same WARN (it names
  the command), so a head through the floor in a lie is never silent. On every path, a bound character whose
  lowest point in a lie stands more than 0.03 x height / 1.70 above the floor prints `FIGURE CHECK WARN lie.<side>_lowest
  <value> floats above the floor ...` (a line, never a fail). A lap with no vertex mostly a thigh's (a robe) cannot be
  measured, so its value is `None`: on paths A, B and D, and on a path C version with its extents, it fails; on a path C
  version without them it is reported with the WARN, as that version's lap is. On the two Meshy chibis (1.0 m, 648 frames), the follow and the skin,
  without extents:

  | version | follow worst | hips | p99 worst (sit, reach, look) | p99 stand, walk, kneel | p999 |
  |---|---|---|---|---|---|
  | cute-tripo C01 v19 | 0.04 deg (shin.L) | 0.0 mm | 2.00 (1.95, 1.95, 1.90) | 1.31, 1.50, 1.35 | 4.01 |
  | cute-meshy C01 v13 | 0.04 deg (hips) | 0.0 mm | 2.37 (2.37, 2.36, 2.30) | 1.42, 1.68, 1.25 | 4.33 |

  The lap (the hands from the thighs' top, both the same) and the lies' lowest points (m, by the side down), without
  extents (reported) and with them (gated; #105):

  | version | lap | back | front | left | right |
  |---|---|---|---|---|---|
  | cute-tripo C01 v19 | +0.087 to +0.027 | -0.147 to 0.000 | -0.013 to +0.080 | -0.035 to +0.001 | -0.030 to +0.001 |
  | cute-meshy C01 v13 | +0.135 to +0.022 | -0.123 to 0.000 | +0.026 to +0.099 | -0.038 to 0.000 | -0.023 to 0.000 |
  | mixamo, Xbot (1.8 m) | -0.003 to +0.007 | -0.022 to +0.004 | 0.000 to +0.009 | +0.006 to +0.041 | +0.006 to +0.041 |
  | vrm, pixiv's sample (1.55 m) | +0.053 to +0.043 | -0.053 to 0.000 | +0.023 to +0.039 | -0.010 to +0.029 | -0.010 to +0.029 |
  | rigify, Human (1.0 m) | +0.058 to +0.017 | -0.103 to 0.000 | -0.039 to +0.030 | -0.025 to +0.023 | -0.025 to +0.023 |

  All five pass with extents, none `out_of_reach`. **The chibis float face down**, 0.08 and 0.10 m, past the 0.018 m that
  prints the WARN: the turned head's box rests on its corner, not on the head's round surface (`body.extent_corners()`,
  every path's). A closer shape is #123. The other three float 0.02 to 0.04 m in some lies, with the same WARN, as the
  kit's own rigs do (blocky-tripo's side lies 0.036, cute-v2's front 0.030).

  Meshy's weights stretch the seat and the arms well past path B's limits at the sit and the reach, as
  path D on Meshy's joints showed: the rig sheet is the owner's card. The M0 scene (`spike/rig_scene.py`, BAKER pinned
  to either version, `--beauty draft`) renders with a follow of 0.02 to 0.03 deg.

  **The other families** (#13 story 13c), each imported with `--keep-rig` (style cute, so `checks.proportions` fails
  on the two humans' `head_to_height`; path C does not need it), `rig.py --path C` (`RIG C01 vN ok (external, <map>)`,
  no WARN, nothing mirrored, the rest correction 0 to 0.005 mm off) and `figure_check.py --model` (648 frames, all
  pass; the model files in `scratch.nosync/m13c/`, never in git; each armature captured by
  `fixtures/armature_fixture.py`):

  | family, file | bones (mapped bind) | follow worst | hips | removed at the bind | p99 worst (stand, walk, sit, kneel, reach, look) | p999 | lowest in the lies, without extents |
  |---|---|---|---|---|---|---|---|
  | mixamo: three.js `Xbot.glb` (MIT), 1.8 m, 0.01 armature scale, seven clips | 67 (16 Empties) | 0.04 deg (hand.R) | 0.0 mm | 0 | 1.00 (1.00 at each) | 5.24 | -0.022 m |
  | vrm: pixiv's `VRM1_Constraint_Twist_Sample.vrm` (VRM 1.0, VRM Public License 1.0: redistribution allowed), 1.55 m, three meshes, 57 shape keys | 154 (22: 6 aim helpers) | 0.04 deg (thigh.L) | 0.0 mm | 0 | 1.52 (1.14, 1.20, 1.50, 1.20, 1.50, 1.52) | 2.90 | -0.053 m |
  | rigify, Basic Human: `fixtures/make_rigify.py` on cute-v2's baker, 1.0 m | 222, 35 DEF (22: 6 loose) | 0.03 deg (farm.R) | 0.0 mm | 217 constraints and drivers | 1.49 (1.23, 1.28, 1.48, 1.24, 1.47, 1.49) | 1.76 | -0.103 m |
  | rigify, Human (`--metarig human`: fingers and face) | 706, 160 DEF (109: 87 face bones by counterpart) | 0.03 deg (farm.R) | 0.0 mm | 561 constraints and drivers | 1.50 (1.23, 1.28, 1.48, 1.24, 1.47, 1.50) | 1.76 | -0.103 m |

  Xbot's p999 is its joint pieces' small separate shells (79 disjoint faces at rig time); the VRM's skin stretches at
  the shoulders and the seat, where VRoid's roll bones would share the turn through their constraints; the Rigify
  fixtures' are bone heat's. Before the aim bones joined their bones, the VRM's sleeves stayed in a T-pose while its
  arms hung (p99 1.45 standing): the gates passed, the sheet did not, so the sheet stays the owner's card. The
  Human's fingers need no rule: Rigify hangs them from `ORG-palm`, a child of `DEF-hand`, so they ride the hand. The
  Meshy versions bind as before (v19 and v13: the same keys), and a fresh `rig.py --path C` on each passes the same
  way. A fresh Meshy version's keys can differ from an older one's in the last digits: its rest correction's
  quaternions are rounded to 6 places, and two runs differ by 1e-6 (cute-meshy v13 and v15, `uarm.L` and `uarm.R`);
  over the M0 take that is at most 2.5e-5 on a key (`RightHand`'s location, bone units) and 6e-6 on a rotation
  (`fixtures/bake_paths.py --keys` on both takes).

Then the joint test: each elbow and knee bent 90 degrees the way the kit's IK bends them, each shoulder raised 90
degrees forward, the neck turned 60 degrees, each measured. It writes the mesh over `v<N>/<CID>-model-v<N>.blend`,
`model.json` with `rig: {kind}`, the new `proportions` and `checks.weights` (`pass` when every limit holds), and
`v<N>/check/rig.json`: the landmarks against the import's, the cut (loose parts whole or cut, seams, caps, each zone's
vertices), each joint's move from the landmarks' place and from its seam's middle, the shape (the hip joint's distance
from the landmarks' leg line, each rest leg's lean and bend), each joint's seam gap at rest, each part's box at rest,
the static metrics and the joint test, each metric with its limit. `checks.weights` also fails when the hip joint is
more than 2 cm off the leg line or a rest leg leans or bends more than 15 degrees. It prints `RIG C01 v<N> ok` or `RIG C01 v<N> fail <why>` (both exit 0: written);
`RIG C01 refused: <why>` exits 1, no such film, model or version 2.

The tear metrics (`meshfit.py`; `rig.py` reads them off Blender):

| Metric | What | Path A limit | Path B limit |
|---|---|---|---|
| `zero_weight` | vertices whose weights add up to 1e-4 or less | 0 | 0 |
| `disjoint_faces` | faces whose corners share no bone with a weight of 0.05 or more | 0 | 0 |
| `head_flaps` | vertices above the head base whose `head` weight is under 1 (B: above the base by 0.15 of the head, under 0.95) | 0 | 0 |
| `weak_bones` | kit bones at least 8 % of the height long with no vertex at 0.5 or more (they move nothing of their own), after the cleanup | — | 0 |
| `weak_bones_short` | the same, for the bones shorter than 8 % of the height (a chibi's hips, neck, shins: every vertex shares them) | — | reported, "bone shorter than 8% of height: a vertex at 0.5 or more is not expected" |
| `edge_stretch_max` | the most an edge (longer than 0.1 mm; B: 1 mm, a shorter sliver's ratio shows nothing) is stretched, posed over rest | ≤ 1.01 | reported, with its worst edges (`worst_edges`: ratio, rest length, place, bones) |
| `edge_stretch_p999` | the 99.9th percentile of the same, over edges of 1 mm or more (a few hidden edges, under the head's overhang, stretch alone) | — | ≤ 2.0 |
| `edge_stretch_p99` | the 99th percentile of the same (the same edges: B 1 mm or more) | — | ≤ 1.35 |
| `crack_max` | vertices one point at rest (under 0.1 mm) that ride the same bone: the widest they open | ≤ 0.001 m | ≤ 0.001 m |
| `head_rigid` | the farthest a head vertex (B: a clamped one) lies from where the head bone's rigid move puts it | ≤ 0.002 m | ≤ 0.002 m |
| `joint_stretch_p99` | at each kit bend of an elbow, knee, hip or shoulder, `edge_stretch_p99` over the joint's edges (both ends with 0.1 or more weight on both its bones; B 1 mm or more) | — | ≤ 1.8 |
| `joint_collapse` | at each kit bend of an elbow, knee, hip or shoulder, the smallest ratio of a joint vertex's distance from its two bones posed to at rest (the candy wrapper goes towards 0) | — | ≥ 0.70 × the ceiling at that bend |
| `edge_stretch_p99_seated`, `joint_stretch_p99_seated` | the two p99s over the lower body's edges (both ends ride the hips, a thigh, a shin or a foot, or rest below the waist) at the sit and kneel bends (`rig.py`) and in the seated and kneeling frames (`figure_check.py`), left out of the two above; the rest of the body's edges stay gated | — | reported, "seated or kneeling stretch at short legs under an apron or skirt; known limit" |
| `edge_stretch_p99_swing`, `joint_stretch_p99_swing` | the same, at the walk's hip bends (`rig.py`) and in the walk's frames (`figure_check.py`) | — | reported, "short-torso chibi: hip swing stretches the seat region" |
| `seam_detach` | per joint, how much farther apart its two seam loops' middles are posed than at rest (the gap at rest, `seam_rest_gap_m` in `check/rig.json`, is 0 but at the shoulders, which the clearance parts) | ≤ 0.02 m | — |
| `penetration_outside_joint` | how deep a part's vertices lie inside its parent part, past the seam's radius from the joint (by more than 0.1 mm: the seam's own farthest corner is on it) | ≤ 0.02 m | — |
| `shoulder_ball` | the larger shoulder seam's radius from its joint over the arm's half thickness, on the T-pose (`rig.py` alone). What reaches past the shoulder line under the arm is cut off with it and moves with it, where no other measure looks: inside the radius the depth is only reported | ≤ 2.5 | — |
| `joint_overlap` | the same as `penetration_outside_joint`, inside that radius (rigid parts bent 90 degrees overlap there by about the limb's radius) | reported | — |
| `seam_detach_at_bend` | `seam_detach` at the hips and knees (left out of the one above) | reported, "rigid parts: capped gap at bend" | — |
| `penetration_outside_joint_at_bend` | `penetration_outside_joint` at the knees (left out of the one above) | ≤ 0.04 m, "rigid parts: capped gap at bend" (they meet deeper bent, by design; the ceiling catches a gross fault) | — |

**Path B's ceiling.** A joint bent θ degrees can keep, at best, `cos²(θ/2)` of a joint vertex's distance from its
bones by a linear blend, `cos(θ/2)` preserving volume: the vertex on the inside of the joint's plane, weighted half on
each bone, lands there (`meshfit.collapse_ceiling`; 0.5 and 0.71 at 90 degrees). Real weights fall short of it, so
the limit is 0.70 of it at the kit's own bend (0.75 until #75; below). The ceiling is worked out for a limb, a tube
about its bones with the joint on its plane (an elbow, a knee); at the hip and the shoulder, where the body's mass is
not such a tube, the share is empirical, not a bound.

**Path B's limits, calibrated by eye (#75).** The first limits (`edge_stretch_p99` 1.3, `joint_stretch_p99` 1.5,
`joint_collapse` 0.75 of the ceiling) were set by estimate. #75's cute v2 baker missed them by small margins and its
preview looked clean; the chibis in an apron look bad (the apron spikes at the sit and the kneel). Every row is the
current code (the shoulder at the arm's root), each at its own control's bends, the kneels included; the chibis' are
the reviewer's `--preview` runs (cute-tripo v13, cute-meshy v9):

| Rig | Looks | `joint_stretch_p99` at the hips | `joint_collapse`, worst against the ceiling | `edge_stretch_p99`, worst | `edge_stretch_p999`, worst |
|---|---|---|---|---|---|
| cute-v2 v4, path B, LBS (`v4/preview/`, `previz/FIGCHK-preview-C01-v4`) | clean at the walk, the sit and the kneel | sit 1.61 to 1.70, kneel 1.66 to 1.76, walk 1.47 to 1.54 | 0.72 of it (the walk's shoulders, 0.666 against 0.924; the kneel's left knee 0.73, the kneel's hips 0.745) | 1.31 (the whole body at the reach, in `figure_check.py`) | 1.70 |
| cute-tripo v13, path B (the chibi in an apron) | bad: the apron spikes | sit 1.80 to 1.85, kneel 2.04 to 2.15 | passes | kneel 1.38 to 1.39 | kneel 2.23 |
| cute-meshy v9, path B (the same chibi, Meshy 6) | bad, as tripo's | sit 1.84 to 1.86, kneel 2.01 to 2.02 | passes (its elbows now pass too) | kneel 1.59 to 1.62, sit 1.43 to 1.45 | kneel 2.34 to 2.35, sit 2.08 to 2.09 |

The limits were placed just above one passing rig, v4: `joint_stretch_p99` ≤ 1.8 at every joint (v4's worst 1.76),
`joint_collapse` ≥ 0.70 of the ceiling (v4's worst 0.72), `edge_stretch_p99` ≤ 1.35 (v4's 1.31).
`edge_stretch_p999` ≤ 2.0 and every static gate are unchanged. The chibis are kept out mainly by the kneel (joint p99
2.01 to 2.15) and by p999 (2.23 to 2.35, a gate that did not move); at the sit alone they are at the line (cute-tripo's
left hip 1.80 against 1.8). One rig is thin evidence: the next characters' stills should test these limits.

**Path B: what is gated and what is reported.** `checks.weights` passes only when every gate holds:

- **Gated, everywhere:** `zero_weight`, `weak_bones` (bones 8 % of the height or longer; the shorter ones are
  `weak_bones_short`, reported), `disjoint_faces`, `head_flaps` (the static four), `crack_max`,
  `head_rigid`, and `joint_collapse` at every kit bend (0.70 of the ceiling at that bend), the walk's hip, the sit and
  the kneel included.
- **`edge_stretch_p999` ≤ 2.0, gated everywhere** (every joint test bend, every `figure_check.py` frame, the lies
  included).
- **`edge_stretch_p99` ≤ 1.35 and `joint_stretch_p99` ≤ 1.8, gated** at the elbows (reach, HANDS), the walk's knees and
  shoulders, and in every `figure_check.py` frame, the crossed arms and the lies included; in the seated, kneeling and
  walking ones, and at the sit, kneel and walk-hip bends, for the upper body's edges (the lower body's are reported).
  The hips stay strict: the upper body's stretch at the sit, the kneel and the walk's hip is a gate, so a short-torso
  chibi fails it and routes to D or C.
- **Reported, never a fail, each with its note**, because the stills show them and nothing but the model's shape or
  the kit's pose would change them:
  - `<p99>_seated`, the lower body's p99s at the sit and kneel bends and in the seated and kneeling frames: "seated or
    kneeling stretch at short legs under an apron or skirt; known limit". The hem is welded over the legs, and the knee
    sits about where the hem ends.
  - `<p99>_swing`, the lower body's p99s at the walk's hip bends and in the walk's frames: "short-torso chibi: hip
    swing stretches the seat region". A chibi's hip joint sits a few centimetres under its belly, and a thigh swung 50
    degrees stretches the seat above it, even with the leg clamp's blend widened up the body.
  - `edge_stretch_max` everywhere, with its worst edges (`worst_edges`): the few most stretched edges hide under the
    head's overhang or in the seat, and the 99.9th percentile gates instead.

Keep chibis standing or walking in v1 scenes; seat one only where the hem's stretch is out of shot.

**Results (#12 and #34, on the Mac, 1.0 m, the cute style, the same control's bends; each version's `check/rig.json` has the numbers).**
Path D's column is #34's run, on the import's joints; #72's, on Meshy's, is below.

| Fixture | Path B (#12) | Path D (#34) | Why |
|---|---|---|---|
| cute-tripo (Tripo H3.1, a chibi baker in an apron) | fail: routes to D or C | fail (v14) | B: the hips, joint p99 at the kneel 2.12 to 2.17 (p999 2.23, p99 1.40 to 1.42), the sit 1.85 to 1.88, the walk 1.57 to 1.59, all past 1.5; elbows, knees, the walk's shoulders and every collapse limit pass; weak_bones 0 (hips, neck and a shin short). D: the hips, joint p99 at the kneel 1.69 to 1.98 (p999 2.49 to 2.58), the sit 1.58 to 1.74 (p999 2.12 to 2.19), the walk's now under 1.5 (1.42 to 1.49); and the elbows, collapse 0.07 to 0.31 against 0.60 to 0.64, joint p99 up to 1.58. Knees and shoulders pass. Meshy's mesh is the version's (0 mm), but its joints sit 2 to 9 cm from the record's (hips 9.2 cm, shoulders 8.2, elbows 7.6): the kit bends at the record's joints, Meshy's weights blend at its own |
| cute-meshy (Meshy 6, the same baker) | fail: routes to D or C | fail (v10) | B: the same hips, and the 78-degree elbow's collapse (0.38 to 0.40 against 0.45). D: the hips, joint p99 at the kneel 2.07 to 2.26 (p999 3.71 to 4.09), the sit 1.82 to 1.92 (p999 3.09 to 3.37), the walk 1.55 to 1.59 (p999 2.42 to 2.58); the elbows, collapse 0.07 to 0.09 against 0.45, joint p99 1.67 to 1.97; one disjoint face. Meshy's hips 10.4 cm from the record's |
| zele (Meshy 6) and cute-trellis (TRELLIS 2) | refused before path B | not tried | not a T-pose (arms 90 degrees down); TRELLIS's open mesh named too |
| cute-v2 (Tripo H3.1, cute v2, "a grumpy baker", no apron; #75) | pass (v4), at the limits calibrated by #75 | not tried | Proportions: head 0.325, crotch 0.32, hips 0.35, knees 0.205, `leg_to_height` 0.35 (the chibis' 0.15). With the shoulder on the torso's side (the import's record): the hips nearly passed (joint p99 at the sit 1.53, at the kneel 1.57, limit 1.5; the chibis' 1.85 and 2.12; the kneel's collapse 0.3255 against 0.3267), the walk's shoulders failed clearly (collapse 0.26 to 0.27 against 0.68 at 35 degrees). With the shoulder at the arm's root (step 0, 4.5 cm out): the shoulders 0.666 to 0.673 against 0.693 (at 32 degrees), the elbows better (collapse 0.70 to 0.78, joint p99 1.28 to 1.33), but the heat weights move with the arm bones and the hips' joint p99 gets worse: the sit 1.61 to 1.70, the kneel 1.66 to 1.76, the walk's left hip 1.54; the kneel's collapse 0.324 against 0.326; the left knee kneeling 0.355 against 0.367. Knees in the walk and the sit, the static gates pass. `dqs` is worse. Each run at its own control's bends (sit hip 87, kneel hip 97, walk hip 62 degrees). At the recalibrated limits (above) the second passes: `RIG C01 v4 ok (heat)`, and `figure_check.py --model C01@4` passes every `rig.*` measure (p99 1.31, p999 1.70); it failed only the four lies' lowest point (the kit's lie), and passes since #66 lifts the lie by the whole body (lying and crossed frames gated: p99 1.22 and 1.19, p999 1.43 and 1.36) |

Path D on the import's joints did not rescue the chibis: with Meshy's weights on the kit's joints, the hips still
failed and the elbows failed worse, because Meshy places the joints elsewhere (its hip joints about 9 cm above the
record's, its shoulders 8 cm in).

**Path D on Meshy's joints (#72, on the Mac, the same rigged files, no new fal call; each chibi's own grey control at
Meshy's proportions, `previz/FIGCHK-meshy-C01-vN`).** Both still fail, honestly:

| Fixture | Path D, Meshy's joints | What changed |
|---|---|---|
| cute-tripo (v14) | fail | The elbows now pass, the left one just (collapse 0.49 to 0.53 against 0.49 at the control's 72-degree bend, was 0.07 to 0.31; joint p99 1.40 to 1.42). The hips still fail: the sit (collapse 0.50 to 0.51 against 0.58, joint p99 1.54 to 1.58, p999 2.10 to 2.12) and, by a little, the kneel's and the walk's collapse (0.62 against 0.64, 0.64 against 0.65); the kneel's knees by a little (collapse 0.62 against 0.64). New: the walk's shoulders (collapse 0.29 to 0.49 against 0.70, joint p99 up to 1.74). Static gates, the walk's knees and the sit's knees pass |
| cute-meshy (v10) | fail | The elbows nearly pass (collapse 0.42 to 0.44 against 0.44 at 81 degrees, was 0.07 to 0.09; the left one 0.02 short; joint p99 1.36 to 1.42). The hips fail worse than tripo's: the sit (p999 2.93 to 3.09, joint p99 1.72 to 1.74, collapse 0.51 against 0.56), the kneel (p999 2.74 to 2.89, joint p99 1.65 to 1.68, collapse 0.57 against 0.60), the walk (p999 2.42 to 2.56, joint p99 1.54 to 1.57). New: the walk's shoulders (collapse 0.40 to 0.57 against 0.69, joint p99 1.59 to 1.66). Knees and the static gates pass; the disjoint face is gone |

The controls' bends are not #34's: on Meshy's proportions the hip joints sit 6 to 7 cm higher and the legs are twice as
long, so the kit sits the chibi with its feet hanging and kneels it less (sit hip 56 to 60 degrees, was 79; kneel hip
45 to 54, was 116; kneel knee 38 to 44, was 87). Even at those smaller bends the hips fail. Meshy's joints help the
elbows and hurt the shoulders: its shoulder joint sits 8 cm in from the record's, on the torso, so the walk's 29 to 34
degree swing pulls the chest with the arm.

**Our landmark joints against Meshy's, on the two chibis** (#72; centimetres, the T-pose, x, y, z: +x the figure's
left, -y its front, z up; the left side shown, the right mirrors it; "Δ" is Meshy's minus ours, with the distance).
Ours are the import's record (`body.from_landmarks`), the arms on the mesh's arm line; Meshy's are its rig's joints
mapped by `bonemaps/meshy.json`. `check/rig.json` has both sets (`meshy.landmark_joints`, `meshy.joints`).

| Joint | cute-tripo ours | cute-tripo Meshy | Δ | cute-meshy ours | cute-meshy Meshy | Δ |
|---|---|---|---|---|---|---|
| pelvis (`hips` head) | 0.0, 0.0, 15.0 | -0.2, 0.4, 24.2 | -0.2, +0.4, +9.2 (9.3) | 0.0, 0.0, 15.0 | 0.0, -2.7, 25.1 | +0.0, -2.7, +10.1 (10.4) |
| hip joint | 11.1, 0.0, 15.0 | 6.5, 0.4, 21.4 | -4.6, +0.4, +6.4 (7.9) | 10.4, 0.0, 15.0 | 6.5, -2.7, 22.2 | -4.0, -2.7, +7.2 (8.6) |
| knee | 11.1, -1.0, 10.5 | 12.1, -3.9, 9.9 | +1.0, -2.9, -0.6 (3.1) | 10.4, -1.0, 10.5 | 11.4, -6.4, 10.5 | +1.0, -5.4, +0.0 (5.5) |
| ankle | 11.1, 0.0, 6.0 | 12.1, 2.1, 3.4 | +1.0, +2.1, -2.6 (3.5) | 10.4, 0.0, 6.0 | 11.2, 1.2, 3.8 | +0.8, +1.2, -2.2 (2.6) |
| chest (`spine` head) | 0.0, 0.0, 22.0 | -0.2, 1.6, 30.6 | -0.2, +1.6, +8.6 (8.8) | 0.0, 0.0, 22.0 | 0.0, -1.5, 31.1 | -0.0, -1.5, +9.1 (9.3) |
| neck | 0.0, 4.7, 46.0 | -0.4, 4.8, 48.1 | -0.4, +0.1, +2.1 (2.1) | 0.0, 1.4, 45.0 | -0.2, 1.8, 47.4 | -0.2, +0.5, +2.4 (2.5) |
| head base | 0.0, 4.7, 49.0 | -0.4, 5.5, 52.1 | -0.4, +0.8, +3.1 (3.2) | 0.0, 1.4, 48.0 | -0.2, 2.7, 51.4 | -0.2, +1.3, +3.4 (3.7) |
| shoulder | 22.9, 4.7, 44.0 | 14.9, 3.4, 45.0 | -8.1, -1.3, +1.1 (8.2) | 22.7, 1.4, 43.0 | 14.4, 1.3, 44.4 | -8.3, -0.0, +1.4 (8.4) |
| elbow | 32.5, 4.7, 43.1 | 25.0, 4.0, 44.3 | -7.4, -0.6, +1.2 (7.6) | 32.6, 1.4, 41.7 | 24.9, 1.1, 43.5 | -7.7, -0.3, +1.9 (7.9) |
| wrist | 39.9, 4.7, 42.4 | 36.1, 4.6, 45.1 | -3.7, -0.1, +2.8 (4.7) | 40.3, 1.4, 40.7 | 36.6, 1.3, 44.2 | -3.7, -0.0, +3.5 (5.1) |

The two disagree the same way on both chibis: Meshy's hip joints sit 4 to 5 cm in and 6 to 7 cm up (inside the
apron's top, where ours sit on the leg line at the crotch), its shoulders 8 cm in (on the torso, where ours sit at
the arm's root past the shoulder line), its elbows 7 to 8 cm in, its knees 1 cm out and 3 to 5 cm forward, its ankles
2 to 3 cm lower. Meshy's are not plainly better: they fix the elbows (the arm bends where the sleeve folds) and break
the shoulders, and the hips fail either way. No humanoid fixture has a Meshy rig yet; a story to use Meshy's joints
for paths A and B waits for one. Until then chibis stay standing or walking, or use a rig of your own (C, #13).

**Cute v2 (#75).** The cute style's v2 asks for a body about 3 heads tall, a neck, a torso with a waist and two long
separate legs, with no apron or skirt (`styles/cute/README.md`). Tripo makes that only when the prompt names the body's
parts: asked for "a big round head", it made an egg (head and torso one shape, no neck) and then a ball (the arms out
of the head), both refused by the import's `head_to_height`. The third baker imports in proportion, and its legs stand
1 to 2 cm apart, which the crotch's back-middle rule read as the floor (the knees in the thighs); the gap rule above
reads it. With the shoulder on the torso's side, the walk's 35-degree arm swing folded the armpit; path B now puts it
at the arm's root (step 0). It missed the first limits by small margins, its preview looked clean, and path B's limits
were calibrated between it and the chibis (Path B's limits, calibrated by eye, above): it is path B's first real pass.
Its sit still sinks the thighs into the seat a little, as the grey control's does (`sit.thigh_low`, the kit's sit).

The two that path B measured are short-torso chibis and it is right to fail them (zele and trellis were refused earlier, at #10's T-pose check, so path B never measured them), and its gates are kept for the humanoid
proportions it suits.

Path B has no seams, so no seam measures. The two joint measures are the joint test's alone; `figure_check.py`
measures the rest.

**Path A's trade-off.** The hip and knee joints sit on the landmarks' leg line, so a seated figure rests on the cushion
and a walking one keeps its feet. Whatever hangs in front of the legs below the hip joint (an apron, a skirt) rides
with the legs, so the hip's and knee's seams are not centred on those joints: at a bent hip or knee the two seams part
and the parts meet deeper. Both sides of every seam are capped, so the gap shows as two flat block faces, as a rigid,
blocky figure's joints do; it is reported, never a fail. `checks.weights` still fails a hip joint more than 2 cm off the
leg line, a rest leg that leans or bends more than 15 degrees, and every limit above. In `figure_check.py`, path A's
`rig.seam_detach` is reported the same way, and its `rig.penetration_outside_joint` is split as `rig.py` splits it
(`rig.at_bend()`): the knees' go to `rig.penetration_outside_joint_at_bend`, held to 0.04 m (rigid parts always meet
deeper at a bent knee: blocky-tripo's 0.022 to 0.027 m at the sit and the kneels, blocky-meshy's 0.020), and the other
joints' stay gated at 0.02 m.

The seam metrics find the seams by the mesh's `rig_seam` point attribute, which path A writes: on each seam vertex, the
index (in `meshfit.ZONES`) of the bone across the seam, plus 1; 0 elsewhere. A mesh without it has no seams to measure
by: `seam_detach`, `penetration_outside_joint` and `joint_overlap` are `None`, "no seams", and never pass.

**What is cut off with an arm (`shoulder_ball`, #36).** The arm is everything out past the shoulder line between the hips
bone and the head base, so a chest or a belly that reaches that far loses its sides to the arms, and they swing with them.
Those sides are part of the seam, which makes the joint's ball large, and depth inside the ball has no limit: the figure
passed every gate with its body in pieces. So the ball is held to the arm it belongs to, and a failure says where the body
must stay (`RIG shoulder_ball`: past which x, between which heights).

| Rig | The ball over the arm's half thickness |
|---|---|
| `blocky-tripo` v4 and v14, `blocky-trellis` v1 and v2 | 1.7 to 1.8 |
| `blocky-meshy` v3 and v12 | 2.1 |
| a figure of the guide's boxes, 0.4 to 1.7 m, and the baker | 1.8 |
| the same with a belly 0.30 or 0.32 of the height wide | 3.5: its sides swing with the arms |
| with a chest 1.35 or 1.5 times as wide | 4.6, 4.8: shards at the shoulders |

A little narrower (a belly of 0.285, a chest of 1.2 to 1.3 times) nothing is cut off, and `penetration_outside_joint`
fails instead. The hips have no such limit. An apron in the legs' seam makes that ball large by design (3.2 times the
shin's half thickness on `blocky-meshy`, which looks right), and hips 1.6 times as wide have a smaller one (2.9). Nothing
is torn off by wide hips; past their `thick` they move the shoulder joint out along the arm, which only the eye sees.

`figure_check.py --model C01@<N>` proves a rigged version in the kit (path C's gates are in Path C, above): it pins BAKER to
that version in the film's `blender/cast.json`, runs the beauty pass's swap (every beauty run gates
`beauty.mannequin_parts_visible` 0), adds the `rig.*` measures (the static
ones once, the posed ones at the six sheet poses and every 12 frames, each the worst) and tiles the six stills into
`rig-sheet.png`; it copies `rig-sheet.png` and `figure-check.json` to `v<N>/check/`. Nothing is waived: every
measure passes on its own (#88 removed `--control`, which waived a measure the grey control failed as badly, once every
bound fixture passed whole). The control is the grey figure with the same proportions (`figure_check.py --proportions
<its model.json> --height <h>`, with `--extents <v<N>/check/extents.json>` when the version has them, so it keys the
moves the version's grey previz keys). Every run also writes the kit's `bends` (the most each knee, hip, shoulder and
elbow turns at the sit, the walk, the reaches and the HANDS presets): a control's are path B's `--bends`. A version
whose eyes `face.py` measured needs its control made again (`rig.py`'s `--bends` checks the control's `eyes`).
`hands.lap_*_to_thigh_top` above +0.05 (the hand too high) is `out_of_reach`, a status of its own (not failed), when the
figure's arms cannot reach any point of its thighs' top (`body.lap()`, the gap in metres in the measure's `out_of_reach`), the kit printed its lap WARN and the posed arm is at full stretch (the fingertip at least 0.97
of `REACH` of the arm's length from the shoulder): a chibi whose hanging hands are at its belly (the cute fixture, the
old cute style; #66). Its figure-check.json lists them in `out_of_reach`.

**Extents** (#66, path C #105). `rig.py --film <film> --cid C01 --version N --extents` measures a rigged version once
(paths A to D; refused for an own rig, an unrigged version and one that already has the file) and writes only
`vN/check/extents.json`. The previz kit reads it for that pinned version in the grey previz and the beauty pass alike (`kit/cast.py`), so the
approved previz keys what renders: the lap's hands land on the thighs' top (`thigh_top`, the thighs' front), and the
grey figure's thighs take that thickness; a lie rests the body's lowest point on the floor, the lower of the grey parts
and each bone's box (`body.extent_corners`: a big head, a thick arm); the hands that pass the torso (`front`, `behind`,
`wrists_front`, `crossed`) move their fingertips and elbow poles clear of it by as much as the torso and the arms are
thicker than the grey parts (`body.clear()`, `body.fold()`, `body.crossed()`). The grey previz and the bound character
key exactly the same, and the grey parts are drawn as thick as the body (#99, below). What is mostly a tail (`rig.trails`)
counts for no bone: a lie would rest on it, in the air. A pinned
version without the file takes the grey parts' radii (`thigh_top` is `thigh_r`), and the kit says so once. How a path C
version's bones and shared vertices count is under `### extents.json`, below.

**The grey parts' shape** (#99, `figures.py` `_fill`, on every path). Each bone's grey parts fill the box of its extents,
so a control's `lie.*_lowest` is within 0.02 of its bound version's. They stay round, except for a rigid-parts
version's skull. The extents say how far a body goes, not how round it is, so the shape was chosen by the lies, each
control's lowest point against its bound version's (m, simulated on eight versions; back lies agree within 0.004 in every row):

| each bone's shape | front lies | side lies |
|---|---|---|
| a box | 0.03 to 0.10 too low on the round heads (it lies on a corner they do not have), within 0.01 on the blocky ones and Mixamo | up to 0.035 too low (the arms) |
| one ellipsoid | 0.03 too high on the two blocky heads and Mixamo's feet, 0.02 too low on one chibi | within 0.015 |
| as built: the kit's own round parts stretched, a rigid-parts skull a box | within 0.016 | within 0.013 |

A control takes the skull's shape from the version's `model.json`: give `--proportions` that file, not a bare
proportions record (then the skull is round).

**A rig preview, to judge a near miss by eye** (#75). `rig.py --path B|D ... --bends <control> --preview`, in a scratch
film under `studio/scratch.nosync/` only (elsewhere it is refused), binds the rig
whatever the gates say and writes it only to `vN/preview/`: `<CID>-preview-vN.blend`, `rig.json` (the facts
`check/rig.json` would hold) and `preview.json`, the record it would have, marked `"preview": "failed gates"` (or
`"gates pass"`) with the measures past their limits. `model.json`, the version's `.blend` and `check/` are never
touched, and it exits 0. `figure_check.py --film <film> --preview C01@N` builds the
figure in the preview's proportions, swaps its mesh in (`kit/cast.py` `swap()`), measures it as `--model` does, and
writes, besides the sheet, `still-<pose>.png`, `still-<pose>-hips.png` and `still-<pose>-shoulders.png` at the walk,
the sit, the kneel and the reach; its `figure-check.json` says `preview` and the gates it failed, and nothing is
copied to the version. No film can cast or bind a preview: a pin names a version's `model.json` (the preview has
none), `model.py` refuses the `preview` key, and `bind()` refuses a record marked preview (`tools/previz/test_cast.py`).
Path A has no preview: it writes its rig, pass or fail.

### Faces

`face.py` gives a rigged version its mouth, its blink and its measured eyes (#15: the mouth #87, the eyes and the blink
#88, shape keys #89). From the sandbox: `python3 scripts/blender-runner/submit.py blender --script
studio/tools/blender/face.py -- --film <film> --cid C01 [--version N] [--route texture|shape_keys|none] [--mouth X,Z]
[--mouth-w W] [--eyes XL,ZL,XR,ZR] [--no-blink] [--images <folder>] [--keys <face map id>] [--again]`. The order is import, rig, face: path A cuts every
mesh in the file, and the card rides the rig's head bone (on path C the rig's own, by its bone map). It writes in place, as `rig.py` does: the version's `.blend`
(the body and the face meshes, the images packed), `model.json` (`face`, `checks.mouth` and `proportions.eyes`),
`v<N>/face/<name>.png` (the mouth images, and `lid-L.png`, `lid-R.png`) and `v<N>/check/`: `face.json` (the facts),
`face-front.png` and `mouth-sheet.png`.

- **The route**: `--route`; else `shape_keys` when the body carries shape keys, whatever the style says (#1's Q2: a
  model that has viseme keys uses them); else the style's `face.mouth`. `texture` needs a face surface in front at the
  mouth. `none` writes `face {mouth: none, blink: none}` and `checks.mouth: n/a`, for a character that does not speak.
- **The shape-key route** (#89): no card and no lids; the model's own keys, which the import keeps through the join (by
  name, each at 0: a key above 0 in the file is a WARN and `import.json`'s `shape_keys_at`; a mesh with keys and a
  modifier other than an Armature is refused, "apply each modifier before the shape keys are made, or remove it") and
  paths A and B keep (path D is not yet run with keys; `check/import.json` and `check/rig.json` give each key's farthest move; a path that drops one is
  refused: "the rig (path B) dropped the shape keys …"). A face map,
  `facemaps/<id>.json` (as the bone maps are data), names the keys it needs (`detect`), each cue's key or mix
  `{key: weight}` (`shapes`, by Rhubarb's letters: A closed P B M, B clenched K S T EE, C open, D wide, E rounded, F
  puckered, G F V, H L, X rest; `{}` is the rest) and its blink keys (`blink`, lists tried in order). The first map
  whose `detect` keys are all on the mesh is used, in this order, or the one `--keys <id>` names:

  | Map | Detect | Blink |
  |---|---|---|
  | `oculus` (Ready Player Me, Character Creator, many GLBs) | the 15 `viseme_sil` … `viseme_U` | `eyeBlinkLeft` + `eyeBlinkRight`, or `eyesClosed` |
  | `vrchat` | the 15 `vrc.v_sil` … `vrc.v_ou` | `vrc.blink_left` + `vrc.blink_right`, `vrc.blink` or `Blink` |
  | `vroid` (VRM 0.x and 1.0 from VRoid) | `Fcl_MTH_A`, `I`, `U`, `E`, `O` (weighted vowels; A and X the rest), after its `strip`: what stands before `Fcl_` (`Face_Blendshape.Fcl_MTH_A`) | `Fcl_EYE_Close`, or its `_L` + `_R` |
  | `arkit` (52 blendshapes) | `jawOpen`, `mouthFunnel`, `mouthPucker`, `mouthClose` (mixes: D `{jawOpen: 0.7}` …) | `eyeBlinkLeft` + `eyeBlinkRight` |

  A VRM 1.0 model from elsewhere than VRoid names its mouth and blink as expressions (`aa`, `ih`, `ou`, `ee`, `oh`,
  `blink`) in the file's VRMC_vrm extension, which point at mesh keys of any name: no face map reads the extension yet,
  so such a model matches only when its mesh keys carry one of the names above (else `--route texture`).

  A face map's `strip` is a regex taken off the mesh's key names before they are matched, as a bone map's; the record
  keeps the mesh's own names, which the scene keys. When it makes two of them one (`Fcl_MTH_A` and `Hidden_Fcl_MTH_A`),
  the one named so exactly is used, else the first on the mesh, and a WARN names them all.

  A key a mix names that the mesh lacks is left out of it, with a WARN (`--keys arkit` on a model without
  `mouthShrugUpper`). `face` becomes `{mouth: shape_keys, preset, shapes, blink: shape_keys, blink_key: [...]}`; with
  no blink keys, `blink: none` and a WARN. Measured: each cue's mix keyed against the rest (every key 0), the farthest
  vertex it moves in the head box below the eyes (`face.json`'s `moves_m`), and the blink keys' alone, in the head box;
  a key above 0 in the version is put back to 0 with a WARN (`keys_at`). `checks.mouth` is `pass` when each cue whose
  mix names keys moves the mouth 1 mm or more and its sheet tile differs from X's over what the cues move
  (`sheet.differs_from_rest`); a blink that moves the eyes less, or looks like the open eyes, is not kept (`blink:
  none`, `blink.why`). The sheet is a column per cue, X first, labelled with its keys (`D viseme_aa`), then `blink`.
  **The eyes** are read off its own blink: where the blink moves the face most, on each side, and `proportions.eyes` goes to the
  face between them, as after a painted face (`face.json`'s `eyes.found_by` `blink`; `none`, with the reason, without a blink on both
  sides: they stay at the head's ratio). So a head with its eyes far out on a snout looks, and is looked at, from there.
  The `.blend` is saved with every key at 0. A clip of the file's own on those keys (a GLB that comes talking) is off
  while they are measured and keyed for the sheet, and saved as it was; the keys themselves are put to 0, on the texture
  route too, since what they hold may be a frame of the clip's (a card would be measured on an open mouth). A key the file drives itself (a driver) fails
  the check, by name: keying it does nothing. `figure_check.py --model` adds `face.keys` (every mapped key came through
  the swap), `face.keys_at_rest` (they stay at 0 over the take: no clip of the file's own plays them) and `face.keys_move` (cue D's mix moves the swapped body 1 mm or more).
- **On a path C version** (#106) the rig's rest pose, its bones' axes, its weights and its scale are the author's (a T-pose
  whose hands reach above a chibi's head base; Mixamo's 0.01 armature), so no step reads them:
  1. the head bone is the one the bone map drives for the kit's head, as `rig.py --path C` resolved it into
     `check/rig.json`'s `rest_correction` and the scene turns it (`Head`, `mixamorig:Head`, `J_Bip_C_Head`,
     `DEF-spine.006`). A version without one is refused (rig it again), and so is a texture face on a head bone that
     deforms nothing;
  2. the rig is posed at that rest correction (the kit's rest pose, `rig.py`'s `kit_pose()`), and each mesh gets a
     stand-in there: metres, an identity transform, its weights added up on the kit's bones, each shape key posed with
     it. Both routes then run on the stand-ins as on the other paths, with the same limits;
  3. the `.blend` is written with the author's root, armature, meshes, actions, constraints and drivers as they were,
     every shape key at 0. The card and the lids are carried from the kit's rest pose into the head bone's own rest and
     put on the rig: children of the armature at an identity transform, an Armature modifier, the vertex group named by
     the head bone;
  4. `face.json` adds `head_bone` and the card's `corners` in the record's frame, for `figure_check.py`. There is no grey
     control to make again, so the run names none.

  When the finder takes something else for the eyes or the mouth (Meshy's cute-tripo: two specks at the sides of its head),
  `figure_check.py` fails `eyes.to_painted`: read the eyes off `check/face-front.png` and run it again with `--again
  --eyes XL,ZL,XR,ZR` (and `--mouth X,Z --mouth-w W`).

  **Its moods** (#158) are its own expressions, `face.moods`: for each, mixes of keys `{brows, lids, mouth, talk}` and `eyes`. They are found
  by name, whatever map the mouth has: keys a model names for it, `mood_<mood>_<part>` (`mouth`: over the letters and in a pause;
  `rest`: a pause's instead of it; `eyes`; `brows`; any may be missing), each in place of the same mood of the first of `facemaps/moods/`
  whose `detect` keys are all there. A `mood_…` key that is no such name, a map that lacks a key or two of these, and what its mixes go
  without are each a WARN. A mood that moves nothing, or whose keys the file drives, is left out with a WARN; a face with none gets a WARN, and
  plays as before. `check/moods-sheet.png` shows each, in a pause and saying D. `kit/faces.py` (`key_tracks()`) lays them over the
  letters as strong as the mood is, eased and with no threshold; `talk` is the smaller mouth under the letters, `lids` are off in a
  blink, and with `eyes: up` no blink comes. Tried on pixiv's VRM sample; the `arkit` mixes are not tried on a real model.

  A `.vrm`'s unlit materials have no base colour the face map can read, so `--route texture` finds no painted face on one
  (the card goes at the head ratio, with the WARN): its own keys are its route.
- **Finding the mouth**: a 160 x 160 grid of front rays over the head box (the head bone's span, the mesh's width above
  the head base) samples each hit's base colour (the image at its UV, else the material's colour). The skin is their
  median; features are hits more than ΔE 18 from it, in 4-connected pieces. Two pieces mirrored about the centre line
  are a pair (eyes, brows, cheeks); the eyes are the best pair in the upper 65 % of the head, or, when that pair is thin
(each no taller than 0.35 of its width: brows) and a pair clearly more like eyes sits right under it (not thin, at
least twice as tall, reaching into the upper 65 %), that pair, with a WARN and `eyes_rule: under_brows` in
`face.json` (cute-v2's eyes are under its brows, their middles just below the 65 % line). Almond eyes over blush keep
the eyes. When the best pair is kept but such a pair sits right under it and is at least as far from the skin colour
(blush is paler), `eyes_rule` is `best_near_brows` and a WARN says to check `face-front.png` or give `--eyes`: brows a
little taller than 0.35 of their width would otherwise be taken for the eyes silently. When no eyes are found so, or only specks at the head's edge, it looks again,
lower in the head (above 15 % of it) and only for what is ΔE 36 from the skin: under a tall hat the eyes are low in the head
box, and shade painted on the skin can join them to it. `eyes_rule` then starts with `low`, and a WARN says so. The mouth is the largest
  piece below the eyes that is in no pair, its middle within 20 % of the head's width of the centre line. Not found,
  it goes at the art set's head ratio (0.23 of the head's height above its base for pixel art, 0.30 for smooth) with a
  WARN. `face-front.png` draws the face map with what was found (the mouth red, the eyes blue, the card green) on a grid
  in head-local metres (x across from the centre line, z above the head base); `--mouth X,Z` in those numbers places
  the mouth by hand, `--mouth-w W` (metres) sizes the card, and `face.json` says `found_by: painted | ratio | given`.
- **The images** (`mouths.py`): the names from the shapes in effect (the model's own `face.shapes`, else the style's),
  the X cue's first (the mouth at rest), then in cue order. The art set follows the style's
  `materials.texture_filter`: `Closest` draws pixel art (16 x 8: the mouth in the skin colour x 0.3; `closed` one row,
  `half` two, `open` four with a row of teeth, `wide` three as broad as the shut mouth, with teeth, `round` a small one without), `Linear` smooth art (256 x 128: the spike's shapes a … h and x, the
  clenched `b` and `g` with round corners and the closed ones shorter than the open ones, so a wide mouth is a small one at rest; the
  ink line the style's outline colour when the outline is on). Each is drawn over a backing the size of the card, which
  covers the painted mouth: for pixel art the skin around it, opaque and hard-edged; for smooth art the face's own
  colours behind the card (the painted mouth's cells filled with the skin around it), feathered over the outer 15 % of
  each half of the card, so its edge meets the face. Only what is whole behind the card is filled, with the cells right round it: a beard or a moustache
  that runs on past it keeps its colour there, and the mouth is drawn on it. Covering a moulded mouth also hides anything painted with it: the
  blocky bakers' moustaches are under the card. `--images <folder>` takes the owner's own `<name>.png` (over the same backing,
  all one size); a name the art set cannot draw and no PNG gives is refused, naming it.
- **The card** `<CID>-mouth`: a 12 x 6 grid of quads built from data, centred on the mouth, the painted mouth's box x
  1.2 and at least the style's `face.mouth_width` of the head's width (`cute` 0.29, else 0.22), as wide as the images to
  their height. For that share it is never wider than the eyes with what is between them: big ears or a hat make the head
  wide, not the face. **Its top stays at or below the bottom of the eyes and of a moulded nose over it** (`under_eyes()`;
  `face_find.nose()`: what stands 1 % of the head's width out from the cheeks beside it, orange in `face-front.png`): the
  card goes down, as far as it still covers the painted mouth, and only then gets smaller. A card that would not pass the
  distance check below, at rest, looking or nodding (a wide head, the chin), gets smaller too, down to 0.22 (`settle()`,
  `lies()`: each width is measured as the check measures it); when none passes it stays as wide as the style says, and
  fails. `--mouth` keeps the place, whatever nose is there, and `--mouth-w` the size you give. `face.json`'s `card` says
  what set the width (`size_by`), `lowered_m`, `narrowed_m`, `over_eyes_m`, how far it covers the eyes all the same (more
  than 0 fails the check; `null`, with a WARN, for an eye given by hand where none was found: its size is a guess), and
  `over_nose_m`, how far it covers a moulded nose (not held to a limit; `null` with no nose above the mouth). The face behind it is sampled four
  times a quad and lifted 1.5 mm x (height / 1.70) off it; each vertex sits on the sample under it and moves forward
  only as far as a sample in a quad it touches stands in front of the card, so a moulded feature never pokes through:
  flat on a flat face, curved on a round head. It casts no shadow.
- **`checks.mouth`**: `pass` when the card is within 3 mm of the face over its whole grid at rest, looking left and
  nodding (the record's bones and skinning; when the painted mouth stands proud of the skin, a moulded moustache, the
  limit grows by that relief, `mouth_depth_m`, to 6 mm at most and no more than the card was pushed forward,
  `pushed_m`: the card has to stand that far off the skin beside it. `face_find.mouth_depth()` measures the relief
  against a quadric fitted to the skin around the mouth, so a round head falling away is none, and whenever a painted
  mouth is found, even under a card placed with `--mouth`. `face.json`'s `checks.gap_m` and the WARN say how much was
  allowed), the card is not over the eyes, no feature cell of the painted mouth's box shows past the card (or where
  its backing is not opaque), and every image shows (the sheet's front tiles differ over the card); else `fail` with
  the reasons (`FACE C01 v<N> fail …`, exit 0: written). `face.json` also gives the card's `relief_m` (how far the face
  behind it ranges front to back) and the mouth's `mouth_depth_m` (how far the painted mouth lies behind the skin).
- **The eyes** (#88): the pair found, or `--eyes XL,ZL,XR,ZR` (each eye's middle in `face-front.png`'s numbers, the
  figure's left eye first: the found eye's size when its middle is inside that box at the given point, else 0.15 of the
  head's width; `face.json` says `found_by: painted | given | none`). `proportions.eyes` becomes the face's
  surface between them (a front ray) moved 5 mm x (height / 1.70) into the head; its `fit` gets ` + eyes face.py v1`,
  and the bones and `head_top` stay. So `look_at`, eyelines and focus land on the painted eyes. The version's grey
  control is then stale (`rig.py`'s `--bends` checks its `eyes`): the run prints the `figure_check.py` line that makes
  it again (only when the eyes moved). `face.json` keeps `before` (the eyes before `face.py` first moved them, through
  `--again`), `was` (the record's at this run) and `after`, and each eye's surface point (`points`). Without eyes,
  `proportions.eyes` keeps its head ratio.
- **The lids** `<CID>-lids` (#88), when there are eyes, the style's `face.blink` is on and `--no-blink` is not given:
  a patch per eye, the eye's box x 1.25, built as the card is (the face sampled eight times a quad), each showing a
  closed lid over the card's backing (the skin around that eye; smooth art: the face behind it, feathered): pixel art
  a 1-row dark bar across the middle, smooth art a downward arc in the ink colour. Its basis shape puts every vertex at
  the head bone's base, inside the head, so nothing covers the eyes; its `closed` shape key is the patches, and the
  key's value is driven by the mesh's `hh_blink` (no Python expression). `swap()` sets each mesh's transform, so the
  lids hide by shape, not by scale. Measured closed: within 3 mm of the face at rest, looking and nodding (plus the
  painted eyes' relief when they are moulded, at most 15 mm x height / 1.70: cute-v2's stand 10 mm proud, with a
  WARN), and every feature cell of the eyes covered; open: every vertex at the base. `face.json`'s `checks.lids` says
  pass or fail. Lids that fail are not kept: the `.blend` is saved without them, `face.blink` is `none` (`face.json`'s
  `blink.why` gives the reasons, the sheet's blink tile shows them) and the run's line says `fail`. No eyes found gives
  `blink: none` and a WARN (#15's Q4).
- **The moods** (#158): every texture face gets `happy`, `sad`, `angry`, `laugh`, `cry` and `surprised`, with nothing made by hand. Its record says so in
  `face.moods`: each mood's two images, `mouth` (at rest) and `open`, its `eyes`, and its `shapes`: the image for each letter as it talks.
  - *Mouths*: two images a mood in `mouths.py`'s art sets, after the cues' own in `face.images`, on the same card, and those it talks
    with between the two: every shape bent its way (`happy-b`, `sad-c`), and an angry one says its teeth with them clenched. `SAID` says
    which stands for which; a laugh talks with the happy ones and `cry` with the sad ones, each with its own rest and open mouth, and a
    round mouth is every mood's; a surprise is round in all of them but the pressed lips. A face made before has no `shapes`: its mood shows on C, D and H only. `--images` takes the user's
    own (`happy.png`, `happy-open.png`, `happy-b.png`); beside the user's other pictures, a WARN names those of the moods that are missing.
  - *Brows*: `face_find.brows()` looks over the eyes for a pair of pieces of their own, or for the broad top of the eyes' own pieces (a
    pixel face's brow and pupil are one). `<CID>-cover` lays plain skin over them, and `<CID>-brows` draws them in their old colours
    (`brows.py`): a shape key a mood, by the style's `face.moods`, and `own`, the old brow's place, tilt and outline, so a mood can start
    where the face was. Smooth brows are strokes; pixel ones are columns that move by whole cells of the mouth card. The look sinks a
    moulded brow under the patch as it sinks an eye under a lid, and lays both on the skin, under a brim or hair (`lay_brows()`).
  - *Eyes*: `<CID>-smile` is a second pair of lids, curved up, for `eyes: up`. Every lid is at least 0.9 of its eye's height wide: a slit
    would shut to a sliver.
  - *Tears* (`tears.py`): `<CID>-tear-l` and `<CID>-tear-r`, a narrow card from each lower lid down the cheek, as far as there is a face to run on, over the
    lids and the mouth. Its pictures are drawn once for each art set, 24 a second, and `hh_tear` says which one shows (0: none, and the card is
    inside the head). A mood with them says `tears: true` (`cry`). A shape-key face gets the same two cards, its eyes being where its blink moves
    it most, and the water stands under the lower edge the blink brings up. Eyes that are dots (narrower than 0.08 of the head) get drops about as big as
    themselves, and a style drawn by hand (`materials.outline.uneven`) draws the drops with its own line. The cards of a shape-key face have the skin's keys, so they go where the cheek goes, and
    under a dot the water goes with the eye; where the cheek turns under, a drop hangs off it a little (`TEAR_FALL`), or it would be a splinter from the side; the wet line ends above the mouth, however wide it opens. No eyes found, or no cheek under one: no tears, a WARN, and `face.json`'s `moods.tears.why`.
  - *At rest nothing changes*: all these meshes are inside the head until a mood asks for them. One thing apart: where the closed lids
    come over the painted brows, as blocky's do, the drawn ones stand in for them in a blink.
  - *No brows*: when they are not found, are grown together with hair or a hat, or are no pair, the character **keeps its own**,
    `face.brows` is `none`, a WARN and `face.json`'s `moods.brows.why` say why, and a mood shows in the mouth and the eyes only (without lids in the mouth only).
  - `check/moods-sheet.png` shows them in the model's own materials, where a moulded brow still stands under its patch;
    `tools/previz/look_check.py --faces happy,laugh-open,sad-b` shows them as a film will.
  - Not tried: skin nearly as dark as the drawing's ink, where neither eyes nor brows are found.
- **Known limit: the 3 mm gap does not scale.** The lids' relief cap scales by height / 1.70, but `GAP` (3 mm) and the
  mouth's `GAP_MOST` (6 mm) are fixed: scaled, every bound fixture's mouth card would fail (at 0.9 m `GAP_MOST` would
  be 3.2 mm against blocky-tripo's 4.3 mm and blocky-meshy's 4.8 mm; at 1.0 m `GAP` 1.8 mm against cute-v2's 2.3 mm).
  On a small character the card and the lids may stand relatively further off the face than on a 1.70 m one.
- **The sheet**, `mouth-sheet.png`: a column per image, its letters (`C D -> open`) under the front tile, then `blink`
  (`hh_blink` keyed to 1) when there are lids, front over three-quarter, 384 px each, the model's own materials under
  the turntable's neutral light (#17 brings the style's look). Each tile is made by keying `hh_mouth` (and `hh_blink`)
  as `kit/faces.py` keys them. `face.sheet()` is the same render for #37.
- **Refused**, one line each, nothing written: a prop; a locked library version (or one whose `meta.json` cannot be
  read; `face.py` reaches versions through `--film` only, and a film's versions are never locked, so this guards a
  library model's folder handed in another way); an unrigged version ("rig it first");
  a rig of your own (#76); a path C version whose `check/rig.json` has no rest correction, or whose rig does not stand in
  the kit's rest pose at it; a version whose `face` is set, without `--again` (which
  removes only `<CID>-mouth` and `<CID>-lids`, and the `face/` images no longer named, and does it again); `mouth: bone` (no jaw on the kit rig);
  shape keys that no face map matches ("shape keys present but no face map matches: the nearest, oculus, misses
  viseme_sil, … ; give --keys <id> or --route texture"); `--keys` whose map's `detect` keys are not all there; `--keys`
  with `--route texture` or `none`; the shape-key route on a model with no shape keys, or with `--mouth`, `--mouth-w`,
  `--eyes` or `--images`; a mesh with nothing above the record's head base; no face surface in front at the mouth or
  the eyes; a malformed `--eyes`; an image name with no art and no PNG. Exit 0 ok or fail, 1 refused,
  2 no such film or version.

**A newer mouth for a character.** A character keeps the mouth it has until `face.py` runs on it again; a film keeps the style it
was started with (`blender/style.json`), and `face.py` reads that one. For a character of the Workshop, whose approved version is locked, in its bench:

```sh
.venv/bin/python tools/blender/model.py next <id> --asked "the style's newer mouth"      # a new round; not when the user's notes opened one
.venv/bin/python tools/blender/style.py copy --film <bench> --replace                    # the bench's style as it is now
blender tools/blender/face.py -- --film <bench> --cid C01 --version <k> --again          # <k>: the bench version the approved one came from
blender tools/blender/figure_check.py -- --film <bench> --model C01@<k>                  # FIGURE CHECK PASS
```

(`<k>` is `bench_version` in the approved version's `check/bench.json`; `blender` as in `recipes/model.md`, 5.) Then publish, the review sheet and the hand-in, as for any version. The
user approves it in the Workshop and casts it again in each film that should have it: it takes the earlier one's place there,
and takes made before stay as they are. Eyes or a mouth given by hand the first time (`face.json`'s `found_by: given`) are given again, and so are the
user's own mouth pictures (`--images`; `card.own_images` names them, and a run without them says so). A folder with a picture for each of the old
shapes but not for the new ones keeps the old shapes.

**The contract** (`kit/faces.py` keys it, #17 shades it, #37 renders it, #76 reuses it):

| What | Where | Meaning |
|---|---|---|
| `<CID>-mouth` | a mesh in the version's `.blend` | Vertex group `head` (path C: the rig's own head bone, `face.json`'s `head_bone`) at 1.0 on every vertex, so `kit/cast.py` `swap()` (path C: `swap_rig()`) binds it and it rides the head. After it, the mesh is `<KEY>.model.<CID>-mouth` (`BAKER.model.C01-mouth`): `kit/faces.py` finds it by `hh_face`, not by its name |
| `<CID>-lids` | a mesh in the version's `.blend` | The blink, when `face.blink` is `texture`: the card's vertex group at 1.0, its basis hidden inside the head, its `closed` shape key over the eyes, driven by `hh_blink` |
| `hh_face` | the mesh's custom property | `"mouth"` or `"lids"`. `figure_check.py` and `rig.py --extents` leave out of the body's measures a mesh marked so and named `…-mouth` or `…-lids`; the no-mannequin check never sees them (never named `*-face*`); `import_model.py` strips every `hh_*` property from an imported file |
| `hh_mouth` | the mesh's custom property, an integer | The image it shows: an index into `face.images`. 0 at rest (the X cue's image). `kit/faces.py` keys it `CONSTANT` |
| `hh_images` | the mesh's custom property | The image names, in `face.images`' order |
| `hh_eye` | the lids' custom property, two shares | How much of each lid's width is its eye's, 1 but for a slit's: where the look puts the light in the eye |
| `hh_blink` | the lids' custom property, 0 or 1 | 0 open (at rest), 1 closed. `kit/faces.py` keys it `CONSTANT` |
| `<CID>-smile`, `<CID>-cover` | meshes built as the lids, `hh_face` `"smile"` and `"cover"` | A mood's shut eyes, and the skin over the old brows: each shown by its own `hh_blink`. `kit/faces.py`'s `wear()` sets a face in a mood, for a still |
| `<CID>-brows` | a mesh, `hh_face` `"brows"` | Both drawn brows: hidden at its basis, a shape key a pose (`own`, then the moods). The values in use add up to 1, and only with the cover on |
| the body's shape keys | `face.mouth: shape_keys` | `kit/faces.py` keys each key `face.shapes` names for a cue (a name at 1, a mix at its weights, every other mapped key 0) and the `face.blink_key` keys (1 closed), `CONSTANT`. The `.blend` leaves every key at 0. `figure_check.py --model` checks they came through the swap (`face.keys`) |
| motion blur | on every `hh_face` mesh | The lids open and close by a shape key from one frame to the next, so blurred they would streak from inside the head. EEVEE cannot turn motion blur off for one mesh, so `kit/faces.py` sets each key half a frame early, outside the shutter: nothing moves while it is open |
| the material | on the mesh | An atlas of the images, image k in cell k; an Attribute node (Object, `hh_mouth`) moves the UV to its cell, at the style's `texture_filter` (the lids' UVs name their own cells). #17 shades it like the model's surfaces, with no outline |

`figure_check.py --model C01@N` binds the card and the lids with the body and adds `face.follows_head`: their four
corners within 1 mm of where the head carries them, at the sheet's poses and every 12 frames; `face.lids_open` (every
lid vertex at one point at those frames) and `face.lids_closed` (`hh_blink` 1 shows them), so the driver came through
the swap; `face.moods`: the laughing eyes, the patches and each pose of the brows show when asked; `face.lids_to_eyes`: closed, each lid's middle within 5 mm of its painted eye carried by the head, at the
sheet's poses (straight out it may stand further, by the relief allowance `face.py` gave the lids' gap). On path C the head is the rig's own, and where the corners stand at rest is read from `face.json`, not
from the mesh: a face put on the rig wrongly fails. For a version whose `face.json` says its eyes were measured, `eyes.ray_to_face` is held to 0.02 m (0.06
otherwise) and `eyes.to_painted` holds the kit's eyes within 0.01 m of the face between the painted eyes.

### Rules

- As for styles: unknown keys are refused at every level, except a top-level `_about`; types are strict; `check` names
  every problem in one run, one `<file>: <key>: <problem>` line each; bad JSON is one line with its line and column.
- A record is written whole and read as written: no defaults are filled in.
- **The folder check**: a `model.json` at `…/cast/<folder>/model/v<N>/` must be in a one-character folder
  (`<CID>-<name>`) and hold that `id` and `version` N; at `…/models/<id>/v<N>/` it holds that `id` and version N. In
  both, `<id>-model-v<N>.blend` is beside it, and a `user` file (or a `source/…` base) is in `../source/`. A record
  anywhere else (the template) is not checked against a folder.
- Exit codes: 0 ok, 1 problems, 2 no such file or film (`credits`: no cast list).

### `model.json`

| Key | Type / allowed | Default | Meaning |
|---|---|---|---|
| `_about` | string or list of strings | — | A header note. Ignored |
| `id` | a CID (`C01`, `C01a`) in a film; a library id (lower case, digits and hyphens) in the library | **required** | The character (or library model) |
| `name` | string, 1–40 characters | **required** | "Anna" |
| `kind` | `character` \| `prop` | `character` | |
| `version` | integer ≥ 1 | **required** | The folder's `v<N>` |
| `made` | `YYYY-MM-DD`, a real date | **required** | The day this version was made |
| `height` | number 0.05–20 (metres) | **required** for a character | Standing height in the T-pose |
| `style` | `{id, version}`: a style id and an integer ≥ 1 | **required** | The style this version was made in |
| `provenance` | one of the four kinds below | **required** | Where the model came from |
| `rig` | `null`, or `{kind, map, paid, …}` (below) | `null`: not rigged yet | A prop has `null` |
| `face` | `null`, or `{mouth, shapes, images, preset, jaw, blink, blink_key}` (below) | `null`: not set up yet | A prop has `null`; written by `face.py` |
| `proportions` | `null`, or the record below | `null`: not fitted yet | The character's joints; a prop has `null`, and so has an own rig (`rig.kind: own`) |
| `size` | `null`, or `{length, width}` (metres, 0.01–50) | — | An own rig's rest box (`import_model.py --own`): its length along Y and width along X |
| `checks` | `{proportions, weights, mouth}`, each `not_run` \| `pass` \| `fail` \| `n/a` | each `not_run` | Written by the import, `rig.py` and `face.py` (`mouth`; `n/a` for `mouth: none`); `proportions: pass` needs a `proportions` record |
| `notes` | string | `""` | |

### `proportions`

The character's joints in the kit's rest pose: facing -Y, its left at +X, feet on z 0, the arms hanging as the kit
mannequin's. Metres at the model's `height`. The previz kit builds the figure's armature from it, and every figure helper
takes its lengths from it (`tools/previz/README.md`, Figures); the beauty pass binds the model's mesh to that armature. The
fit writes it: `kit/body.py` `from_landmarks` (the import, and path B, from the mesh), `from_rest_bones` (path A, from the
joints on the cut mesh's seams; path D, `source: rig`, from Meshy's joints, #72; path C, from the rig after the rest-pose
correction). The rules live in `kit/body.py` (`check`).

| Key | Type / allowed | Meaning |
|---|---|---|
| `source` | `landmarks` \| `rig` \| `manual` | What it was measured from |
| `fit` | string | What wrote it (`body.from_landmarks v1`) |
| `bones` | all 16 kit bones (`hips spine neck head`, `uarm farm hand thigh shin foot` `.L`/`.R`), each `[[x, y, z], [x, y, z]]` (head, tail) | The source of truth: every length a helper needs comes from them |
| `eyes` | `[x, y, z]` | The point between the eyes (`face.py` measures it from the painted eyes, #88) |
| `head_top` | number > 0 | The top of the head; within 0.02 of `height` |
| `thigh_r` | number > 0 | Seated, the hip joint this far above the cushion |
| `half_width`, `half_depth` | number > 0 | The torso's half breadths (lying, and the facts' body breadth) |

`check` refuses, one line each: a missing or unknown bone, heights out of order (0 < ankle < knee < hip < shoulder ≤ neck < head
base < head top ≤ height + 0.02), a left bone more than 1 cm from its mirrored right one, a bone with no length, eyes outside
the head, a `head_top` more than 0.02 from `height`, and a key that is not one of these.

### `extents.json`

A rigged version's thickness about each bone, measured once from its `.blend`'s mesh in the kit's rest pose
(`rig.py --extents`, `meshfit.bone_extents`), in metres at the model's height; the same record on every path. The rules
live in `kit/body.py` (`check_extents`); the previz kit refuses a file with problems.

| Key | Type / allowed | Meaning |
|---|---|---|
| `fit` | string | What wrote it (`rig.py --extents v1`) |
| `height` | number > 0, within 0.01 of the model's | The model's height it was measured at |
| `made` | `YYYY-MM-DD` | |
| `from` | string | The `.blend` measured |
| `bones` | all 16 kit bones, each `{front, back, left, right, up, down, past_head, past_tail, vertices}` | Over the vertices with more than half their weight on the bone: the farthest one from the bone's line (head to tail), perpendicular to it along the rest pose's axes (front -Y, back +Y, left +X, right -X, up +Z, down -Z), and along it past its head and past its tail (each ≥ 0; 0 when none is that side); `vertices`, how many |

The grey previz parts are drawn to these numbers (`body.extent_box`; a bone with 0 vertices keeps its
own grey size, and the hips' and the neck's, often a few vertices' only, never get narrower than it).
The moves take `thigh_top` from the thighs' `front` (seated, their top); the lie every bone's box (all eight numbers);
the hands that pass the torso its front or back (`spine` and `hips`, the farther) and the arms' depth (`uarm` and
`farm`, `front` + `back`). Each number is the farthest vertex that side, so one stray vertex sets it, and every move keeps it:
the figure_check measures are by vertex too (the thighs' highest, the lowest point lying, the penetration), so a
percentile would leave out the very vertex that fails. A path A part cut at the middle carries the crotch: `thigh.L`'s
`right` (inward) can be several times its `left` (blocky-tripo v12: 0.092 against 0.020); lying on a side, the outward
side is the one down, and the inward side's box stays above the lower thigh.

**On path C** (#105) the skin is the author's, so what counts for a kit bone is decided so:
- the pose: the rig stands at `check/rig.json`'s `rest_correction`, as the scene binds it (`kit/cast.py`
  `pose_corrected()`), so the numbers are along the kit's rest pose like the other paths' (the author's rest may be a T).
  The `.blend` is only read. The posed joints must stand at the record's, within what its mirroring can move them
  (`bonemap.misposed()`: 0.026 of the height and 1 mm), or nothing is measured: a body measured in its own T would pass
  the gates, floating;
- a rig bone with no kit counterpart (a finger, a toe, a twist or extra spine bone, hair, a skirt) counts for the kit bone
  it rides in a scene, its nearest driven parent's (`kit/cast.py` `kit_of()`, the bone map's own answer on every family:
  `test_bonemap.py`), its weights added to that bone's (the deform bones' alone, their sum made 1, as the Armature
  modifier weighs them: `meshfit.kit_shares()`): long hair is in the head's numbers and a skirt in the hips'. A
  bone that rides none stays with the figure's root, as the hips do: the hips';
- a mesh parented to a bone (a hat) is wholly that bone's; one parented to the armature itself is the hips';
- a vertex shared between bones is the one's that has more than half of its (summed) weight, else no bone's: the rule of
  the other paths and of `figure_check.py`'s thighs, so the lap is planned on the surface it is measured on. The run
  prints how many are no bone's (`RIG extents shared ...`). Meshy blends a chibi's crotch so widely that no vertex is
  mostly the hips', whose `vertices` is then 0 and every number 0, as for a chibi's `neck`. What a reader does with such
  a bone: `thigh_top` falls back to `thigh_r`, the lie skips its box (the grey part still counts), and the hands that
  pass the torso read 0 and rest on the spine's, the farther of the two.
  The lies are still measured over every vertex, the shared ones too.

### `provenance`

`kind` says which keys it has; a key of another kind is refused ("not a key of a generated provenance").

| `kind` | Keys | Refused when |
|---|---|---|
| `generated` | `service` (string 1–80, the `spend.md` service cell), `endpoint` (a fal endpoint id, as a style's `generator`), `job_id` (string 1–200), `cost` (`{amount: number ≥ 0, currency: EUR \| USD}`), `prompt` (string 1–4000), `images` (a list of one or more paths, from the model folder; publish makes them `source/<name>`) | `service`, `endpoint`, `job_id` or `cost` is missing; neither `prompt` nor `images` is given |
| `asset` | `source` (`polyhaven` \| `polypizza` \| `sketchfab` \| `other`), `id` (the source's id), `url` (`https://…`), `title` (string 1–200), `licence` (below), `author`, `attribution` (the credit line exactly as the source gives it), `licence_ok` (the owner's yes, `"<YYYY-MM-DD> · <the owner's words>"`) | `licence` is missing or not in the list; a `BY` licence has neither `author` nor `attribution`; an `NC` or `ND` licence has no `licence_ok` |
| `user` | `file` (a file name in `model/source/`, no `/`), `from` (who made it, where it came from) | `file` is missing, or (the folder check) not in `source/` |
| `built` | `by` (string, default `"modeler"`), `base`: `null`, or `{ref, provenance}`. `ref` is `library:<id>@v<n>`, `film:<CID>@v<n>` or `source/<file>`; `provenance` is the base's own, of any kind, checked by these same rules (its keys named `provenance.base.provenance.…`), at most 4 deep | `base` has no `ref` or no `provenance`; a bad `ref`; a problem of the base's provenance (a model built from an NC asset still needs that asset's `licence_ok`) |

**Licences**: `CC0-1.0`, `CC-BY-3.0`, `CC-BY-4.0`, `CC-BY-SA-3.0`, `CC-BY-SA-4.0`, `CC-BY-ND-4.0`, `CC-BY-NC-4.0`,
`CC-BY-NC-SA-4.0`, `CC-BY-NC-ND-4.0`, `sketchfab-standard`. Any other is refused, not guessed: a new one is a line in
`model.py` and here. `NC` does not allow use in a film you may earn from; `ND` does not allow changes, and rigging and
restyling are changes: both are refused until `licence_ok` records the owner's yes. Every `BY` licence owes a credit.

One of each:

```json
{"kind": "generated", "service": "fal.ai · Tripo v2.5 image-to-3D", "endpoint": "tripo3d/tripo/v2.5/image-to-3d", "job_id": "<the job id>", "cost": {"amount": 0.3, "currency": "USD"}, "prompt": "low-poly blocky voxel style, a grumpy baker in an apron, T-pose, full body, plain background"}
{"kind": "asset", "source": "polypizza", "id": "<the source's id>", "url": "https://poly.pizza/m/<id>", "title": "Baker", "author": "<the author>", "licence": "CC-BY-4.0"}
{"kind": "user", "file": "anna.glb", "from": "made by the owner in Blockbench"}
{"kind": "built", "by": "modeler", "base": {"ref": "library:grumpy-baker@v3", "provenance": {"kind": "asset", "source": "polypizza", "id": "<id>", "url": "https://poly.pizza/m/<id>", "title": "Baker", "author": "<the author>", "licence": "CC-BY-4.0"}}}
```

### `rig`

| Key | Type / allowed | Meaning |
|---|---|---|
| `kind` | `rigid_parts` \| `auto_weights` \| `external` \| `own` (**required**) | The rig path (the style's `rig.default` is the one a new model tries first); `external` is path C, the model's own rig mapped onto the kit; `own` (#76) a rig that keeps its skeleton and plays its own clips (`import_model.py --own`), never mapped. #14's identity-transform rule is relaxed for `external` and `own`: their `.blend` holds the `<CID>-root` Empty with the import's matrix N, the armature under it, not applied |
| `map` | a bone-map id (lower case, digits and hyphens) | **Required** for `external` (`mixamo`, `meshy`, `rigify`, `vrm`, …); with `auto_weights`, the map its weights came through (path D: `meshy`); absent or `null` for `rigid_parts` |
| `paid` | `null`, or `{service, endpoint, job_id, cost}` as `generated`'s | A paid rigging job: `external`, `auto_weights` with its `map` (path D, the fal receipt's), or `own` (Hyper3D's, the import's from the receipt); never with `rigid_parts` |
| `skinning` | `lbs` \| `dqs` (default `lbs`) | `auto_weights` and `external`: the beauty pass deforms the mesh by a linear blend, or preserving volume (dual quaternions; path C takes it from the file's Armature modifier); never with `rigid_parts` |
| `armature` | the armature's name in the `.blend` | **Required** for `external` (`<CID>-rig`, path C writes it) and `own` (`<CID>-rig`, the import writes it); never with the kit's own kinds |
| `trails` | `null`, or `{<name>: {kind, bones, rest}}` | `external`: the ears and tails that move along by themselves (path C finds them; `kit/trails.py`). Named `ear.L`, `ear.R`, `tail`, `tail2`; `kind` `ear` \| `tail` (**required**), `bones` from the root to the tip (**required**), `rest` a `[turn, lift]` in degrees for each bone, to the character's left and up (`rig.py --rest`); absent: held as the file has it |
| `root` | a bone of `armature` | **Required** for `own`: the bone that carries the body (the facts' hips, the root motion's) |
| `feet` | a list of different bone names | `own`: the bones that touch the floor in a grounded clip, any number (the slide and floor measures, the facts' feet); without them the slide check is skipped |
| `look` | `null`, or `{bone, neck, eyes, max_yaw, max_pitch}` | `own`: `bone` (**required**) turns to aim the eyes, `neck` shares the turn, `eyes` a point `[x, y, z]` at rest in metres in the model's frame, `max_yaw` 0–180 (default 60) and `max_pitch` 0–90 (35) degrees. Without it `look_at` is refused |
| `hold` | `null`, or a bone name | `own`: the bone a prop is held on (a mouth, a claw); `null`: `hold()` is refused |
| `clips` | `{<verb>: clip}` | **Required** for `own`, with `idle` at least (every character can stand). A verb is lower case, digits and `_`, 1–32 characters: the kit's `idle`, `walk`, `run`, `turn`, `sit`, `lie`, `talk` and `look`, or any other (a custom verb, `act()`'s). Each clip: `action` (**required**, an action in the `.blend`), `loop` (**required**), `stride` (metres per cycle at the model's height: **required** for `walk` and `run`), `layer` `base` (default) \| `over` (added over the base, a tail's wag), `hold_last` (default `false`; a one-shot that ends held, never with `loop`), `grounded` (default `true`; `false` for a fly, a jump or a swim: no floor gates), `rate` (0.05–20, default 1) |

`root`, `feet`, `look`, `hold` and `clips` come with `own` only, and `map` never does. In a model folder the check reads
`check/import.json`'s `rig` block: `armature` is the `.blend`'s, every bone named is the armature's, and every clip's
`action` is in the `.blend`.

### `face`

| Key | Type / allowed | Meaning |
|---|---|---|
| `mouth` | `texture` \| `shape_keys` \| `bone` \| `none` (**required**) | As a style's `face.mouth`; `none`: the model does not speak |
| `shapes` | an object with exactly the keys `A B C D E F G H X` | **Required** for `shape_keys`: each a shape-key name (1–63 characters, e.g. `vrc.v_aa`, `jawOpen`) or a mix `{key: weight 0–1}` (`{}`: the rest). May be given for `texture`: mouth image names, as a style's (left out, the style's `face.shapes` applies). Refused for `bone` and `none` |
| `images` | a list of 1–48 different mouth image names | `texture` only: the card's images in order, `hh_mouth`'s index into them; every name `shapes` gives is in it, the X cue's first, and the moods' after them |
| `moods` | an object of `happy`, `sad`, `angry`, `laugh`, `cry`, `surprised`, each `{mouth, open, eyes, shapes}`; with `shape_keys` each `{brows, lids, mouth, talk, eyes}`; `tears: true` when it weeps | The moods the face has. `texture`: its two images; `eyes`, `open` or `up`; `shapes`, an image for each letter A to H (none on a face made before moods talked). `shape_keys`: mixes `{key: weight 0–1}` over the letters, `mouth` in a pause and `talk` while it speaks |
| `brows` | `none` \| `texture` | `texture`: it has the drawn brows and the patch over its old ones. `none` (the default): it keeps its own |
| `preset` | a face-map id (lower case, digits and hyphens) | `shape_keys` only: the preset its map came from (#89) |
| `jaw` | string, 1–63 characters | The jaw bone's name: **required** for `bone`, refused otherwise |
| `blink` | `none` \| `texture` \| `shape_keys` | Default `none` |
| `blink_key` | a shape-key name (1–63 characters), or a list of them | The blink's shape key or keys (`eyeBlinkLeft`, `eyeBlinkRight`): **required** when `blink` is `shape_keys`, refused otherwise |

### The cast list, `blender/cast.json`

```json
{
  "cast": {
    "ANNA": { "cid": "C01", "version": 2 },
    "BAKER": { "cid": "C02", "version": 1, "from": "library:grumpy-baker@v3" }
  }
}
```

- The keys of `cast` are previz tags: upper case, digits and `_`, from a letter. Each pin is `cid` (a CID), `version`
  (integer ≥ 1) and, optionally, `from`: the library version it was copied from, `library:<id>@v<n>`. Two tags may
  pin the same CID.
- Casting a character from the library writes its pin (Casting into a film, below); one made in the film is pinned by hand,
  from `templates/blender/cast.json`.

**`check --film <film>`** checks every `cast/*/model/v*/model.json`, then `blender/cast.json`, one line per file (ok or
its problems), and also names: a CID with two cast folders; a pin that finds no `cast/<cid>-*/model/v<version>/model.json`,
or one with problems; a pinned version made in another style than the film's frozen `blender/style.json` ("C01 v2 was
made in cute v1; the film is blocky v1"), or in a version of it whose models differ (`style.py`'s `fit()`; for one cast from the
library, which its `check/library.json` says too, that is a line and no problem, since the cast asks the owner); a frozen style with problems (`style.py check` names them); and a tag
that `previz/film.json` does not list, when it has a cast. A film
with neither prints `no models in <film> yet`.

### Credits

`model.py credits --film <film>` reads the models pinned in `blender/cast.json` and walks each one's provenance, through
a built model's base. Every asset whose licence asks for a credit (any `BY`) gives one line: its `attribution` when it
has one, else `"<title>" by <author>, <licence> (<url>)`. The lines are sorted, each once; with none, it prints
`no credits needed`. Copy them into the release texts. `--json` prints one item per tag and asset:
`{tag, cid, version, title, author, licence, url, line}`.

### Library models

A model made once and used in many films lives in the library, outside any film: `<library>/models/<id>/`, where
`<library>` is `HARNESS_LIBRARY`, else `<HARNESS_DRIVE_ROOT or assets>/library` (as for library styles), and `<id>` is
a library id (lower case, digits and hyphens).

```
models/<id>/
  meta.json        the model: name, type, style, its rounds and approvals
  start.json       a start from a file, the app's: the file, and where the user says it is from ({file, from})
  source/          the files as received, for every version, and what each version was made from (publish, below)
  voice/           the recordings its default voices need (The default voice, below); written by the app only
  bench/           the model's working film (The bench, below): never a version, never cast, never listed
  v1/              <id>-model-v1.blend, model.json, notes-v1.md, review/ (The review sheet, below), check/ (bench.json,
                   extents.json ...)
  v2/              ...
```

**The rule.** A model is made in rounds; each round makes one version, `v<N>/`. A version is **open** until it is
handed in for review. From then on it is **locked**: nothing in it changes again, and every later change goes into
`v<N+1>`. An **approved** version is a locked version the owner approved, or an assistant of theirs for them (`approve`, below); it stays approved for good, unless the owner takes such an assistant's approval back, and films pin it
(`from: library:<id>@v<n>` in `blender/cast.json`). The owner may approve any handed-in version, an older one too, or
one approved before (going back to it); the model's approved version is the latest approval made. Status and the approved version are never stored: they follow
from the rounds and approvals.

| Status | When |
|---|---|
| `draft` | the last round is open (its version is being made) |
| `in review` | the last round is handed in and its version is not approved |
| `approved` | the last round's version is approved |

A model with an approved v2 and an open round 3 is `draft`, and v2 can still be cast.

**`meta.json`** (written by `model.py new` and the app, never by hand):

| Key | Rule |
|---|---|
| `id` | the folder's name |
| `kind` | `"model"` |
| `name` | 1–40 characters |
| `type` | `character` \| `prop`; every version's `model.json` `kind` is the same |
| `style` | a style id there is (shipped or the library's); every version's `model.json` `style.id` is the same (its style version may differ) |
| `made` | `YYYY-MM-DD` |
| `rounds` | one or more: `{n, at, by, asked, start?, v?, handed?, sums?, no_sheet?}`. `n` runs 1, 2, 3 …; `at` and `handed` are UTC (`2026-12-21T10:02:11Z`); `by` is `owner` \| `alma`; `asked` is the brief or the notes (1–4000 characters); `start` (`build` \| `generate` \| `refine`) only on round 1. `v`, `handed` and `sums` (each file of the version, `{"review/turntable.mp4": "sha256:<hex>"}`) are set together by `hand-in`, and round `n` hands in `v<n>`. `no_sheet` (1–4000 characters) is why it was handed in without a review sheet: a page shows it in the sheet's place. Only the last round may be open |
| `approvals` | `{v, at, by: "owner"}` each, or `{v, at, by: "assistant", name, looked, despite?}` (its name, 1–40 characters; what it looked at, 1–1000; and each thing the checks found that it let stay, `{result: "warn" or "fail", said, reason}`), possibly none: a handed-in version, not the one the approval before it approved, at or after its hand-in |
| `taken_back` | optional: an assistant's approvals the owner took back, `{v, at, name, looked, despite?, back}` each; no assistant approves such a version again, and the model is never deleted, since a film may have it |
| `voice`, `voices` | optional, a character's only: its default voice, and the ones before it, the latest last (The default voice, below) |

Times never go backwards: each round's `at` and `handed` come after the ones before, and so do the approvals'.
| `tags`, `note` | optional, as other library entries |

**The commands** (Alma's and the Modeler's; `<id>` or the model's folder):

- `model.py new <id> --name "<name>" --type character|prop --style <id> --asked "<brief>" [--start build|generate|refine] [--by owner|alma]`:
  makes the folder, `source/` and `meta.json` with round 1 open. Refused when the id is taken or the style is unknown.
- `model.py next <id> [--asked "<what changes>"]`: prints the folder to write into, and on a second line why
  (`v3, new: v2 is handed in and locked`). It is the only way to get one, and it never gives a locked version: the
  open version (made when it is not there yet). Refused while the latest version waits for the owner's review. On an
  approved model it is refused unless `--asked` opens a new round, Alma's: the approved version stays as it is, and
  the new one needs the owner's approval before a film can use it.
- `model.py hand-in <id> [--no-sheet "<why>"]`: locks the open version and asks for the owner's review, once its
  `model.json` passes the check (the folder check, and the type and style of `meta.json`), it holds no symbolic link (a
  version holds its own files) and it has its review sheet (below), made from its `.blend` and `model.json` as they are
  now. A locked version can never get one, so without it hand-in is refused, with the command that makes it. `--no-sheet
  "<why>"` lets it through, and the round keeps the reason (`no_sheet`); it is refused when the sheet is there. It
  records the sums of its files, under `meta.json`'s lock from the first sum to the write. Prints `handed in: <id> v<n>`
  (`, without a review sheet: <why>`).
- `model.py check <id>`: `ok: <id> <name>, <k> versions, <status>[, approved v<n>]`, or every problem, one
  `<file>: <problem>` line each: `meta.json`'s; each locked version's `model.json` (a locked version must be there);
  a version folder no round makes; and every file of a locked version added (a link too), missing or changed since its
  hand-in, by its sums, whatever its time says: this catches a write that went around `next`. The Mac's own files
  (`.DS_Store`, AppleDouble `._*`) are not a version's: hand-in and check leave them out. A file written after
  the hand-in with the same content is listed and does not fail; nor do the open version's problems, marked
  `(open, not handed in)`.

`meta.json` has two writers, `model.py` and the app, one at a time: each holds `meta.json.lock` (made exclusively,
removed after; tried 20 times, 50 ms apart; a lock older than 30 seconds is a writer that died, and only the waiter
that makes `meta.json.lock.takeover` takes it over), re-reads the file and
writes it only when it is as it was read. Otherwise nothing is written, and the line says so.

**The owner's actions are the app's** (`src/server/library/models.ts`, behind the Workshop's buttons): notes on a
handed-in version start the next round (`next` then gives its folder), and **approve**. An approval `by: "owner"` is only ever made by their click in the Workshop: no command makes one. One
with no click behind it is not ready for a film: `castable` here says only that `meta.json` has an approval; whether the
approved version may be used is the app's word (`castReady` in `src/server/workshop/ready.ts`: the owner's last click, or
the last approval an assistant made while they let it, was for that version with those files, and they are as they were
handed in).

**An assistant of the owner's own** (one outside this app, that they talk to elsewhere) may approve for them while they let
it: the switch "Let my assistant approve for me" at the foot of the Workshop page (`/workshop#assistant`), off until their
own click turns it on, with the assistant's name. Never Alma, the Modeler or any other agent of the app: whoever builds a
model, or sends who does, does not approve it, and a hook and the command itself refuse them. Two commands:

- `model.py look <id> [--v <n>]` prints a handed-in version for whoever is to judge it: the sum of its files, the files of
  its review sheet, what stands against approving it, each warning and failure word for word, and whether it waits for a yes. It changes nothing.
- `model.py approve <id> --v <n> --files <sum> --looked "<what was looked at>" [--despite "<what a check found>: <why it may stay>" …]` approves it. Refused, in one line, unless
  the switch is on (its file `harness/workshop-assistant.json` and the owner's last click on it in the app's log agree); the
  version is a character's newest, handed in and waiting, not discarded and never taken back; `--files` is the sum of its
  files, and they are as they were handed in; it has its review sheet, and no check
  was left out (that one can be run, in a new version); each warning and each failure is named with a reason; and `--looked` says something. The rule for the checks is the page's own
  (`againstApproving` in `src/lib/workshop.ts`): `fixtures/against-approving.json` holds both to it.
- `--despite "not a T-pose: its arms hang slightly, and the rig check passed"`, once for each warning or failure: its first words are
  enough, with the check before them (`Rig: …`) where two begin alike. What counts is what the check says is wrong, else a
  number past its limit, else the check's name. Without a reason for each the command prints them all and approves nothing;
  a reason for something they did not find is refused too. The page shows each with its reason, a failure as one.

Such an approval has the assistant's name and words, in `meta.json` and in the app's log, and the bell says it once. The
model's page shows it with **Take it back**: the version waits for the owner again, and films that have it keep theirs. It
is a matter of trust, not a lock: the switch says that the owner lets an assistant do this, not who sits at the keyboard.
**Discard** hides a model from the Workshop's list by the tag `discarded` in its `meta.json` and deletes nothing; only a
discarded model that was never approved can then be deleted, whole, on a second confirm.

#### The default voice

A character can have a default voice, so that it sounds the same in every film. It belongs to the model and to no
version: choosing one makes no version, and approving one touches no voice. Only the app writes it (`setVoice`), behind
the owner's click on the Workshop; there is no command for it. The voice it replaces goes to the end of `voices`.

```json
"voice": {
 "voice_id": "fal:elevenlabs/tts/eleven-v4#Roger", "voice_type": "fal", "model": "ElevenLabs v4",
 "fal": {"endpoint": "elevenlabs/tts/eleven-v4", "voice": "Roger", "settings": {"stability": 0.5}},
 "preview": "voice/grumpy-baker-voice-1.mp3", "f0": 112.4, "seconds": 13.1,
 "source": "Workshop voice round r1, option 2", "at": "2026-12-24T10:00:00Z", "by": "owner"
},
"voices": []
```

| Key | Rule |
|---|---|
| `voice_id` | `fal:<endpoint>#<voice>`, always what the `fal` block says; `voice_type` is `fal` |
| `model` | the service's label, as `voices/cast.json` has it |
| `fal.voice` | a preset's name; a clone's id; or `ref:voice/<file>`, the recording Chatterbox copies |
| `fal.settings` | plain values under the service's own keys (`tools/voices/fal_voices.json`), `{}` for its defaults |
| `fal.clone_of` | a clone's only: the clip it was made from. fal deletes a clone 7 days after its last use, and then it is cloned again from this |
| `preview` | its recording |
| `f0`, `seconds` | its pitch in Hz and its length, or `null` |
| `source`, `at`, `by` | where it came from, when it was chosen (UTC), `owner` |
| `note` | optional: the owner's words |

Every file is a path from the model's folder, in `voice/`, named `<id>-voice-<k>` with `-copied` or `-cloned` for the
other two; none is ever overwritten or deleted, and a number in `meta.json` is never given out again. Which voices may be one: a preset of a service that is on, a copied
recording, and a clone that has its clip (`src/server/workshop/voice.ts`). `check` holds the shape and wants the files
there; `fixtures/model-states.json` has it for both languages.

**What a film gets** is `preset_of` here and `presetOf` in the app, the same object, `null` until a version is approved:

```json
{"v": 3, "style": {"id": "cute", "version": 2}, "height": 1.1, "rig": {"kind": "auto_weights", "map": null},
 "face": {"mouth": "texture", "blink": "texture"}, "voice": {"voice_id": "…"}, "castable": true}
```

It says what the files say. Whether they may be used is the app's `castReady(id)` (`src/server/workshop/ready.ts`), which
casting asks first (Casting into a film, below):

```json
{"v": 3, "ready": true, "voice": {"value": {"voice_id": "…"}, "use": false, "noClick": true, "why": "This is not the voice you chose last with your own click."}}
```

- `ready` is about the version alone. `voice.use` is about the voice alone: `true` only when the owner's last click was for
  this voice, its settings and its recordings as they are now, and its service is on.
- `ready` and not `voice.use`: cast the version and give the film no voice; it runs its own voice round. `voice.why` is the
  line to show, `voice.value` is `null` when there is no voice at all.
- With `voice.use`, `giveVoice` (`src/server/workshop/voice.ts`) puts the voice into the film; the model's own bench gets it
  the same way. It copies the recordings into the film's `voices/options/` and writes the character's row in
  `voices/cast.json`, which `fal_tts.py record` speaks from for each kind of voice:

  ```json
  "C01": {"name": "Grumpy Baker", "voice_id": "fal:<endpoint>#<voice>", "voice_type": "fal", "model": "ElevenLabs v4",
          "source": "library: model grumpy-baker v3, its default voice",
          "preview": "voices/options/C01-grumpy-baker-library-grumpy-baker-voice-1.mp3",
          "fal": {"endpoint": "<endpoint>", "voice": "<voice>", "settings": {}}, "at": "2026-12-24T10:00:00Z"}
  ```

  - a preset: `fal.voice` as it is;
  - a copied recording: `fal.voice` is `ref:` and the film's own copy of it (`…-voice-1-copied.mp3`), and `voice_id` ends the same;
  - a clone: `fal.voice` is its id, and `fal.clone_of` the film's copy of its clip (`…-voice-1-cloned.mp3`). When fal has
    deleted the clone, `fal_tts.py clone quote <CID> --from <that file>` makes it again, on its own price and go.

  Two things `fal_tts.py` checks hold it together: `source` starts with `library:`, and each copy is named
  `<CID>-<slug>-library-<the file's name here>`. The model's own `source` is not taken over: "option 2" in it would be read
  as the film's. From then on the voice is the film's own, and an override of one film or scene (#117) changes nothing here.
  A default chosen later has another `at` than the row.
- A voice that cannot be read (an unknown key, a missing one) stops no round and no approval: `check` names it, the page
  shows it as not used, and the owner's next choice takes its place. It goes to `voices` when it can be mended, else into
  the app's `writes.log` as it was.

#### Casting into a film

"Cast from the Workshop" on a Blender film's Characters page copies a character's approved version into the film, as one of
its people. It is the owner's press and nobody else's: the app asks `castReady(id)` and then runs

```sh
.venv/bin/python tools/blender/model.py cast <film> <CID> --from library:<id>@v<n> [--name "<who, in the film>"]
    [--files <sum>] [--over <v>] [--made-in <v>] [--height-was <m>] [--voice <folder>] [--json]
```

Alma's shell may not (`scripts/workshop-approve-hook.py`): the command alone cannot see the owner's click. It does this:

| What | How |
|---|---|
| the version | its files into `cast/<CID>-<name>/model/v<k>/`, `k` the film's next version of that character, each checked against its hand-in sum as it is copied. Not `review/` (but its `front.png`), `preview/` and `check/bench.json`. The source files the record names go into the film's `model/source/` |
| the names | every datablock `C01-…` in the `.blend` becomes `<CID>-…`, in Blender, in about 2 seconds: objects, meshes, the armature, materials, images, shape keys, actions. What points at one follows it (parents, modifiers, drivers, constraints). Bones, vertex groups, the shape keys' own names and action slots are the model's and stay. The copy is opened again and compared with the library's file. A character cast as C01 needs no change, and no Blender |
| the records | `model.json` with the film's `id` and `version`, `rig.armature` and an own rig's actions renamed; the same names in `check/*.json`, with their `cid` and `version`; `check/library.json`: `{from, at, sha256, names}`. What a check says it was run on, a file name or a folder, stays as it was written |
| the pin | `blender/cast.json`: `{cid, version, from}` under the character's previz tag: the one they have, else the tag of `previz/film.json` that has their name, else a new one from it |
| the height | the model's, in `previz/film.json` (made when there is none; whatever else it says stays) |
| the picture | `pick-model.png`, or the next one (`model.py pick`'s rule) |
| the voice | with `--voice`, a folder the app made with `giveVoice`: its recordings, and the row in `voices/cast.json` |

**Refused, with nothing written** (exit 1, the reason on stderr; 2 for no such film or model): the library model does not
pass `check`, now or once Blender is done; `v<n>` is not its approved version, or its files are not those of `--files`; it is
a prop, or discarded; it was made in another style than the film's; the film is not on
Blender, or its cast list or plan cannot be read; the same version is that character already. Three things need the owner's yes,
given by naming what is there now: `--made-in <v>` for a character made in a version of the film's style with other
proportions, rig or face (Styles, Rules; a new look alone asks nothing), `--over <v>` for a character who has a model (the earlier version stays in its folder, and
takes made with it stay as they are), `--height-was <m>` when `previz/film.json` has another height (`--json` prints
`{"ask": "height", "was": 1.7, "is": 1.0}`, or `"ask": "style"` with its `parts`).

**All or nothing.** Everything is built in `<film>/.cast-<name>.nosync/` and moved in at the end, with a list of the moves
written first. A failure or a stop signal takes them back at once. After a kill or a power cut the next cast settles it, or
`model.py cast <film> --undo`, which the app runs when its page finds such a folder; `check --film` names it. A cast that had
moved and written everything is finished, so nothing done in the film since is lost; any other is taken back, and what somebody
changed since, or a row they wrote still names, stays in the film. A line says which, and the page shows it. One cast at a time in a film. The library is only read.

Checked with Blender 5.3 on every kind of rig (rigid parts, automatic weights, Mixamo, VRM, Meshy and Rigify rigs, shape-key
faces, an own rig): `figure_check.py` on a copy gives the numbers of the library's file to the last digit, and the mouth and
the blinks play as before (`kit/faces.py`).

#### The review sheet

What the owner looks at to say yes or give notes: one folder per version, `v<n>/review/`, made between `publish` and
`hand-in` and locked with the version. From the sandbox:

```sh
python3 scripts/blender-runner/submit.py blender --script studio/tools/blender/review_sheet.py -- <id | models/<id> folder> --beauty draft
```

`review_sheet.py` renders the turntable and copies the rest from the version's `check/`, where `face.py`,
`figure_check.py` and `clip_check.py` left it; it makes none of their pictures again. It renders only through
`blender_run.py`'s beauty lane and is refused anywhere else. It takes the open version, as `hand-in` does: a version that
is handed in is refused, also when that happened while the sheet was rendering, and so is one whose `model.json` fails the
check or that holds a symbolic link. A sheet whose `.blend` or `model.json` changed while it rendered is refused too: run
it again. A re-run replaces that version's `review/` whole and touches nothing else. The new
one is built beside the versions and moved into place, so a failed run leaves the old one. It costs nothing.

| File | What it is |
|---|---|
| `turntable.mp4` | One turn in 6 s, 1080 × 1080 (480 × 480 in the versions from before 30 December 2026, which stay as they were handed in), 24 fps, H.264 (yuv420p, BT.709), a keyframe every half second, so it scrubs. The version's `.blend` as it stands, a tail held as `rig.trails` says (paths A, B and D with the arms down, an external or own rig in its author's rest), with its face, in its own materials under the import's neutral light. It loops without a repeated frame. The style's own look comes with beauty mode (#17) |
| `front.png`, `three-quarter.png`, `side.png`, `back.png` | Four of its frames (0, 45, 90 and 180 degrees). The import's `turntable.png` shows the same sides before the rig and the face |
| `rig-sheet.png` | `figure_check.py`'s six poses. For an own rig, `clip_check.py`'s `clip-sheet.png` and one `clip-<verb>.mp4` a clip |
| `mouth-sheet.png`, `face-front.png` | `face.py`'s: every mouth shape on the face, and the face map with what was found (none for a face of shape keys) |
| `stats.json`, `index.json` | Below |

A version with no `review/index.json` was handed in before this tool, or with `--no-sheet`: its round's `no_sheet` in
`meta.json` says why. When a round has `no_sheet` and there is a sheet all the same, that sheet is of other files: show the
reason with it.

**`index.json`** is what a page reads. `items` holds the same six keys in the same order in every index, so two versions
line up row by row, by `key`:

```json
{
 "schema": 1,
 "id": "grumpy-baker", "name": "Grumpy Baker", "version": 2, "kind": "character",
 "style": {"id": "cute", "version": 2}, "made": "2026-12-24T15:04:10Z",
 "made_from": {"grumpy-baker-model-v2.blend": "sha256:<hex>", "model.json": "sha256:<hex>"},
 "gates": {"import": "pass", "rig": "pass", "face": "warn", "scene": "pass"},
 "stats": "stats.json",
 "items": [
  {"key": "turntable", "title": "Turntable", "files": [{"file": "turntable.mp4", "kind": "video", "label": "turntable", "w": 1080, "h": 1080, "fps": 24.0, "frames": 144, "seconds": 6.0, "poster": "front.png"}]},
  {"key": "stills", "title": "Four sides", "files": [{"file": "front.png", "kind": "image", "label": "front", "w": 1080, "h": 1080}, "… three-quarter, side, back"]},
  {"key": "rig", "title": "Rig", "files": [{"file": "rig-sheet.png", "kind": "image", "label": "poses", "w": 2880, "h": 1080}]},
  {"key": "mouth", "title": "Mouth shapes", "files": [], "missing": "no face yet"},
  {"key": "face", "title": "Face", "files": [], "missing": "no face yet"},
  {"key": "talk", "title": "Talking test", "files": [], "missing": "the talking test comes with lip-sync"}
 ]
}
```

- `file` is a name in `review/`, never a path. `kind` is `image` or `video`. `w` and `h` are its pixels, so a page can
  keep its place before it loads.
- `missing` is there when something is not: one plain line to show, always when `files` is empty (`not rigged yet`, `the
  rig failed its checks: …`, `no face yet`, `a prop has no rig`, `rigged, not checked yet (…)`), and also beside the files
  there are, naming the ones there are not (`not there: clip-sit.mp4 (clip_check.py makes them)`).
- `gates` is each gate's `result` (below), always these four. Show anything but `pass` and `n/a`; `stats.json` has the
  numbers and what failed. The tool prints a `REVIEW gate` line for each `fail` and `warn`.
- `made_from` is the sums of the files the sheet is of; `hand-in` compares them.
- `schema` goes up when a key changes its meaning or goes. A new key, or a new item at the end, does not raise it, so a
  reader skips what it does not know and refuses only a higher `schema`.

**`stats.json`**, the version in numbers, with the same `schema`:

| Key | What |
|---|---|
| `id`, `version`, `height` | The record's |
| `polys` | `{triangles, vertices, face_triangles, imported, budget}`: the model's own, `face.py`'s mouth card and lids apart, the triangles as imported and the style's `poly_budget` they were held to (path A's cuts add faces after it) |
| `materials` | `[{name, textures: [{name, w, h}]}]`, the face's too |
| `rig` | `null`, or `{kind, path, map, skinning, clips, paid}`; `path` is `A` to `D`, `null` for an own rig |
| `face` | `null`, or `{mouth, images, blink}`; `images` is how many |
| `gates` | Always `import`, `rig`, `face` and `scene`, in that order: `{key, title, result, from, failed, measures}` (below) |
| `provenance` | The record's, with a generated model's cost |
| `cost` | `null` without a bench, or `{eur, cap_eur, from}`: what the model has cost on fal.ai so far, every round, from its bench's `spend.md`. A model generated somewhere else shows its price only in `provenance` |

A gate's `result` is `pass`, `warn`, `fail`, `not_run` or `n/a`: the record's `checks` for `import` (proportions), `rig`
(weights) and `face` (mouth), and for `scene` whether `figure_check.py` failed anything. An own rig's weights are
`clip_check.py`'s verdict, so they are its `scene` result, and its `rig` is `n/a`. `warn` is a pass whose check file names a
failure all the same: `face.py` drops lids or blink keys that fail and still passes the mouth, so the character does not
blink and the gate is `warn`, never a clean pass. `from`
is the check file (`null` when there is none) and `failed` the names or reasons that failed. A measure is `{name, value,
limit, state, note?}`: `value` is `null` when it could not be measured, `limit` is words, or `null`; `state` is `ok`, `fail`, `warn` (past the limit, and allowed to be: an
external rig's own weights, a hand that cannot reach) or `reported` (held to no limit). `rig`'s are each at its worst
joint, at rest and in the joint test. Names are the same in every version, so two versions compare by `name`.

**The talking test** (`review/talk.mp4`: one line in the model's default voice, its mouth moving) waits for lip-sync (#21,
#22); the voice is `meta.json`'s `voice`. `review_sheet.py`'s `talk()` is its place; its item is in every index already.

#### The bench

Every Blender tool (`import_model.py`, `rig.py`, `face.py`, `figure_check.py`, `clip_check.py`, `generate.py`) and
`tools/voices/fal_tts.py` works on a film, and the fal budget is a film's. So a library model is made in a small
Blender film of its own, its **bench**, `models/<id>/bench/`, where they all run unchanged on its one character, `C01`
(`--film <library>/models/<id>/bench --cid C01`, `--model C01@<k>`; `FILM=<bench>` for the voices). A finished bench
version is then published into the model's open version. Characters only for now: `import_model.py` writes every record
as `kind: character`, so publish refuses a prop's.

- `model.py bench <id> [--height <m>]`: prints the bench's folder, and on a second line whether it was made. A new
  bench needs `--height` (the model's standing height); an existing one is returned as it is, nothing written. It holds
  only:
  - `brief.md`: the title `Workshop · <name>`, `- Video: Blender, style <style>`, `- Voices: fal` and
    `- fal budget: €10` (`HARNESS_FAL_BUDGET_EUR`, else €10, as a new Blender film's; `fallib.cap` reads it), with
    the model's brief as its cast line;
  - `blender/style.json`, the model's style frozen (`style.py copy`);
  - `previz/film.json`, one cast tag at the height: the model's name in capitals (`Grumpy baker`: `GRUMPY_BAKER`);
  - `blender/cast.json`, that tag pinned to `C01` v1, so `import_model.py` finds the height (`figure_check.py --model`
    adds its own `BAKER` pin);
  - `cast/C01-<id>/model/source/<id>-work.blend`, an empty file to open in the GUI Blender (a copy of
    `templates/blender/work.blend`);
  - `review/cards.json`, empty: `tools/fal/fallib.py` writes the card of each quote there, and refuses a film without the
    file. A bench made before #115 is given one by the same command, and nothing else in it changes;
  - `spend.md`, its fal jobs' rows, and `voices/spec.py`, with `C01`'s candidate text for a voice round.

  **Money in a bench.** A quote there always asks for the go on its own card, whatever `--go` says (`fallib.is_bench`). The
  model's page in the app shows the card with its price, and the user's press there is the only thing that writes the
  answer (`src/server/workshop/jobs.ts`); the tool that runs the job reads it first.

  The bench is never in `films.txt`, the Films page or the Library page, never cast and never released; `model.py
  check <id>` leaves it out (it checks the `v<N>/` folders), and the app shows of it only the paid jobs that wait for a go and the voices of its voice rounds. A bench
  that is a symbolic link, or a file, is refused: it lives inside the model's folder. Blender MCP's guard lets the
  library thread use it (its folders are `studio/scratch.nosync/` and `<library>/models/`).
- `model.py base <id> --from <a model file | library:<other>@v<n>> [--provenance <json>]`: makes ready a model that starts
  from another one (`--start refine`). It copies the file into the bench's `source/` and writes `<id>-base.json` beside it, the
  provenance the import takes: `built`, with `base.ref` and the base's own provenance under it.
  - **A file** (`.glb`, `.vrm`, `.fbx` or `.blend`: whole in one file) is only read. Its name is made plain, in Latin letters (`Мой пекарь (2).glb`:
    `Moy-pekar-2.glb`; one that looks like the Modeler's own files gets `start-` before it), and `base.ref` is `source/<name>`. Its provenance is `--provenance` (an asset, with its licence), else
    its fal receipt's when it has one beside it (a generated file, with the pictures it was made from copied too), else the
    user's own file, `from` the words in `start.json`. A file that changes while it is copied is refused, as `publish` refuses
    one, and so is an empty one. Pictures that an `.fbx` or a `.blend` keeps in other files do not come along: the import then
    warns that they could not be found. The copy never has a receipt beside it: the import would call the result generated.
  - **A library version**, once it is handed in and as it was then: what is copied is the original it was made from (its
    `check/import.json`, by the sum), since a rigged version has no T-pose left; a version built by hand gives its separate
    parts. It is looked for in that model's `source/`, then in its bench (published before #115). The copy is
    `<other>-v<n>-<name>`, and `base.ref` is `library:<other>@v<n>`, so `credits` finds what is owed through it.
  - **The model's own version** (a later round): the base that version had is handed on, or the generated or received file
    it was made from; never the version itself, so the bases do not nest deeper with each round.

  It prints the copy, then `base: <ref> (<kind>)`. Refused, with nothing written: a round that is not open, no bench, a `.gltf`
  or an `.obj` (their colours are in other files), a licence with NC or ND and no `licence_ok`, more than 4 provenances deep,
  a version not handed in or changed since, an original that is gone, another file of that name.
- `model.py publish <id> --bench-version <k>`: copies bench `C01` v`<k>` into the model's open version `v<n>/` (made
  when it is not there yet), built whole beside it and moved into place:
  - its files as they are (`check/`, `face/`, the sheets), the `.blend` renamed `<id>-model-v<n>.blend`; the objects
    in it keep their `C01-` names (`C01-root`, `C01-rig`, `C01-mouth`): casting renames them to the film's CID;
  - `model.json` with `id` and `version` rewritten, every other key as it was (`rig.armature` stays `C01-rig`), but for the
    paths of its provenance's pictures: they are in `source/` from here on;
  - `check/bench.json`, `{bench_version, from, at, sha256}`: the bench version it came from, its folder, when, and
    the `.blend`'s sum;
  - into the model's `source/`, what it takes to make the version again without its bench: the source file the record names
    (`provenance.file`, `base.ref: source/<file>`), the file it was imported from (`check/import.json`, checked against the sum
    it had then) with its fal receipt, the separate parts when that is a fused file of the Modeler's (`<id>-built-r<n>.blend`
    for `<id>-fused-r<n>.blend`), and the pictures a generated model was made from (one with a taken name gets its sum's
    first eight digits after its own). The check asks only for the files the record names, as before, so versions
    published before #115 pass as they are.

  It prints `published: <id> v<n> from bench C01 v<k>`; then `review_sheet.py` makes its sheet (above) and `hand-in`
  locks both. Refused, with nothing written, when
  the last round is not open (handed in, or approved), `v<n>/` holds files already (a version is never written over:
  hand it in, or take its files out first), the bench is not the model's own, bench `v<k>` holds or is reached through
  a symbolic link, its `model.json` fails the check (the folder check, and `meta.json`'s type and style), its
  `checks.proportions`, `weights` and `mouth` are not `pass` (`n/a` for a prop, and an own rig's proportions), or a
  source file is in `source/` already with other content, or is reached through a symbolic link; the file it was imported
  from is gone or changed, or a picture is not in the bench any more. A failed copy, or a
  file that appears in `v<n>/` meanwhile, is refused too, and leaves the model as it was.

  Keep the bench all the same: a later round goes on in it.

#### By hand

The Modeler (`recipes/model.md` in the app) builds a character in the owner's open Blender through MCP and takes it
through the bench. `build_guide.py` gives it the measures: a part for each bone at the style's `head_to_height`, with the
thinnest and the thickest it may be, and the joints the rig will bend it at. A figure made of those parts passes every
gate as it is, at these heights (`build_heights.json`; metres, a hat counted):

| Build | Default | Passed | Failed |
|---|---|---|---|
| boxes, `blocky` | 0.9 | 0.7 to 1.2, and 1.3 by a hair (`penetration_outside_joint` 0.019 of 0.02) | 0.4 to 0.6: the legs stand bent and the walk goes under the floor. 1.4 and 1.7: `penetration_outside_joint`, the raised thigh |
| rounded parts, `cute` | 1.0 | 0.7 to 1.4 | 0.6: the walk goes under the floor. 1.5 and 1.7: the cup does not sit in the hand (`look.cup_angle`) |

The bare parts and the two bakers below were run through the chain, the baker of each at 0.1 m steps over the range. `least` and `most` stop one step short
of the failures (1.2 and 1.3 at the top); outside them the guide prints a `WARN` on stderr and its numbers all the same.
The Workshop's form can read the file: `boxes` is for a style whose `rig.default` is `rigid_parts`, `rounded` for the others.

**Where the sizes come from.** The kit does not fix them. The import fits the kit's skeleton to the mesh, so the legs'
length and the limbs' girth are the mesh's to choose; a style says only the head's share of the height. The guide's first
sizes were the kit's own mannequin under the style's head: an adult's long legs (the hip at 0.47 of the height) and an
adult's thin arms (0.024 thick from the middle), which passed and looked like no style. The two builds (`BUILDS`) are now
measured off the generated characters that pass the same gates:

| Shares of the height | blocky-tripo v14 | the boxes | cute-v2 v4 | the rounded parts |
|---|---|---|---|---|
| hip joint | 0.31 | 0.38 | 0.35 | 0.34 |
| arm, middle to side | 0.041 | 0.052 | 0.045 | 0.044 |
| leg, across | 0.124 | 0.124 | 0.119 | 0.124 |
| hand, across | 0.124 | 0.116 | 0.037 (a flat one) | 0.108 |
| chest, half its width | 0.128 | 0.112 | 0.122 | 0.115 |

**How far they may move** (`RANGE`, `LEGS`; times the guide's own size, that part alone, at the default height, every gate passed):

| Part | Boxes | Rounded |
|---|---|---|
| head | 0.8 to 1.25 | 0.8 to 1.2 |
| neck | 0.6 to 1.25 | 0.7 to 1.25 |
| chest and belly | 0.6 to 1.1 | 0.7 to 1.1 |
| hips | 0.8 to 1.25 | 0.7 to 1.25 |
| upper arm | 0.6 to 1.1 | 0.7 to 1.25 |
| forearm | 0.6 to 1.25 | 0.7 to 1.25 |
| hand | 0.6 to 1.25 | 0.7 to 1.25 |
| thigh | 0.6 to 1.1 | 0.7 to 1.05 |
| shin | 0.6 to 1.25 | 0.7 to 1.05 |
| foot | 0.6 to 1.1 | 0.7 to 1.1 |
| the legs' length (`--legs`) | 0.85 to 1.1 | 0.75 to 1.13 |

Both arms and both legs whole were also run, at the ends where their parts allow it. Past them: a thicker arm reaches the
neck joint and its corner is taken for the head's; a thicker chest is in the folded arms' way; thicker rounded legs grow
together; a higher or longer foot pulls the ankle line forward and the leg stands bent.

What the gates asked of the parts, found by building them:

- **The parts are fused before the import**, on both paths. Boxes left loose have no seams at the shoulder, the elbow,
  the hip or the knee (`rig.py` finds a seam where it cuts), so any overlap of a bent joint counts as one part going
  through another. Rounded parts left loose tear at the knees and the elbows (`disjoint_faces`, `joint_collapse`).
- **Boxes:** a wide chest is in a folded arm's way. Hips and legs wider than the chest help: the import reads the shoulder
  at the widest thing that reaches down the body, so the arm's joint moves out. The hips are as wide as the legs and
  deeper, or a raised thigh's corner goes into them; and they end below the waist joint, since above it whatever is out
  past the shoulder line is cut off with the arm. An arm's top stays under the neck joint.
- **Rounded parts:** the colours of the arms and legs are fused at a voxel of 0.0095 of the height, the rest at half as
  much again. With one voxel for all, the head and the clothes take the triangles, the import decimates the whole to the
  style's budget, and the inside of a kneeling knee or a bent elbow collapses on some builds and not on others. The legs
  stand at least two and a half voxels apart, or the fusing makes a web between them. The voxel is given to the micron:
  rounded to 0.1 mm it was a slightly different share at each height, and the baker's kneeling knee collapsed (0.95 and
  0.97 of its limit) at 0.9 and 1.1 m but not at 0.8, 1.0 or 1.2. Now it reads 1.19 or 1.2 from 0.7 to 1.5 m.
- **The eyes and other loose details are sunk into the body**, with no other skin between them and the bone (a cap of hair
  that goes through the head). One that sees no bone gets no bone heat, and the whole mesh falls back to the proxy's
  weights, which pass by less.
- **Boxes and rounding.** `penetration_outside_joint` used to let rounding decide whether a seam's own farthest corner was
  past the joint's ball: 4 of 12 box figures failed at an upper arm nothing had changed (0.4 micron past). A corner now
  has to be past it by 0.1 mm. `blocky-tripo` v14 reads 0.0110 instead of 0.0129, `blocky-meshy` v12 0.0142 as before.

`fixtures/hand_built.py` proves the recipe and the guide together, without the GUI: it runs the recipe's own Python with
the guide's numbers and the bench's paths filled in, each call in the 3D Viewport's context as the add-on runs it. Then
the recipe's chain (import, rig, face, extents, `figure_check.py`, publish, hand-in). `--from <round>` runs a later round
from the built file of an earlier one, and `--stops` opens someone else's file in the middle of a round and checks that
every call stops and no file changes.

| Character | Path | `figure_check.py` | The number nearest its limit | Face |
|---|---|---|---|---|
| the guide's parts, blocky, 0.9 m | A | PASS | `rig.penetration_outside_joint` 0.0143 (0.02) | mouth and blink ok |
| `hand-built/baker-blocky.py`: a flat cap, an apron, rolled sleeves, boots, a moustache | A | PASS | 0.0129 (0.02) | ok |
| the guide's parts, cute, 1.0 m | B, bone heat | PASS | the kneeling knee's `joint_collapse` 1.12 times its limit | ok |
| `hand-built/baker-cute.py`: a round belly, a puffy cap, a scarf, hair and ears | B, bone heat | PASS | the reaching elbow's, 1.20 times | ok |
| `hand-built/notes-cute.py` on it: "a rounder belly", "a smaller hat" (`--from 1 --round 2`) | B, bone heat | PASS | v1's built file unchanged | ok |

These are the Mac's (#36), the first four through publish, the review sheet and hand-in. The same four passed
there at both ends of their heights (0.7 and 1.2 or 1.3 m), and the cute baker at 0.9 and 1.1 m. Blender 5.3.1's own
`bpy` module on Linux gave the same numbers, and the ranges above were swept there.

`scripts/blender-guard-test.ts` sends the same calls to the MCP guard.

#### Received

A character that starts from a generated model or a file (`recipes/model.md`, "From a received body") goes through the same
chain and the same gates; none is eased for it. One generated character of each kind was put
through all of it at each height, from the file as it was paid for (`build_heights.json`, `received`; the app's form reads it):

| Received body | Path | Passed | Failed |
|---|---|---|---|
| Tripo H3.1, blocky (`blocky-tripo`) | A | 0.8 to 1.1 m | 0.7: the legs stand bent, the walk goes under the floor. 1.2: `penetration_outside_joint_at_bend`. 1.7: the same, the cup, the mouth |
| Meshy 6, blocky (`blocky-meshy`) | A | 0.8 to 1.1 m | 0.7: the walk goes under the floor. 1.2 and 1.3: `penetration_outside_joint`, and the mouth's card stands too far off |
| Tripo H3.1, cute (`cute-v2`, its third try) | B, bone heat | 0.8 to 1.2 m | 0.7: `joint_stretch_p99` and `joint_collapse` at the hips. 1.3, 1.4 and 1.7: the mouth's card is 3.1 to 4.0 mm from the face (3) |

On the Mac: both Tripo bodies at their default heights (0.9 and 1.0 m), through the review sheet and hand-in, and at 1.0 and
1.1 m (blocky), 0.8 and 1.2 m (cute); a library model started from each (`library:<id>@v1`: the cute one as it was, the
blocky one with a cap added); and the Meshy body as a user's own file, with a cap. The rest ran in Blender 5.3.1's own `bpy` module on Linux. The range is narrower than for a figure
built by hand, because the limits are in metres and a body that nobody shaped for them starts nearer to them. Three bodies are thin
evidence: a new try may fail at the default height. In the cute style two of the three tries paid for were refused for their
shape, and neither of the two short-legged characters that path D was tried on passed with it (Rigging, above).

What was learned from changing one:

- **A received body is changed as an import left it**, before its rig: a rigged version is cut or turned to the kit's rest pose.
  The Modeler brings the body of an unrigged import into the work file (the recipe's "bring the body in"), adds pieces, saves the
  parts and imports that file with `--up z --turn 0`. Nothing is fused.
- **A piece on the head can send `face.py` wrong while it says `ok`.** It takes the most common colour for skin, so a brown cap on
  the cute baker made its chin the mouth (the card 57 mm off: `fail`), a cream one left the mouth right but took the brows for the
  eyes (`ok`), and one on the blocky baker lost the eyes (`blink none`). `--again` with the places read off `face-front.png`
  mended the blocky one, and the cap on the Tripo body needed nothing.
- **The cute body has nothing to spare.** With a belt around its hips the kneel's `joint_collapse` was 0.297 of 0.305, and the
  rig was refused.

`fixtures/hand_built.py --body <k> --extra fixtures/hand-built/cap-on-a-body.py` sends the recipe's calls for it, and `--stops`
checks that each one stops at someone else's file.

## Dialogue track

A Blender take's sound is its scene's recorded lines on the previz clock, so the take's audio, its cuts and its mouth
shapes keep one timeline. `dialogue.py --film <film> --id <G>` makes it; `lipsync.py` reads its JSON (Mouth cues, below),
and `take.py` calls it for every take (a later milestone).

- **The plan:** the scene's previz take JSON, `previz/<G>/<G>-previz-take-N.json` (`--take N`, else the newest), or any
  take JSON of that shape (`--from`, such as a beauty run's `previz/<G>/beauty/<G>-beauty-<n>.json`, which keeps the previz `lines`). Its `fps`,
  `frames` and `lines` (`{who, text, t: [t0, t1]}`) are read.
- **The lines:** each previz line is matched to its record in `audio/lines.json` (`tools/voices/record.py`). The
  lines with their own `id` (`id: 'V03'` in the scene script) are matched first, and their `who` must be the
  record's speaker. The rest are matched by the character (its `voices/cast.json` name in capitals is the line's
  `who`) and the same words, as `tools/voices/film.py` folds them (a written `(beat)` left out); a line said twice is
  matched in order, and no record is taken twice. There is no near match. Refused with nothing written: a line with
  no record, two lines naming one id, an id on another speaker's line, a record with no `id` or `file`, and a record
  whose file is missing; the line names the scene, the time, who and the words.
- **Placing:** each line file is placed so that its first word (the record's `speech_start`) lands on the line's `t0`,
  to the sample; the lead room before the word comes before `t0`. Lines that overlap (an interruption) are summed and
  neither is shortened. The track is turned down only when the sum peaks over -1 dBFS, and then as a whole; levels are
  otherwise left to the sound stage. `t1` never cuts a line.
- **Warnings** (in the JSON and on stderr; the track is still written): a line's speech running more than a frame past
  its `t1` (re-time the previz, Flow 5), a line cut at the scene's end (with a 40 ms fade-out), lead room cut at 0 s,
  speech cut at 0 s (with a 10 ms fade-in), and the peak turned down.
- **Written** in the scene's generation folder (`generations/<G>`, else `blocks/<G>`, as the previz kit finds it),
  both again on every run: `blender/<G>-dialogue.wav`, mono 48 kHz 16-bit, exactly `round(frames × 48000 / fps)`
  samples (silence for a scene with no lines), and `blender/<G>-dialogue.json`:

```json
{"about": "The scene's dialogue track (tools/blender/dialogue.py): the recorded lines at the previz times. Read by lipsync.py and take.py.",
 "generation": "S3", "from": "previz/S3/S3-previz-take-2.json", "from_sha1": "<the take JSON's>",
 "fps": 24, "frames": 300, "duration": 12.5,
 "sample_rate": 48000, "samples": 600000, "wav": "S3-dialogue.wav", "gain_db": 0.0, "made": "2026-12-21T10:00:00Z",
 "lines": [{"id": "V03", "character": "C01", "who": "ANNA", "text": "You're late.",
            "spoken": "You're late.", "t": [3.9, 4.6],
            "file": "audio/lines/V03-anna.wav", "sha1": "<the line file's>", "offset": 3.8, "speech": [3.9, 4.58],
            "cut_head": 0.0, "cut_tail": 0.0}],
 "spans": {"C01": [[3.9, 4.58]]},
 "warnings": []}
```

`spoken` is the recording's words (its `text` in `lines.json` without `[directions]` or `(beat)`s): what the line
file says, and what lip-sync (#21) reads; `text` is the previz line's. `offset` is where the line file starts in the
scene, `speech` its first and last word in scene seconds, `cut_head` and `cut_tail` the seconds the scene's start and
end cut off it. A line that was said again in another voice (`tools/voices/voice_box.py`) also has `plain` and `plain_sha1`: the
person's own voice at the same moments, which the mouth cues are made from. `spans` lists each character's speech, sorted. `from` with `from_sha1`, and each `sha1`, tell a take
whether its track is older than the plan or a line re-recorded since; running `dialogue.py` again is always safe.
Both files are written whole, the JSON last, and a write that fails leaves no part file. Exit codes: 0 written, 1 a
line or a file refused (or the write failed), 2 no film, no such scene id, or no take JSON (or one with no frames).

## Mouth cues

`lipsync.py --film <film> --id <G>` reads the scene's `<G>-dialogue.json` (Dialogue track, above) and writes, beside it,
one file for each character who speaks: `blender/<G>-mouth-<CID>.json`. The kit's faces (#22) read it in a beauty render.
A real one, made through the Mac's Rhubarb, is `fixtures/mouth-cues/S1-mouth-C01.json`.

```json
{"about": "...", "generation": "S1", "character": "C01",
 "wav": "S1-dialogue.wav", "wav_sha1": "<the track's>", "fps": 24, "frames": 115, "duration": 4.792,
 "mode": "visemes", "method": "rhubarb",
 "lines": [{"id": "V01", "spoken": "Who left flour all over my counter? Not again.", "sha1": "<the line file's>",
            "speech": [1.0, 3.81], "sound": [1.0, 3.825], "method": "rhubarb"}],
 "cues": [{"start": 0.0, "end": 1.0, "value": "X"}, {"start": 1.0, "end": 1.1, "value": "F"}, ...],
 "warnings": []}
```

- **`cues`** are in scene seconds, sorted, and cover the whole scene with no gap and no overlap: the first starts at 0,
  each starts where the one before it ends, the last ends at `duration` (`frames / fps`), and two in a row never have the
  same `value`. So every moment of the scene has exactly one cue.
- **`value`** is one of Rhubarb's letters, `A B C D E F G H X`, always: a reader maps it through the model's own
  `face.shapes`. `X` is the mouth at rest: outside the lines' `sound`, and in their pauses. `A` is lips pressed together
  inside speech. Loudness (below) only ever gives `X A B D`.
- **`lines[].speech`** is the dialogue track's: the first and last word as `record.py` measured them. **`lines[].sound`** is
  where the line is really heard, and what the cues follow: a reader or a check that wants the mouth shut looks outside
  `sound`, not `speech`. It reaches at most 0.1 s outside `speech` (How they are made, below).
- **Times are not on frames.** A shape lasts 0.04 s or more, which can still be under a frame; a rest (`X`) between two lines
  can be shorter than that. Frame `f` (1 is the first) shows the cue at its middle, so a cue that starts at `t` first shows on frame `round(t x fps) + 1`. The style's `min_hold_frames` is the
  reader's to keep.
- **`mode`** is the face's `lipsync` (`visemes`, `shapes` or `open_close`), `method` how the cues were made (`rhubarb` or
  `loudness`; each line has its own, and the file's is `mixed` when they differ).
- **`wav_sha1`** is the sum of the track the cues belong to: a reader refuses cues whose track has changed since.
- A character with no line in the scene has no file, and an old one is removed.
- **`take.py` always runs `dialogue.py` and then `lipsync.py`,** and never keeps cues because their `wav_sha1` still matches:
  when a line moves to another character the track sounds the same, so the old character's file matches until `lipsync.py`
  has run again.

### How they are made

| The face's `lipsync` | How | Shapes |
|---|---|---|
| `visemes`, and `shapes` with a mouth the loudness never shows (`blocky`'s five) | Rhubarb Lip Sync, told the line's words (`spoken`) | all 9 |
| `open_close`, and `shapes` with no more mouths than `A`, `B`, `D` and `X` show (`blocky` before v4: three) | the line's loudness between 300 and 3000 Hz, where open vowels are strong and m, b, p, s and f weak | `D` loud, `B` softer, `A` nearly shut |

- **The face** is the character's pinned model's (`blender/cast.json`), by how many different mouths its `face.shapes`
  names: 2, 3 to 5, or more. A character with no pinned model, or a model with no face yet, has the film's style's `lipsync`.
  `--method` picks one way for every line.
- **Each line is heard in its own file,** so another character talking over it does not move this mouth. When a
  character's own lines overlap, the later one has the mouth.
- **Rest:** a silence of 0.15 s or more is `X`, whatever Rhubarb says: it keeps the mouth open in a pause. A shorter one is
  the shut part of a p, t or k. Where Rhubarb rests in the middle of sound, the loudness fills in.
- **Where a line's sound starts and ends:** `record.py`'s `speech` follows the same rule as here (`tools/lib/speech.py`,
  since #147). A line recorded before that starts at -38 dBFS, after a soft first h, f or th, and the mouth would open late.
  So the sound that is there when the speech starts is followed back to where it began, and
  the last one on to where it stops, at most 0.1 s, never out of the line's own file or the scene, nor into another line of
  the same character.
- **A breath, a click or the room's noise does not open the mouth:**
  - sound that goes on past that 0.1 s, or into the file's 0.04 s fade, is no first sound: the start stays at `speech`;
  - only sound that touches the speech counts, so a click or a breath with a gap after it is left out;
  - a sound of its own next to a pause or the line's edge that never comes within 14 dB of the line's loud parts is a breath,
    in a pause too, and also when `record.py` took it for the first word (every word has a vowel, and a vowel is louder);
  - silence is 35 dB under the loud parts, or 6 dB over the recording's own background when that is higher.
- **With music or a loud room behind the voice, pauses stop resting the mouth:** from about 25 dB under the voice, the
  background counts as sound, so the mouth keeps moving through a pause. Lines are recorded clean; use the clean one.
- **A recording with no voice in it** (its loud parts under -62 dBFS, or under -50 dBFS and nearly as even as the room) leaves
  the mouth at rest, with a `WARN` that names the file. A voice turned down by 40 dB still works.
- **Shapes shorter than 0.04 s** join the longer shape they touch.
- **Rhubarb** is `RHUBARB_BIN` (the environment, else the app's `.env.local`, read as `setup.sh` reads it), else the
  one `setup.sh` installed, else `rhubarb` on the PATH, else the Mac's job runner (`scripts/blender-runner/submit.py rhubarb`,
  from a sandbox, for a film in the repo folder). With none of them, or when it fails on a line, the loudness is used instead and one `WARN` line says so, also in `warnings`. A run may take 60 s and 15 s
  for each second of the line. When it takes longer, or the job runner stopped it, it is not asked for the lines after it.
  When `RHUBARB_BIN` names no program on this machine, as the Mac's path in a sandbox, a `WARN` line says so and the others are
  tried. Through the job runner, only the last 8 KB of its answer comes back, about 2 minutes of speech: a longer line goes
  by loudness.
- **Other languages:** Rhubarb's word recogniser knows English only. Words with a letter outside the Latin alphabet (Cyrillic,
  Greek, Chinese) are left to its sound-by-sound mode (`-r phonetic`), which does not look at the words, and a `WARN` line says
  so. Spanish, Italian and others in Latin letters cannot be told from English: give `--phonetic`, or they are heard as
  English words. Loudness does not depend on the language.
- **Refused, nothing written:** a line file changed since the track was made (its `sha1`) or missing, a changed previz take,
  a missing track. Run `dialogue.py` again. The same track always gives the same files, byte for byte. Exit codes: 0
  written, 1 refused, 2 no film, no such scene id or no dialogue track.

### How well it is timed

Measured on 2026-12-25 on 102 lines whose every sound has a known time: 90 sentences by three speakers, and 12 lines of two
with a written `(beat)` of 0.2 to 0.8 s. None of them was used to set the levels or the rules. In milliseconds, + is late; a
frame at 24 fps is 42. Measured again the same day with the lines trimmed and measured by the shared rule (#147); Rhubarb's own
numbers are from the first run.

| | Error, median | 9 in 10 within | Within 1 frame | Within 2 frames |
|---|---|---|---|---|
| The mouth opens at the line's start | +15 | 45 | 87 % | 95 % |
| It shuts at the line's end | +10 | 83 | 67 % | 90 % |
| It rests when a pause starts (19) | +20 | 104 | 53 % | 84 % |
| It opens when the pause ends (19) | +20 | 58 | 68 % | 95 % |
| Shift that fits the whole line best, loudness | 0 | 20 | 97 % | 98 % |
| Shift that fits the whole line best, Rhubarb | -20 | 60 | 84 % | 98 % |

| | Loudness | Rhubarb |
|---|---|---|
| Open vowels that show an open mouth (`C`, `D`) | 94 % | 76 % |
| m, b and p that show a shut one (`A`, `X`), give or take a frame | 87 % | 99 % |
| Vowels that show a shut mouth at their middle (wrong) | 4 % | 3 % |

- The ends and the pauses are the same in both ways, as both follow the line's sound.
- All 12 written beats were found. The misses are the speakers' own short breaks: one under about 0.2 s may not rest the mouth.
- Loudness cannot tell sounds apart: it also shuts the mouth on many an s, f, t or k.
- **Rhubarb's sound-by-sound mode** was measured against its word mode on 27 of these lines, in English. The best shift was -10 ms
  in both, 9 in 10 lines within 58 ms (with the words, 24), and m, b and p shut in 81 % (with the words, 100 %). It was not
  measured on another language.
- **A breath put before each of 90 sentences** opened the mouth early in none of them up to 20 dB under the voice, though the
  record's own `speech` began on it in 79 of them at 20 dB. At 16 dB under, it did in 1 of 90, with a gap before the word.
  (A made-up breath: shaped noise, 0.3 s long. On sentences 91 to 150, which chose this rule, 4 of 540 at 16 dB.)
- These are studio recordings in English. The times they are held to come from aligning the words to the sound by machine;
  how far off those are was not measured. Whether it looks right is the eye's to say, on a rendered clip.

To run it again: `.venv/bin/python tools/blender/fixtures/mouth-cues/measure_cues.py` (`--no-rhubarb` for loudness alone, a
few minutes; `--phonetic` for the sound-by-sound mode). It downloads the speech, about 8 MB, into `scratch.nosync/arctic/`; no recording is in the repo. It is
CMU ARCTIC (festvox.org/cmu_arctic), Copyright (c) 2003 Carnegie Mellon University: free to use, copy and change for any
purpose, as long as its copyright notice, conditions and disclaimer are kept with it.

## Takes

`take.py` makes a Blender scene's take and lands it, at 0 credits. From the studio folder:

```bash
.venv/bin/python tools/blender/take.py --film $FILM --id S1 --quote    # how long it will need: before the user is asked
.venv/bin/python tools/blender/take.py --film $FILM --id S1            # the take, after the yes on the previz
.venv/bin/python tools/blender/take.py --film $FILM --id S1 --look     # a 480p clip with sound to look at, no take
```

Start a take in the background, with a time limit well over its quote: a run stopped at its limit is a failed take.
`--phonetic` (with any of them) is `lipsync.py`'s, for lines that are not English; `--method rhubarb|loudness` is its way of making the
cues. The last line of a take that landed is `judge due: S1 take 2`. `--redo-of <N>`: Made again after the judge, below.

- **Before anything is made** a run is refused, in one line and with no take, when the render would be wasted:
  - another run of `take.py` on the scene is still at work;
  - the scene is not on Blender, the cards file or the spend table can't take the take, or a line has no recording;
  - the user's yes on the previz is not on file: the newest card with `"ask": "yes"` and `"at": "previz"` that is about the
    scene has no answer, or its answer is no yes. A card about "S1 to S3" is about S2 too; one about a pick-up
    (`FIX-door-S1`) alone is not about S1. A click in the app counts before the card says it. The scene's first take
    also needs the yes to be newer than the previz take; a take rendered again does not;
  - the scene script, or a file it uses, changed or went after its newest previz take: render the previz again first. A
    take is what its previz shows;
  - a line the previz acts (the kit's `talk()`: its gestures follow the sound) was recorded or changed after that take: the
    same answer.
- **The take** is `generations/<G>/takes/take<N>/<G>-take<N>-480p.mp4`. The name is the one every tool finds a take by; the
  picture is 1080p, so it needs no 1080p pass. H.264 with the scene's sound as AAC, every frame, both as long as the scene:
  a clip that is not all of that never lands. Beside it: the job id, `-sent.json` (what it was rendered with), `cuts.json`
  (the scene's own cuts), and `-run.json` (how far the run got). Its `spend.md` row is `Blender (local)`, `0 cr`.
- **In the app** it shows as rendering from the moment it has its job id, and lands like any take: its card, and for the
  first one its place on the timeline. Exit code 3 says it landed but the timeline did not take it, and why.
- **It is safe to run again.** Every run makes the next take, and none is written over.
  - A run that fails, is refused by the render or is stopped leaves `failed.txt` in its take's folder, with the reason. The
    app then says the take failed. A run that is killed outright is marked by a small second process. When that is gone
    too (a log out), the app sees within a minute or so that the run's process, named in `-run.json`, is no longer there.
  - When the render was whole and only the landing failed or was stopped, the next run lands it and renders nothing. A
    landing that failed twice, or a clip that was refused as not whole, is left, and a new take is made.
  - It lands such a render only while the scene is still the one it shows: the same previz take, script, sound, characters
    and style. Otherwise that take is marked failed (or, with its clip in place already, gets its card and no place on the
    timeline; a card that fails is tried again on the next run) and the run makes a new one.
  - Two runs on one scene at the same time: the second is refused. (The lock is a file lock, which Docker's shared folders
    don't keep: on the Mac it holds, between two runs in a sandbox it doesn't.)
- **An hour is the most** a job on the Mac's runner may take. From a sandbox, a scene whose quote goes over it is refused
  before it renders, and one that is stopped there says so. On the Mac itself, where Alma runs it, there is no limit. The runner
  takes only a script committed in `studio/tools`, so a film's own scene script always needs the Mac itself.

### The render quote

`--quote` writes `blender/<G>/<G>-render-quote.json` (`minutes_low` to `minutes`), which the Go page shows and waits for. It is
measured, not planned:

- **Before the scene's first take,** and after a new previz, it renders a few stills of the scene (`--check`, three a shot) at the take's own size, with the
  style's `samples_final`, and times them. That is under a minute for two shots, and it shows early what a render would refuse.
- **After that** it takes the seconds a frame of the scene's own takes of its newest previz, with the same samples and style
  version, and renders nothing. Another scene's never count: one can take many times as long as another.
- **It is a range,** because nobody knows how busy the Mac will be. On 2026-12-24 the same 1080p frames took 0.76 s each, and
  1.40 s ten minutes earlier. The low end is a little under the quickest frame measured, the high end the slowest, or 1.9 times
  the quickest when that is more. The mouth cues are in it: Rhubarb needs about a second for each second of a line, and up
  to 9 on a busy Mac. Waiting for another render to finish is not.

Measured on the cute baker at 64 samples, with no look yet: 4 s in two shots took 143 s in Blender, then, with a mouth that
moves, 99 s; the quote made between the two said 2 to 5 min.

## The take's own numbers

A flat picture can't show whether a hand is in a body or in front of it. A take keeps the scene file it was rendered from
(`previz/<G>/beauty/<G>-beauty-<n>.blend`), and `take_check.py` measures that, on every frame. It renders nothing and leaves the scene file as it is.
`take.py` runs it after the landing; what it finds never unmakes the take. A take from before it, by hand:

```bash
.venv/bin/python tools/previz/blender_run.py tools/blender/take_check.py -- --film $FILM --id S1 --take 2
```

| Number | Says | Past its limit when |
|---|---|---|
| `hand_depth`, `prop_depth` | how deep a hand or its forearm, or a thing held in a hand, is in a body, one's own or another's; under 0 it is outside, that far off at its nearest | over 0.02 m * |
| `hand_rests` | the same while the hand lies still on that body: on the hips, round somebody, on a thigh | over 0.04 m, on a small body too. Between `hand_depth`'s limit and this one it holds, but the judge may still say really bad: a small hand can be sunk in a belly by then |
| `touch_gap` | how near a hand gets to the skin around the place a movement lays it on (`touches` in the take's json; within 6 cm * of it, 0.3 of the head's width on a small head, so a hand on the ear is on no brow), at its nearest | over 0.02 m * |
| `face_covered` | the share of one's own head that a hand lies over in the picture. A movement that brings a hand to the face (`touches` in the take's json) is left out while it plays, and `not_measured` says so | over 0.01 for 12 frames or more |
| `arm_twist` | how far an arm that hangs is turned about its own length | over 45 degrees for 12 frames or more |
| `arm_out` | how far an upper arm at rest stands out to its side from straight down. At rest: the hand keeps its place, hangs under the elbow and no nearer to the middle than it, and holds nothing | over 33 degrees on a body of blocks, 40 on a round one, for 18 frames or more |
| `foot_slide` | how far either foot of a body that stands glides in one go while it touches the floor; a step, or a turn on the ball of the foot, is none | over 0.05 m * |
| `foot_height` | how far its lowest part is above what is under it, or a foot below it (not the toes of a leg that kneels) | over 0.03 m * for 3 frames or more |
| `jump` | the change of a hand's or a head's speed against the hips' from one frame to the next, cuts left out; and of the whole body's, half its speed taken off | over 0.055 m * |
| `nobody_moves`, `talks_still` | for how many frames no head and no hand moves; and only the speaker's, in their own line, whatever the others do | 24 frames or more (the take's last second aside) |
| `looks` | how far a face is off the lens, off another one's eyes and off all that lies between | over 26 degrees alone, 30 with others |
| `framing` | the chin's and the head's top's place in a close shot, and how much of the head's width the side of the picture cuts off | chin under 65 % of the height, top over 8 %, more than 15 % of its width for 2 frames: a fault only when something is cut |
| `mouth_cues` | for how many frames the mouth isn't the one its cue file asks for | over 2: a fault of the tools, told to the user, since a redo would repeat it |
| `blown`, `edge` | the burnt share of the face's skin and how far the head stands off the background, on the middle frame of each shot (`kit/stills.py`) | as in `look_check.py` |

\* on a body 1.70 m tall; a smaller one has a smaller limit.

- **Only what the picture shows counts.** A hand out of the frame is in nobody's body, and a place nobody can see by the scene file is no fault. Such a place is
  noted (`unseen`), and then the numbers don't stand in the judge's way.
- **How deep** is measured to the body's outside, not to a face between two of its parts (two blocks that meet, a shirt under a coat).
- **Never another scene's:** `take.py` notes the hash of the scene file in `-run.json` (`blend_sha1`), and a file that was changed since is refused.
- **It holds nothing up for long.** On the Mac itself it doesn't wait for the renders, and after 10 minutes `take.py` stops it and says "not measured". From a
  sandbox it is a job of the Mac's runner, which stands in the renders' line like any other, within the same 10 minutes.
- **A resting hand cut by the frame's edge is no fault** on any body: in a close-up and a medium close-up the kit lets the arms hang as they fall. No number asks about it, and the entry `cut-off` says so.
  One that makes a gesture is the picture's to judge, by the same entry.
- **A camera that follows the speech** (#179) cuts closer and zooms inside a shot; the render's record says where (`follow`). The pack then treats each view as a shot of its own, 1a and 1b, and
  says that the cuts, zooms and shakes are meant. The light is measured in each view, the camera that stands is the shot's widest view, whom the camera has left is not called still while nobody sees
  them, and one a view isn't meant for isn't asked about their place in it. Tried on a 14 s take of two with five such cuts: without this the one who was speaking off screen counted as a statue for 29
  frames, with it for 13.
- **The camera's own movement is taken out** of who moves: each point is seen through the shot's camera as it stands at its middle.
- **Beside the take:** `<G>-take<N>-numbers.json`, with each number's worst frame, the stretches past its limit (`apart`: each hand's or arm's own frames in them) and what was not measured, and
  `<G>-take<N>-heads.json`, where each head is on every frame. Both name the clip's sum, so a number never speaks for another clip.
- **Not measured, and said so:** an arm that is out of the picture, never hangs down (`arm_twist`) or never rests (`arm_out`), an own rig (an animal), a path C character in a scene file from before its rig's bones were written into it, a body too
  open to say what is inside it, a mouth whose cues were made again since.
- **A redo for a fault that a number settles** has to bring that number within its limit on the judge's own frames in the 480p look, or no 1080p is rendered (Made again after
  the judge).

Tried on 25 Dec 2026 in the sandbox's Blender, without rendering:

- **The scene file gives the take's picture back.** Two frames of a take from the Mac, rendered again from its file: 2.2 of 255 in the largest cell. The
  same scene at 480p differs by 3.4.
- **Through and in front.** A hand 6 cm in a chest fails, on one's own body and on the other's, and so does a forearm that goes through while the hand comes out at the back; a
  hand 2 cm in front holds. A held rod that goes through the body fails, one that stands before it holds. These and the other planted faults are a scene of
  their own (`fixtures/take_check_scene.py`), which the test builds and measures where there is a Blender.
- **Ordinary poses hold:** standing, hands on the hips (2 to 4 cm in), kneeling, walking and running on five characters, and an embrace of two. But the blocky baker's arms are
  twisted by 76 degrees with the hands on its hips, and look it; and the Mixamo fixture's right hand is 6 cm in its thigh, also as it stands.
- **It agrees with `talk_check.py`,** which uses the same functions: the same numbers as before on the cute baker and on a pair, in under half the time.
- **An arm that looks broken:** the blocky baker's, 52 to 74 degrees while it rests in a medium close-up; 41 at most with the arm's fix, 37 as `stand()` leaves it. Other
  characters: 37 at most. A blocky arm that swings in a walk passes 52 for ten frames, which nobody sees: hence the 12 frames.
- **An arm that stands out:** `stand()` leaves an upper arm 17 to 21 degrees out. Where a close shot would cut a resting hand, the kit swings the arm out of the frame, and that is what this
  number finds: on 14 of the judge's test clips it is 36 to 48 degrees in the five blocky close shots, which look like a scarecrow, and 31 at most in the other blocky ones. A round arm at 36 was fine to the
  user, hence two limits. Both are starting values.
- **Feet:** in ten walks and runs a foot slides 0.03 m at most; a body moved without steps 0.60 m.
- **Running** goes up and down with every step, so a hand's speed is taken against the hips'. There it changes by 0.046 m at most; the two hands that jump, by 0.08 to 0.14.
- **A statue** beside one who moves: 60 frames of its line. The one frozen clip: 34 frames of its line in the first shot, and the second shot, 41 frames, which the
  picture alone had taken for movement because the camera pushes in.
- **What it found by itself:** a hand that jumps beside the face within one frame, in a two-character scene and in the VRM fixture's talk.
- **How long:** on the Mac 37 s for a 15 s scene with two characters in four shots, 8 s for a 4 s take; in the sandbox 5 to 30 s for scenes of 4 to 15 s. The Mac and the
  sandbox gave the same 21 numbers, to the last digit.

## The judge's pictures

A finished take can be looked at by a judge, a sub-agent that goes through the list of known faults (`take-faults.md` and
`take-faults-mine.md` in the studio folder; the app's recipe `recipes/qc-critic.md`, "A Blender take"). It can't play a clip, so
`judge_pack.py` makes pictures for it, in `$FILM/scratch.nosync/judge/<G>-take<N>/`, in a few seconds and at no cost:

```bash
.venv/bin/python tools/blender/judge_pack.py --film $FILM --id S1 --take 2
.venv/bin/python tools/blender/judge_pack.py --film $FILM --id S1 --take 2 --frames 81,82 --crop face:ANNA    # up to 4 more
```

| Picture | What is on it |
|---|---|
| `overview-<k>.jpg` | the whole take, 2 frames a second, 16 to a sheet |
| `full-<frame>.jpg` | each shot's first and last frame at 720 x 1280, the two sides of every cut; the middles too while there are 12 at most |
| `move-<k>.jpg` | 8 frames, two apart: each shot's largest change, a still stretch (its 8 are spread over all of it), the moves the scene's record names, then the next largest changes: one a shot, six for 15 s, and on top three across the longest stretches that are on none, or without the take's own numbers as many as there are tokens for |
| `mouth-<TAG>-<k>.jpg` | every frame of TAG's lines and two before and after, 24 to a sheet, each with its cue's letter and the word |
| `listens-<TAG>-<k>.jpg` | TAG's mouth in every fourth frame in which it has no line |
| `numbers.txt` | no picture: the take's own numbers in words, a line each, for after the pictures |

- **Frames are counted from 1,** as Blender does: frame f is on screen from second (f - 1) / fps. Each is taken by counting the decoded
  frames from the start. The number stands over its tile, never on the picture.
- **The shots are the scene's own,** from the render's record. A cut between two alike shots can't be missed, and a flash is no cut.
- **A mouth's tile follows the head,** frame by frame, when the take's own numbers are there, so a head that moves fast stays in it.
- **Without them it is wide.** The facts measure the heads at each shot's start, middle and end and at the previz panels only, so one
  tile takes in all of those places with room to spare. On the six talking clips of 25 Dec 2026 (two styles, one and two
  characters, with push-ins) every third tile was looked at, 541 of them: the whole mouth was in each.
- **A still stretch** is measured on the scene file (above). Without that it is 12 frames or more in which under 3 % of the picture's cells change; a mouth that moves alone doesn't break it,
  a sway of the body does. For each the list says how far heads and hands move, found by following what lies over the eyes and round
  each hand the facts see, and in which frames nobody's moves by more than 0.5 % of the picture's height. That limit is a starting
  value. On the seven takes it was tried on, the one graded frozen stays under it for 35 frames of its line; in the others the longest such
  part of a shot is 22 frames, at the end of a take.
- **What the picture alone doesn't see:** a statue while the camera moves, because a push-in counts as movement (the list then names those shots, and there the
  picture decides), and somebody who talks like a statue beside one who moves. With the take's own numbers the list names both.
- **A strip shows the worst frame** of each number past its limit (not of `looks`, `framing`, `blown` and `edge`: full frames show those). The list
  only says that a number asks about it, so that the judge looks before it reads.
- **By their frames the list also names** the next largest changes that are on no strip, and frames that differ from both their
  neighbours (a blink of light). In the seven takes there is none of the second kind.
- **Letters only from this take's own cues.** `take.py` notes the sums of the mouth cue files it rendered with (`cues_sha1` in
  `-run.json`). Another run's cues, or a take rendered without any: no letters, and the list says so. With no record of who speaks when, or another one, nobody is shown listening.
- **`pack.json`** holds each tile's frame, second, shot, line, cue and word, the shots, the lines, the picture tokens, and `missing`: a
  transcript (then the words are spread over their lines by their letters), a cue file, the facts, the render's record, or a
  scene built again since this take; `left_out`: what had no room. The tool makes what it can without them.
- It only reads the take's folder. A new pack takes the place of the old one's pictures and leaves anything else in the folder.

**What it costs.** A picture costs a Claude model one token for each square of 28 pixels, width and height rounded up. Measured on
25 Dec 2026:

| Clip, 1080 x 1920 | Picture tokens with the take's own numbers | Without them |
|---|---|---|
| 4 s, 1 shot, one character | 22,854 | 26,286 |
| 6 s, 2 shots, one character in each | 29,156 | 40,700 |
| 15 s, 5 shots, two who never stop talking (worked out, not rendered) | 65,636 | 98,396 |
| 30 s, 10 shots, the same | 93,896 | 93,896 |
| 30 s, 15 shots, the same | 98,836, and ten shots without a movement strip | the same |

- **A take that was measured gets the small pack:** a strip a shot (six for 15 s), one across a still stretch, one at each number past its limit, and three across the longest
  stretches that are on none. No fault with a number can hide between two strips. One without a number can (a torn body, a covered face): on the 26 test clips, 4 to 7 s long, a fault of half
  a second lies on two neighbouring tiles in 91 % of the places it could be; without those three it was 44 %. The frames that blink and the next largest changes are still named.
- **Without the numbers what is to spare goes into movement strips.** On the two long clips a fault of half a second lies on two neighbouring tiles in 85 to 89 % of
  the places it could be (31 to 36 % with six strips), one of a second in 99 %.
- **Two real looks** (a judge on Opus 5.6), before those strips were added: the 4 s clip's 15 pictures added 29,805 tokens where the count says 29,220, and the whole look
  added about 70,000 to the 24,000 the judge starts with. A 14 s clip with two characters (34 pictures at 480p, 43,574 tokens) added
  about 78,000. Beside the pictures that is up to 4 more frames, the brief, the list and the records, and 12,000 to 18,000 tokens of
  thinking and writing. Each look took two to three minutes. With the pack as it was on 25 Dec 2026 (34,000 picture tokens for a 4 s clip) a look comes to
  about 100,000 tokens in all; with the small pack, before its three strips on top (7,500), eight looks took 62,000 to 86,000: most of a look isn't pictures.
- **A look stops at 100,000 picture tokens.** Over that the listening mouths are shown every
  eighth frame, then the movement strips get fewer and smaller, one step at a time. When that is not enough, movement strips are left out, the smallest
  change first, and the list names the shots. The two sides of every cut always stay. A take that is still over is refused.

## The judge's report

The judge writes what it saw to `answers.json`, beside its pictures. The rest is worked out, so a grade never depends on what it
remembers:

```bash
.venv/bin/python tools/blender/judge_report.py --film $FILM --id S1 --take 2    # answers.json → qc/take-S1-r<n>.json
.venv/bin/python tools/blender/judge_report.py --faults                         # the fault list alone: is every entry whole?
```

- **Refused, with every reason at once and nothing written:**
  - a fault of the list with no answer, one that isn't on it, a frame the take doesn't have, a row that is no answer;
  - a small or really bad one that no miss tells; a part that isn't the entry's; a grade the entry says is never given;
  - evidence that is no picture of this pack, or none that shows a frame the answer names;
  - really bad without two neighbouring frames (two in a row, or two tiles side by side on a strip), unless the entry says one is enough or
    it is settled by the transcript;
  - a `next` sentence of more than 160 characters;
  - `not checked` without a reason. `missing`: the pack lacks what the entry needs, or left something out; a mouth can be judged without
    letters and without a transcript. `not in the picture`: only for feet, covering another, sizes, a jump at a cut, the mouths and the words
    when nobody speaks (or no speaker is seen), and faults the user added. And more than a third of the list `missing`, faults the user added counted whatever their reason;
  - `frozen` as `fine` when the pack measured 24 frames or more in which nobody moves, not only in the last second, unless its note says
    "the scene asks for it" (the user's own entry for it isn't held to that);
  - `hand-through-body` or `feet-slide-or-float` as `really bad` when everything the entry speaks of was measured and holds (the user's own entries aren't held to that);
  - `fine` with no note on an entry with a number past its limit: the note says that nothing is seen at its worst frame;
  - a pack made from another clip, or with another fault list than now. The answers are set aside once their report is written
    (`answers-r<n>.json`), so none is handed in twice.
- **The grade is the worst of this take's own answers,** never another take's, and the app's score follows from it: `fine` 9.5, `small things` 9.4 and a tenth less for each more, down to 8.5,
  `really bad` 4.0. The pages show the grade in words.
- **From look to look,** at the same take or along its redos: a fault keeps its id, by the shot when there are two of a kind. One that was open and is answered `fine` now is written as
  fixed in this take; one that is `not checked` now stays in sight (`unchecked`), with no grade. When that one was really bad, the take is `small things` at best and the printed verdict `watch`: a take made again for a fault nobody checked isn't good. A check from before this judge, or a report written by hand, is left as it is.
- **An older take may be looked at again.** The page goes on showing the newest one's grade.
- **Which look it is** (`redo`: 0, 1 or 2) is counted from the takes: a take the judge had made again has
  `<G>-take<N>-redo.json` in its folder, with `"replaces": <the number of the take it was made for>`. A take that failed on the way isn't counted. A take the user asked for has none and starts again at look 1.
  `take.py --redo-of` writes it (below).
- **The report** has the fields of every QC report (`recipes/qc-critic.md`), and `take`, `grade`, `redo`, `faults` (the sum of the two lists),
  `answers` (`{fault, name, grade, frames, note}`), and on each miss `fault`, `part` and `severity`. It is a new file each time.

**The user's own list** is `studio/take-faults-mine.md`. It holds their words, so git ignores it (`studio/.gitignore`). The first tool that reads the fault list makes it from `studio/take-faults-owner.md`, the
empty one that comes with the app, and one that is there is never touched. The empty one stays tracked, and its text is never changed again (a test holds its sum), because of what `git pull` does with a
file that an update takes out of git, tried on 26 Dec 2026:

| On that machine the file is | An update that removes or moves it | An update that leaves it as it is |
|---|---|---|
| as it came | is deleted | stays |
| filled in, not committed | the update is refused; with `--autostash` the words land in the file it was moved to, which is tracked | stays, and the update goes through |
| filled in and committed | the same: gone from its place, the words in the tracked file | stays |

So nothing that somebody wrote is lost or moved by an update: their entries are copied into the user's own list the first time it is made, and `judge_report.py --faults` says that the tracked one still has them.

## Made again after the judge

`judge_redo.py` says what comes next for a judged take, and does the paperwork of making one again. It reads files and starts nothing:

```bash
.venv/bin/python tools/blender/judge_redo.py next --film $FILM                    # a line a scene (--id S1 for one, --json)
.venv/bin/python tools/blender/judge_redo.py start --film $FILM --id S1 --change "she waves on 'me'"
.venv/bin/python tools/blender/judge_redo.py changed --film $FILM --id S1         # right after the scene script was changed for it
.venv/bin/python tools/blender/take.py --film $FILM --id S1 --redo-of 1           # after a new previz
.venv/bin/python tools/blender/take.py --film $FILM --id S1 --user-asked          # a new take the user asked for: the count starts again
.venv/bin/python tools/blender/judge_redo.py hold --film $FILM --id S1 --words "leave it like this"
```

| `next` says | When |
|---|---|
| `judge` | the newest take has no report about its own clip (a deleted take's number is given again) |
| `propose` | it is really bad and the judge's own redos are off (below), which is how it comes: a new take is the user's, `take.py --user-asked` |
| `second look` | they are on, and no number confirms the fault: another judge looks at other frames first (`judge_pack.py --pack b`, `judge_report.py --pack b`) |
| `redo` | they are on, two agree, and a free change can mend it. One part at a time, in this order: set, placing, framing, movement, talking, look; faults of one part go together |
| `ask` | two redos were made, or one was and its folder is gone; two changes missed the fault; a fault of the model, or one whose entry says that something is asked first (it may cost, or hold for the whole film); a redo failed twice; the judge left no report twice (`tries` in `pack.json`); the fault a redo was made for could not be checked; or the scene's records or its report can't be read (the other scenes are still told) |
| `nothing` | fine, small things, a render is running, a judge is at it (its pictures are younger than 15 minutes), or the user's own work comes first |

- **The switch.** `judge_redo.py switch --film $FILM` says whether the judge makes redos by itself, and what is missing. Two things, read from the files each time; there is no setting that skips one:
  1. the film's `brief.md` has the user's standing word, exactly so, with the film's own folder name, their words and the date:
     `- Judge redos: on · my-film · "yes, let it" · 2026-12-26`. A line in a comment or a code block is none, a copied film's is another film's, and any other line that speaks of judge redos
     (`off`, `on hold`, `on?`) means off;
  2. the judge has earned it on real takes (`judge_word.py`, `trust()`): of the last 10 takes the user said something about, in all films beside this one, 9 agreed and none was a false alarm, nor
     any of the last 5 the judge called really bad. Two false alarms among the last 10 switch it off again, and the 10 are counted anew.
     Two missed faults among them don't, but `next` and `switch` say that the user is to be asked whether to go on. While a word file or a line of the list can't be read, or the list lacks a word that a
     file has, it is off, and says which.

  Off, `start` and `take.py --redo-of` refuse. These numbers are a choice, not a measurement. Five really bad ones without a false alarm still allow a judge that is wrong in up to 45 % of such calls (at 95 % certainty). That is why a redo
  also needs two that agree, stops after two, costs nothing, and never takes the old take away.
- **Two have to agree** on the same fault, by its id: the judge, and either a number that settles the entry (`Settled by: number`) and is past its limit on the judge's frames or six on either side **for the one the
  judge named** (`who` in its answer, asked for when more than one is in the picture), or a second look at the same moment: in the same shot, the two looks' frames overlapping or 12 apart at most, and the
  same one named. `mouth_cues` speaks for no entry, so it confirms nothing. Faults that nobody confirmed are left out of the redo.
- **The second look** is another judge's, who isn't told of the first. Pack b lies apart from the first (`scratch.nosync/look/<G>-take<N>/`, not `…/judge/…`), its brief says to open nothing in `qc/`, and it has other frames of the same moments: the overview half a step on, the full frames a third
  into each shot instead of the middle, a strip through what the first look named, on the frames between, named like any other strip, and the other strips a frame on. The sides of a cut and every frame of a spoken line are the same, since
  there are no others. Its report holds both looks (`look: 2`, `first`): really bad is what both call so, and what one alone calls so is small and says so.
- **The user's word stops it.** When they called a really bad fault of this take, or of one it was made from, fine or small (`judge_word.py`), it is not made again; `take.py --redo-of` asks once more after its look.
- **The user's work comes first.** A really bad take is not made again when, since it was rendered, the scene script, the cast, the style, a
  background picture or `film.json` changed, or a line was recorded again; when the user decided on it on the New takes page; when its clip in the
  cut was trimmed, split, mirrored or moved, or was put in and is there no more (undone or deleted; a later redo of it in its place is a swap), or a step of the user's in the cut names the
  scene; when its clip was deleted; when a newer take has landed; or after `hold`. The takes it was made again from count too. `take.py --redo-of`
  asks all of this once more before it renders, and again after its 480p look. What only Alma can see: that the user has written about the scene since, or asked for a
  take that waits.
- **Two in a row.** They are counted from `<G>-take<N>-redo.json` in the takes' folders (`replaces`, `number`; also in `-run.json`), so nobody has
  to remember, and a clip or a folder deleted for room loses nothing. A third is refused by `take.py --redo-of` itself. A plain `take.py` on a take the
  judge found really bad is not refused: it says so, at the start and at the end, goes on with take N's `--method`, and is counted as the next one. A take the user asks for is made with
  `--user-asked`, always: it is never refused for the judge's count, and only it starts the count again. The refusals say so too.
- **`start`** keeps the script take N was rendered from, `<G>-take<N>-scene.py` beside it, and writes `blender/<G>/<G>-redo.json`. The same change
  as last time is refused. Stopped half way, `next` goes on from there.
- **`changed`** writes down the scene script as it is once the redo's change is in it. An edit after that is the user's, and stops the redo; so does a
  script that was changed and never written down.
- **Take N's `--phonetic` and `--method` go on** in the redo, so that a second one doesn't undo what the first mended; another `--method` takes its place.
- **Something has to change.** `--redo-of` is refused in this order, each time with nothing landed:
  1. the previz has other shots, times or words: the scene keeps its place in the cut;
  2. nothing went in that take N didn't have (script, characters, style, background, mouth cues, kit): before any render;
  3. a 480p look shows take N again on the fault's own frames: before the 1080p render. The look is then `blender/<G>/<G>-look-missed.mp4`, and
     `start` with other words says what is tried instead. After the second such look the user decides.
- **How much is a change?** Both clips are made 160 px high and compared in cells of 10 px; the largest mean change of a cell, on the frames the
  judge named and six on either side in the same shot, has to be 10 of 255 or more. Measured on the Mac on 25 Dec 2026, on one 4 s scene
  with the cute baker and with the blocky one, plain background:

  | Against the 1080p take | Largest cell, any frame |
  |---|---|
  | the same scene again at 1080p | 0.0, the same picture (an older pair of takes) |
  | its 480p look | 3.4 (cute), 3.3 (blocky) |
  | its 480p look, thick black lines on white, the head filling the frame (26 Dec) | 6.5 with an even line, 8.3 with one drawn by hand |
  | the same scene, that line drawn otherwise | 23.5 |
  | a 480p look in which only the mouth follows other cues | 47.5; 27 or more in any half second of the line |

  Measured in the sandbox's Blender, not on the Mac, with a very detailed, sharp background and the camera pushing in: the 480p look against the
  1080p take 3.8. And painted on real frames, only the mouth shut: 32 to 57 in a two-shot with small faces, 63 in a close shot. Not measured: a very
  small character in a wide shot, where a change of the mouth alone may stay under 10.
  A change that only moves the camera passes, whatever the fault was: the judge's next look has to catch that.
- **When a number settles the fault** and was past its limit in take N (The take's own numbers, above), it is measured on the look's scene file too. Still past it on the judge's
  frames and six on either side, or worse elsewhere than in take N by more than a tenth: refused, and counted like a look that shows nothing new. A number that is past
  its limit elsewhere, as it was in take N, holds nothing up.
- A redo costs nothing but time, and neither tool can start a paid job (a test holds that). It is never put on the timeline, not even where the
  scene's boards stand: the user does that. It never writes over a take.
