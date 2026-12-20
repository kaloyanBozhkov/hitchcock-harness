---
tags: [ai-filmmaking, film-flow, film-flow-v3-5]
version: 3.5
chest: retake
tool: edit-mode
name: Edit mode
kind: method
does: Sends the shot itself to the model's edit mode, with words that keep everything and change one thing.
good_for:
  - one small change to a shot said in words (a gesture)
  - on Muse Video 2, an object put in, from a still made first
not_for:
  - on Seedance 2.5, a change that needs a real object shown
  - the edited picture laid under the old sound
  - one object replaced in a finished shot (Object replacement)
needs:
  - the shot cut out of the take as a new file of at least 4 s (Muse Video 2)
  - for an object put in, a still of it in the scene's material and light
cost: About 14 for a 4 s shot on Seedance 2.5 (billed by the clip); about 1 a second on Muse Video 2
go: As the drawer says. On Muse Video 2 every try keeps the spend gates.
status: tried
experiment: yes
seen_on: Seedance 2.5, a retake test (Dec 2026, lost); Muse Video 2, three edits on a real film (Dec 2026, none a drop-in)
models: [seedance-2.5, muse-video-2]
uses:
  - "Flow v3.5 - Task - A film or a take on Muse Video 2#The facts of the model"
---
# Flow v3.5 · Tool · Retake · Edit mode
One tool with a section per model: choose it by the fault, then follow the section of the model the job goes to. Muse Video 2 only when the user names it ([[Flow v3.5 - Card]], rule 5; [[Flow v3.5 - Task - A film or a take on Muse Video 2]]). The Muse model's facts (720p only, no draft mode) are printed below this page.

## More on when to use it
- On Muse Video 2 it is the way for one small change to a shot: edit the shot rather than make a new take, since a take asked again with one part changed comes back as a different take (the Muse page).
- The edit may remake or retime the sound, so the edited shot is laid with its own sound (step 5 below).
- On Seedance 2.5 it cannot be shown a real object; it was tried once and lost.
- **Each use runs as an experiment, on both models**, Seedance 2.5 and Muse Video 2: its plan before and its result after ([[Flow v3.5 - 8 Redos#Experiments]], printed with the drawer), and say in the one line that it is being tested.
- Not for replacing or changing one object inside a finished shot: [[Flow v3.5 - Tool - Retake - Object replacement on Happy Wan|Object replacement on Happy Wan]].
- **The go on Muse Video 2**: as for any redo. A redo the user asked for is its own go, a job under 20 credits that serves an ask needs no go, a take of 20 credits or more keeps its gate (the drawer, The go).

## Steps
From [[Flow v3.5 - 8 Redos]] it uses its own `FIX-<name>` folder and name and the whole shot as its span ([[Flow v3.5 - 8 Redos#The span]]), the frames and continuity sheet ([[Flow v3.5 - 8 Redos#Frames and continuity]]), then the quote to the place in the cut. It skips the boards, step 8 and the reference set (no face reference): its one video is the shot itself. No media-list marker or `check.py` path is written for this tool.

### On Muse Video 2 (`video_edit`)
1. **Edit the shot rather than make a new take** for one small change (a gesture, an object put in).
2. **Cut the shot out of the take** as a new file of at least 4 s. Send it as the one video reference, with `model: muse_video_2_0`, `mode: video_edit` and the duration the next whole second at or above the file's length. **No `draft`, no `resolution`**: Muse renders 720p only and has no draft mode (the model's facts, printed below; check them with `models_explore` before the film's first job on it).
3. **The prompt**: "Edit this video. Keep everything exactly as it is: <the people, faces, clothes, place, light, framing, camera, movements and timing, the same spoken words in the same voices, the same sounds>. Change one thing only: <the change, written as what happens>. Nothing else changes."
4. **An object to put in is made first as a still** in the scene's material and light ([[Flow v3.5 - 4 Locations and props]]), and that still goes in as an image reference, upscaled to about 4K first ([[Flow v3.5 - Task - About to send paid videos]], step 3). Never feed raw artwork: a raw cartoon mark came out glossy and painted (seen on Muse Video 2).
5. **Lay the edited shot with its own sound**, never as picture alone under the old sound. The edit may change the sound: it may remake it (a slower line, a higher voice) or keep it but stretch a pause and move the lips to match (seen on Muse Video 2). Its last word may end later than in the source, so the clip may need to run some frames longer: keep it to the end of that word and its tail ([[Flow v3.5 - 9 Edit]], step 3), and trim the frames that run past the source's length.
6. **Then** the set-up card, the gate, land, the keeper and the place in the cut: [[Flow v3.5 - 8 Redos#Quote]] to [[Flow v3.5 - 8 Redos#Keeper and place]].

### On Seedance 2.5
1. The flow writes only one row for it: one small change said in words; it cannot be shown a real object; about 14 credits. Its arguments and prompt form are not written. The one test's prompt opened "Edit this video and change one thing only: … Keep everything else exactly as it is: …" (not a rule).
2. **Then** the quote to the place in the cut, as an experiment ([[Flow v3.5 - 8 Redos#Quote]] to [[Flow v3.5 - 8 Redos#Keeper and place]]; [[Flow v3.5 - 8 Redos#Experiments]]).

## How to check
- Check the result against its source, frame by frame and word by word.
- The sound: remade or kept with a stretched pause and the lips moved to match; listen for both.

## Evidence
- **Seedance 2.5, a retake test** (Dec 2026): the untouched shot and the prompt in the edit mode, 14 credits, billed by the clip; lost to [[Flow v3.5 - Tool - Retake - First and last frame|First and last frame]].
- **Muse Video 2, three edits on one film** (Dec 2026), each 5 s, none recorded as an experiment:
  - words only, to fix the hands: the hands right; the sound remade, slower and higher, so not a drop-in under its own sound;
  - a sign put in from the raw cartoon artwork fed as it is: came out glossy and painted; the sound kept with a stretched pause and the lips moved to it;
  - the same sign made as a picture first: the right material (weathered wood), too big, the shot retimed.
- **Muse Video 2 with a grey box**: [[Flow v3.5 - Tool - Retake - Grey box plus a picture|Grey box]], the bag test.
- Not written: a shot shorter than 4 s for an edit (the file must be at least 4 s; what else it then holds). Say which way you took in one line.
- Left out, waiting for tests the user has not asked for: the model guide's plain edit wording against this keep-everything form, and its keep-the-audio line.
