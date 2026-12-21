# tools/blender/spike: the M0 spike (#2, #3, #4)

Throw-away code and notes that answer the epic's risky questions with numbers (docs/blender/epic-plan.md, M0). Nothing
here is part of the flow; later milestones may copy from it and then delete it.

- **The films:** `assets/films/blender-spike-blocky` and `assets/films/blender-spike-cute` (made by `new_film.py --video
  blender --style …`). There are two because `generate.py` assembled the prompt from the film's frozen style, and a film
  has one style. Each brief caps fal at €1.85, so the two together stay under the owner's $4. Since #51, one experiment
  film without a frozen style would do: `generate.py quote --style <id>` per style.
- **The experiment:** `assets/experiments/2026-12-21-blender-spike/`. It holds `experiment.json` (the Experiments page),
  the previews, the concept images, `measurements.json`, a checked `model.json` for each model under `models/`, and later
  the `.blend` files, clips and cue files the Mac run adds. Everything under `studio/assets/` is git-ignored, so no binary
  of the spike is committed.
- **The GLBs:** each film's `cast/C01-<style>-baker/model/source/`, each with its fal receipt (`.fal.json`).

| Script | Runs in | Does |
|---|---|---|
| `glb_facts.py` | a Python with trimesh (a venv under /tmp) | `measure`: triangles, watertight, parts, box, pose, skins, morphs, textures, receipt. `front`: a flat front picture |
| `rig_fit.py` | Blender (imported) | import and normalise a GLB; fit the kit's bones to it; bind by path A, B or C; drive it from the kit figure |
| `rig_scene.py` | `blender_run.py` | the scene (walk, sit, look_at, reach) with the character in place of the mannequin |
| `lipsync_cues.py` | `python3` | mouth cues by Rhubarb (timed) or by the RMS fallback |
| `lipsync_scene.py` | `blender_run.py` | one line spoken by a head: a 3-shape or 9-shape mouth card, open/close, or shape keys |
| `MAC-RUNBOOK.md` | the owner's Mac | the part a sandbox cannot do: Blender, MCP, rigs, lip-sync |

## #2: what the generators give back (sandbox, 2026-12-21)

One character, "a grumpy baker in an apron", in each style, through `generate.py`. The prompt came from `prompt.py`
(`--film`). The text-to-3D endpoint got the prompt. The image-to-3D endpoints got one concept picture per style, which is
the Tripo model's front view drawn by `glb_facts.py front` (`<style>-concept.png` in the experiment). They got that because
the catalogue has no text-to-image kind to make a concept with, and the real flow would give them the cast pick.

| Model | Tris | Watertight | Parts | Pose (arm angle) | Rigged | Box (glTF units, x·y·z) | Faces | Textures | fal s / wall s | Cost |
|---|---|---|---|---|---|---|---|---|---|---|
| Blocky · Tripo H3.1 text | 1,478,774 | yes | 1 | T (3°) | no | 0.26 · 1.00 · 0.88 | +X | 3 × 2048² (jpeg, jpeg, png), 48 MB | 96 / 102 | $0.20 |
| Blocky · TRELLIS 2 image | 473,350 | no | 20 | T (0°) | no | 0.88 · 1.00 · 0.24 | +Z | 2 × 2048² webp, 15 MB | 107 / 207 | $0.30 |
| Blocky · Meshy 6 image | 30,000 | yes | 1 | T (10°) | no | 1.69 · 1.90 · 0.55 | +Z | 1 × 2048² jpeg, 3.5 MB | 169 / 195 | $1.20 |
| Cute · Tripo H3.1 text | 1,491,682 | yes | 1 | T (4°) | no | 0.60 · 1.00 · 0.88 | +X | 3 × 2048², 49 MB | 94 / 101 | $0.20 |
| Cute · TRELLIS 2 image | 468,666 | no | 2,714 | T (0°) | no | 0.91 · 1.00 · 0.59 | +Z | 2 × 2048² webp, 18 MB | 279 / 285 | $0.30 |
| Cute · Meshy 6 image | 30,000 | yes | 1 | T (4°) | no | 1.71 · 1.90 · 1.00 | +Z | 1 × 2048² jpeg, 3.1 MB | 212 / 239 | $1.20 |
| Blocky / Cute · Tripo v2.5 image | — | — | — | — | — | — | — | — | failed in 6 s | $0 |

