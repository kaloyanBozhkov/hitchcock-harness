# tools/voices

The voice scripts. On a Higgsfield film they call no service: every paid voice job (a voice from the face, a variant of a
preset, a saved voice, the spoken lines) is a Higgsfield call Alma makes through the `higgsfield` MCP server, and these
scripts handle the files before and after. On a Blender film the paid voice jobs go through fal.ai (`fal_tts.py`, On
fal.ai below). Word times come from Whisper on this Mac (`tools/lib/stt.py`, free). The rules are in
`flow/Flow v3.5 - 3 Voices and video elements.md`.

A pick is recorded, never saved: `cast.json` holds the picked preview file and the user's words. The video model learns
the voice from the element line cut from that preview. A voice is saved on Higgsfield (`create_voice_from_confirmed_audio`)
only when a later job must speak new words in it, and then `pick.py --voice-id` records the saved voice. Old `cast.json`
entries (a voice id and no preview) read as before.

On a Blender film a character can also speak with a person's own recordings, with no AI voice at all (Own recordings,
below).

Run from the studio folder with the film folder in `FILM` (or `--film <folder>` on any script):

```bash
FILM=$PWD/assets/films/<film> .venv/bin/python tools/voices/<script> ...
```

## Per film

Copy `spec_template.py` to `$FILM/voices/spec.py` and fill it from the locked script: `TITLE`, `SPEC` (per character:
name, brief, instruction, candidate text, sample lines), `LINES` (id, character, tags, parts), `GAP`, `BEAT`,
`GAP_BEFORE`, `TEMPO`, `EQUIV`, `ALLOW_EVENTS`. Update a line there whenever `takes.py` or `speed_up.py` changes its
recording, so the spec matches the file.

## Scripts

