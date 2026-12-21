# M0 spike on the Mac: Blender, MCP, rigs and lip-sync (#2, #3, #4)

The sandbox made the models and measured them (README.md here). This runbook does what only your Mac can do. You type
three things; Claude does the rest and writes the results into `tools/blender/spike/README.md` ("Mac results") and the
experiment folder `assets/experiments/2026-12-21-blender-spike/`.

## You

1. Open Blender. The add-on starts its server by itself. To check: `nc -z localhost 9876 && echo running`. If it is not
   running: mouse over the 3D view, press N, open the **MCP for Blender** tab and press **Connect to MCP server**.
2. In Terminal, from the harness folder (on `main`):

```sh
cd studio && claude mcp add-json -s local blender-safe "{\"type\":\"stdio\",\"command\":\"$(command -v uvx)\",\"args\":[\"mcp-for-blender@2.6.7\"],\"env\":{\"DISABLE_TELEMETRY\":\"true\",\"BLENDER_MCP_SAFE_MODE\":\"1\"}}" && claude
```

   This adds a second, safe-mode copy of the Blender server for this folder only, and starts Claude.

3. Paste this prompt:

```
Run the M0 Blender spike: read tools/blender/spike/MAC-RUNBOOK.md, section "For Claude", and do every step in order without asking me, except where it says to ask. Write every result into tools/blender/spike/README.md under "Mac results" and into assets/experiments/2026-12-21-blender-spike/. Do not commit or push. When done, give me the list of clips to watch.
```

When it has finished, remove the safe-mode server (`claude mcp remove -s local blender-safe`), watch the clips it lists,
and tell the sandbox "spike done", with any verdict you have on the clips.

**Optional, $0.20 list price:** if you have topped up fal, Claude makes the path C rig with Meshy rigging. If you have not,
it skips that and looks for a free rigged character instead. fal's balance was empty after the sandbox's $2.60.

## For Claude

You run in `studio/` on the owner's Mac. This is the owner's own session, not Alma, so the harness's MCP guard (#9) does
not apply to you. Still:
- keep every file you write inside `assets/experiments/2026-12-21-blender-spike/` (EXP below), or inside the two spike
  films' `previz/` folders where the kit puts takes;
- never touch other films, `.env.local` or the FAL_KEY;
- never commit or push.

Use absolute paths in MCP code. Run `pwd` first, and write each path out in full.

```sh
EXP=assets/experiments/2026-12-21-blender-spike
BLOCKY=assets/films/blender-spike-blocky; CUTE=assets/films/blender-spike-cute
SRC_B=$BLOCKY/cast/C01-blocky-baker/model/source; SRC_C=$CUTE/cast/C01-cute-baker/model/source
```

| Model | File | Turn on import (°, about Z) | Budget (tris) |
|---|---|---|---|
| blocky-tripo | `$SRC_B/C01-h3-1-text-to-3d-1.glb` | -90 | 15000 |
| blocky-trellis | `$SRC_B/C01-trellis-2-2.glb` | 0 | 15000 |
| blocky-meshy | `$SRC_B/C01-meshy-v6-image-to-3d-3.glb` | 0 | 15000 |
| cute-tripo | `$SRC_C/C01-h3-1-text-to-3d-1.glb` | -90 | 30000 |
| cute-trellis | `$SRC_C/C01-trellis-2-2.glb` | 0 | 30000 |
| cute-meshy | `$SRC_C/C01-meshy-v6-image-to-3d-3.glb` | 0 | 30000 |

If a spike script fails, fix it with the smallest change in `tools/blender/spike/`. Run it again, and list each change
under "Mac results › Script fixes". Do not spend more than about 15 minutes on one step. When a step stays stuck, write
down what blocked it, then move on.

### 1. MCP and the models (#2)

1. `claude mcp get blender` and `claude mcp get blender-safe`. Record each server's command, its version and that
   `DISABLE_TELEMETRY=true` is in its env.
2. Through the `blender` server, call `get_addon_status`. Record the Blender version, the add-on version, the
   generators and libraries that are on, and anything it says about telemetry. Telemetry must be off. If it is not, stop
   and ask the owner.
3. For each of the six models, through `execute_blender_code` on the `blender` server:
   - clear the scene of objects;
   - `bpy.ops.import_scene.gltf(filepath=<the file, absolute>)`, timed with `time.time()` inside the code;
   - turn the imported root by the table's angle about Z;
   - return the object count, the triangles, the dimensions and the import seconds;
   - `bpy.ops.wm.save_as_mainfile(filepath=<EXP absolute>/models/<model>.blend)`.

   Record the import seconds and the `.blend` size for each. Look at one viewport screenshot (`get_viewport_screenshot`)
   per style, to confirm the model faces the front (-Y) after the turn.
4. One Poly Haven prop: `search_assets` / `import_asset` for a simple kitchen object (a stool, a bread loaf or a crate).
   Save it as `<EXP>/models/prop-polyhaven-<id>.blend`, and record its id, licence, triangles and the seconds it took.
