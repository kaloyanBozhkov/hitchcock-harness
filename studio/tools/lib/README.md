# tools/lib

Shared by more than one tools folder; a script imports them with `sys.path.insert(0, <tools>/lib)`, found from its own
location.

- `stt.py`: word times from Whisper on this Mac (faster-whisper through `uv`, free): `stt_words(path)` returns
  `[{text, start, end, type, probability}, …]`. `.venv/bin/python tools/lib/stt.py CLIP` prints the words. Used by
  `stt/transcribe.py`, `voices/`, `takes/verify_clip.py`, `release/make_srt.py`, `edit/probe_clip.py`.
- `speech.py`: where the voice is in a recording, by its own loudness: its first and last sound, its silences, and what is
  only a breath, a click or the room. Used by `voices/measure.py`, `voices/own_voice.py`, `voices/polish.py` and `blender/lipsync.py`; tested by
  `voices/test_own_voice.py` and `blender/test_lipsync.py`. numpy.
- `filmpath.py`: finds the film folder (`--film` path or a name under `assets/films/`, `$FILM`, or the working
  directory), a location's folder in it (`location_dir`) and that folder's next round of pictures (`next_round`). Used by the `release/` scripts, `blender/dialogue.py`,
  `blender/photo.py` and `blender/place.py`.
- `script_md.py`: the spoken lines of `script.md` (`### S<n>` sections, `**NAME:** "words"` rows). Used by
  `release/make_script_json.py`, `takes/verify_clip.py` and `stt/transcribe.py --lines`.
- `person.py`: a character's name in its many spellings, and the previz tag made from it: whom a name means (`find`), whom a word
  of a scene means, a tag or a name (`whose`), whether two are one (`same`), the tag (`tag`). "Jim" is never "Lil Jimmy Jim-Jam". Every tool that compares names asks here: `blender/dialogue.py`,
  `blender/cast_model.py`, `blender/judge_pack.py`, `blender/take_check.py`, `previz/kit/film.py` (`Film.tag()`), `script_md.py`. The app's own is
  `src/lib/person.ts`. Tested by `blender/test_names.py`.
- `project.py`: the project a film belongs to, its brief's `- Project:` line: a name as it is kept (`project_name`), the line read (`brief_project`), and written with
  all the rest of the brief as it was (`with_project`). Used by `film/new_film.py` and `blender/universe.py`; the app's own is `src/lib/project.ts`. Tested by
  `blender/test_universe.py`.
- `voice_choice.py`: what was chosen for a film's own recordings, `voices/polish.json`: read (`settings`) and written (`keep`), with the edits there are and the voices of the voice box by name. Used by
  `voices/polish.py`, `voices/record_page.py` and `blender/universe.py`; the app's own is `src/server/record/hear.ts`. Tested by `voices/test_polish.py` and `voices/test_record_page.py`.
- `filehash.py`: `sha1(path)`, a file's SHA-1 hex digest, read a megabyte at a time. Used by `film/land.py`,
  `higgsfield/upload.py`, `fal/fallib.py` and `blender/dialogue.py`.
- `scene_id.py`: scene ids as the Hitchcock Harness reads them (`S2`, `S2b`, and a part `S2.1`: a scene split off S2):
  the patterns, `is_scene_id`, `parse_scene_id`, `scene_sort_key` (S2 < S2.1 < S2.10 < S2b < S3). Used by
  `film/land.py`, `takes/record_sent.py`, `prompts/check.py`, `script_md.py`, `edit/first_cut.py`, `previz/timing.py`;
  tested by `test_scene_id.py`.
