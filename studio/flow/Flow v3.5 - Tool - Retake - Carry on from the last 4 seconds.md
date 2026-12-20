---
tags: [ai-filmmaking, film-flow, film-flow-v3-5]
version: 3.5
chest: retake
tool: carry-on
name: Carry on from the last 4 seconds
kind: method
does: Remakes a whole shot, cut to cut, by continuing the last 4 s of the shot before it, so the join does not show.
good_for:
  - a new delivery of a line, a face, a turn
  - a shot remade in the cut
  - a physical fault (a hand through a table, a prop that melts)
  - any retake no other tool fits (the default for now)
not_for:
  - a carry-on over 5 s (untried)
  - several videos, backward, a carry-on of a carry-on (untried)
  - a film on Muse Video 2 (`video_extend` in a film is not known yet)
needs:
  - the cut as it stands, to cut the last 4 seconds of the shot before so the join falls on the existing cut
  - the approved take's cut points (`cuts.py`) and its `transcript.txt`, for the span
  - the scene's last sent prompt, and the approved take's prompt and media lists
  - "beside the video, when sent: the character's video element (a sheet only for a character with none), a view of the place the camera turns to, a short clip of the character's own line (at least 2 s)"
cost: 12 for 4 s, 15 for 5 s (3 a second, 480p draft, Seedance 2.5); about 16 a second to finalize
go: As the drawer says.
status: default
experiment: no
seen_on: Seedance 2.5, a real film (Dec 2026)
models: [seedance-2.5]
uses:
  - "Flow v3.5 - 8 Redos#Frames and continuity"
  - "Flow v3.5 - 8 Redos#The shots after"
  - "Flow v3.5 - 8 Redos#Quote"
  - "Flow v3.5 - 8 Redos#Land"
  - "Flow v3.5 - Task - Putting takes into the cut#A long take and a carry-on"
---
# Flow v3.5 · Tool · Retake · Carry on from the last 4 seconds
The default retake for now; it may change after more retakes are compared.

## More on when to use it
- It replaces the whole shot, cut to cut, whatever the fault: for a physical fault too.
- It is outside the rule that a change which moves anyone or the camera goes through the previz first; a try by it that fails goes back through the previz ([[Flow v3.5 - 8 Redos#The previz for a move]]; [[Flow v3.5 - 8 Redos#Boards]]).
- Not tried yet, each an experiment if used: several videos at once as the thing to continue ([[Flow v3.5 - Tool - Retake - Several cuts continued in one go|Several cuts]]), continuing backward (`extension_mode: backward`), a continuation of a continuation, a carry-on over 5 s.
- **Not written** (say which way you took in one line, and in the take's `findings.md`): the shot before shorter than 4 s (what the 4 seconds are then); the shot before in another framing (the default opening says "the same close-up, the same framing"); a carry-on of exactly 5 s (only "over 5 s" is untried; a 5 s carry-on has worked, below).
  - The nearest ways, none of them a rule for this: [[Flow v3.5 - Tool - Retake - Pick-up from a real frame|Real frame]] (proven; the motion does not carry over the cut); [[Flow v3.5 - Tool - Retake - First and last frame|First and last frame]] (allowed beside this tool, an experiment); the last 4 s of the cut taken across the earlier cut, said in the one line (check which person the model continues); or ask on a card. For another framing, say where the video ends, then one camera move to the new framing (Evidence).

## Steps
The build sections it uses are printed below this page (frames and continuity, the shots after, the quote, landing, and how it goes into the cut). It skips the boards and step 8 of [[Flow v3.5 - 8 Redos]]; its references are only what step 3 below sends; its media list is written by hand ([[Flow v3.5 - 8 Redos#Media list]]): the 4 seconds as its one `video_references` entry, the parent's `previz_take` with the `"span"` of the shot. An untried variant runs as an experiment (the drawer).
1. **The span: the whole shot, cut to cut.** What the video carries before or after the shot is not part of it; the take is cut at the same points and filed the same way as the takes before it.
2. **Cut the 4 seconds**: the last 4 seconds of the shot before it, from the cut, so the join falls on the existing cut. Upload them (`upload.py`, [[Flow v3.5 - 8 Redos#Tools]]).
3. **Send** with `generate_video` on the default video model: `mode: video_extension`, `extension_mode: forward`, the 4 seconds as the one `video_references` entry, a 480p draft like every job (the call and its price: [[Flow v3.5 - 13 Services and costs]], the carry-on row; "Drafts only": [[Flow v3.5 - 0 Standing rules#Drafts only]]).
   - **No `start_image`**: the 4 seconds are where it starts.
   - **Beside the video, may go**: the character's video element (a sheet only for a character with none), a view of the place the camera turns to, and a short clip of the character's own line as `audio_references` for the voice.
4. **The prompt, by default**: open it with "Continue this shot without a cut, the same close-up, the same framing, light and background, for <n> more seconds", then say where the video ends, then the action and the line in plain words. Write what happens, not a ban. The open alternative is the shot's own block of the last sent prompt, word for word (Open, below).
5. **What comes back** is only the new seconds, starting on the frame after the given video ends.
6. **Before sending**:
   - the prompt diff ([[Flow v3.5 - 8 Redos#Checks of the prompt]]) is open for a carry-on, because its prompt's shape is open;
   - `check.py` ([[Flow v3.5 - 8 Redos#The pre-submit check]]) has no marker for a carry-on and has not been run on one. Run it, and report any STOP that comes only from the carry-on's shape rather than reshaping the carry-on to pass.
7. **1080p**: it finishes like any draft ([[Flow v3.5 - 10 Finish and 1080p]]).

## How to check
- The redo checks after landing ([[Flow v3.5 - 8 Redos#Checks after landing]]; the lock frame pair at the join).
- In the cut it replaces the take from the join on; its start cannot be trimmed without losing the join.
- Whether the voice sample was followed is judged by ear.

## Evidence
- **A one-word reply** (Seedance 2.5, Dec 2026): against the same moment remade from its start frame and from its first and last frames, this way gave the strongest face, went into the cut and was finished at 1080p. The word came late, 3 s in; the voice had no reference (that try sent the video alone). Judged from frames, not heard.
- **A 5 s carry-on of a question, the same film**: 15 credits, sent with a still sheet, a view of the place and 2.6 s of the character's own line as `audio_references`; his hands came out in the same guard, which a separately made shot had got wrong. First take used. (A sheet beside the video was the way then; the rule now is the element.)
- **1080p**: the carry-on finishes like any draft and matched its draft frame for frame.
- **Muse Video 2** (not a rule): two `video_extend` tests gave the new part only and took one video, no picture or voice sample; `video_extend` in a film is not known yet ([[Flow v3.5 - Task - A film or a take on Muse Video 2]]).

**Open** (your judgment on each, said in the one line):
- Which of this tool and [[Flow v3.5 - Tool - Retake - First and last frame|First and last frame]] makes the better retake.
- Whether the fed 4 seconds are upscaled first or sent as the 480p they are (the drawer's upscale rule names pictures; this is video). No rule yet: it is to be tested, one retake both ways, compared in the film, and a comparison runs only when the user asks for it (the drawer, The go).
- The prompt's shape: the default opening (step 4), or the shot's own block of the last sent prompt, word for word.
- The face reference: the character's element beside the 4 seconds, or not; the 4 seconds are its one video reference.
- `check.py` has no carry-on marker yet (a tool change, for `flow-fixes.md` when it is asked for).
