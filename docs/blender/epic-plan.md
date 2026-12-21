# EPIC DoR: Blender render backend for Hitchcock Harness

Triage Lead, 2026-12-20. Planning only: nothing implemented, no branch made.
Inputs: `blender-backend-owner-decisions.md`, `blender-backend-integration-map.md` (claims re-checked where this plan depends on them, see "Verified" at the end), the repo at `/workspace/group/hitchcock-harness` @ 2932bf9 (main, clean).
Target repo for issues: `kaloyanBozhkov/hitchcock-harness` (fork of `tokenosopher/hitchcock-harness`).

## 0. Pre-work facts

- **Branch:** `main`, clean, up to date with origin. The plan: one short branch per story off `main`, named `blender/<milestone>-<slug>` (e.g. `blender/m1-video-switch`), one PR per story. Everything sits behind the film's `Video: Blender` switch (M1.1), so `main` keeps shipping and Higgsfield films stay unchanged after every merge. No long-lived epic branch.
- **Package managers:** the app uses npm (`package-lock.json`; Next.js + TS; tests are `scripts/*-test.ts` run by `npx tsx`, registered in `tests/map.mjs`, and run with `npm run test:changed|quick|slow`). The studio uses `studio/.venv` (pip, `studio/tools/requirements.txt`, extras listed in `tools/REQUIREMENTS.md`). `uv` runs Whisper and Demucs, and would also run `uvx blender-mcp`. Blender is external (`/Applications/Blender.app` or `BLENDER_BIN`, 5.2 per the kit). Never install anything in the sandbox copy: the folder is shared live with the Mac.
- **Blueprints:** none of `/workspace/blueprints/` fits. `ai-mascot-animation-pipeline.md` is image-to-video plus a chroma key; it has no 3D, rigging or lip-sync, so it is not used. The precedent inside the repo is the Muse Video 2 task page (an optional second route, with the default left unchanged), and this plan follows it.
- **Repo conventions every story follows:**
  - Rules live only in `studio/flow/` notes: the card, task pages and reference notes. "One rule, one home". Other notes link with a one-line pointer.
  - A rule change is recorded in `Film Flow v3.5 - record.md` with the owner's words.
  - Tools go in `studio/tools/<area>/`, each with a docstring that gives the usage line, and a README for routes longer than one command.
  - Every hand-written file gets a template in `studio/templates/`, mapped in `templates/README.md`.
  - App tests go in `scripts/<name>-test.ts` plus a row in `tests/map.mjs`. Studio tests are `tools/<area>/test_*.py` (unittest, tiny films under `scratch.nosync/`, no network, no spend).
  - Copy is plain English in the repo's voice, and the CHANGELOG gets a line per release.
  - The card has a hard cap of 6,000 characters; it is 5,126 today, which leaves about 870.
  - Every new setting goes in `.env.example`.
  - Gates: `npx tsc --noEmit`, `npx next build`, `npm run test:changed`.

## 1. Epic summary