5. Safe mode, through the `blender-safe` server's `execute_blender_code`. Send three snippets one by one and record for
   each whether it ran or was blocked, with the words of the answer:
   - (a) `bpy.ops.wm.save_as_mainfile(filepath=<EXP absolute>/models/safe-mode-test.blend, copy=True)`;
   - (b) `open('<EXP absolute>/models/safe-mode-test.txt', 'w').write('x')`;
   - (c) `import os; os.listdir('<EXP absolute>')`.

   Remove any file they made. The plan expected safe mode to block saving. The add-on's README says safe mode blocks
   direct file access but allows saving. Write down which one holds.

### 2. Rig and animate (#3)

The scene is `tools/blender/spike/rig_scene.py`: the kit's minimal kitchen, with BAKER (1.70 m) walking to the chair,
sitting, looking at the cup, reaching for it and looking up. Read its docstring.

1. The fal rig (path C), only when fal works:
   - `.venv/bin/python tools/fal/fal.py status` must say `FAL_KEY: set`.
   - Make the input file:
     `echo '{"model_url": {"file": "cast/C01-cute-baker/model/source/C01-meshy-v6-image-to-3d-3.glb"}, "height_meters": 1.7}' > $EXP/rig-input.json`.
   - Quote it:
     `.venv/bin/python tools/fal/fal.py quote $CUTE --endpoint fal-ai/meshy/rigging --input $EXP/rig-input.json --for C01 --kind rig --what "C01 Cute Baker rig" --stage "2 Characters" --go "the owner's go for the M0 spike, about \$2-4 on fal"`.
     The quote may show $0.80, which is fal's unit price; the list price is $0.20. If the quote says it is over the cap,
     stop this step.
   - Run it:
     `.venv/bin/python tools/fal/fal.py run $CUTE --quote C01-rig-1 --out cast/C01-cute-baker/model/source --name C01-meshy-rig-1`.

   If this fails (balance, 403), or there is no key: through MCP `search_assets`, find a free (CC0) **rigged** humanoid
   on Poly Pizza or Sketchfab (a Quaternius character, for example), import it, and export it with
   `bpy.ops.export_scene.gltf(filepath=<EXP absolute>/models/rigged-<id>.glb)`. Record its licence. If neither works,
   skip path C and say why.
2. The renders, from `studio/`, one at a time:
   - `R=480`, then the same four (or five) renders again with `R=1080`;
   - name the take folders `S1M`, `S1A`, `S1B`, `S1B2`, `S1C` at 480, and the same with `-1080` added at 1080
     (`SPIKE_G=S1A-1080`).

```sh
RUN=".venv/bin/python tools/previz/blender_run.py tools/blender/spike/rig_scene.py --"
SPIKE_G=S1M                                                                                                          $RUN --film $BLOCKY --res $R --samples 16   # the mannequin, for reference
SPIKE_G=S1A  SPIKE_PATH=A SPIKE_GLB=$SRC_B/C01-h3-1-text-to-3d-1.glb SPIKE_TURN=-90 SPIKE_BUDGET=15000           $RUN --film $BLOCKY --res $R --samples 16   # rigid parts, blocky
SPIKE_G=S1B  SPIKE_PATH=B SPIKE_GLB=$SRC_C/C01-h3-1-text-to-3d-1.glb SPIKE_TURN=-90 SPIKE_BUDGET=30000           $RUN --film $CUTE   --res $R --samples 16   # auto weights, cute
SPIKE_G=S1B2 SPIKE_PATH=B SPIKE_GLB=$SRC_C/C01-trellis-2-2.glb       SPIKE_TURN=0   SPIKE_BUDGET=30000           $RUN --film $CUTE   --res $R --samples 16   # auto weights on 2,714 parts: the voxel proxy
SPIKE_G=S1C  SPIKE_PATH=C SPIKE_GLB=<the rigged .glb from step 1> SPIKE_TURN=0                                   $RUN --film $CUTE   --res $R --samples 16   # its own rig by bone map
```

   - Path C prints the rig's bone names when the Mixamo names do not match. If they do not, write
     `$EXP/models/bone-map.json` (`{kit bone: its bone}` for hips, spine, neck, head, uarm/farm/hand.L/R,
     thigh/shin/foot.L/R), then run again with `SPIKE_MAP=$EXP/models/bone-map.json`.
   - Copy each take into the experiment as `$EXP/rig-<A|B|B2|C|mannequin>-<480p|1080p>.mp4`. Each take is
     `<film>/previz/<G>/<G>-previz-take-<N>.mp4`, the highest N.
3. Look at every 480p clip yourself: `ffmpeg -ss <t> -i <clip> -frames:v 1 <EXP>/frames/<name>-<t>.png` at t = 1.5, 3.8,
   5.2 and 7.0, then read the pictures. For each path, record:
   - does the mesh follow the walk, the sit, the look and the reach;
   - tearing or stretching (where);
   - feet on the floor while walking, and while seated (sunk or floating, about how far);
   - how far the hand stops from the cup;
   - the head and eye line.

   The take json's `spike` block has the landmarks (`head_to_height`, `leg_to_height`), the weights route (heat or voxel
   proxy) and the log.
