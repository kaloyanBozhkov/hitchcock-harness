# Hitchcock Harness — Blender render backend: integration map (Explore agent, 2026-12-20)
Repo: /workspace/group/hitchcock-harness @ 2932bf9

## Seam (summary)
Take submit/land boundary. Everything from studio/tools/film/land.py on is file-driven and backend-agnostic.

## Higgsfield-specific (must branch on backend)
- Flow notes: studio/flow/Flow v3.5 - 7 Takes.md:21-71, 13 Services and costs.md:12-21, Card rule 5, Film Flow v3.5.md:68-69
- studio/tools/higgsfield/upload.py, verify_prompt.py
- studio/tools/takes/record_sent.py (generate_video params, default model seedance_2_5 ~L243, exits 2 on missing media id)
- studio/tools/film/land.py (--job "Higgsfield job id" L309, --url-file, "draft" sub-line L408-409)
- studio/templates/generation/media.json (settings.model seedance_2_5)
- src/server/films/read/scenes.ts:161 (on:'Higgsfield'), :183/:210 (take-folder prefixes grey|seedance|genjutsu), :228 (job id regex)
- src/server/films/read/spend.ts:1-4,23-28,31-40,70 (SERVICES only Higgsfield)
- src/server/films/read/prompts.ts:141-169,252,268 (seedance rate / model warning)
- src/components/takes/landed.ts:136-160 (MODELS regex)
- src/server/settings.ts:72-206, claude/process.ts:54, claude/accounts.ts:284-328, edit/fullsize.ts:6-19, UpscaleCheck.tsx, EditPage.tsx:1458/2386/2493, FinishPage.tsx:86-100, intro/intros.ts:26-123, shell/inFlight.ts:8-22
- src/server/types.ts:157-162, ~858 (model?: "seedance_2_5")
- Characters: Flow v3.5 - 2 Characters.md:20-60 (Soul Cinema faces, Seedream sheets), templates/elements.json, src/server/films/read/cast.ts:1-40
- Retake drawer (chest) and 8 Redos: Higgsfield methods only
- 10 Finish / 1080p assumes Seedance upscale

## Generic (reuse unchanged)
land.py naming/cards/timeline drop; cut engine (src/server/edit/cutEngine.ts, shots.ts; cuts.json/under.json win); takePlan.ts; placing engine (placing.ts, placeEngineV4.ts); scripts/take-tool.ts, layCheck.ts, layouts.ts; findings; tools/stt/transcribe.py; tools/takes/verify_clip.py; tools/edit/cuts.py; render.ts (anullsrc for silent clips); fullsize.ts; tools/voices/record.py (TTS line files + timed table read).

## Existing Blender (previz only)
studio/tools/previz: blender_run.py (headless wrapper, BLENDER_BIN, 3 slots, memory gate), kit/core.py (EEVEE+AgX, refuses runs outside wrapper), kit/figures.py (grey IK mannequins: stand/walk/sit/kneel/lie/look_at/reach/idle; no faces/hair/clothes/lip-sync; no user model import), kit/props.py, kit/cameras.py (shot(id,t0,t1,diag,pos,pt,in_frame,move,handheld,focus)), kit/shared.py + build_location.py (rooms from previz/rooms/<LID>-people.json), kit/output.py:262-279 (take mp4 + json with per-shot t0/t1, cameras, lines, moves), assemble_film.py, precheck.py, timing.py, storyboard.py. Previz lands in previz/<G>/, never laid as a take; grey figure in a take is a fault (7 Takes:132). No Blender MCP anywhere; only MCP is higgsfield (setup.sh:202).

## What a Blender take must look like
generations/<G>/takes/take<N>/<G>-take<N>-480p.mp4 (or full-size; fullsize.ts treats as own original), H.264 yuv420p, film ratio/fps, always an AAC track (record.py dialogue at previz lines[].t or silence); UUID v4 in <G>-take<N>.jobid; land via land.py --file --job <uuid>; cuts.json from render shot t0s with SHOT ids from <G>-shots.json; -sent.json model:"blender" + settings (engine, samples, res, blend, script) + layout.previz_take + holds — needs record_sent.py --backend blender; findings as today; spend.md row "Blender (local)" cost 0.

## Risks
Grey-by-design kit + flow rules forbid detail (scope to Higgsfield); no rigged character pipeline / retargeting onto kit armature unproven; no facial/lip-sync; audio must come from TTS + SFX; EEVEE 1080p on 16 GB Mac throttled by slots; retake/redo semantics need Blender variant; Go gate is a spend gate (keep as approval at 0 cost?); MCP edits bypass blender_run.py lock/PREVIZ_SLOT guard. Not read fully: show.md >L100, most of edit.md, stage notes 9/10/11.