| Script | Command | What it does |
|---|---|---|
| `hf_candidates.py` | `hf_candidates.py add <CID> --round r1 --kind preset\|face\|variant --file <audio> [--voice-id ID] [--voice-type preset\|element] [--job ID] [--instruction '…']` · `hf_candidates.py list` | records one candidate Alma made: copies it to `voices/options/`, measures pitch and length, writes `voices/options.json` (the round's text from `spec.py`) |
| `pick.py` | `pick.py C01 3 --note '…'` · `pick.py C01 --preview FILE --note '…'` · `pick.py C01 --voice-id ID --voice-type preset\|element --source '…'` · `pick.py C01 --own --note '…'` | records the pick in `voices/cast.json` (the preview file and the user's words) and the chosen option in `voices/options.json`; `--preview` records any preview file (another character's option, a library voice's preview); `--voice-id` records a voice saved on Higgsfield, or a preset; `--own` marks a character as speaking with own recordings |
| `element_line.py` | `element_line.py C01 [--option N \| --preview FILE] [--dry-run] [--force]` | cuts "This is how I look and this is how I sound." from the picked candidate (the chosen option, else the preview in `cast.json`) by its word times → `cast/<CID>-<name>/voice/element-line-5s.mp3` (+ `-raw.mp3`), its entry in `voices/element-lines-5s.json` |
| `fal_tts.py` | `fal_tts.py preview quote <CID> --round r1 --voice <endpoint>#<voice> …` · `clone quote <CID> --from <file>` · `record quote [<CID> …] [--redo V05 …] [--dry-run]` · `run --quote <QID>` · `voices` | a Blender film's voices on fal.ai (On fal.ai, below) |
| `record.py` | `record.py [--todo] [--redo V05 …] [--changed] [--read [--take N]]` | builds every line from its raw takes in `audio/raw/<VID>-<name>-<part>.mp3`: checks the words, cuts a line out of a take with context, joins parts, trims, applies `TEMPO` → `audio/lines/`, `audio/lines.json`, `audio/table-read-vN`; `--todo` lists the takes still to speak |
| `own_voice.py` | `own_voice.py <recording> [--lines V05 …] [--character C01] [--how raw\|clean\|studio] [--said V05]` | a person's own recording as a character's lines, found in it by their words (Own recordings, below) → `audio/own/`, `audio/raw/<VID>-<name>-<n>.own.wav`, then `record.py` |
| `polish.py` | `polish.py check <recording>` · `preview <recording> [--line V05] [--how studio]` · `choose V05\|C01 raw\|clean\|studio\|default` | the standard edit of an own recording: is it good enough, before and after to hear, and which edit a line gets (The clean-up, below) → `voices/polish.json` |
| `voice_box.py` | `voice_box.py install` · `voices` · `say <in> <out.wav> --as <voice>` · `measure` · `check` · `remove` | a person's line in another voice, made on this Mac (In another voice, below) |
| `record_page.py` | `record_page.py make [--own C01 …] [--goes-on alma\|director] [--talk <slug>]` · `check`, `file` (the app's) | the list a person records their lines from on their phone, and its link; then what they sent, filed (The record page, below) → `voices/record/` |
| `talk.py` | `talk.py new --title "…" [--ask "…" …] [--language en\|bg] [--slug …]` · `list` · `hear`, `write` (the app's) | a talk: what the owner tells their phone before there is a film; its folder and its link; then written down (A talk, below) → `assets/talks/<slug>/` |
| `talk_lines.py` | `talk_lines.py cut --line V05` (the app's) | a line the person said in a talk already, cut out of it (Lines out of a talk, below) → `audio/own/V05-talk-1.wav` |
| `takes.py` | `takes.py V17 --add A <file> --add B <file>` · `takes.py V17 --choose A --note '…'` | alternative deliveries of one line, checked and trimmed; then the pick becomes the line |
| `speed_up.py` | `speed_up.py V04 --factor 1.15` · `--target 5.1` · `--all --factor 1.2` | `atempo` (pitch kept), re-checked by transcript, original kept |
| `emphasis.py` | `emphasis.py V17 --word any` · `emphasis.py take.mp3 --word face` | per-word level and pitch: where the stress falls |
| `pad_short.py` | `pad_short.py [--min 2.0] [--to 2.6]` | padded copies of lines under 2 s for Seedance → `audio/padded/` |
| `measure_speech.py` | `measure_speech.py` | speech edges, level and pitch of every line; outliers per character |
| `measure.py` | `measure.py FILE …` (no `FILM` needed) | length, speech edges, median pitch, level |
| `film.py` | library | film folder, `spec.py`, `lines.json`, snapshots, transcript folding, Whisper word times, ffmpeg helpers (`trim`, `atempo`, `concat`, `silence`, `dur`) |
| `spec_template.py` | copy to `$FILM/voices/spec.py` | the per-film tables, with a made-up example |

## Own recordings

A person records a character's lines, on a phone or anywhere, and the film uses the recording. No voice is made, nothing is
quoted or paid, and the recording never leaves this Mac: Whisper and ffmpeg run here. Only `fal_tts.py change` sends a cleaned-up
line out, after a go (In another voice, below). Another character in the same scene can have an AI voice.

```bash
# once: Agnes speaks with own recordings (the user's words go in the note)
.venv/bin/python tools/voices/pick.py C01 --own --note 'The user, <date>: "I will say her lines"'
# the lines still to record, to read from
.venv/bin/python tools/voices/record.py --todo
# hand a recording in: one line, or several in one go, in any order
.venv/bin/python tools/voices/own_voice.py ~/Downloads/kitchen.m4a               # all the lines still to record
.venv/bin/python tools/voices/own_voice.py ~/Downloads/one-line.m4a --lines V05  # only some of them
```

- **The file** can be m4a, mp3, wav, ogg or opus (a chat's voice note): anything ffmpeg reads. A file attached to a message in
  the app is not in the film folder: it is in the app's `harness/uploads/<thread>/`, and the message names its full path.
  Give that path. The recording is copied to `audio/own/` and neither copy is ever changed or written over.
- **Which lines** are in it is told by the words: every line of the characters marked as own is looked for (`--lines` or
  `--character` narrows what is filed). A line said more than once is taken from the last time. Words that are no line
  ("okay, next one") are left out when there is a pause of 0.35 s or more around them, and the run names them. But speech that
  goes on within a second after a line that was named, or that is followed by a long pause, may be the end of the sentence
  ("under the mat, the red one"): the line is then shown as said in other words.
- **Other words are never used.** The run prints the script's version and the recording's, and leaves the line as it was
  (exit 1). The person chooses: keep the recording (change the line in `voices/spec.py` and `script.md`, then run the same
  command again) or record the line again. With few or no words in common, a line is still told by its place between the
  lines around it. The tool never edits the script. When Whisper only misheard a name, and the
  person says so, `--said V05` files the stretch that was shown for the line, and nothing else, for exactly the script's words
  of now (what was shown is kept in `audio/own/<recording>.shown.json`). The film's own spellings go in `EQUIV`.
- **The same words in another spelling are the same words** (`film.py` `canon`, `as_written`; the record page's check uses them too): 0 to 99 in
  digits and in English or Bulgarian words, a "%" ("percent", "процента"), a range ("1 -4" is "one to four", and "one four" is not), a year in English ("2015", "twenty fifteen", "two thousand and fifteen"), contractions ("I'm", "I am"; "don't", "do not"). None of these need `EQUIV`: that is for a name that Whisper keeps misspelling, and for numbers from 100 on ("100": "a hundred"), one word a key. An "um", "uh" or "ъ" right before a line is left out of it, and so is a "Thank you." at the end that Whisper
  wrote over silence. Everything else is asked about: "gonna" for "going to", "една" for "един", an "um" inside the line.
- **Nothing is passed over.** The lines named, or with none named every line of theirs that has no recording yet, are the
  ones the person was meant to speak: each one that was not filed is named, and the run ends with exit 1. So when only some
  lines were recorded, name them with `--lines`.
- **What is done to the sound:** the ends are trimmed (0.1 s before the first word, 0.35 s after the last), the recording is
  cleaned up (next heading), and the line is made as loud as the film's AI lines are in the middle case (-20 dBFS over the voice
  when there are none), its peaks under -1 dBTP. When AI lines come later at another loudness, `record.py` brings the
  recordings along. Speed, pitch and pauses are the person's: no `TEMPO`, no `BEAT` (a line with a written (beat) is recorded
  in one go), and `speed_up.py` leaves these lines alone.
- **The scene follows the recording.** `lines.json` has each line's real length and first and last word, as for any line, so
  the scene script times its shots from them, `dialogue.py` places the lines and `lipsync.py` moves the mouth, all as they do
  for an AI voice.
- **Refused for such a character:** `fal_tts.py` (a round, a clone, takes, and a quote made before that was not sent yet),
  `hf_candidates.py add`, `element_line.py` and `takes.py`. Only on a Blender film: on Higgsfield the video model speaks the
  lines, and the recording would have to be sent to it.
- **Back to an AI voice:** pick one as ever (`pick.py C01 3`). The recordings stay, and the row keeps the change in `history`.
- **Another language than English:** `LANGUAGE = 'bg'` in `voices/spec.py`, or per character (`{'C01': 'bg', 'default':
  'en'}`). Whisper then uses a model of many languages, `large-v3-turbo`, which the first such run downloads (about 1.6
  GB; free, on this Mac). In a trial with eight Bulgarian lines in a computer voice it wrote five exactly and one word
  wrong or split in each of the others (`medium` got four, `small` two), so expect to use `--said` now and then. A
  recording holds one language: with characters in two, name one (`--character`). `lipsync.py` follows the sounds of
  another alphabet by itself; for a Latin one give it `--phonetic`.
- Whose voice it is matters: record yourself, or someone who has said yes to it. No copy of a person's voice is made.

### The clean-up

`polish.py` does what a sound editor does by hand, with ffmpeg's own filters, in three edits:

| Edit | What it does |
|---|---|
| `raw` | as recorded: trimmed, and as loud as the film's lines |
| `clean`, for every line unless another is chosen | also: overloaded peaks rebuilt, the rumble under 80 Hz cut, clicks and mouth sounds taken out, a mains hum and the room's steady noise taken down (up to 16 dB) |
| `studio` | also: a little less mud (200 to 400 Hz) and more presence (3 to 5 kHz), hard s sounds softened, loud and soft words nearer to each other (3:1), with breaths and pauses held down. All of it is left out when noise is still near the voice |

- **The settings follow the recording.** The noise is measured in its pauses, in 15 bands; a step with nothing to do is left
  out, and the run and `lines.json` (`takes[0].polish`) say which were done, and the noise under the voice before and after.
- **Choose:** `own_voice.py … --how studio` for the lines handed in, or later `polish.py choose V05 studio` (or `C01`, for all of
  a character's lines), then `record.py --redo V05`. No new recording is needed: the edit starts from the file in `audio/own/`
  each time, which never changes. The choice is kept in `voices/polish.json`, `{"C01": "studio", "V05": "raw"}`: a line's own
  first, then its character's, then `clean`. A file with a mistake in it stops the run with a word: it is never passed over or
  written over.
- **The length and the word times are the same in all three,** so the scene, the shots and the mouth stay as they are.
- **Hear it first:** `polish.py preview audio/own/<recording> --line V05 --how studio` makes `before.wav` and `after.wav`, equally
  loud, in the app's harness folder (kept 14 days, never in the film), and prints where they are. `after.wav` is made by the
  function that makes the film's line: once the line is filed, it is the same file. `in_film` says whether the film has that edit
  now.
- **Is the recording good enough?** `polish.py check <recording>` answers `good`, `fine` or `again` with one sentence for the
  person and the numbers. `again` is too loud for the microphone, very quiet, noise nearly as loud as the voice, or no voice.
  An echoing room is only a hint: it is read from how fast the ends of the words fall away. Noise is told from the pauses, so
  nothing is said of it when there is none.
- **A knock is no speech:** the tap on Record or on Stop, a short sound with a pause between it and the voice, does not make the line longer, and is
  cut from the room the line keeps around it. Only a sound under 60 ms goes, or one under 80 ms without a pitch, and never one that Whisper heard
  a word in. That it heard none proves nothing: it leaves out an "uh" and a stammer.
- **What it cannot do:** take an echo away, or take out sounds that come and go, such as a car or another voice.

### In another voice, on this Mac

The voice box says a person's line again in another voice: their acting, timing and feeling stay. It is free, and nothing is
sent anywhere. It comes after the clean-up, for all of a character's lines.

```bash
.venv/bin/python tools/voices/voice_box.py install      # once: asks first. About 2.5 GB, on a Mac with Apple silicon
.venv/bin/python tools/voices/voice_box.py voices       # the voices, and where each is from
.venv/bin/python tools/voices/polish.py preview audio/own/<recording> --line V05 --voice warm-girl     # hear it first
.venv/bin/python tools/voices/polish.py voice C01 warm-girl      # or own: the person's own voice again
.venv/bin/python tools/voices/record.py --redo V05 V07            # builds the lines again (polish.py voice names them)
```

- **The choice** is in `voices/polish.json` beside the edit: `{"C01": {"how": "studio", "voice": "warm-girl"}, "V05": "raw"}`.
- **A character that isn't in that file** has no choice yet, and gets the voice its universe has for it with the next `record_page.py make` (The record page, below). `voice C01 own` is a choice, too, and is written
  down with its edit: `"C01": "clean"`. `choose C01 default` after it takes that back.
- **The length stays, and the sound is laid where the line's was,** so the scene and the shots stay as they are.
- **The mouth** goes by the line in the person's own voice, `audio/plain/<VID>-<name>.wav`, which `lines.json` names as `plain`: it is
  said at the same moments, and heard more clearly. When a voice was chosen for a line that a scene has already, run `dialogue.py`
  and `lipsync.py` for the scene again.
- **Whisper checks the words.** With other words, the line is tried once more. With other words again, or when the voice box fails,
  a new recording is in the film in the person's own voice, marked to check, and the run says why; `--redo` has other goes at it.
  `takes[0].polish` has `said_as`, and then `other_words` or `no_voice`. A line that is in the voice already, from the same
  recording, stays as it was: marked to check, with `not_built` (the edit that was wanted, and why not). `tries` has what is known
  of each edit: the seed that was right goes first the next time. `--changed` leaves it, `--redo` tries again. A preview is checked in the same way.
- **How long it takes** differs from Mac to Mac: `voice_box.py measure` tries the graphics chip and the processor, and the quicker one
  is used from then on. The model is loaded once for all the lines of a run, and one run at a time uses it.
- **Where it lives:** `voice-box/` in the app's harness folder. `voice_box.py remove` takes it off again; the lines it made stay.
- What it is made of, and the licences: `tools/voicebox/README.md`.
- **A line filed before there was a choice** is built as it was then, until an edit is chosen for it (or for its character), or
  its recording is handed in again.
- After a change to a setting: `fixtures/polish/measure_polish.py`, which prints a table of what each edit does to speech in eight
  made rooms, and what Whisper hears in it.

## The record page

A page of the app for the person's phone, `/record/<film>`: every scene with its picture and who is in it, and every line with
its feeling, theirs large, to record, hear, record again and send. It can be made once the script is locked and `LINES` in
`voices/spec.py` is filled; a picture shows
once the film has it (the place's picked background, else the characters from the front).

```bash
python3 tools/voices/record_page.py make --film $FILM --own C01     # any python3 will do: no numpy, no ffmpeg
```

- **It writes** `voices/record/sheet.json` from `script.md` and `voices/spec.py`, and prints the link. The app reads that file and
  never runs `spec.py`. The link opens on the phone when the app was started with
  `npm run dev:remote`, or when `HARNESS_PHONE_URL` is set (the app's README, Your phone).
- **Run it again** when a line, a scene or a name changed; the link stays the same. Until then the page says that the script
  changed. `--own`, `--goes-on` and `--talk` are kept from the last run when they are not given.
- **The two files have to hold the same lines,** word for word (as `record.py` compares them), by the same speaker, in the same
  order. Each one that differs is named, nothing is written, and the run ends with exit 1. Never mend it by changing the locked script
  without the user's word.
- `--own C01` says who the person speaks on the page; it writes nothing in `voices/cast.json`, so `pick.py C01 --own` is still what
  makes it so in the film. A character marked there is theirs on the page anyway.
- **A film in a universe** (`tools/blender/universe.py voice`) needs no `--own` for the characters who have a voice there: they are the person's to speak, and start with that voice and its edit, written into `voices/polish.json`
  as if chosen on the page. The run says who got which, and who has none there. Whoever has a choice in the film already keeps it, also an AI voice picked for it (`voices/cast.json`) or that its lines are built with, and so does whoever has a
  recording in it; the page offers the universe's with one press. When one of the film's files can't be read, nobody gets a voice, and the run says which file.
- **With `--own`,** nobody else is the person's: name all of them, also those with a voice in the universe, when they speak one more who has none there.
- **In a film from before this,** Me pressed on the page after another voice left no trace: such a character counts as one with no choice yet, and the run says it when they get the universe's.
- `--talk 2026-12-29-k7qd`: the film is made from that talk, and what the person said there needs no recording (Lines out of a talk, below).
- `--goes-on` says who goes on once the lines are in: `alma`, or `director` for a film made from the chat.
- `sheet.json`: `scenes[]` (`id`, `title`, `place`, `happens`, `people`, `lines[]` with `id`, `character`, `feeling`,
  `gap`: seconds from the last word of the line before to its first, `words`, `fold`: the words as they are compared, and `read`: with
  their `(beat)`s and `[directions]`; and `talk`: `recording`, `part`, `first`, `last`, `start`, `end`, the place of a line that is in the talk, and `why` when it is to be recorded all the same), `characters[]` (`id`, `name`, of those who speak `language`, and `member`: who they are in the film's universe), `own`, `goes_on`,
  `equiv` (`EQUIV`), `sums` of the two files, `made`, `version`.
- **What they send** the app files by itself: it writes `voices/record/submitted-<n>.json` and runs `record_page.py file --submission <n>`,
  which hands each recording (`audio/own/V05-page-<n>.m4a`) to `own_voice.py` and writes `voices/record/filed-<n>.json`, after each line and
  with `finished` at the end. Whoever goes on with the film reads that file: for each line its `state`, `in` (with `file`, `seconds`,
  `speech_start`, `speech_end`, `transcript`), `mine` (their own words are to stand, below), `words` (`script` and `heard`; not used), `nothing` (no speech in it) or `failed` (`why`); `missing`, the lines still to
  record; and `ai`, the characters the person wants an AI voice for after all.
- **Each recording is checked as it comes up** (`record_page.py check --take <file> --line V05`, which the app runs): against the list's words, never with
  `spec.py`. The person is asked when they said it differently. "I did say the script" is filed with `own_voice.py --said`, when what is heard at filing is what
  they were shown; else they are asked again.
- **"Change the script to my words"** is their yes to those words, for that line only. `filed-<n>.json` then has `state` `mine`, `script` (the words of now), `heard` (theirs,
  as Whisper wrote them: mend a comma or a capital, never a word) and `at`, the line of each file where they go (`{"script.md": 31,
  "voices/spec.py": 12}`). Put them into both, `script.md` as a new version, and run `make`. The page then has the same recording as right, and it goes in with
  their next Send; on the Mac, `own_voice.py <recording> --lines V05` files it at once. Nobody records it again.
- **How it sounds** is chosen on the page too, and kept in `voices/polish.json` (The clean-up, above). A line that is in the film already the app builds again with
  `record.py --redo`: its sound changes, its length and word times do not. So a clip made from the line before has the old sound, until its dialogue track is made again.
- **Sounds like**, under it: the person, or one of the voice box's voices (In another voice, on this Mac, above), when that is on the Mac. It is not offered otherwise.
- `sounds` in that file: their lines that are only a sound ("[laughs]"). The page cannot record one, and nothing waits for it, but it is still to be made.
- **One run at a time writes `audio/lines.json`:** `record.py`, `takes.py`, `speed_up.py`, `pad_short.py` and `measure_speech.py` wait for each other and for a filing (`film.py`
  `lock_lines`), and say so.
- Not for an episode of a series, nor for a film that is not on Blender (exit 1).

## A talk

The owner tells something on their phone, in parts, before there is a film (the app's `/talk/<slug>`).

```bash
python3 tools/voices/talk.py new --title "How we met" --ask "Where did it begin?" "What do most people get wrong?"     # any python3
python3 tools/voices/talk.py add --talk <slug> memo.m4a     # a recording made elsewhere (m4a, mp3, wav, webm) becomes the next part
python3 tools/voices/talk.py seen --talk <slug>     # when sound is missing: what the phone did with the screen and the microphone, and why each recording ended
python3 tools/voices/talk.py list     # title, day, how much there is, state and link of each talk
```

It makes `assets/talks/<slug>/` with `talk.json` (`title`, `ask`, the prompts shown while they record, `language`) and prints the link. The
rest of the folder is the app's, and only to be read:

- `recordings/P02-1.m4a` (`.webm` from Chrome, `.mp3` or `.wav` when it was made elsewhere): part 2 as it came. Recorded again it is `P02-2`. None is ever changed or deleted. When a
  recording was cut in the middle of a block, what came after its last whole one stands beside it as `P02-1.tail`.
- `page.json`: `parts[]` in order, each with `counts` (the recording that counts), `out` (left out), and `recordings[]` with `file`, `seconds`,
  `language`, `at`, `cut` (cut off: a call, the lock screen, a lost page), `mends[]` (words the owner put right on the page: Whisper's words `from` to `to`, which
  `was`, said `at` that second, are `text`; written down anew, a mend goes with its word, by the time, and `transcript.md` names one whose word is gone); and `done`, once the owner said so.
- `transcript.md`: to read. A heading a part ("Part 2 (P03)": the number on the page, which counts all parts, and the id, which can have gaps), the time at each paragraph (`[3:12]`, from the start of its part), `(?)` after a word Whisper was unsure
  of (under 0.35: 1 word in 100 of a clear reading), and at the top whether the owner is `done` and all of it is there (`complete`).
- `transcript.json`: the same for tools, each word with its number, start and end, what Whisper `heard` where the owner put it right, and the parts the owner left out apart (`left_out`). `talk.py`'s
  docstring has the fields.
- `recordings/P02-1.stt.json`: what Whisper wrote, untouched. A word with `second` came from the second try: where somebody clearly speaks and
  Whisper wrote nothing for 3 s and more, it hears that stretch again in pieces of 7 s at most, and a piece it is sure of counts. Beside it `invented`, the words nobody said ("Thank you." over silence or a beep; not in the
  transcript, which says how many were left out and where), `without_words`, the stretches of 3 s and
  more where somebody clearly speaks and that gave nothing either (both transcripts name them at their place), `times`, each word without the silence next to it, over which Whisper stretches it, and `rests`, where the voice rests. `P02-1.hearing.json`: how far a run
  is, or why it did not work.
- `inbox/`: where `talk.py add` puts a file until the app takes it in; `<name>.txt` there says why one can't be used.
- `.incoming/`: what is still on its way, or went on after its end. `<id>.refused.m4a` is something that came and was no sound recording, and
  `aside/` has sound that belongs to nothing; the app takes a file away only when a kept recording holds the same bytes. Put nothing in here: a
  sound file whose name could be a recording's id (8 to 64 letters, digits and dashes: `interview-1.m4a`) becomes a part after 10 minutes, any
  other name is left alone.

The app has each part written down by itself (`talk.py hear`, on this Mac, free). By hand: `.venv/bin/python tools/voices/talk.py hear --talk <slug>
--take P02-1 --again`. In another language than English the first run fetches a model of 1.6 GB, and only with 5 GB free.

The folder is named after the day and four letters, never the title: a folder's name stands in logs. The app reads and writes nothing
through a link in it, so put files there, not links.

What is said in a talk stays there: never into the repo, an issue or a log.

### Lines out of a talk

```bash
python3 tools/voices/record_page.py make --film $FILM --own C01 --talk 2026-12-29-k7qd     # prints which lines are in the talk, and which are to record
```

- **Which lines:** those the person speaks that the talk has word for word, as `own_voice.py` compares words, in a part that counts and in the
  character's language. One word changed, and the line is to be recorded. An "um" that Whisper wrote down makes it another line; one that it left
  out is heard, so listen.
- **Only where it can be cut out cleanly** (`talk.py` `span()`). The voice has to rest at both ends: a full stop and 0.15 s of quiet, or a comma and 0.25 s; the cut is in the middle
  of that rest. And nothing may be in the line that nobody knows of: more than half a second of sound without a word (Whisper leaves out speech now and then, and says
  nothing), or a pause of more than 1.5 s. Else the line is to be recorded: `make` names it with its place and says why, and so does the page, with Listen. Another
  passage may do: whole sentences mostly can be taken. Said twice, the last one that can be cut out counts.
- Why so strict: Whisper's own times are more than 60 ms off at a third of the words that run on, and without a stop or a comma every second pause was
  the wrong one, since it likes to put a "to" or a "by" before the pause that is said after it. Measured on twelve readers of LibriSpeech (LibriVox readings with
  known word times): 161 of 215 sentence ends were taken, 125 of 206 whole sentences, and of 524 ends one lost more than 20 ms of a word (21 ms). On 14 other readers, on whom nothing was set: 109 of 185 sentences, and one of 380 ends (64 ms). Free speech
  and other languages were not measured.
- **When the page is looked at,** the app cuts each one out (`talk_lines.py cut --line V05`), one after the other, and shows it as recorded: "From your talk. Keep
  it, or record it again." Send files it like any other. It never takes the place of something the person recorded, on the page or in a chat, also when that came
  later. A cut that was not sent yet goes when `make` finds the line elsewhere or not at all: its words changed, or the part was left out or recorded again. The talk is only read,
  and when it is gone, what was cut stays.
- The rests are written down with the words (`rests` in `recordings/P02-1.stt.json`). A part from before they were has none: they are measured when a line is cut out of it, and `make` says
  that the page will tell.

## Where a line's words start and end

`tools/lib/speech.py` finds the first and last word by the recording's own loudness and room noise, the same rule the mouth
cues use, so a soft first h, f or th is in and a breath on its own is not a word. On 90 lines of three speakers with known
times it starts 15 ms late in the middle case (9 in 10 within 45 ms); the fixed -38 dBFS line it replaced was 36 ms late
(9 in 10 within 77 ms). A first "s" with a stop after it ("school") can still be taken for a breath: the trim keeps it, but
the line is then placed up to 0.2 s early. Lines measured by the new rule have `"edges": "heard"` in `lines.json`. A line
from before has none, and `measure_speech.py` and `speed_up.py` go on measuring it by the old rule, so an old film keeps its
timing until the line is recorded again.

## On fal.ai

A Blender film's voices (or a film whose brief says `- Voices: fal`) are made on fal.ai by `fal_tts.py`, on the fal client
(`tools/fal/README.md`): every job is priced, quoted on a card (`at: voices`) and counted against the film's fal budget,
then run after its go with `fal_tts.py run --quote <QID>`. A Higgsfield-voiced film is refused (exit 2).

- `preview quote`: up to 6 presets a round (`fal_voices.json`: each endpoint's presets, how it reads tags and the
  settings it may be sent) speak `SPEC[<CID>]['text']`, one quote per endpoint; `--voice Aria` with no endpoint uses the
  default voice endpoint (`HARNESS_FAL_DEFAULT_VOICE`). `--set voice_setting.emotion=sad` adds a setting: only one the
  endpoint lists, a plain value (never a speed, a file, an input the client sets or a catalogue default).
  `run` records each through `hf_candidates.py`'s add: `kind` and `voice_type` `fal`, `voice_id`
  `fal:<endpoint>#<voice>`, a `fal` block (`endpoint`, `voice`, `settings`).
- `pick.py <CID> <N>` on a fal option copies the id, the type, the `fal` block and the endpoint's label (as `model`) into
  `cast.json`; `--voice-id fal:… --voice-type fal` records one from the library (never a `#ref:` voice). A pick
  saved to the library keeps its settings there (`voice.settings`), and a model's default voice takes them, but `--voice-id`
  does not: a fal voice reused on another film speaks with the endpoint's own settings.
- In a library model's bench (`FILM=<library>/models/<id>/bench`, one character, `C01`) a round makes the voices its owner
  chooses the default from, on the model's Workshop page. There is no script lock there, so every quote waits for the go
  on its card, whatever `--go` says, and a clone's first words are quoted on a card of their own. The page runs `pick.py
  C01 <N>` in the bench at the choice; the default voice itself is `meta.json`'s, with its settings
  (`tools/blender/README.md`, The default voice).
- `clone quote <CID> --from <file>`: a MiniMax clone of a candidate in `voices/options.json`, or of a library voice
  picked into `voices/options/`, of 10 s or more (never a recording of a person; `clone_source()` is that rule), then its first words in MiniMax Speech 2.8 HD as an option
  (`fal.clone_of`, `fal.clone_quote`). A Chatterbox candidate copies a file with `--voice …#ref:<file>`.
- `record quote`: the takes `record.py --todo` lists (or `--redo` lines), one quote per character per 20 takes, after a
  table of takes, characters and price per character and a total against the film's cap (each quote counts the ones
  before it; `--dry-run`: the table only). The picked voice and its settings are checked again first. `run` copies each take to
  `audio/raw/<VID>-<name>-<part><ext>` (`-t<N>-` before the part when the name is taken); then run `record.py`.
- `change quote V10 V11 --voice Jessica Will`: **in another voice, for money** (the voice box does it free, on this Mac). A person's own lines, spoken again by a voice changer with
  their timing and tone (ElevenLabs; `--endpoint resemble-ai/chatterboxhd/speech-to-speech` for Chatterbox). One request a line and
  voice, priced by the seconds sent. It takes only a built line with the clean or the studio edit, never a raw recording, and the
  card says that it leaves this Mac. fal deletes what it was sent and what it made within an hour, and the file that went up as
  soon as the job is done, or refused, when the key may (`assets:write`); so run it to the end in one go. Each line is read once,
  right before it goes, and must be what was quoted: one built again since stays here, the others go. `run` puts each voice
  beside its line, `audio/changed/<VID>-<voice>.mp3`, never over it, and `audio/changed/changed.json` has its length and word
  times against the line's.
- fal's files and receipts stay in `voices/fal/<QID>/`, with the plan of each quote in `voices/fal/<QID>.plan.json`.

## Files they write

- `voices/options.json`, by character ID: `name`, `options[]` (`option`, `round`, `file`, `f0`, `f0_element_line`,
  `seconds`, `brief`, `voice_id`, `kind`, `voice_type`, `job`, `instruction`), `rounds.<round>` (`design_prompt` = the
  candidate text, `brief`, `instruction`), `chosen` (`option`, `note`, `voice_id`, `voice_type`).
- `voices/cast.json`, by character ID: `name`, `preview` (the picked preview file), `voice_id` (only for a preset or a
  voice saved on Higgsfield), `voice_type`, `source` ("… option N …" marks the pick), `note`, `model`, and `history` when
  the voice changed (a saved voice is never lost). A character who speaks with own recordings: `voice_type` `own`, `source`
  `own recording`, `note`, and no `voice_id`, `preview` or `model`.
- `voices/element-lines-5s.json`: a list of `{character, name, option, voice_id, voice_type, note, raw, file,
  seconds_raw, seconds, transcript, f0, source}` (or a map by character ID, when the file already is one).
- `audio/lines.json`: one record per line (`id`, `character`, `file`, `text`, `transcript`, `verified`, `seconds`,
  `tempo`, `speech_start`, `speech_end`, `edges`, `takes`, picks under `note`, `chosen_take`, `alternates`, `previous`). An
  own recording's line has `own: true`, `level` (the loudness it was made for) and, in `takes`, the `recording`, `cut_from`,
  `cut_to`, `clean` and `said`.
- `audio/own/`: the recordings as they were handed in, each with Whisper's words beside it (`.stt.json`).

Every raw take stays in `audio/raw/`; a replaced line file is kept in `audio/takes/`, and `lines.json` is snapshotted in
`audio/history/` before a run changes it.
