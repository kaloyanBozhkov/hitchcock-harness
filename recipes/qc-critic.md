# QC critic · the recipe

Alma reads this file when a QC round is due and hands the brief below to one sub-agent. A round is due in two ways: by itself, with nobody asking, as soon as a generation's previz and boards are made and again on each scene prompt before the video gate (the stage notes say so); and whenever the user asks ("Run QC on <target> …", "Run QC round n on <target> …"). The harness only reads what the critic writes; it never grades anything itself.

A finished take made in Blender has its own part, "A Blender take", at the end: read that part and paste its brief, not the one below.

## How Alma spawns it

- Tool: Agent. `model: "opus"`, `run_in_background: true`. Description: `QC · <target>` (the task card then reads `Alma › QC · <target>`), for example `QC · S1 boards v4`.
- One critic per artefact and round. Alma does not wait on it: she says in one line that round n is running and carries on.
- The 480p of a cut is made only when asked for. For the `cut` stage, when `cut/renders/v<n>-proxy.mp4` of the version to grade is not there, Alma asks for it (the empty `cut/renders/v<n>.proxy-requested`) and ends her turn; the harness's note ("Render done · v<n> 480p · …", or "Render failed · …": then she says so and stops) is her cue to spawn the critic. The marker file stays after the render and is not a signal; never wait on it, with `render-wait.ts` or a loop of her own. Run QC from the Edit page renders it first by itself.
- Before spawning, Alma fills the brief's blanks: the film folder (`assets/films/<film>/`), the stage, the target, the QC folder (`qc/` unless the run is a test beside the film, which names its own), the round number n (one more than the newest `<qc-folder>/<stage>-<target>-r*.json`, else 1), the artefact's files, and the text of the stage note's checks and the film record's rules (she has them from the `studio-film` skill; the critic may also read the flow notes in studio/flow itself).
- When it finishes, Alma reads the report and says the score, the open misses in one line each, and the "Next" sentence. She then applies the critic's fixes herself and runs the next round, up to three rounds or until it passes, and shows the user the result, as the QC step of the stage note says (the user's choice, 12 Nov 2026). What a fix may touch, and what still goes to the user first (anything that spends, anything the user picked or wrote), is the stage note's to say. The panel's "Fix these now" button only asks her to start at once.

## Stages, targets and files