How the columns were measured:
- **Watertight:** measured after welding the UV and normal seams. **Parts:** the connected pieces.
- **Pose:** the arm line's angle below horizontal, taken past the head. The cute arms sit a little lower, which matches the
  pictures.
- **Faces:** the direction the front looks in glTF (+Z is glTF's front). Blender's import turns glTF +Z into -Y, which is
  how the kit's figures face. So a Tripo model needs a -90° turn about Z on import, and the others need none.
- **fal s** is fal's own inference time; **wall s** is the time from submission to the file on disk. Three jobs ran at
  once.

Every model's `generated` provenance, as `generate.py run` prints it, passes `model.py check`:
`assets/experiments/2026-12-21-blender-spike/models/*.model.json`, six times `ok`.

### What it shows

- **No generator rigs, and every one gives a T-pose.** The cute arms are about 4° down. Rigging is ours (path A or B) or
  Meshy rigging's (path C, #34).
- **Scale is arbitrary.** Tripo and TRELLIS come in 1.0 tall and Meshy 1.9 tall. Import must scale to `model.json`'s
  `height`, as `rig_fit.load` does.
- **Facing is not consistent.** Tripo H3.1 faces +X, the others face glTF's front. Import needs a per-endpoint turn, or a
  check that finds the face.
- **Tripo H3.1 is heavy.** The endpoint picks the face count itself, so it sends 1.5 M triangles and 48 MB at the
  default, 50–100 × the styles' `poly_budget`. The endpoint takes `face_limit` (1,000–2,000,000) and `negative_prompt`.
  `generate.py` sent neither, so the style's `avoid` words were printed but never sent. **Fixed by #51:** the style's
  `poly_budget` goes into `face_limit` (TRELLIS `decimation_target`, Meshy `target_polycount`) and its `avoid` into
  `negative_prompt`, for the endpoints that take them (the catalogue's `style_fields`).
- **TRELLIS 2 is not watertight and comes in pieces:** 20 parts for blocky, 2,714 for cute. That is the case Blender's heat
  weighting fails on, so path B needs the voxel-proxy fallback. The textures are webp.
- **Meshy 6 has the cleanest topology:** exactly 30,000 triangles, watertight, one part, one texture. It costs the most
  and needs a picture.
- **Looks:** all three keep the concept well (`sheet-front.png`). The blocky models really are blocky, with a pixel
  texture and box limbs. TRELLIS's cute texture is speckled.

### Recommendation (per style)

- **Blocky:** **Tripo H3.1 text-to-3D** ($0.20, no picture needed, about 100 s), with `face_limit` at the style's 15,000.
  Until that is wired in, decimate on import. Rig path A (rigid parts) suits its box limbs.
- **Cute:** **Tripo H3.1 text-to-3D** for the first model, with `face_limit` 30,000. **Meshy 6 image-to-3D** ($1.20) is the
  re-make from the approved picture when the topology has to be clean (heat weights, Meshy rigging). Do not use TRELLIS 2
  for characters (open, in pieces). It may still do for props and set dressing, which are not rigged.
- Tripo v2.5 image-to-3D could not be judged: both runs failed on fal's side (below).

### Spend (#2)

| Job | Film | Request id | Cost (list) | `spend.md` says |
|---|---|---|---|---|
| Tripo H3.1 text, blocky | blocky | 01a298e6-cbce-7c73-8ac1-e33fa46f2be2 | $0.20 | about $0.20 |
| Tripo H3.1 text, cute | cute | 01a298e6-cbd3-7e31-9947-4254f3408a50 | $0.20 | about $0.20 |
| TRELLIS 2, blocky | blocky | 01a298eb-1397-7610-8c80-df9bc9dc20f5 | $0.30 | about $0.30 |
| TRELLIS 2, cute | cute | 01a298eb-1376-7d71-bb82-a3a8046125da | $0.30 | about $0.30 |
| Meshy 6, blocky | blocky | 01a298eb-12f4-7d01-b109-f5bdae0c2c37 | $1.20 | about $1.20 (textured) |
| Meshy 6, cute | cute | 01a298eb-1797-7b91-baa6-f9be3a2e06b6 | $1.20 | about $1.20 (textured) |
| Tripo v2.5 image, blocky | blocky | 01a298eb-1381-7521-bb5d-3ea0a8bc86fb | $0 | $0 (failed: http 422) |
| Tripo v2.5 image, cute | cute | 01a298eb-1415-7c20-b892-d8adfd05a46c | $0 | $0 (failed: http 422) |
| **Total** | | | **$3.40** (list prices) | |

`fal.py settle` could not confirm what fal billed: the key has no BILLING scope. The TRELLIS and Meshy rows of both
films' `spend.md` were corrected by hand (#51); each film comes to €1.59, under its €1.85 cap.

### Faults found in the fal client (#33), for a follow-up

1. **Quotes under-price image-to-3D.** Fixed by #51.
   - A quote leaves a film file out of the input it asks fal to estimate. The input then lacks its required `image_url`, so
     fal gives no estimate.
   - The fallback, fal's "unit price", is per fal unit and not per request: $0.05 for TRELLIS 2 (list $0.30), $0.01 for
     Tripo v2.5 image (list $0.30), $0.80 for Meshy rigging (list $0.20).
   - So the cap and the `spend.md` rows count TRELLIS at $0.05.
   - With a stand-in value for the file (`"x"`), fal's estimate was right ($0.30).
   - **Fix:** estimate with a placeholder link for file fields. Use a unit price only when its unit is a request, else use
     the catalogue's price.
2. **An empty balance reads as a bad key.** Fixed by #40.
   - fal answers 403 with "User is locked. Reason: Exhausted balance".
   - The client says "fal refused the key (403): check FAL_KEY in .env.local".
   - **Fix:** read the 403's `detail` and say "the fal balance is used up: top up at fal.ai › Billing".
3. **Meshy 6 image-to-3D costs $1.20, not $0.80:** fal textures by default (`should_texture: true`), and $0.80 is the
   untextured price. The catalogue says $1.20 since #51.
4. **Tripo v2.5 image-to-3D failed twice at fal** with 422 "Upload error: 503 … text/html", Tripo's side, at $0. Its retry
   could not be sent, because the balance had run out by then.

## #3 and #4: on the Mac

The sandbox has no Blender (no Linux arm64 build) and cannot reach the Mac's, so the rigs, the MCP checks and the lip-sync
run on the Mac from `MAC-RUNBOOK.md`. Its results go in the section below.

What the kit's helpers assume about a 1.70 m mannequin. This comes from reading `tools/previz/kit/figures.py`; the Mac
run confirms or corrects it by eye.

| Helper | Assumes | Expected to break on | Fix (M2.5, plan §2.4) |
|---|---|---|---|
| `sit` | the hip joint at 0.92 and the thigh radius `THIGH_R` above the seat | a chibi (hip at about 0.3 H): sinks into the seat | the figure's `hip_h` from the fit |
| `walk` | `LEG = 0.8315`, hip at 0.92, step 0.6, ankle 0.09 | short legs: feet slide or float, the stride is too long | the figure's `leg`; step scaled by it |
| `stand`, `kneel`, `lie` | feet at 0.09, knee poles at 0.5, kneel drop 0.44 | short legs: knees and feet off their marks | the figure's `leg`, `hip_h` |
| `reach`, `hands` presets | arm length (shoulder 1.36 → fingertips 0.67) | short chibi arms: the hand stops short of the target | the figure's `arm`; reach clamps and leans the spine |
| `look_at`, `eyes_world`, `head_world` | the head pivot at 1.47 and eyes 0.118 above it | big heads: the look and the eye line are off | the figure's `eye_h` |

A character driven by copied rotations (`rig_fit.drive`) keeps its own bone lengths. Its pose therefore matches the kit's
angles, not the kit's targets: feet and hands land where its own limbs reach.

## Mac results

(written by the Mac run; see MAC-RUNBOOK.md)
