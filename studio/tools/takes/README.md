# tools/takes

The record of what was sent for a take, and the check of a landed take (`flow/Flow v3.5 - 7 Takes.md`, step 8 and the checks after landing).

| Script | Command | What it does |
|---|---|---|
| `record_sent.py` | `.venv/bin/python tools/takes/record_sent.py "$FILM" --kind take\|pickup\|element --id <G> --take N --version vN --job <job id> [--params <the generate_video arguments as sent, saved to a file>] [--holds <file>]` | the record of what was sent to the model for one take, run right after `generate_video` returns the job id: `<G>-take<N>-sent.json` beside the take with the exact prompt, the model and its settings, every reference in the order sent (role, tag, media id, file), the layout (previz take, storyboard version) and the `spend.md` row it found; writes the job id file when there is none. `--holds` adds the list of what a take is meant to hold, for a take not made shot for shot from its scene's plan (a loose long take, one unbroken shot for several planned shots, a take over two scenes), in the shape of the app's `docs/take-holds.md`. The shape is in its docstring. `--backend blender --settings <file> --prompt <file>` records a Blender take (`tools/blender/take.py` runs it): the render's settings, no references, no prompt version |
| `test_blender_sent.py` | `PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/takes/test_blender_sent.py` | offline tests of `record_sent.py` and `land.py` with `--backend blender`, and of a Higgsfield take recorded as before (`fixtures/higgsfield-sent/`, made by the tool before `--backend`) |
| `verify_clip.py` | `.venv/bin/python tools/takes/verify_clip.py "$FILM/generations/<G>/takes/take<N>" --film "$FILM" [--no-stt] [--lines FILE] [--shots FILE] [--panels DIR]` | the take's words against the generation's lines (its `stt.json`, written by `tools/stt/transcribe.py`, else Whisper runs now), its cuts against the planned shots (scene score above 0.18), the tail after the last word, and a contact sheet by frame index; writes `check.json` and `check.jpg` in the take folder |

The verdict is a prompt for your own look and listen: open the sheet and play the clip. Its words check is unproven on a
real transcript: read it against `transcribe.py --lines`.