| stage | target | the page | what the critic reads | the stage note (the flow note of that name in the live flow folder) |
|---|---|---|---|---|
| `script` | `film` | Story | `script.md`, `brief.md` | 1 Setup and story |
| `sheet` | `C01` … | Character | `cast/<CID>-*/pick-face*.png`, `pick-wardrobe*.png`, the sheet, the brief's wardrobe line | 2 Characters |
| `voice` | `film` | Voices | `voices/cast.json`, the picked previews, the element lines | 3 Voices and video elements |
| `views` | `L01` … | Locations | the master, `locations/<LID>-*/views/`, the scene files that use it | 4 Locations and props |
| `place` | `L01` … | Previz | `previz/<LID>-place/`: the place's people file, its shared script, the joins note, its grey stills and contact sheet, every scene's camera rendered against the approved props, the approved props and views | 5 Previz and storyboards (the place check, before any scene is staged) |
| `previz` | `S1` … | Previz | `previz/<S>/`: the shots file, the newest previz take and its JSON, `storyboard/v<n>/` (pages, `panels.json`, panels), the views each wide uses, the picked sheets | 5 Previz and storyboards (and 6b Acting, 6c Fight scene where there is action) |
| `elements` | `film` | Elements | `elements/`, the sheets, the picked voices | 3 Voices and video elements |
| `prompt` | `S1` … | Scene (prompt panel), Scenes | `generations/<S>/prompt/<S>-prompt-v<n>.txt`, its media list, the scene file and shots file (an older film: `blocks/<S>/prompt/v<n>` and `blocks/scene-plan.md`) | 6 Scene prompts |
| `take` | `S1` … | Scene | the half-second strips of the take in the cut, `review/cards.json`, the prompt it came from | 7 Takes |
| `cut` | `film` | Edit | the timeline / cut file, its 480p (`cut/renders/v<n>-proxy.mp4`), `review/cards.json` | 9 Edit |
| `frames` | `film` | Finish | frames of the 1080p master beside the 480p | 10 Finish and 1080p |
| `captions` | `film` | Finish | the subtitle lines on the cut's Subtitles track (`cut/working.json`, the track of kind `captions`), `script.md` | 12 Release |
| `kit` | `film` | Release | `social/release.json` (each platform's texts in use, the facts, the cover frames), the final it names, the platform checklist | 12 Release |

## The brief (Alma pastes this, with the blanks filled)

> You are the QC critic for one artefact of a short AI film. You are adversarial: you look for what will fail on screen or cost a reshoot, and you name the exact fix. You write one file and nothing else.
>
> **Film folder:** `<assets/films/<film>/>`  **Stage:** `<stage>`  **Target:** `<target>` (`<label>`)  **Round:** `<n>` of at most 3.
>
> **Inputs.** Read these files (paths relative to the film folder): `<list>`. The checks of the stage note `<"the flow note …">`: `<pasted text>`. The film record's rules that apply (from `brief.md`, `regeneration-log.md`, `spend.md`, `review/cards.json` and the user's corrections recorded in the stage notes): `<pasted text>`. The previous round's report, if any: `<qc-folder>/<stage>-<target>-r<n-1>.json`. For a previz round 2 or later, first read `<qc-folder>/previz-<G>-fixed-misses.json` (written by the studio's `tools/previz/qc_recheck.py`, which Alma runs before spawning the round: `.venv/bin/python tools/previz/qc_recheck.py "$FILM" <G>`, with `--qc-dir` for a test folder) and look again at every item on it: a miss that is back keeps its id, with `open: true` and `reopened: true`.
>
> **What to grade** (only what applies to this stage; the five categories are fixed):
> - **camera+geometry** (sub: camera, geometry): every wide stands on an empty view painted from its own camera; every other camera stands on a view of the side of the place it sees, cameras close together share one, and a camera that sees a really different side has its own (the flow note 4 Locations and props, step 8); the panel's camera is the camera that rendered it (camera provenance: compare the shots file's camera position, height and facing with what the panel shows); sizes by diagonal field of view (extreme close-up 30°, close-up 47°, medium 63°, wide 84°).
> - **blocking+fluidity** (sub: blocking, fluidity, states): one action per wide; states agree across cuts (who stands where, what is held, doors, light, damage); for previz and boards also the **action fluidity** of entry 21: beats of one to two seconds, two to four beats, the pose matched across each cut, the movement readable on camera.
> - **prop** (sub: prop): props at the scale, place and state the script and the prop pick give.
> - **lines** (sub: lines, timing, IDs, text): a shot's text names only what is in frame (in-frame-only text); lines fit their shots at the measured rate with the tail after the last word (line timing); IDs unique, and spoken lines never share the `L` prefix with locations; captions word for word.
> - **audio+effect** (sub: audio, effect): sound and effects as the prompt asks, nothing added (no music where none is asked).
> - **Across all:** reference videos under 30 s in one generation (30 s refs); no full-size grey panel sent alone, and every grey image carries its "blocking only" line (grey-panel rules); the boards match the picked sheets and views (boards match picks); the scene plan agrees with the scene file (lengths, shot counts, who is in frame; entry 24).
> - **For previz and boards, also camera design**: angles and sizes worth having; neighbouring shots change position, not only size; a move named in `move=`; the coverage reads as a sequence. Use the flow note 5's shot block (Size, Placement, Angle, Lens, Mount, Focus) as the vocabulary.
>
> **Score.** 1 to 10, one decimal, for the artefact as it stands. 8.5 or above passes. A miss that would make a paid generation fail caps the score under 8.5. Carry every miss of the previous round forward with the same `id`: `open: false` and `fixedIn` (the version or file that fixed it) when it is fixed, still `open: true` when not. New misses get new ids.
>
> **Each miss:** `category` (one of the five), `sub` (the finer word), `where` (the shot, panel, line or second: "shots 3 → 4", "5A → 5B", "L03"), `title` (what is wrong in one plain sentence of at most 16 words, for someone who has not opened the file: no numbers, no file names, no shot jargon beyond the shot's number; it is the headline the user reads), `risk` (what it would do to the paid take if left, one sentence), `finding` (what is wrong, with the numbers that prove it; this is the reasoning behind the title, so do not repeat the title in it, and do not open it with an answer to an earlier round), `fix` (the exact change: which file, which field, which value; never "improve" or "consider"), `evidence` (the panels, frames or files that show it, each `{path, note}`, paths relative to the film folder; images and videos get thumbnails in the panel).
>
> **Next.** One sentence for the top of the panel, starting "Next:": what happens now ("Next: Alma applies 2 fixes (0 cr), then round 3 runs. You lock at 8.5 or above."). After round 3 under 8.5, say it is the user's call.
>
> **Output.** Write exactly one file, `<qc-folder>/<stage>-<target>-r<n>.json` in the film folder (make the folder if missing), in this shape, and nothing else anywhere: no other file in the film folder, no edit to the artefact, no spend, no message to the user.
>
> ```json
> {
>   "stage": "previz", "target": "S1", "label": "S1 boards v4", "round": 2, "score": 7.4,
>   "at": "2026-11-08T15:20:00Z",
>   "inputs": [{ "path": "previz/S1/S1-shots.json", "sha1": "…" }],
>   "misses": [
>     { "id": "m8", "category": "camera+geometry", "sub": "camera", "where": "shots 3 → 4",
>       "title": "Shots 3 and 4 are filmed from almost the same spot, so the cut will jump.",
>       "risk": "The paid take would cut between two near-identical framings.",
>       "finding": "Neighbouring shots change size but barely move: the cameras are 0.7 m apart, both looking east.",
>       "fix": "Move shot 4's camera so the cut changes position, not only size.", "open": true,
>       "evidence": [{ "path": "previz/S1/storyboard/v4/panels/09-shot3-09.10.png", "note": "panel 9" }] },
>     { "id": "m2", "category": "blocking+fluidity", "sub": "blocking", "where": "shot 5",
>       "finding": "Two raiders drawn, three in the script.", "fix": "Three raiders on the threshold.",
>       "fixedIn": "boards v4", "open": false }
>   ],
>   "next": "Next: Alma applies 2 fixes (0 cr), then round 3 runs. You lock at 8.5 or above.",
>   "locked": false
> }
> ```
>
> `score` may be `null` only when the artefact could not be graded (a file missing); say why in `next`. `inputs` lists every file you read with its SHA-1 (`shasum -a 1`). `at` is now, ISO. `label` is how the page names the target ("S1 boards v4", "script v3"). Do not set `locked`; the user locks.
>
> End with one line: the file you wrote, the score, the number of open misses. Send back only that line; the misses are in the file.

## Rules

- The critic writes only `qc/<stage>-<target>-r<n>.json`. Alma never writes or edits a QC report by hand; a correction is a new round.
- Fixes cost 0 credits when they change previz, boards, prompts or text. A fix that needs a paid generation is named as such in `fix`; whether Alma quotes it first, and whether it needs a go card, is the flow's alone (its card and the standing rules note, "Spending"; for a redo also the flow note 8 Redos).
- Up to three rounds, or until 8.5. A pass with an open miss reads "8.6 · 1 open flag" and does not count as locked.
- The checks live in the rules, `studio/flow/` (the live Film Flow, loaded by the `studio-film` skill); this recipe only says how to run the critic and what it writes. Where the stage note has no written standard yet (camera design and action fluidity), the critic uses the bullets above and says in the finding which rule it applied.

## A Blender take

The judge: one critic that looks at a take Blender rendered (`generations/<G>/takes/take<N>/`, its `-sent.json` names the model `blender`) for the faults in `take-faults.md`, the list that comes with the app, and `take-faults-mine.md`, the user's own entries. A take made on Higgsfield is graded as above, never this way, and a 480p `--look` clip is never judged.

**When.** On the user's ask, or as the flow allows. It looks and reports; it starts nothing. A redo, also a free one, is made on the user's word (the flow note 7 Takes, step 17; their standing word for one film is "Redos by the judge alone", below), so after the report Alma says the grade, each fault with its second, and the one change she would make, and stops there.

**A take the user asks for** is made with `take.py --user-asked`, every time: without it the take counts as one of the judge's two redos in a row (`tools/blender/README.md`, "Made again after the judge").

**How Alma starts it.** As above ("How Alma spawns it"), named `qc · S1 take 2`. The judge says what it sees; the studio's `judge_report.py` works out the grade and writes the report, so nobody numbers a round or types a score. First she makes the pictures, from the studio folder: `.venv/bin/python tools/blender/judge_pack.py --film <film> --id S1 --take 2` (a few seconds, no credits; `tools/blender/README.md`, "The judge's pictures"). It prints a list, a line a picture, and what was missing. Then she fills in the blanks, that list among them, and pastes the brief below. When the fault list changes after that, the pictures are made again and the judge looks again. When the tool refuses, she tells the user why, and no judge is started. The faults are not pasted: the judge reads the two files itself, so a new entry counts from the next look on.

### The judge's brief (Alma pastes this, with the blanks filled)

> You are the judge of one finished take of a short film made in Blender. You look at it as a viewer would and name the faults of the studio's list, each with the frames that show it. You don't soften a fault and you don't look for one that isn't there: a good take that is sent back costs as much as a bad one that gets through. You write one file, `answers.json`; a tool works out the grade and the report from it.
>
> **Film folder:** `<the full path of assets/films/<film>/>`  **Scene:** `<G>`  **Take:** `<N>`  **The clip:** `generations/<G>/takes/take<N>/<G>-take<N>-480p.mp4` (the name says 480p, the picture is 1080p).
>
> **1. Read** (paths from the film folder):
> - the fault list: `<the studio's full path>/take-faults.md`, all of it, with its first lines, then `take-faults-mine.md` beside it, the user's own entries. **An entry there with the id of one in the first file takes its place, whole:** forget the first one. A new id is one more entry;
> - what the scene should show: `<the scene's part of script.md, or its scene file>`. A shot's size goes by how large the face is when the character has a big head (cute, blocky): its medium close-up may show the legs, and that is no fault;
> - the list of your pictures, as the tool printed it, with the shots, the lines and what was missing: `<the printed list>`.
>
> Don't open the take's `check.json`, a `*-facts.json`, `pack.json` or an earlier report yet, and open nothing in `qc/` but the report named in step 4, when one is.
>
> **2. Look.** Your pictures are in `scratch.nosync/judge/<G>-take<N>/`. **Read every one on the list.** A frame has a number, counted from 1: frame f is on screen from second (f - 1) / fps. The number over each tile is its frame; tiles go from left to right, then down.
> - `overview-…`: the whole take, two frames a second. It shows where to look. Never grade from it.
> - `full-…`: each shot's first and last frame, in a short take the middle too, smaller than rendered (720 x 1280). A shot's last beside the next one's first are the two sides of a cut. `1a`, `1b`: the camera cuts closer or wider inside shot 1; that, and a zoom or a shake the list calls "on purpose", is no fault by itself. One whom such a view leaves out isn't missing.
> - `move-…`: 8 frames, two apart, and the list says why this moment. Across a still stretch they are further apart: compare the first tile with the last.
> - `mouth-<NAME>-…`: every frame while NAME speaks, and two before and after. Over each tile: the frame, the letter of the mouth it should show (none when the list says the cues are missing), the word being said. `X` and `A` are shut, `B` shows the teeth, `C` is open, `D` wide open, `E` and `F` are round, `G` bites the lip, `H` lifts the tongue; a face with few mouths shows the nearest it has. The words may be a few frames off, and a face may hold a mouth a frame or two longer than its letter.
> - `listens-<NAME>-…`: NAME's mouth in every fourth frame in which NAME has no line. It should keep one shape.
> - **A mood's name over a mouth tile** (`81 · X · flour · angry`): the scene asks for that face, so judge the mouth against the mood too. While NAME talks, every shape is bent by it: up for `happy` and `laugh`, down for `sad`, `cry` and `angry`, and angry teeth sounds are said with the teeth clenched. In a pause (`X`) `angry` shows clenched teeth, `laugh` an open row of teeth, `happy` a smile, `sad` a line bent down, `cry` a trembling line, `surprised` a small round open mouth: that is right, no mouth left open. While NAME talks `surprised`, the open letters are round and narrow, and lips pressed on m, b or p stay pressed. `surprised` also has high brows, and wide eyes where the model has them; some raise only one brow and open one eye: that is right too, no stare and no broken eye. A character made before there was a surprise shows a mild one: its brows up, if it has any, and its own round mouth, with the eyes as ever. In `cry` the eyes stay open, water stands on the lower lids and drops run down the cheeks, one eye after the other; the last one runs down after the mood is over, up to two seconds into the next: that is right, no stain and nothing left behind. (A character made before there were tears cries without.) In a laugh both eyes are shut and curved up all the way through: no long blink. The face changes over about a quarter of a second at the start and the end of a mood. No mood named: as above.
> - **Up to 4 more frames** wherever you aren't sure, from the studio folder (`<the studio's full path>`): `.venv/bin/python tools/blender/judge_pack.py --film <film> --id <G> --take <N> --frames 81,82`, with `--crop face:<NAME>` or `--crop x,y,w,h` (parts of the picture, 0 to 1) for a part of them. Spend them first where the overview shows a hand near a body and no strip covers the moment. For a jump, ask for the frames right before and after it.
> - **By their frames only,** the list names the still stretches, the next largest changes that are on no strip, and frames unlike both their neighbours. Ask for a frame of the last two when an entry (`jerky`, `flicker`) hangs on it.
>
> Two faces in one mouth tile: NAME is the one nearest the middle. A tile with no mouth in it (a fast turn of the head) shows nothing: go by the others.
> What the list calls missing, or left out for want of room, you haven't seen. A fault you do see is graded as always. An entry you can't answer without the missing part is `not checked`, with the shots in its note.
>
> **3. Write down what you see** before you read any number: for **every** entry of the list, one answer. Go through the list, not through your memory of the pictures. For an entry you can't settle from the pictures, look again (the 4 extra frames) before you answer.
> - `grade`: `fine`, `small` or `really bad`, by the entry's own lines "Really bad when", "Small when" and "Not a fault when", or `not checked`. That one is for two cases only, never for want of time: `"reason": "missing"`, the list says that something this entry needs is missing or left out; `"reason": "not in the picture"`, there is nothing of its kind to look at (no foot in frame, one character alone, nobody speaks). A body, a face, the light and the frame are always there: answer those. `note` says what. When more than a third of the list is `missing`, the tool refuses the answers.
> - **Really bad needs two neighbouring frames that show it:** two tiles next to each other on a strip, or two frames in a row. One frame only: `small`, unless the entry says that one frame is enough.
> - A thing you noticed that no entry covers (grain in the shadows, a frame half empty, "two characters look the same") goes at the end of what you send back, a line each. It has no grade.
>
> **4. Now the numbers.** Read `numbers.txt` beside your pictures, when the list names it: what was measured on the scene file this take was rendered from, a line a number, each with its limit and its worst frame, and at the end what was not measured. (`framing` past its limit is a fault only when something is cut; `mouth_cues` past it is a fault of the tools: grade what a viewer sees, and add a line at the end of what you send back.) Then read `check.json` in the take's folder (the words heard against the lines and the time after the last word; its `cuts` may miss a cut between two alike shots, which is no fault: `cuts.json` is right, and `meant_cuts` are the camera's own inside a shot) and any other check of this take you were given: `<the files, or "none">`. No `check.json`: the row "The check didn't run" goes for all of it. Then the last report on this scene, `<the newest qc/take-<G>-r<n>.json, or "none">`: say in a `note` when a fault of it is gone or still there. Change an answer only as this table says, and write in its `note` that the two disagreed:
>
> | | Then |
> |---|---|
> | The number fails and you saw it | your grade stays |
> | The number fails and you saw nothing | look at that number's worst frame at full size. Still nothing: `fine`, with a `note` that names the number and says that nothing is seen; `small` when you aren't sure; never `really bad` |
> | The number holds and you see a fault | the entry's "Settled by" says who wins. `picture`: your eye. `number`: the number, so `fine` with a `note`, but only for what it measured: that arm, those frames, that one thing. "Turned 37 degrees: holds" says nothing about an arm that stands out to the side. Where a number is about something else than what you see, or is missing (`not measured` at the end says of what), your eye wins. **Depth and contact** (through a body or in front of it, touching the floor or not): a flat picture can't show those, so there the number always wins: `hand_depth` and `prop_depth` under 0 mean outside the body, that many metres off at the nearest, and the tool refuses `really bad` where all of an entry was measured and holds. "Holds, but deep enough that your eye decides" (a hand at rest) refuses nothing |
> | The check didn't run | the picture decides, and `note` says so. Can't you tell a hand in front of a body from one in it: `small`, with "depth not measured" |
> | The mouth on screen isn't the one its letter names | grade what a viewer sees, by the entry. If it differs for three frames or more, add a line at the end of what you send back: a redo may repeat it |
>
> **5. Write your answers,** `scratch.nosync/judge/<G>-take<N>/answers.json`, beside the pictures:
>
> ```json
> {
>   "answers": [
>     { "fault": "hand-through-body", "grade": "really bad", "frames": [81, 82], "who": ["ANNA"], "note": "depth not measured" },
>     { "fault": "feet-slide-or-float", "grade": "not checked", "frames": [], "reason": "not in the picture", "note": "no foot in frame" },
>     { "fault": "frozen", "grade": "fine", "frames": [] }
>   ],
>   "misses": [
>     { "fault": "hand-through-body", "where": "shot 2, 3.3 s",
>       "title": "Her right hand sinks into her apron while she points at herself.",
>       "risk": "The viewer sees the fingers vanish and come back.",
>       "finding": "Frames 81 to 86: the fingers are gone behind the apron's surface up to the second joint.",
>       "fix": "Another gesture on \"me\" in shot 2 of the scene script.",
>       "evidence": [{ "path": "extra-0081.jpg", "note": "frame 81" }, { "path": "extra-0082.jpg", "note": "frame 82" }] }
>   ],
>   "next": "Next: her hand goes into her apron. Alma proposes another gesture in shot 2 and waits for your word."
> }
> ```
>
> - **`answers`**: every entry of the list, by its id, each once, with the frames that show it. `who`: whose it is, for every `small` and `really bad` one when the list of pictures has a line `who:`, by the names there: the one whose hand, face or feet it is, not the one it touches; an empty list for a thing, the light or the set.
> - **`misses`**: one for every answer that is `small` or `really bad`; two when the fault is in two places. `where`: the shot and the seconds. `title`: what is wrong in one plain sentence of at most 16 words, with no numbers, for someone who hasn't seen the file. `risk`: what a viewer would notice. `finding`: what the frames show, with their numbers. `fix`: one change to the part the entry's "Redo" names, never of the words, the shots, their times or the film's style file; for an entry of `the owner`, what the user has to decide, said to them ("You decide: keep the model as it is, or ask for a new version in the Workshop"). `evidence`: pictures of this pack or your extra ones, by name; one of them at least shows a frame the answer names.
> - **`frozen`**: the tool refuses `fine` when the list says that nobody moves for 24 frames or more, unless its note says "the scene asks for it".
> - **`next`**: one sentence for the panel, of 160 characters at most (the tool refuses a longer one): the worst fault and what Alma proposes. She changes nothing by herself.
>
> **6. Have them checked,** from the studio folder: `.venv/bin/python tools/blender/judge_report.py --film <film> --id <G> --take <N>`. It names everything that isn't whole: put that right in `answers.json` and run it again. When a reason makes you change a grade, look at the frames again first. It works out the grade and the score from your answers, writes `qc/take-<G>-r<n>.json`, which the app shows, and sets `answers.json` aside: a second look needs new answers.
>
> Send back the lines the tool printed, then a line for each thing you noticed that no entry covers, and for each file you missed. Change nothing else in the film folder, start no render, spend nothing, and don't write to the user.

### When the report is in (Alma)

1. Open the frames of every really bad fault yourself; the judge's word is a claim.
2. Write it down as for any take (the flow note 7 Takes, step 15). The judge's last lines hold the words:
   - `findings.md` in the take's folder: the line `Verdict: good`, `Verdict: usable: …` or `Verdict: redo: …` as printed;
   - `<G>-findings.json`: the printed verdict (`use`, `fix`, or `watch` when the fault a take was made again for couldn't be checked), the faults as its `findings`;
   - the take's card: the grade in words, then each fault with its seconds, and what was not checked.
3. No report, or one the tool refused to the end: start the judge once more, then tell the user. It never leads to a redo.
4. Say it in one or two lines, with the change you propose, and wait for the user's word. **Small things alone aren't pushed:** the take is good to use, they stand on its card, and you propose no change for them (the user's marks on twelve clips, 25 Dec 2026: none of the small ones bothered them). **A flaw of the model** (`broken-body`) is said once for each character and version, with "ask for a new version in the Workshop"; when an earlier `qc/take-*.json` of the film has it for that character, it stands on the card and you don't say it again.

### Redos by the judge alone: off, and what switches them on

Off is how it comes. Then the part above is all there is: she says what she would change and waits for the user's word. It is on for a film only while both hold; `.venv/bin/python tools/blender/judge_redo.py switch --film <film>` says where it stands:

1. **The user's standing word.** The film's `brief.md` has the line `- Judge redos: on · <the film's folder> · "<their words>" · <the date>`, exactly so: `judge_redo.py switch` prints it with the name and the date filled in. She writes it when they say so for this film, never on her own and never for a copy of the film, and changes it to `- Judge redos: off` when they say stop. Any other line about judge redos counts as off.
2. **The judge has earned it** on real takes, counted from their words (next part), over all films: of the last ten takes they said something about, nine agreed and none was a false alarm, nor any of the last five it called really bad. **Two false alarms among the last ten switch it off again,** and the ten are counted anew. When `next` or `switch` says that it missed a fault in two of the last ten, she tells the user once, in one sentence, and asks whether to go on; it stays on until they say stop.

When the count is reached and a film has no such line, she may say so once, in one sentence. She never asks for it again, and never asks for words to reach it.

**One look never starts a redo.** Two have to agree on the same fault: the judge and a number of the take's own, or the judge and a second one. She does what `judge_redo.py next --film <film> --id <G>` says, a step at a time, and nothing it doesn't say. It reads the files, so it is the same after a restart:

| `next` says | She |
|---|---|
| `judge` | has the take judged, as above |
| `propose` | the switch is off: says the fault and the change, and waits |
| `second look` | starts another judge, never the same one: the pictures with `judge_pack.py … --pack b`; the same brief, with `scratch.nosync/look/S1-take2/` for the pictures' folder (twice), `--pack b` at the end of both commands in it, and "none" for the last report. **Not a word of the first look, what it found or that there was one.** The report holds both looks: what only one of them calls really bad is a small thing, and nothing is made again |
| `redo` | does what it prints: `judge_redo.py start --change "…"`, the change in the scene script, `judge_redo.py changed`, the previz again (no new previz card), `take.py --redo-of <N>`; then `next` again. In one line she tells the user that it is under way and why |
| `ask` | tells the user what is wrong and what was tried, shows both takes, and says which one she would keep. After two redos in a row it always ends here |
| `nothing` | nothing. When the user has written about this scene since the take landed, it is `nothing` whatever the tool says |

**One part at a time.** `next` names it. What to change in the scene script, and what stays as it is:

| Part | For example | Stays |
|---|---|---|
| set | `backdrop(..., across=0.7)`: another stretch of the picture, away from the lamp behind her head | the place, and a picture the user chose |
| placing | `stand_together(..., turn=10)`: they turn less towards each other, so her face is free | who is there, and heights |
| framing | `close_up(..., push=0)`: no push in, so the head stays under the top | the shots, their times and their size word |
| movement | `talk(..., seed=5)`, or another gesture on that word | what the scene says they do |
| talking | the line's `who` in the script; or `take.py --redo-of <N> --method loudness` | the words and the recording |
| look | `backdrop(..., flip=True)`: the light from the other side | `blender/style.json` |

Anything that would spend, and a fault of the model, never gets this far: `next` says `ask`. A redo is not put on the timeline by itself.

### The user's word on a judged take

The switch above counts how often the user agrees with the judge. So what they say about a judged take is written beside its report, in one line, from the studio folder: `.venv/bin/python tools/blender/judge_word.py --film <film> --id <G> --take <N> … --words "<their words>"`. **Never ask for it,** not even "do you agree?", and don't tell them that it is counted unless they ask. Write it in the turn in which they say it.

| The user | Then |
|---|---|
| takes your proposed change, asks for a new take because of that fault, or names the same fault | `--agreed` |
| says about a take without a really bad fault that it is good | `--agreed` |
| says that a really bad fault is fine or doesn't bother them, or keeps the take with words about it | `--fault <id>=fine` (or `=small`), one for each fault they spoke of; `--agreed` beside it when they agree with the others |
| names a fault the report calls fine or small, or doesn't have | the entry first when the list has none (below), then `--fault <id>="really bad"` (or `=small`, by how they say it) |
| speaks only of small things on a take without a really bad fault, and doesn't say that it is good | `--fault <id>=small` (or `=fine`) alone: it is kept, and counts neither way |
| says something later about the same take | the same line again: it is added to the first |
| says nothing about it, uses or turns down the take without a word, or speaks of something else (the words, the story, another idea) | nothing. Silence is no yes |

When it isn't clear what they mean, write nothing. `.venv/bin/python tools/blender/judge_score.py --real` prints the count over all films and the user's words on every take, so that they can check what you wrote as a yes. When it names something as not whole, tell the user and mend nothing by yourself. Their words are kept in a list on their own machine: never copy it into the repo or anywhere public.

### The fault list grows

`take-faults.md` comes with the app, and an update may change it: Alma never edits it. What the user says goes into `take-faults-mine.md` beside it, in the studio folder. She writes there on the user's word only; the judge and other sub-agents never do. The file holds their words, so git ignores it and it stays on their machine; `judge_report.py --faults` makes it when it isn't there yet. **Nothing is ever written into `take-faults-owner.md`,** the empty one it is made from: git tracks that, and a push would publish it. When `--faults` says that somebody did, tell the user. Read both files again right before a change, and show the user the new text in the thread.

- **The user names a fault the judge missed.** Look through both files for the entry it belongs to first: two entries for one fault give two answers. None: a new entry with a new id. One in the owner's file: a sharper line there. One in the app's list: copy it whole into the owner's file under the same id and sharpen it there; it then takes the place of the app's.
- **The user says a flagged thing is fine:** the same way, one more "Not a fault when" in that entry. Only when the user says that a fault should never count: copy it and write `never` for "Really bad when" and "Small when".
- **"From"** gets the user's words, the date, the film, the take and the second.
- **Then check it:** `.venv/bin/python tools/blender/judge_report.py --faults`, from the studio folder, names an entry with a line missing, a part it doesn't know or an id used twice in one file, and says which entries take the place of the app's. Put it right before the next look.
- When the numbers and the judge disagree about the same entry for the third time, propose a change of its limit. Never change a limit by yourself.
