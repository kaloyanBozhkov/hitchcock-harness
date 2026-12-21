# tools/blender

The Blender route of a film: which films render in Blender, and the look they render in. Standard library only; run
from the studio folder with `.venv/bin/python`.

- `film_video.py`: a film's video route from its brief's `- Video:` lines, as the app reads it (`src/lib/video.ts`).
  `film_video.py <film-folder | brief-file> [--scene <G>] [--json]` prints `blender, style blocky` or `higgsfield`.
  Tested by `test_film_video.py` and the app's `scripts/video-backend-test.ts`.
- `style.py`: the styles (below). `style.py list [--json]`, `style.py check <id | path>`,
  `style.py copy [<id>] --film <film> [--replace]`. Later tools read a style with `style.load(id)` or
  `style.load(None, film)`, which returns it complete (every default filled in) or raises `StyleError`.
- `prompt.py`: the modelling prompt for a model in a style.
  `prompt.py <id | path> "<description>" [--kind character|prop] [--film <film>] [--json]`.
- `test_style.py`, `test_film_video.py`: `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/blender/test_style.py`.

## Styles

A film's look is data. A style is one JSON file that says how its models are prompted, how their surfaces, light and
render look, how they move, which rig path a new model tries first, and how mouths speak. Nothing in Blender reads it
yet: the kit's beauty mode, import, animation and lip-sync do, in later milestones.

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
- Colours are `[r, g, b]`, three numbers from 0 to 1, in linear RGB.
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
| `avoid` | string | `""` | Words the generator should avoid, printed on their own `avoid:` line |
| `generator` | a fal endpoint id in lower case (`owner/model`, more `/parts` allowed), or `null` | `null` | The preferred fal endpoint for this style; `null` uses the settings default. `check` validates only its shape |
| `poly_budget` | integer 500–500000 | `30000` | The most triangles a character may have |
| `head_to_height` | number 0.1–0.7, or `null` | `null` | Head height divided by total height; import warns outside ±25 % of it. `null`: no check |

**Prompt assembly** (`prompt.py`): `prompt_prefix`, the description, then `character_suffix` (or `prop_suffix` with
`--kind prop`). Each part is stripped of spaces and of commas at its ends, and the description also of a full stop at
its end; an empty part is left out, and the rest are joined with `", "`. `blocky` and "a grumpy baker in an apron":

```
prompt: low-poly blocky voxel style, pixel-art textures, a grumpy baker in an apron, cube head, rectangular box limbs, T-pose, full body, plain background, game asset
avoid: realistic, photoreal, smooth skin, rounded shapes, detailed fingers
```

`--json` prints `{"style", "version", "kind", "prompt", "avoid", "generator"}`; `--film` uses the film's frozen copy.

### `materials`

| Key | Type / allowed | Default | Meaning |
|---|---|---|---|
| `shader` | `flat` \| `toon` \| `principled` | `principled` | `flat`: matte diffuse, no gloss. `toon`: hard light bands. `principled`: the model's own materials as they are |
| `toon.bands` | integer 2–4 | `2` | The number of light bands (with `shader` `toon`) |
| `toon.shadow_tint` | colour | `[0.6, 0.6, 0.75]` | The colour multiplied into the shadow band |
| `toon.rim` | number 0–1 | `0` | Rim-light strength; 0 is off |
| `outline.on` | boolean | `false` | Draw an ink outline |
| `outline.width_px` | number 0.5–10 | `2` | Line width in pixels at a 1080 short side; a 480p draft scales it down |
| `outline.color` | colour | `[0.05, 0.05, 0.05]` | The line colour |
| `texture_filter` | `Closest` \| `Linear` | `Linear` | Image-texture interpolation; `Closest` keeps pixel art crisp |
| `saturation` | number 0–2 | `1.0` | Multiplies the saturation of base colours; 1 leaves them as they are |

### `lighting`

| Key | Type / allowed | Default | Meaning |
|---|---|---|---|
| `rig` | `sun_sky` \| `three_point` \| `soft_key` | `three_point` | `sun_sky`: one sun and a sky-coloured world. `three_point`: key, fill and rim area lights. `soft_key`: one large soft key and a bright world |
| `key_power` | number 0.1–10 | `1.0` | Multiplies the rig's normal key strength (not watts) |
| `fill_ratio` | number 0–1 | `0.5` | Fill strength as a share of the key |
| `world` | colour | `[0.05, 0.05, 0.05]` | The world (ambient) colour |
| `shadows` | `hard` \| `soft` | `soft` | Small or large light radius |

### `render` (EEVEE always)

| Key | Type / allowed | Default | Meaning |
|---|---|---|---|
| `samples_draft` | integer 1–256 | `16` | Render samples for a 480p draft |
| `samples_final` | integer 1–1024, and ≥ `samples_draft` | `64` | Samples for the 1080p final |
| `motion_blur` | boolean | `false` | Render motion blur |
| `filter_px` | number 0–3 | `1.5` | The pixel filter width (Blender's default 1.5); lower is crisper |
| `view_transform` | `Standard` \| `AgX` | `Standard` | `Standard` keeps flat toon colours exact; `AgX` is the grey previz's |
| `look` | string | `"None"` | Blender's look for the view transform, e.g. `"AgX - Medium High Contrast"` |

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
| `default` | `rigid_parts` \| `auto_weights` \| `external` | `auto_weights` | The path a model of this style tries first when it has no rig. A model with a rig of its own goes `external` whatever this says |

### `face`

| Key | Type / allowed | Default | Meaning |
|---|---|---|---|
| `lipsync` | `open_close` \| `shapes` \| `visemes` | `open_close` | How many mouth states: 2, 3 to 5, or all 9 Rhubarb shapes. The cues are always full Rhubarb (A–H, X); the style maps them down |
| `mouth` | `texture` \| `shape_keys` \| `bone` | `texture` | `texture`: a mouth image swapped on a mouth card or face region. `shape_keys`: the model's own keys, mapped in its `model.json`. `bone`: a jaw bone |
| `shapes` | object with exactly the keys `A B C D E F G H X`; each an image name: lower case, letters, digits, `_` and `-`, up to 24 characters | by `lipsync`, below | Which mouth image shows for each cue. The different names are the images the mouth atlas holds |
| `min_hold_frames` | integer 1–12 | `2` | The fewest frames a mouth shape is held |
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