4. From `scratch.nosync/previz-blender/blender-runs.log`, take each run's `ran` seconds and `peak_gb`. The frames are
   8 s × the film's fps, so compute seconds per frame at 480p and at 1080p.
5. Check the README's table of helpers that assume mannequin proportions against what you saw. Correct it, and add any
   helper you saw break.
6. Give a go or no-go for each path (A, B, B with the proxy, C), each with one line of why.

### 3. Lip-sync one line (#4)

```sh
mkdir -p $EXP/lipsync; L=$EXP/lipsync
TEXT="Who left flour all over my counter? Not again."
say -v Samantha -o $L/line.aiff "$TEXT" && ffmpeg -y -loglevel error -i $L/line.aiff -ac 1 -ar 22050 -c:a pcm_s16le $L/line.wav
python3 tools/blender/spike/lipsync_cues.py rhubarb $L/line.wav --text "$TEXT" --out $L/cues-rhubarb.json
python3 tools/blender/spike/lipsync_cues.py rms $L/line.wav --out $L/cues-rms.json --levels 2
```

1. Record Rhubarb's run time per second of audio and its build. The script prints both; `bin_arch` says x86_64 under
   Rosetta or arm64.
   - If `brew search rhubarb` or the project's releases page offers an arm64 build, get it into `/tmp`, run the same
     line with `--bin <it>`, and compare the time and the cues.
   - If neither offers one, say there is none.
   - Recommend one build.
2. The clips:

```sh
LS=".venv/bin/python tools/previz/blender_run.py tools/blender/spike/lipsync_scene.py --"
$LS --model $SRC_B/C01-h3-1-text-to-3d-1.glb --turn -90 --budget 15000 --cues $L/cues-rhubarb.json --audio $L/line.wav --mode shapes3    --filter Closest --out $(pwd)/$L/a-blocky-shapes3.mp4
$LS --model $SRC_C/C01-h3-1-text-to-3d-1.glb --turn -90 --budget 30000 --cues $L/cues-rhubarb.json --audio $L/line.wav --mode visemes9   --filter Linear  --out $(pwd)/$L/b-cute-visemes9.mp4
$LS --model $SRC_B/C01-h3-1-text-to-3d-1.glb --turn -90 --budget 15000 --cues $L/cues-rms.json     --audio $L/line.wav --mode open_close --filter Closest --out $(pwd)/$L/d-blocky-rms-open-close.mp4
```

   - Look at a frame of each, read from its `-slow2x.mp4`. If the mouth card misses the face, change `--mouth`, the share
     of the head's height above its base (default 0.28; the hat on the cute model may need 0.2), and run again.
   - **(c) shape keys:** this needs a model with viseme shape keys (ARKit `jawOpen`/`mouthFunnel`…, VRM `vrc.v_*`, or
     Oculus visemes). Through MCP, search Sketchfab and Poly Pizza for a free (CC0 or CC-BY) one.
     - If you find one, export it as GLB to `$EXP/models/visemes-<id>.glb`.
     - Write `$L/keys.json` (`{A..H, X: its key}`).
     - Run `--mode shape_keys --keys $L/keys.json --out $(pwd)/$L/c-shape-keys.mp4`, with `--turn` set as it faces.
     - Record its licence. If none turns up in about 10 minutes, skip (c) and say so.
3. Timing check:
   - For each clip, compare the cue starts with the line's loud onsets (the RMS cue file's opens) and give the largest
     lag in frames.
   - List the `-slow2x.mp4` clips for the owner to judge by eye (the AC: no shape more than 2 frames late).
   - Give each clip's render seconds per frame (from its `.json`).

### 4. Write back

- `tools/blender/spike/README.md` › "Mac results", in short sections with tables:
  - **#2:** the MCP servers and `get_addon_status` (telemetry), import seconds and `.blend` sizes, the Poly Haven prop,
    the safe-mode answers.
  - **#3:** per path: the clip names, what you saw, seconds per frame and peak GB at 480p and at 1080p, the corrected
    helper table, and the go or no-go.
  - **#4:** Rhubarb's time and build, per clip: the mode, the cues, the largest lag and the seconds per frame, then the
    build recommendation and a go or no-go per mode.
  - **Script fixes:** each change you made to a spike script.
  - **Spend:** any fal job you ran, with its request id and cost.
- `$EXP/experiment.json`: keep the six model ways (a–f) and add one way per clip, with keys from g on. Each new way
  gets:
  - `name`, for example "Rig A · rigid parts · blocky Tripo";
  - `how`;
  - `result`, the 480p clip's file name in EXP (for lip-sync, `lipsync/<clip>.mp4`);
  - `cost` ("$0", or the rig's cost);
  - `notes`, with the verdict in a line.

  Set `"status": "done"` and write `verdict`: a go or no-go per rig path and per lip-sync mode, in two or three sentences.
  Keep the file valid JSON, written whole.
- Last, print the list of clips for the owner to watch: the six rig clips at 480p and the slow2x lip-sync clips.
