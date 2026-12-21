# fixtures/higgsfield-voices

A Higgsfield film's voices stage, as `hf_candidates.py`, `pick.py` and `record.py` ran it before `fal_tts.py` came
(#40). `test_fal_tts.py` (the `HiggsfieldUnchanged` case) builds the same tiny film (`higgsfield_film()`: tones made by
ffmpeg, each take's words in a `.stt.json` beside it, so Whisper never runs), runs the same commands and compares what
they print and write with `expected.json`, string for string.

`expected.json` holds, per command, its stdout, then `voices/options.json`, `voices/cast.json`, `audio/lines.json`
and the files under `audio/`. It was written once by the tools as they were on main before #40; never rewrite it to
make a change pass.
