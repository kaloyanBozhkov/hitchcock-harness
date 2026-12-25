# Blender render backend (fork work)

Plan for making 3D-rendered films with Blender + Blender MCP in the same flow as the Higgsfield films. Tracking: epic #32 and the project board "Hitchcock Harness · Blender backend".

- `epic-plan.md`: the epic Definition of Ready (architecture, milestones M0–M7, stories)
- `integration-map.md`: where Higgsfield is coupled, what the previz kit already does, the seam
- `owner-decisions.md`: the owner's first decisions

Decisions made after these files were written (see #1):
- All paid generation goes through **fal.ai with one `FAL_KEY`**: 3D models (Tripo, TRELLIS 2, Meshy 6), Meshy rigging (#34) and voices (#40). Hunyuan3D is off (its licence excludes the EU). The client, its settings, the film's € cap (€10 a film by default; a brief's `- fal budget: €N` overrides it) and the quote cards: `studio/tools/fal/README.md` (#33).
- Voices on fal.ai (#40): a Blender film's candidates, clones and lines are made by `studio/tools/voices/fal_tts.py` (ElevenLabs v4 by default, priced per 1,000 characters), and `record.py` builds the lines from them as on any film; a Higgsfield film's voices stage is unchanged. Cloning is from studio-made voices only until the owner answers Q1 on #40.
- Own recordings (#156): a character can speak with a person's own recordings in place of an AI voice, filed by `studio/tools/voices/own_voice.py` and marked with `pick.py <CID> --own`; nothing is quoted, paid or sent. `studio/tools/voices/README.md`, Own recordings. Left for later: recording in the app, and a copy of a person's voice that speaks new lines.
- The dialogue track (#20): `studio/tools/blender/dialogue.py` places a Blender scene's recorded lines at its previz times, one 48 kHz wav on the previz clock plus a JSON of the placed lines and each character's speech spans, for lip-sync (#21) and the take (#24); `studio/tools/blender/README.md`, Dialogue track.
- Faces (#15, story 15a #87): `studio/tools/blender/face.py` gives a rigged model version its mouth, a card on the head bone that shows one of the style's mouth images (pixel art for blocky, smooth visemes for cute) over a skin backing that covers the painted mouth, switched by the card's `hh_mouth` (the contract for #22, #17 and #37); `studio/tools/blender/README.md`, Faces.
- Eyes and blink (#15, story 15b #88): `face.py` writes `proportions.eyes` from the painted eyes (so `look_at` and focus aim the real eyes) and builds `<CID>-lids`, shown by `hh_blink`; `figure_check.py` holds measured eyes to `eyes.ray_to_face` ≤ 0.02 and `eyes.to_painted` ≤ 0.01, and its `--control` waiver is gone (nothing is waived).
- Shape-key faces (#15, story 15c #89): a model that carries its own viseme or ARKit keys keeps them through the import and the rig, and `face.py` maps them to the cues with a face map (`studio/tools/blender/facemaps/`: `oculus`, `vrchat`, `vroid`, `arkit`), blink keys included; `studio/tools/blender/fixtures/face_keys.py` builds the test model; `studio/tools/blender/README.md`, Faces.
- The review sheet (#37): `studio/tools/blender/review_sheet.py` gives a library model's open version its `review/` (a turntable mp4, four stills, the rig, mouth and face pictures, `stats.json` and `index.json` for the Workshop page, #38); the talking test waits for #21 and #22; `studio/tools/blender/README.md`, The review sheet.
- The Workshop page (#38): `src/server/workshop/`, `src/components/workshop/`; the owner makes, reviews and approves library models there. Approving is the owner's click only: ARCHITECTURE.md, "An approval is your own click".
- v1 films are whole-film Blender. Alma re-renders freely; the first takes still need "Go for the video?".
- A character's default voice (#116): `src/server/workshop/voice.ts`, `setVoice` in `src/server/library/models.ts`; the shape, and what a film reads of it (#39, #117): `studio/tools/blender/README.md`, The default voice.
- Casting a library character into a film (#39, part 1): `studio/tools/blender/cast_model.py`, `src/server/workshop/cast.ts`; `studio/tools/blender/README.md`, Casting into a film. Left for later: offers for a newer version or voice, a film in another style version, a new model started from a film.
- **M8 Model Workshop** (#35–#39): make and review models outside a film, then cast approved versions.
- The fork follows this repo's conventions and merges `upstream/main` before each milestone.

`scripts/mac-setup.sh` is a one-shot Mac setup (Homebrew tools, Blender, Claude Code, `./setup.sh`, word timings, `FAL_KEY`, quick tests). `./setup.sh` sets up the Blender parts (#8, `scripts/blender-setup.sh`): the `blender` MCP server (`mcp-for-blender@2.6.7`, telemetry off), the MCP for Blender add-on (commit 4cae3ff, sha256-checked) installed and enabled headless, and Rhubarb 1.14.0. If an asdf ffmpeg shadows Homebrew's, run `asdf set -u ffmpeg system`: the app needs libx264.