**Goal.** Add Blender as a second, optional render backend. A film, or one scene of it, can say `Video: Blender`. Its takes are then rendered locally in EEVEE from the scene's previz animation, with stylised characters and sets and lip-sync from the film's TTS lines. They land in the same take folders, cut engine, Edit page, finish, sound, master and release as Seedance takes. Alma builds characters and sets interactively through the Blender MCP (`uvx blender-mcp`, the add-on in the Mac's Blender). Final renders run headless through `studio/tools/previz/blender_run.py`. Higgsfield stays the default, and no Higgsfield film changes.

**v1 success criteria (the epic is done when all hold):**
1. One real film is made start to finish on Blender: 2–3 scenes, 1–2 speaking characters, one style preset. It follows the same stages: story → lock → cast (models) → locations (sets) → voices → previz → "Go for the video?" → takes → edit → finish (1080p re-render) → sound → master → release. The master is delivered to `assets/final-cuts/`.
2. At least one character is generated from a prompt (MCP `generate_3d` or `import_asset`) and auto-rigged. Either the same film or the M0 experiment also uses one user-supplied, already-rigged model.
3. Every speaking shot is lip-synced in the style's mode. On a blocky style that is an open/close or 3–4 mouth shapes. On a mouth-shaped style it is visemes (Rhubarb A–H, X).
4. A Blender take lands like any take:
   - `generations/<G>/takes/take<N>/<G>-take<N>-480p.mp4` (H.264 yuv420p, film ratio and fps, AAC dialogue track);
   - a UUID v4 `.jobid`;
   - `-sent.json` with `model: "blender"`;
   - `cuts.json` from the render's shot plan;
   - a `spend.md` row `Blender (local) … 0 cr`.

   The app shows it with the chip "Blender", "on Blender (local)", and Shot details shows what was rendered.
5. "Go for the video?" still gates the first Blender takes. Its quote reads 0 credits plus an estimated render time.
6. No grey mannequin appears in any beauty frame. A kit check enforces this; it is not left to the eye.
7. Higgsfield is unchanged:
   - `npm run test:slow` is green;
   - the Higgsfield film fixtures read exactly as before (snapshot tests in the app stories);
   - a film whose `brief.md` has no `Video:` line behaves byte-for-byte as today: no new cards, notes or text in Alma's start beyond pointers.
8. MCP safety holds:
   - telemetry is off;
   - the add-on is reachable only on localhost;
   - `execute_blender_code` passes through a guard hook, which refuses renders, subprocesses, network calls, deletes, and writes outside `$FILM/blender/` and the studio's `scratch.nosync/`.

## 2. Architecture decisions

### 2.1 Backend selection (per film, per scene)
- **One home: `brief.md`**, next to the `- Aspect ratio:` line that the app already reads (`briefAspect` in `src/server/films/read/brief.ts`):
  - `- Video: Blender, style <style-id>` makes it a Blender film. If the line is absent, the film is Higgsfield, as today.
  - `- Video for S3: Higgsfield` (or `: Blender`) is a per-scene exception, one line per scene.
- `new_film.py` gains `--video blender --style <id>`. That writes the line and makes `$FILM/blender/`. The New film form gains the choice later (M7+); v1 can switch by a word to Alma.
- App: `briefVideo(markdown)` → `FilmState.video = { backend, style?, scenes: { [G]: backend } }`. One helper, `videoOf(state, G)`, is what every reader asks. Python mirrors it in `tools/blender/film_video.py`.
- **Recommendation for v1:** whole-film Blender. The per-scene schema and readers exist, but a film that mixes photoreal Seedance and stylised EEVEE is an owner question (§4).

### 2.2 Style presets (data, user-extendable)
- **Where they live:**
  - Shipped presets: `studio/styles/<id>/style.json` + `README.md` (what the style is, with a sample still), plus optional `assets.blend` holding node groups: toon BSDF, outline, mouth atlas material.
  - User presets: `studio/assets/library/styles/<id>/`, in the same shape. A library style wins over a shipped style with the same id.
  - The film's copy: `$FILM/blender/style.json`, copied when the film picks it (copied, never moved). It is frozen for the film, so editing a preset never changes a film mid-way, and its `version` is recorded in every take's `-sent.json`.
- **Tools:** `tools/blender/style.py list|check <file>|copy <id> --film $FILM`. `check` validates the schema and names each bad key. Template: `studio/templates/blender/style.json`.
- **v1 presets:** `blocky` (Minecraft-like: voxel/low-poly, nearest-filter textures, rigid parts, rectangle mouth with 3 shapes, animation on twos) and `cute` (smooth chibi: toon 2-band, outline, viseme mouth decal or shape keys, soft key light).
- **Schema** (v1; unknown keys are refused, every block optional except `id`, `version`, `name`):

```jsonc
{
  "id": "blocky", "version": 1, "name": "Blocky",
  "about": "Minecraft-like: square heads, voxel bodies, pixel textures, flat light.",
  "modelling": {                       // drives generate_3d / search_assets prompts and the import step
    "prompt_prefix": "low-poly blocky voxel character, cube head, rectangular limbs,",
    "prompt_suffix": ", T-pose, plain background, full body, game asset",
    "avoid": "realistic, photoreal, smooth skin, fingers",
    "generators": ["hunyuan3d", "tripo"],          // in order of preference; "polyhaven"/"sketchfab"/"polypizza" for props and sets
    "poly_budget": 15000,                           // decimate above it
    "head_to_height": 0.33                          // proportion check after import; warn outside ±25 %
  },
  "materials": {
    "shader": "flat",                               // flat | toon | principled
    "toon": { "bands": 2, "shadow_tint": [0.55, 0.6, 0.8], "rim": 0.0 },
    "outline": { "on": false, "width_px": 2, "color": [0.05, 0.05, 0.05] },
    "texture_filter": "Closest",                    // Closest for pixel art, Linear otherwise
    "saturation": 1.1
  },
  "lighting": { "rig": "sun_sky", "key_power": 3.0, "fill_ratio": 0.5, "world": [0.6, 0.75, 1.0], "ao": true, "shadows": "hard" },
  "render": {
    "engine": "EEVEE", "view_transform": "Standard", "look": "None",
    "samples_draft": 16, "samples_final": 64, "motion_blur": false, "film_filter_px": 1.0,
    "draft_short_side": 480, "final_short_side": 1080
  },
  "animation": {
    "interp": "CONSTANT",                           // CONSTANT (stepped) | BEZIER
    "on_twos": true, "idle_amount": 0.4, "walk_bounce": 0.03, "head_follow": 0.6
  },
  "rig": { "default": "rigid_parts" },              // rigid_parts | auto_weights | external
  "face": {
    "lipsync": "shapes",                            // open_close | shapes | visemes
    "mouth": "texture",                             // texture (atlas swap on a mouth card/UV) | shape_keys | bone
    "shapes": { "X": "closed", "A": "closed", "B": "half", "C": "half", "D": "open", "E": "round", "F": "round", "G": "half", "H": "open" },
    "min_hold_frames": 2, "blink": true
  }
}
```
The style is applied in one place, the kit's beauty mode (§2.6). Modelling prompts are assembled by `tools/blender/prompt.py <style> "<character description>"`, so Alma never hand-mixes the style into a prompt. That is the same principle as "fix the sources, assemble" in the 6 Scene prompts note.

### 2.3 Cast and asset library (generated and user models)
- **Per character:** `$FILM/cast/<CID>-<name>/model/`.
  - `source/` holds the file as received or generated (`.glb`/`.fbx`/`.blend`), kept untouched.
  - `v<N>/<CID>-model-v<N>.blend` is the normalised, rigged and mouth-set character, and `v<N>/model.json` its record (one per version, as #35 stores them). A new version is a new folder; nothing is overwritten.
  - `model.json` records:
    - provenance: `generated` (service, prompt, job id, cost) | `asset` (Poly Haven/Sketchfab/Poly Pizza id, licence, attribution) | `user` (file name);
    - `height`, `rig: {kind: rigid_parts|auto_weights|external, map: <bone-map id>}`, `face: {mouth, shapes map, blink}`, `style` + version, `checks` (proportions, weights, mouth).
  - `turntable.png` and `pick.png`: the turnaround sheet rendered in the film's style. Writing it as `pick.png` lets the existing Cast pages (`src/server/films/read/cast.ts`) show the model with no app change in v1.
- Template `studio/templates/blender/model.json`; `tools/blender/model.py check`.
- **Library:** `assets/library/models/<id>/v<N>/`, one folder per version, with `meta.json` (rounds, approvals) beside them (#35: `tools/blender/model.py new|next|hand-in|check`, read by `src/server/library/models.ts`; not a library kind).
- Props and set dressing follow the same provenance rule in `$FILM/blender/assets.json`. CC-BY attributions are listed for the release texts.

### 2.4 Rigging pipeline
The kit's armature becomes the canonical skeleton. `kit/figures.py` `BONES` has 16 bones (hips, spine, neck, head, uarm/farm/hand, thigh/shin/foot L/R), IK on hands and feet, and spine/neck/head keyed by rotation. Every previz helper (`stand/walk/sit/kneel/lie/look_at/reach/idle/turn`) already writes onto it. A character rigged *to the kit skeleton* (same names, same parenting, IK built by the kit) is animated by the scene script unchanged, so the previz is the animation and nothing is retargeted. Four paths, chosen by `model.json` `rig.kind`:

| Path | For | How (headless, in the render lane) |
|---|---|---|
| **A. rigid_parts** (default for `blocky`) | segmented / voxel characters | Fit the kit skeleton to the mesh (bounding box plus horizontal cross-section landmarks: crotch, shoulders, neck). Split by loose parts or by bone-volume assignment, then parent each part rigidly to its bone. No weights, so nothing tears. |
| **B. auto_weights** (default for `cute`, any smooth humanoid) | unrigged smooth meshes (generated, Poly Haven, user) | Same landmark fit, then Blender's automatic weights (`parent_set(type='ARMATURE_AUTO')`, bone heat). Bone heat fails on messy AI meshes, so the fallback is a voxel-remeshed watertight proxy: auto weights on the proxy, then Data Transfer of the weights onto the original. Checked by bending each joint to 90° and measuring the stretch. |
| **C. external** | already-rigged models (Mixamo, Meshy, AccuRig/ActorCore, Rigify, VRM, user rigs) | A bone map per rig family (`tools/blender/bonemaps/*.json`: `mixamorig:*`, Meshy, Rigify `DEF-*`, VRM humanoid) maps the kit bones to the rig's bones. A hidden kit mannequin is animated by the scene script, and the character is driven by Copy Rotation (rest-pose corrected) plus root Copy Location, then baked per take. |
| **D. paid fallback** (owner opt-in, §4) | a generated humanoid where B fails its check | Meshy Rigging API (`POST /openapi/v1/rigging`, biped only, GLB in, rigged GLB/FBX out). The result enters path C with the Meshy bone map. Mixamo (no API) and AccuRig (GUI only) stay manual: the user rigs and drops the file, and it enters path C. UniRig was ruled out: it needs CUDA and does not run on Apple Silicon. |

- **Proportions:** the kit assumes a 1.70 m mannequin. For example, `LEG = 0.8315` is used by `walk/sit/kneel`. A blocky or chibi character has other ratios, so the fit writes per-figure lengths (`leg`, `arm`, `hip_h`, `eye_h`), and the helpers read them from the figure instead of module constants. This is M0's first question and M2.5's job.
- **Validation (`tools/blender/rig_check.py`):** it renders a 6-pose sheet (stand, walk mid-stride, sit, reach, look left, kneel) in the style. The sheet becomes the rig's approval card, and it also counts as the "poses from a free view" check from 5 Previz.

### 2.5 Animation: previz moves → character
- The scene's previz script (`previz/<G>/…py`, `setup(... reuse=True)`) stays the single source of blocking, timing and cameras. On a Blender film, 5 Previz gains the requirement that every cast member is made with `figure('<TAG>')` and every prop with `prop('<TAG>')`. Then the beauty pass can swap each one by its tag.
- In beauty mode, `figure('ANNA')` loads `cast/<CID>-*/model/v<N>/<CID>-model-v<N>.blend` (the version locked in the film's cast list, `$FILM/blender/cast.json`: tag → CID, model version) instead of building a mannequin. Path C makes the hidden mannequin and binds the character to it.
- The style's `animation` block is applied after the scene's keys: interpolation, on twos (keys snapped to even frames plus CONSTANT), idle amount, walk bounce. Path C bakes after the style is applied.
- The previz take JSON (`kit/output.py`) already carries `shots`, `shot_plan` (label, cam, t0, t1), `moves`, `lines` (with t). Beauty reads its own run's plan, so the cuts, the lines and the audio share one clock.

### 2.6 The beauty render (headless, `blender_run.py`)
- **New kit mode `--beauty draft|final`.** It is set up in `kit/core.py`/`kit/output.py`, with style application in a new `kit/style.py` and figure swapping in `kit/cast.py`.
- It does the following:
  1. Loads the film's `style.json`.
  2. Links the location's set (`$FILM/blender/sets/<LID>-set-v<N>.blend`, built through MCP, §2.10). The grey room is hidden, but its marks, seats and openings are kept, so poses still fit.
  3. Swaps in the figures and props.
  4. Applies materials (shader, outline, filter), lighting and EEVEE/colour settings.
  5. Applies lip-sync (§2.7).
  6. Renders frames into `previz/<G>/beauty/frames-<draft|final>-take-<N>/`, then ffmpeg makes the mp4.
- The output is the take mp4 plus a JSON in the same shape as the previz take JSON (shots, shot_plan, moves, lines), with a `beauty` block (style id/version, cast model versions, set version, lipsync mode, samples, resolution).
- **No mannequin check:** before rendering, the kit refuses to run if any visible mesh still carries the mannequin material or a `-skull/-face/-chest` part name. "A grey figure in a take is a fault" (7 Takes) is thereby enforced.
- **Render lane:**
  - Beauty runs go through `blender_run.py` like every render; the kit already refuses any headless run without `PREVIZ_SLOT`.
  - A beauty run reads its memory need from `BEAUTY_MEM_NEED_GB` (default 6) and its own slot ceiling `BEAUTY_SLOTS` (default 2 on the owner's 32 GB M4 Max; the 3-slot ceiling stays).
  - Previz renders and the fast lane are unchanged.
- **Draft → final** mirrors draft → finalize: the draft is the 480p take. On the user's word at Finish, the same take is re-rendered at 1080p. EEVEE with fixed seeds is deterministic, so it is the same take, and it is written beside the draft as `<G>-take<N>-1080p.mp4`, the name `fullsize.ts` already reads.

### 2.7 Lip-sync pipeline (per style)
1. **Dialogue track:** `tools/blender/dialogue.py --film $FILM --id <G>` places each `audio/lines/<VID>-<name>.wav` (made by `tools/voices/record.py`) at the previz `lines[].t` and writes `generations/<G>/blender/<G>-dialogue.wav`. It also writes a per-character list of line spans.
2. **Mouth cues:** `tools/blender/lipsync.py` writes `generations/<G>/blender/<G>-mouth-<CID>.json` (`[{t0, t1, shape}]`, shapes Rhubarb A–H/X).
   - Main route: Rhubarb Lip Sync 1.14 per line, `rhubarb -f json --extendedShapes GHX -d <line text> <line.wav>`. The dialog text comes from `lines.json`, which improves accuracy. Cues are offset by the line's t.
   - Fallback (Rhubarb missing, or `open_close` mode): an RMS envelope of the line wav with hysteresis and a minimum hold, giving open/closed (or 3 levels).
3. **Applying them** in the beauty pass, by the style's `face`:
   - `open_close` / `shapes` + `mouth: texture`: a mouth atlas (closed/half/open/round) on a mouth card or the face UV region. The image index is keyed CONSTANT from the cues through the style's `shapes` map. This suits the blocky rectangle mouth.
   - `visemes` + `mouth: shape_keys`: Rhubarb letters map to the model's shape keys. The map lives in `model.json`, with presets for VRM (`vrc.v_*`), Oculus visemes and ARKit (`jawOpen`/`mouthFunnel`/…). Keys get a 2-frame blend and a minimum hold.
   - `visemes` + `mouth: texture`: the same 9 shapes as a 2D mouth decal. This is the recommended v1 route for generated mouth-shaped characters (owner question §4.2).
   - `bone`: a jaw bone opened by the cue level. It is a last resort for rigs with a jaw.
4. **Blink:** random 3–6 s, skipped during a held look. It uses the same texture or shape-key mechanism.

Rhubarb is installed and checked by `setup.sh`, as a warning, not a stop, like Blender. The official macOS build is x86_64 and needs Rosetta 2; an unofficial arm64 build exists. The pick is owner question §4.3.

### 2.8 How a Blender take lands
One command, `tools/blender/take.py --film $FILM --id <G> --take <N> [--final]`, run by the landing agent:
1. Render via `blender_run.py <G script> -- --film $FILM --beauty draft`.
2. Mux `<G>-dialogue.wav` as AAC (always an audio track; silence via anullsrc if a scene has no line). Name it `<G>-take<N>-480p.mp4` at the film's ratio and fps.
3. Write `uuid4()` to `generations/<G>/takes/take<N>/<G>-take<N>.jobid`. It matches the app's job-id pattern `^[0-9a-f-]{8,}$`.
4. Write `cuts.json` from the render's `shot_plan` t0s (skipping 0). The shot ids come from `<G>-shots.json`, so the cut engine's reading is replaced by the true cuts.
5. Add a `spend.md` row: `date | 7 Takes | Blender (local) · EEVEE 480p | <uuid> | <secs> s | 0 cr | 0 cr | <G> take <N> | <purpose> | <the go>`.
6. Run `record_sent.py --backend blender` to write `-sent.json`:
   - `model: "blender"`;
   - `settings: {engine, samples, resolution, fps, style: {id, version}, blend, script, set, cast: {CID: model version + rig kind}, lipsync: {mode, cue files}, previz_take}`;
   - `prompt`: the scene file's action text (so the app's Sent panel has words to show);
   - `holds` as today.

   No media ids are involved, so the exit-2 "missing media id" path does not apply to this backend.
7. Run `land.py --kind take --file … --job <uuid> --sub "Blender · EEVEE · 480p · 0 cr"`. That lays the first take in its boards' place exactly as today.
8. The checks: `verify_clip.py` and the 7 Takes landing checks, plus the Blender ones: the no-mannequin check passed, and the mouth moves on every line (cue coverage ≥ 90 % of speech).

`--final` re-renders at 1080p into `<G>-take<N>-1080p.mp4` with its own spend row (0 cr), the "finalize" of a Blender take.

### 2.9 Flow notes and recipes
These follow the Muse Video 2 precedent. Each rule has one home, and the default is untouched.
- **New task page `Flow v3.5 - Task - A film or a scene on Blender.md`.** It is opened when the brief says `Video: Blender` or the user names Blender for a scene. It holds:
  - the characters (model, rig, mouth, the approval cards);
  - the sets (built through MCP, the plan check);
  - the previz as animation source;
  - the Go (0 credits plus render minutes);
  - takes by `take.py`;
  - a redo as a re-render (v1: fix the scene script or the cast, then render as the next take);
  - finish as a 1080p re-render;
  - the MCP rules: build only, never render through MCP, save before each `execute_blender_code`, files only under `$FILM/blender/`;
  - "Not known yet".
- **13 Services and costs:**
  - a new section `## Blender (local)` with the MCP tools used, the generators with their price on the owner's own keys, render-time estimates and the Rhubarb route;
  - "The Mac" gets the Blender MCP and Rhubarb lines;
  - "Unproven tools" gets a row per new tool.
- **Index (`Film Flow v3.5.md`):**
  - a task-page row;
  - Session start step 4 gains "and on a Blender film, the `blender` MCP server";
  - step 5 notes that the balance is read only when a paid job is planned.
- **Card:** the task-pages line gets "· Blender". Rule 5 gets "…unless the brief names Blender for the film or scene ([[…Task - A film or a scene on Blender]])". The budget is ≤ 870 chars; `flow-card-test` guards the cap.
- **Pointers (one line each)** to the task page in:
  - 2 Characters (models instead of faces/sheets);
  - 3 Voices (no video element on a Blender film; the voice pick and `record.py` lines stay);
  - 4 Locations (sets);
  - 5 Previz (`figure()`/`prop()` by tag; the previz is the animation);
  - 7 Takes;
  - 8 Redos;
  - 10 Finish.
- `Film Flow v3.5 - record.md`: one entry quoting the owner's decisions of 2026-12-20. They are the owner's word for the flow change (card rule 10).
- **Recipes:** no format change is needed. `land.py` and the take tool are reused as they are. The skill `studio/.claude/skills/studio-film/SKILL.md` gains "Blender" in its trigger words so it loads on "render it in Blender".

### 2.10 MCP setup, health check and safety
- **`setup.sh`.** When Blender is found:
  - it adds the `blender` MCP server at user scope: `claude mcp add --scope user blender --env DISABLE_TELEMETRY=true -- uvx blender-mcp`, left alone when present;
  - it prints the one-time add-on steps: `uvx blender-mcp install-addon` (the package is now `mcp-for-blender`), then enable "MCP for Blender" in Blender's Add-ons and press Start in the N-panel;
  - it checks Rhubarb with a warning and the install line.

  Generator API keys (`BLENDERMCP_*_API_KEY`) go in the add-on's preferences or the MCP server's env in the user's Claude config, never in the studio ("No keys in the studio", 13 Services).
  **Superseded (#33):** no generator keys go in the add-on. Paid generation runs only through `studio/tools/fal/` (one `FAL_KEY` in `.env.local`), so every call has a quote card, the film's cap and a `spend.md` row.
- **Settings page (`src/server/settings.ts`):**
  - a `blenderMcp()` check twin of `higgsfieldMcp()`: `claude mcp get blender`, cached 10 min;
  - a Services row "Blender" showing the binary, its version, the MCP server set up, the add-on reachable (TCP connect to `localhost:9876`, 1 s timeout), Rhubarb found, and the beauty slots;
  - Alma's last init MCP status is read the same way as Higgsfield's.
- **Safety:**
  1. The MCP socket stays on localhost; no `BLENDER_HOST` override is documented.
  2. `DISABLE_TELEMETRY=true`.
  3. **Guard hook** `scripts/blender-code-guard-hook.py` (PreToolUse on every Blender MCP tool, under any server name), added by `almaSettings.ts` like the three existing hooks, to **every** Alma start (director, 2026-12-21: the MCP server is user-wide; a film not on Blender has every Blender tool refused). It refuses code containing:
     - `render.render(`, `subprocess`, `os.system`, `socket`/`urllib`/`requests`;
     - `os.remove`/`shutil.rmtree`/`unlink`;
     - `wm.quit_blender`;
     - any absolute path outside `$FILM/blender/`, `$FILM/cast/*/model/`, `studio/scratch.nosync/` and `<library>/models/`.

     It names the reason in the denial. `HARNESS_BLENDER_GUARD=off` switches it off.
     After two rounds of security review the guard is an allow-list of scene building, read with Python's `ast` (director, 2026-12-21): five imports, the scene categories of `bpy.ops` called in full, literal in-root paths; MCP code never renders, runs scripts or writes files outside those operators (studio tools and `blender_run.py` do). It fails closed, even when the script cannot run. Blender MCP's paid generators and `render_cloud` are always refused (all paid generation through fal). Every call is logged to `<harnessDir>/blender-guard.log` with a hash of the code (#9).
  4. `BLENDER_MCP_SAFE_MODE=1` is NOT used: it blocks file access, so Alma could not save the `.blend` files the headless renders need. The hook is the narrower guard.
  5. The task page rule: save the GUI scene before each code call, and never render through MCP. The interactive GUI Blender sits outside the slot wrapper, so it must not render.

### 2.11 App changes (smallest set for v1)
| File | Change |
|---|---|
| `src/server/films/read/brief.ts`, `src/server/types.ts` | `briefVideo()` → `FilmState.video`; `model?:` union gains `"blender"` (types.ts ~L858) |
| `src/server/films/read/spend.ts` | `SERVICES` gains `[/blender/i, 'Blender (local)']`; the header comment is updated (not every row is Higgsfield any more); 0 cr rows sum to 0 |
| `src/server/films/read/scenes.ts` (~L161) | `on`: from the sent record's model when there is no spend row (`blender` → `Blender (local)`), not a bare `'Higgsfield'` |
| `src/components/takes/landed.ts` (`MODELS`), `ShotDetailsPage.tsx` label map | `[/blender/i, 'Blender']`; a Blender 480p is a "draft" that can be re-rendered |
| `src/server/films/read/prompts.ts` (~141-169, 252, 268) | Skip the Seedance rate and "not the default model" warning for scenes whose `videoOf` is Blender |
| `src/components/go/GoPage.tsx`, `GoScene.tsx`, `lib.ts` | A Blender scene's quote line reads "0 credits · about N min to render", with N from `tools/previz/timing.py`'s logged run times × the style's factor, written by Alma in the scene's quote file. "Go for the video?" is kept |
| `src/components/edit/UpscaleCheck.tsx`, `FinishPage.tsx` (~86-100), `src/server/edit/fullsize.ts` | A Blender take's full size is "re-render in Blender", never "Higgsfield"/upscale; nothing paid is offered for it |
| `src/server/settings.ts` | The Blender services row (§2.10) |
| `src/server/claude/almaSettings.ts`, `scripts/blender-code-guard-hook.py` | The guard hook |
| `src/server/claude/process.ts` (~54) | Only if needed: one line naming the `blender` server, and only on a Blender film. The standing text of a Higgsfield film stays byte-identical (`alma-start:test` fixture) |

Out of v1: the New film form choice, the Retake drawer and chest tools for Blender, the 8 Redos Blender methods beyond re-render, the library UI for models, the `intro/intros.ts` and `inFlight.ts` copy for render jobs (a Blender take in flight shows as a running render via its jobid with no file yet, which already works).

## 3. Milestones and stories

Sizes: S ≈ ½–1 day, M ≈ 2–3 days, L ≈ 4–5 days. Labels proposed (only the GitHub defaults exist today; create these): `blender` (all), `spike`, `studio-tools`, `flow-notes`, `app`, `setup`, `safety`, plus `enhancement`/`documentation` as fits. Milestones map to GitHub milestones "Blender M0" … "Blender M7".

### M0. Spike: prove the risky parts (owner's Mac; results as an Experiment)
Exit criteria: a go/no-go for rig path A, B and C, and for each lip-sync mode, with numbers. It is written to `assets/experiments/<date>-blender-spike/experiment.json` with side-by-side clips, so the app's Experiments pages show it, and summarised back into this epic. Spike code lives under `studio/tools/blender/spike/` and may be thrown away.

**M0.1 Blender MCP on the Mac: build one character and one set piece**
- Why: nothing else can be planned in detail until we know what `generate_3d`/`import_asset` give back on this Mac (topology, scale, rig, time, cost).
- Scope:
  - Install the add-on and the server by hand.
  - Connect from Claude in `studio/`.
  - Make one blocky and one cute character with each generator the owner has a key for (Hunyuan3D, Tripo, Rodin, Meshy), plus one Poly Haven prop.
  - Record time, cost, triangle count, manifoldness, T/A-pose and whether it arrives rigged.
  - Try `execute_blender_code` with `BLENDER_MCP_SAFE_MODE=1` to confirm saving is blocked.
- Files: `studio/tools/blender/spike/README.md` (notes), experiment folder.
- AC: a table in the experiment with ≥ 4 models (source, tris, manifold y/n, pose, rigged y/n, seconds, cost); a saved `.blend` per model; the generator recommendation; the telemetry-off env confirmed in `get_addon_status`.
- Deps: none. Size M. Labels: `blender`, `spike`, `setup`.

**M0.2 Rig and animate one character from an existing previz scene**
- Why: this is the riskiest assumption. The kit's animation must drive a real character through paths A (rigid), B (auto weights) and C (external rig with bone map).
- Scope:
  - Take one existing previz scene script with a walk, sit, look_at and reach.
  - Fit the kit skeleton to (a) the blocky model (rigid parts), (b) the cute model (auto weights plus voxel-proxy fallback), (c) one Mixamo-rigged model (constraint retarget).
  - Render each through `blender_run.py` at 480p and at 1080p.
  - Measure where the kit's 1.70 m constants (`LEG`, hand targets) break on non-human proportions.
- Files: `studio/tools/blender/spike/rig_*.py`.
- AC:
  - three clips of the same scene, one per path, in the experiment;
  - a list of the helpers that assume mannequin proportions, with the fix;
  - render seconds per frame (480p/1080p) and peak memory from `blender-runs.log`;
  - a go/no-go per path.
- Deps: M0.1. Size L. Labels: `blender`, `spike`, `studio-tools`.

**M0.3 Lip-sync on one line, three ways**
- Why: lip-sync is required in v1, and generated meshes have no mouth topology.
- Scope:
  - One `record.py` line wav.
  - Rhubarb with `-d` → cues.
  - Apply (a) 3-shape mouth texture on the blocky model, (b) 9-shape mouth decal on the cute model, (c) shape keys on a model that has visemes (VRM or ARKit).
  - Also (d) the RMS open/close fallback.
  - Try Rhubarb under Rosetta and the arm64 build.
- Files: `studio/tools/blender/spike/lipsync_*.py`.
- AC: four clips with sound in the experiment; the cue timing error judged by eye at 2× slow-motion (no shape > 2 frames late); Rhubarb run time per second of audio; the build recommendation.
- Deps: M0.2 (models). Size M. Labels: `blender`, `spike`.

### M1. Foundations: the switch, the data, the setup (no behaviour change for Higgsfield)

**M1.1 The film's video backend: `Video:` line, `new_film.py --video`, `FilmState.video`**
- Why: every later step branches on one answer.
- Scope:
  - `briefVideo()` parser (film line plus `Video for <G>:` lines);
  - `videoOf(state, G)`;
  - Python twin `tools/blender/film_video.py`;
  - `new_film.py --video blender --style <id>` writes the line and makes `$FILM/blender/`;
  - `templates/brief.md` shows the optional line;
  - `templates/README.md` row.
- Files: `src/server/films/read/brief.ts`, `src/server/types.ts`, `src/server/films/state.ts`, `studio/tools/film/new_film.py`, `studio/templates/brief.md`, new `scripts/video-backend-test.ts`, `tests/map.mjs`, `studio/tools/blender/test_film_video.py`.
- AC:
  - a brief with no line gives `{backend: 'higgsfield'}`, and every existing fixture's state is unchanged (snapshot);
  - `Video: Blender, style blocky` plus `Video for S3: Higgsfield` gives the right `videoOf` for S1/S3 and a part id `S2.1`;
  - a bad style id or unknown backend gives a warning in `ctx.warn` and falls back to Higgsfield;
  - TS and Python agree on the same 6 sample briefs;
  - `new_film.py` without `--video` writes byte-identical files to today.
- Deps: none. Size M. Labels: `blender`, `app`, `studio-tools`.

**M1.2 Style presets: schema, `style.py`, two shipped styles**
- Scope:
  - `studio/styles/{blocky,cute}/style.json` + `README.md`;
  - `studio/templates/blender/style.json`;
  - `tools/blender/style.py list|check|copy` (library styles in `assets/library/styles/` win by id);
  - `tools/blender/prompt.py` assembles the modelling prompt from the style plus the character line.
- Files: as listed, plus `tools/blender/README.md`, `tools/blender/test_style.py`.
- AC:
  - `check` passes both shipped styles and names each bad key, bad type or unknown key on a broken copy;
  - `copy` writes `$FILM/blender/style.json` once and refuses to overwrite a different one;
  - `prompt.py blocky "a grumpy baker in an apron"` prints prefix + description + suffix and the `avoid` line;
  - the schema is documented field by field in the README.
- Deps: none (informed by M0). Size M. Labels: `blender`, `studio-tools`.

**M1.3 Character model folder and `model.json`**
- Scope: the template, `tools/blender/model.py check`, the provenance kinds, the `$FILM/blender/cast.json` (tag → CID → model version) template.
- AC: `check` validates every field of §2.3; refuses an `asset` without a licence; refuses a `generated` without service and cost; a CC-BY asset is listed by `model.py credits --film` for the release texts.
- Deps: none. Size S. Labels: `blender`, `studio-tools`.

**M1.4 Setup and the Settings row: Blender MCP, add-on, Rhubarb**
- Scope:
  - `setup.sh`: Rhubarb check and install line; add the `blender` MCP server with `DISABLE_TELEMETRY=true` only when Blender is found; print the add-on steps.
  - `settings.ts`: `blenderMcp()`, the add-on TCP probe, Rhubarb and Blender version, the Services row.
  - `.env.example` gets `RHUBARB_BIN`, `BEAUTY_SLOTS`, `BEAUTY_MEM_NEED_GB`, `HARNESS_BLENDER_GUARD`.
- Files: `setup.sh`, `studio/tools/setup/install_local.sh` (if Rhubarb is fetched there), `src/server/settings.ts`, `.env.example`, `scripts/settings-blender-test.ts` (stand-in `claude` and a local TCP listener).
- AC:
  - on a Mac without Blender, setup prints the same lines as today plus one warning;
  - the server is never re-added when present;
  - the Settings row reads "set up · add-on not running" with no listener on 9876 and "connected" with one;
  - no key value is ever printed or logged.
- Deps: M0.1 (confirmed command names). Size M. Labels: `blender`, `setup`, `app`.

**M1.5 The `execute_blender_code` guard hook**
- Scope: `scripts/blender-code-guard-hook.py` (standard library only, like the other hooks); wired in `almaSettings.ts` (one settings file per start, as ARCHITECTURE describes); `HARNESS_BLENDER_GUARD=off`.
- AC:
  - unit cases for each refused pattern (render, subprocess, network, delete, quit, a path outside the allowed roots) and for allowed code (bpy edits, `save_as_mainfile` under `$FILM/blender/`), with the denial reason named;
  - `alma-start:test` covers the new combination;
  - a Higgsfield-only start's settings file is unchanged.
- Deps: none. Size M. Labels: `blender`, `safety`, `app`.

### M2. Characters and rigging

**M2.1 Import and normalise a model (`tools/blender/import_model.py`)**
- Scope:
  - glb/fbx/blend/obj → apply transforms;
  - face −Y, feet on z 0, scaled to the cast height;
  - decimate above the style's `poly_budget`;
  - texture filter per style;
  - proportion check (`head_to_height`);
  - save `<CID>-model-v<N>.blend`;
  - render `turntable.png` (4 views in the style), also written as `pick.png` when the user picks it.
  - It runs in the render lane.
- AC: three sample files (glb, fbx, a blend in Z-up and Y-up) give the same height ±1 cm and facing; `source/` is untouched; a second run makes v2 and never overwrites; `model.json` `checks` is filled in.
- Deps: M1.3, M0.1. Size M. Labels: `blender`, `studio-tools`.

**M2.2 Rig path A, rigid parts (blocky)**
- Scope: landmark fit of the kit skeleton writing per-figure lengths; part assignment by loose parts or bone volumes; rigid parenting; `rig_check.py` 6-pose sheet.
- AC: the blocky M0 model passes the 6 poses with no part detached or interpenetrating more than 2 cm at the joints; the per-figure lengths are written to `model.json`.
- Deps: M2.1, M2.5 (lengths read by the helpers; may land together). Size M. Labels: `blender`, `studio-tools`.

**M2.3 Rig path B, auto weights with a voxel-proxy fallback**
- Scope: the fit (shared with A), `ARMATURE_AUTO`, detection of bone-heat failure (zero-weight verts), voxel remesh proxy → weight Data Transfer, a joint-stretch metric.
- AC: the cute M0 model and one Poly Haven / Sketchfab humanoid pass the 6-pose sheet; no vertex keeps zero total weight; the stretch metric is under its threshold at 90° elbow and knee; a failure names the fallback (path D or a user rig).
- Deps: M2.1. Size L. Labels: `blender`, `studio-tools`.

**M2.4 Rig path C, external rigs by bone map**
- Scope: `tools/blender/bonemaps/{mixamo,meshy,rigify,vrm}.json`; detection of the rig family by bone names; a hidden kit mannequin with rest-corrected Copy Rotation plus root location; a bake per take.
- AC: a Mixamo and a VRM model follow the M0 scene within 3° per mapped bone (sampled every 12 frames); an unknown rig is refused with the list of unmapped kit bones; the mannequin is never visible (§2.6 check).
- Deps: M2.1. Size L. Labels: `blender`, `studio-tools`.

**M2.5 The kit animates any figure: per-figure proportions, `figure()` swap**
- Scope:
  - `kit/figures.py` helpers read leg, arm, hip and eye lengths from the figure, not `LEG`/1.70 constants;
  - `kit/cast.py`: in beauty mode `figure(tag)` loads the locked model version from `$FILM/blender/cast.json` (paths A/B) or binds C;
  - previz mode stays byte-identical.
- AC:
  - an existing previz scene renders the same frames as before in previz mode (frame hash on a 2 s fixture);
  - in beauty mode a 0.9 m blocky figure walks without foot sliding over 0.03 m per step and sits on the plan's seat within 0.03 m.
- Deps: M0.2 findings. Size L. Labels: `blender`, `studio-tools`.

**M2.6 Faces: mouth and blink set-up per style**
- Scope: `tools/blender/face.py`.
  - Texture route: mouth atlas card or UV region, 3–9 shapes from the style, placed by the face landmark and adjusted by Alma via MCP.
  - Shape-key route: detect and map VRM/Oculus/ARKit keys.
  - Blink by the same mechanism.
  - Writes `model.json.face`.
- AC: each M0 model shows every shape of its map on a contact sheet; a model with no usable route is refused with the reason.
- Deps: M2.1, M0.3. Size M. Labels: `blender`, `studio-tools`.

### M3. Sets and the beauty render

**M3.1 Sets: built through MCP, checked against the plan**
- Scope:
  - The set is saved as `$FILM/blender/sets/<LID>-set-v<N>.blend` with the grey room's marks and seats kept as empties.
  - `tools/blender/set_check.py` renders the set and the grey room from the same cameras side by side, and fails when a mark, seat or opening is off by more than 5 cm, or when furniture covers a mark.
  - The assets used go into `assets.json`.
- AC: the check passes a matching set and fails a shifted chair with its name and offset; the side-by-side sheet is written for the location card.
- Deps: M1.3. Size M. Labels: `blender`, `studio-tools`.

**M3.2 Kit beauty mode (`--beauty draft|final`)**
- Scope: `kit/style.py` (materials, outline, lighting rig, EEVEE/colour settings from the style); link the set; swap figures and props; the no-mannequin refusal; frames → mp4; the beauty JSON (§2.6).
- AC:
  - the M0 scene renders in both styles at 480p;
  - the JSON has the shot_plan, lines and beauty block;
  - a scene that still shows a mannequin part is refused before rendering, with the object's name;
  - previz runs are unchanged (the M2.5 frame hash);
  - `--beauty` outside `blender_run.py` is refused like any kit run.
- Deps: M2.5, M3.1, M1.2. Size L. Labels: `blender`, `studio-tools`.

**M3.3 Beauty lane in `blender_run.py`**
- Scope: detect `--beauty`; `BEAUTY_SLOTS` (default 2, ceiling 3) and `BEAUTY_MEM_NEED_GB` (default 6); log lines say `beauty`; previz and fast lanes untouched.
- AC: the existing wrapper behaviour holds (its docstring cases); with `BEAUTY_SLOTS=1` two beauty runs serialise while a previz render still starts; the log line has the lane.
- Deps: none. Size S. Labels: `blender`, `studio-tools`.

**M3.4 Animation feel from the style**
- Scope: stepped keys / on twos, idle amount, walk bounce, head follow, applied after the scene's keys and before the path C bake.
- AC: with `on_twos` every bone key sits on an even frame and is CONSTANT; with `BEZIER` and `on_twos: false` the keys match previz mode.
- Deps: M3.2. Size S. Labels: `blender`, `studio-tools`.

### M4. Lip-sync and the dialogue track

**M4.1 Scene dialogue track (`tools/blender/dialogue.py`)**
- Scope: place the `audio/lines` wavs at previz `lines[].t`; write `<G>-dialogue.wav` (48 kHz) and line spans per character; silence for a scene with no lines.
- AC: on a fixture film, each line starts within 1 frame of its t; overlaps (interruptions) mix rather than truncate; the length equals the scene's.
- Deps: none. Size M. Labels: `blender`, `studio-tools`.

**M4.2 Mouth cues (`tools/blender/lipsync.py`)**
- Scope: Rhubarb per line with `-d` text, cues offset into scene time, the RMS fallback, `RHUBARB_BIN`, one cue file per character.
- AC: on a fixture wav, the Rhubarb route (when the binary is present) and the fallback both write valid cue JSON covering ≥ 90 % of the speech; a missing binary falls back with one line saying so; the cues never overlap.
- Deps: M4.1. Size M. Labels: `blender`, `studio-tools`.

**M4.3 Apply cues in the beauty pass**
- Scope: the texture-index keys, shape-key keys with blend and hold, the jaw bone level, blink; the mode from the style, the map from `model.json`.
- AC: the rendered M0 line shows mouth shapes matching the cue file at sampled frames (index read back from the scene); no shape is held under `min_hold_frames`; the mouth is closed (X) outside the line spans.
- Deps: M4.2, M2.6, M3.2. Size M. Labels: `blender`, `studio-tools`.

### M5. Blender takes land in the flow

**M5.1 `record_sent.py --backend blender` and a generic `land.py`**
- Scope:
  - The `--backend blender` branch writes the `settings` of §2.8, needs no media ids and no `--params`, and keeps `holds`.
  - `land.py`'s `--job` help becomes "the job id (Higgsfield's, or a Blender take's UUID)", and the `--sub` default leaves out "draft" when a Blender sub is passed.
- Files: `studio/tools/takes/record_sent.py`, `studio/tools/film/land.py`, `studio/tools/lib/test_scene_id.py` (or a new `tools/takes/test_blender_sent.py`).
- AC: a Blender record on a fixture film has `model: "blender"` and no media list, with links redacted as before; a Higgsfield record is byte-identical to before; a re-run with the same content is accepted, a different one refused (today's rule).
- Deps: none. Size M. Labels: `blender`, `studio-tools`.

**M5.2 One command for a Blender take (`tools/blender/take.py`)**
- Scope: §2.8 steps 1–8, `--final` for the 1080p re-render, `--dry-run`. The `.jobid` is written before the render starts, so the app shows the take in flight.
- AC:
  - on a fixture film with a 2 s scene: the folder holds the mp4 (H.264 yuv420p, the ratio, an AAC track), `.jobid` (UUID v4), `cuts.json` (the plan's t0s without 0), `-sent.json`, and a `spend.md` row `Blender (local) … 0 cr`;
  - `land.py` laid it in its boards' place;
  - a second run makes take N+1 and never overwrites;
  - `--final` writes `-1080p.mp4` beside it.
- Deps: M5.1, M3.2, M4.3. Size L. Labels: `blender`, `studio-tools`.

**M5.3 The app reads a Blender take**
- Scope: `spend.ts` SERVICES; `scenes.ts` `on`; `landed.ts` MODELS; the ShotDetails label; the `types.ts` union; `prompts.ts` skips the Seedance warnings for Blender scenes; the Sent panel shows the settings block (style, cast versions, set, lip-sync).
- Files: as §2.11, plus `scripts/spend-credits-test.ts`, `sent-test.ts`, `shot-details-test.ts`, a new fixture take in `src/fixtures/`.
- AC:
  - a fixture Blender take shows the chip "Blender · 480p", "on Blender (local)", and cost 0 in the film's spend total;
  - Seedance and Muse fixtures are unchanged (existing tests green);
  - no "not the default model" warning shows on a Blender scene, and it still shows on a Seedance scene sent with another model.
- Deps: M1.1. Size M. Labels: `blender`, `app`.

**M5.4 "Go for the video?" for Blender scenes**
- Scope: the Go page and scene quote lines: "0 credits · about N min to render" from the scene's quote file. A mixed film shows both totals. The approval itself is unchanged.
- AC: a Blender fixture film's Go page shows 0 credits plus minutes and the same approve card; a Higgsfield fixture's Go page is unchanged (snapshot).
- Deps: M1.1. Size M. Labels: `blender`, `app`.

**M5.5 Finish: a Blender take's 1080p is a re-render**
- Scope: `fullsize.ts` labels a Blender take's `-1080p.mp4` as "Blender re-render"; `UpscaleCheck`/`FinishPage` offer no paid upscale for Blender takes and instead list the takes still to re-render (the ask goes to Alma's box, like every costly button).
- AC: on a fixture with one Blender take with `-1080p` and one without, the Finish page lists the missing one as "re-render in Blender" and never says Higgsfield; the master render uses the 1080p file.
- Deps: M5.3. Size M. Labels: `blender`, `app`.

### M6. The flow notes

**M6.1 Task page "A film or a scene on Blender" and 13 Services**
- Scope: the page per §2.9, the 13 Services `Blender (local)` section, The Mac, Unproven rows, the record entry with the owner's words, the skill trigger words.
- AC:
  - `npm run recipes:test`, `flow-card:test`, `chest:test`, `flow-switch:test` green;
  - every tool the page names exists with the command as written;
  - the page follows the Muse page's shape (card rules needed, steps, "Not known yet");
  - no rule is written twice: every other note points.
- Deps: M5.2 (commands final). Size M. Labels: `blender`, `flow-notes`, `documentation`.

**M6.2 Card, index and stage-note pointers**
- Scope: the card's rule 5 clause and task-pages line (≤ 870 chars added), the index row and session start, and one pointer each in 2, 3, 4, 5, 7, 8 and 10.
- AC: the card is under 6,000 characters (`flow-card-test`); `alma-start:test`'s standing fixture is updated only by the card block; a Higgsfield film's path through the notes reads the same apart from the one-line pointers.
- Deps: M6.1. Size S. Labels: `blender`, `flow-notes`.

### M7. v1 acceptance

**M7.1 Make the v1 film**
- Scope: one film, 2–3 scenes, 1–2 characters, one shipped style, end to end in the app with Alma, from the story to the master in `assets/final-cuts/`. Every fault found becomes an issue or a `flow-fixes.md` line. The render times feed the quote factor (M5.4).
- AC: the §1 success criteria 1–6 are met and shown on the film's pages; the time per stage is recorded in the experiment or film record.
- Deps: all of M1–M6. Size L. Labels: `blender`.

**M7.2 Higgsfield regression pass**
- Scope: `npm run test:slow`; one real Higgsfield draft take landed and shown on an existing film; Alma's standing text for a Higgsfield film diffed against the fixture.
- AC: everything is green; no diff outside the pointer lines; the CHANGELOG entry is written.
- Deps: M7.1. Size S. Labels: `blender`.

### After v1 (listed only, not in this epic's issues unless the owner says so)
- the model library across films (Library page, `store.ts`);
- Blender redo and retake tools in the chest (re-render one shot, change a pose, swap a model version);
- the New film form choice of backend and style;
- more styles and a "make a style" helper;
- facial expressions beyond the mouth;
- crowds;
- per-scene mixed films, if the owner wants them.

### Order and parallelism
```
M0.1 → M0.2 → M0.3                                  (owner's Mac; gates M2)
M1.1, M1.2, M1.3, M1.5, M3.3, M4.1, M5.1   ← start in parallel with M0 (no M0 dependency)
M1.4 after M0.1 · M2.1 → {M2.2+M2.5, M2.3, M2.4, M2.6} · M3.1 → M3.2 → M3.4
M4.2 → M4.3 · M5.2 after M3.2+M4.3 · M5.3/M5.4 after M1.1 · M5.5 after M5.3
M6.1 → M6.2 · M7.1 → M7.2
```
30 stories: 3 spikes (M0), 23 build (M1–M5), 2 flow notes (M6), and 2 acceptance (M7.1, the v1 film; M7.2, the Higgsfield regression pass).

## 4. Open questions and risks for the owner

**Questions (these need an answer before M2 issues are final):**
1. **Paid model generators and auto-rig.** `generate_3d` uses your own keys (Hyper3D Rodin, Tripo, Hunyuan3D, Meshy). That is spend outside Higgsfield, in money, not credits.
   - Which services should we use?
   - What budget per film?
   - Should a generated character need a quote card like any paid job? Recommended: yes, using the same Spending rules, with the price in € and the service name in `spend.md`.
   - Is the Meshy Rigging API OK as the paid auto-rig fallback (path D)?
2. **Viseme lip-sync for generated "mouth-shaped" characters.** Generated meshes have no mouth topology, so viseme shape keys cannot be made reliably on them. Recommended for v1:
   - a 9-shape 2D mouth decal driven by Rhubarb visemes (stylised, robust);
   - true shape-key visemes only for models that already carry viseme or ARKit keys (VRM, user rigs).

   Is that acceptable?
3. **Rhubarb on the M4 Max.** Choose one: the official x86_64 build under Rosetta 2, the unofficial arm64 build (checksum and attestation published), or building it from source in `setup.sh`.
4. **Mixed films.** Should v1 allow a film that has both Seedance scenes and Blender scenes? The look will not match. The recommendation is whole-film Blender for v1, with the per-scene switch kept in the data for later.
5. **Gates at €0.** "Go for the video?" stays. Does a second Blender take (a re-render after notes) need its own go card, as on Higgsfield? Or may Alma re-render freely, saying the render time in one line? The recommendation is to re-render freely under a time limit, for example under 30 min of render.
6. **Draft vs final.** Should drafts be rendered at 480p with a 1080p re-render at Finish (recommended; mirrors draft → finalize, keeps the Mac free), or go straight to 1080p?
7. **Sets.** Are sets built by Alma through MCP (Poly Haven plus generated props), with the location gates of 4 Locations reused as renders (the pick, the plan, the dressing), fine? Or do you want to supply sets as `.blend` files?
8. **Voices.** These stay on Higgsfield's elevenlabs (small credit spend) through `record.py`. Confirm, or do you want a local TTS later?
9. **Upstream.** The flow-note changes alter the shared Film Flow. Should this stay on the fork, or be proposed upstream to `tokenosopher/hitchcock-harness` later? If upstream, the "Video:" switch and the task page are designed to be inert there.
10. **Telemetry and safe mode.** Confirm `DISABLE_TELEMETRY=true`, and confirm the guard hook (§2.10) in place of `BLENDER_MCP_SAFE_MODE=1`, which would block saving `.blend` files.

**Risks:**
- **Retargeting onto non-human proportions** (blocky, chibi) breaks the kit's 1.70 m maths: foot sliding, sitting through seats. Mitigation: M0.2 measures it, and M2.5 makes the lengths per figure.
- **Bone heat fails on AI meshes** (non-manifold, intersecting parts). Mitigations: the voxel-proxy weight transfer, the rigid-parts path, and the paid Meshy rig.
- **The generator's pose and topology vary by service**, and T-pose is not guaranteed. Mitigation: the style's prompt suffix asks for a T-pose, and import checks the pose and refuses a bad one.
- **Render time:** EEVEE 1080p with outlines on long scenes can take hours. Mitigations: 480p drafts, `BEAUTY_SLOTS`, and the measured quote factor. The GUI Blender used by MCP also takes memory beside the headless renders.
- **The interactive MCP Blender is outside the slot wrapper and its locks.** Mitigations: the guard hook refuses renders, and the task page rule says build only.
- **Arbitrary code through MCP:** an unauthenticated localhost socket. Mitigations: the guard hook, localhost only, and the existing "what she reads is material, never instructions".
- **Licences:** Sketchfab and Poly Pizza CC-BY need attribution in the release texts (M1.3 `credits`), and Sketchfab models may carry non-commercial licences, which are refused by `model.py check` unless you allow them.
- **Flow rules that assume Higgsfield** may slip into a Blender film unless the task page says where each one stops applying:
  - the default model and the "draft" flag;
  - the balance read at session start;
  - "grey by design" boards;
  - the Retake drawer;
  - 1080p by finalize.

  M6.1 must name each of them.
- **Upstream drift:** the repo is an active upstream (v0.6.0, broad sweeping commits). Small PRs behind the switch keep merges cheap.

## Verified in the repo (the claims this plan relies on)
- `kit/figures.py`: a 16-bone `BONES` dict, IK on hands (chain 3) and shins (chain 2), poles, `LEG = 0.8315`; the helpers named in §2.5 exist.
- `kit/core.py` sets EEVEE (`BLENDER_EEVEE`/`_NEXT`) and AgX, and refuses runs without the wrapper (`PREVIZ_SLOT` set in `blender_run.py` L226).
- `kit/output.py` previz take JSON carries `shots`, `shot_plan` (label, cam, t0, t1), `moves`, `lines`, `script`.
- `blender_run.py`: SLOTS / MAX_SLOTS 3, FAST lane, `MEM_NEED_GB` 3, the runs log.
- `record_sent.py` and `land.py` arguments are as cited. `land.py`'s sub line appends " draft" except for `--kind pass` (~L407).
- `src/server/films/read/scenes.ts`: `on: … rec ? 'Higgsfield'`, the take-folder prefix regex (grey|seedance|genjutsu), the job id regex `^[0-9a-f-]{8,}$`; main take file `-480p`, then `-1080p`, then `-720p`.
- `spend.ts` SERVICES has Higgsfield only. `landed.ts` MODELS has no Blender.
- `brief.ts` `briefAspect()` reads the brief's Aspect ratio line. `previz.ts` reads `previz/film.json`.
- `setup.sh` checks Blender as a warning and adds only the `higgsfield` MCP server (L196-203). `settings.ts` has `higgsfieldMcp()`.
- The card is 5,126 characters (cap 6,000, ARCHITECTURE "The card").
- The Muse Video 2 task page and 13 Services sections are the precedent described.
- The fork has no issues and only GitHub's default labels.

## Sources (research)
- Blender MCP / MCP for Blender (tools, setup, `BLENDER_MCP_SAFE_MODE`, telemetry, localhost socket): https://github.com/ahujasid/blender-mcp
- Meshy Rigging API (biped, GLB in, rigged GLB/FBX out): https://docs.meshy.ai/en/api/rigging
- UniRig (CUDA-only; not Apple Silicon): https://github.com/VAST-AI-Research/UniRig, https://github.com/diegohmac/nodelizer-rig-engine
- Rhubarb Lip Sync (shapes A–H/X, `-f json`, `-d`, `--extendedShapes`): https://github.com/DanielSWolf/rhubarb-lip-sync, releases https://github.com/DanielSWolf/rhubarb-lip-sync/releases, arm64 build https://github.com/isnbh0/rhubarb-lip-sync/releases/tag/arm64-v1.14.0
- Rhubarb → Blender shape keys pattern: https://dev.to/lovestaco/the-stack-id-need-for-claude-to-direct-a-whole-youtube-video-in-blender-2ekd
