# Dispatch · the recipe

Alma reads this file whenever work can run side by side: at the script lock, when several characters, locations or scenes are ready at once, and when a long job (a render, a mix, an upscale) should not hold the thread. It says how to hand work to background sub-agents so the harness shows each one in the right place and so two writers never spoil one file. It holds no film rule: which jobs exist, their round sizes, their checks and their gates are in the standing rules ("After the script locks: work in parallel", "Agents and waiting") and the stage notes, and they win wherever this file seems to differ.

## The order the board shows

The Main page draws the film as this board. Each step lights while a sub-agent works on it, shows "waits for you" while a card asks there, and fills once its files exist.

```
Story (the script lock)
  ├─ Places:  Locations → the pick → Views (only if the script needs more angles) → Shots (the scene files) → Previz
  └─ People:  Faces → the pick → Clothing → Sheet        and, after each face pick, that character's Voices
The gate: every pick made, every input final → the first takes, on the go the flow gives for them
Elements → Scenes → Edit → Finish → Sound → Release
```

Both chains start together at the lock. Inside a chain a step waits only for the pick before it; across chains nothing waits. Shots are the scene files the previz stage note starts with (one per scene: shots, acting tasks, fight beats, start and end states); the Blender previz is built from them, and the scene prompts are assembled from them later. Previz starts on grey stand-ins and takes the faces and clothing as they are picked. A character's voices start once that character's face is picked, not at the lock: dispatch that voice round when the face pick comes in (the standing rules, "Chain B, the people", and the flow note 3 Voices and video elements).

**The previz kit shares a location's people (since 15 Nov 2026).** On the first film that used it, each scene's agent built the room and its own crowd on every Blender run: one harbour had five different crowds, and the stage took over five hours, most of it building. The kit (`tools/previz/README.md` in the studio, the section "What a scene agent does now") now builds what a location's scenes share once, into one file every scene opens: the room, the principals at their heights on their marks, each crowd and standing group, the props that live there. The mechanics for a dispatch:
- Before any scene agent of a location is briefed, that location's people file exists and is built (`previz/rooms/<LID>-people.json`, `build_location.py`). One job writes it; a scene agent never does.
- Each scene's brief names the people file and points to that README section: the script loads the shared file, builds no one it holds, and stages only its own action.
- The cast's heights reach the scenes through the people file, never as numbers typed into a brief.
- Blender runs go through `tools/previz/blender_run.py` (at most three renders at once, two when memory is short; runs that render nothing have their own lane). After the stage, `tools/previz/timing.py` prints how long every run waited and ran.

## One sub-agent per independent unit

A unit is something that can be finished without anyone else's result: one character's face round, one location's style image, one scene's prompt, one voice's options, one take's checks, one clip's upscale. Start each as its own background sub-agent, on the model the standing rules name (say the model in the line that announces the launch, as they ask), and keep answering the user while they run.

**Agents that build in Blender run on the film's Blender model.** On a Blender film, and in the library's thread, the harness gives your sub-agents that build in Blender the thread's own model, whatever model the call names: Opus, or the one picked in the thread's header. It knows them by the whole job name: `previz`, `scene`, `scene files`, `set`, `model` or `modeler`, `rig`, `beauty` or `blender`, and nothing beside it (`modeler · Chick · chick`, `rig · C01`). Use those names for that work and for no other, and say that model in the launch line. A location's pictures are `location · L01 style images`; its room built in Blender is `set · L01`. Every other name (`scene prompts`, `previz qc`), and every sub-agent of a Higgsfield film, runs on the model you give it; so do all of them with `HARNESS_ALMA_PERMISSIONS=ask`.

- Do not chain inside one sub-agent what the user has to pick between (faces, then clothing for the picked face): end the sub-agent at the pick.
- Do not split what shares one result (the two characters of one two-shot board).
- **Video generations are not units.** You submit each take yourself; sub-agents write the prompts before and run the checks after, side by side. Which takes go together, in one message, and which wait for the one before to land is the flow's rule (its card, the standing rules and the flow note 7 Takes say when and on which go). Stills, voices, music and upscales follow their own stage notes.
- Keep the thread yours: you read reports, show results (the show recipe) and talk to the user. A sub-agent never asks the user anything; it reports to you.
- **Every sub-agent runs in the background.** The harness moves one you start without `run_in_background` to the background by itself (a hook on your sub-agent tool), so the call returns at once and you are told when each one finishes. After you dispatch, say what went out in one line and end your turn; never wait, sleep or poll for a sub-agent, and never start one to wait on another. Its report comes to you as a new turn.

## The name is how the board finds the job

Write every sub-agent's description as `<job> · <target>`. The harness lights the step whose word appears in the job, and ties the task to the part whose ID appears in the target.

| Step | A job word that lights it | Example |
|---|---|---|
| Story | script, story, brief, research | `script · table read notes`, `research · lighthouse lamps`, `script attention · round 1` |
| Locations | location, style image, master, prop | `location · L01 style images` |
| Views | view, plate, angle | `views · L01 reverse angle` |
| Shots | shot list, shots, scene file | `shot list · S3`, `scene files · S1-S5` |
| Previz | previz, storyboard, board | `previz · S3 boards` |
| Faces | face | `faces · C01 round 2` |
| Clothing | clothing, wardrobe, costume | `clothing · C02 looks` |
| Sheet | sheet | `sheet · C01` |
| Voices | voice | `voices · C02 options` |
| Elements | element | `element · C01 clip` |
| Scenes | prompt, take, scene, generation, redo, pick-up, speed | `take · S4 take 2`, `pick-up · FIX-S3-grin`, `speeds · S2 pacing` |
| Edit | edit, cut, stitch, proxy, timeline, render, draft | `cut · v12 trims`, `render · v14 480p`, `cut attention · round 2` |
| Finish | 1080, finish, upscale, upscaled, caption, subtitle, title card | `upscale · S5 take 3`, `captions · final` |
| Sound | music, score, sound, mix, sfx, loudness, lufs, mux, stem, table read, clone, voice fix | `music · score take 3`, `voice fix · C02 "island"`, `stems · S3 music out` |
| Release | release, kit, social, deliver, post, thumbnail | `social · platform texts`, `post · TikTok`, `thumbnails · round 2` |

- Use one job word. A name with two goes to the first match in this order: Sound, then `1080`, `upscale` or `upscaled` (Finish), then Faces, Clothing, Sheet, Voices, Views, Shots, Previz, Locations, Elements, Scenes, Edit, the rest of Finish, Release, Story. So `voice fix` lights Sound, and `caption cut` would light Edit, not Finish: say `captions`.
- `master` alone means a location's master image. For the film's 1080p file say `1080p`.
- A check names its target and the word `qc`: `qc · S4 take 2` lights Scenes, on S4. A check that names only an ID goes by the ID's kind (`qc · C01` lights Sheet, `qc · L01` Locations, `qc · S3` Scenes, `qc · film` Edit). Its report goes through the QC recipe.
- IDs in the target (`C01`, `L01`, `P01`, `S3`, `C05-C06` for a range) put the task on that character, location, prop or scene. Without one it shows on the step only. A pick-up that covers two scenes names both: `pick-up · FIX-S2S3-gull` shows on S2 and on S3.
- **A library model** (by hand, from a generated model or from a file) is `modeler · <name> · <id>` (`modeler · Grumpy baker · grumpy-baker`), that job word alone, then the model's name and its library id (two models may share a name), on the library's thread and through the recipe `recipes/model.md`. One at a time, whatever else runs side by side: it builds in the user's open Blender, and so do you when you use it. A generated one is quoted before anyone is sent, and paid only after the user's press on the model's page. It lights no step, since no film owns it.

## Who writes what

Parallel writers on one file lose each other's work. So:

| File | Who writes it |
|---|---|
| Anything inside the unit's own folder (`cast/C01/…`, `locations/L01/…`, `generations/S4/…`, a new file under `audio/…`) | the sub-agent |
| `spend.md` | one writer per job: whoever submits it, the moment it is submitted, as one new row at the end of the table (the stage notes give the row). Read the file right before, add the row, change no other line. If you submit the job yourself, the row is yours; never both. |
| Files a flow script rewrites whole (`voices/options.json`, `voices/cast.json`, `generations/upload-registry.json`, `generations/upload-pending.json`, `audio/score/score-log.json`, `cues.json`) | one writer at a time: run those scripts yourself, or one sub-agent after another, never two side by side |
| `review/cards.json`, and so every landing with `land.py` | you, one at a time, as each report comes in. The one exception (the standing rules, "Agents and waiting"): a sub-agent you sent to land and check a take runs `land.py` itself, and the take's card that `land.py` writes is its to write; its check goes into the take's own folder and the generation's `<G>-findings.json` (the flow note 7 Takes, step 15). |
| `taste.md`, `regeneration-log.md`, `brief.md`, `script.md`, `elements.json` | you |
| `cut/alma/<YYYYMMDD-HHMMSS>.json` (a drop: your change to the cut) | you (the edit recipe), one per piece of work; never a sub-agent |
| `cut/v<n>.json`, `cut/working.json`, the history (`harness/cut-history.json`, `harness/cut-states/`), a drop's answer | the harness only: it takes your drop in and saves the version (the edit recipe) |
| `social/release.json` | you and the page, one change each, re-read right before each write (the release recipe); never a sub-agent |
| git commits | you. A sub-agent never runs git. |

## The brief you give

Write it as the standing rules ask (the intent and the hard constraints; creative judgement stays with the model), and always include:

1. The film folder and the unit's own folder, and that it writes nowhere else except its one `spend.md` line per paid job and its scratch (viewing copies, crops, downloaded previews), which goes in `$FILM/scratch.nosync/<job>/`, never `/tmp`.
2. The stage note to read for the job, by name. Do not paste rules into the brief.
3. What it may spend: what covers this job under the film flow's spend rule (its card and the standing rules, "Spending"), named as that rule names it (the user's go in its words, where there is one), and that it stops there.
4. What to send back: its report in the short shape below, and nothing more. The details stay in the files it wrote. No keys and no signed URLs: a result still to be landed is handed over as its job id and the path of the URL file it left in its unit's folder, never the link itself.
5. That it deletes, moves and overwrites nothing, and never asks the user.

**The report's shape** (paste it into the brief as it is). Four headings, about a dozen lines in all:

```
Verdict: use | fix | reject | watch (a check), or done | stopped (other work), then one sentence why
Frames: up to five frames or moments that show it (file and second, or timecode)
Faults: one line each, what is wrong and where, and anything it could not do ("none" when none)
Files: the files it wrote, relative to the film folder; for each paid job its id and cost
```

## When a report comes in

1. Read it and look at the files yourself; a sub-agent's "done" is a claim.
2. Land or card the result, one report at a time (the show recipe), and say in one line in the thread what is up and where.
3. If it starts the next step and nothing waits on the user, dispatch that step now. If it waits on a pick, write the card that asks and carry on with the other chain.
4. Commit.

- **The timeline follows the work.** After the script lock, after the shot lists and after each scene's boards, bring the timeline up to date with one call (`recipes/edit.md`, "The timeline from day one"); the moment a scene's take lands, `land.py` puts it in its boards' place there, before its check (the call only when it exits 2). Never write a planned clip yourself.

**The bell.** The header's bell shows the user, on every page, what happened in every film: a card waiting, a sub-agent ending, takes, full-size takes and music landing, your changes to the cut. The harness sees those itself; write nothing for them. When something stopped or needs the user and only you know it (a background job refused for an empty balance, an upscale that ended outside a sub-agent), add one line: `cd "$HARNESS_APP" && npx tsx scripts/notify-add.ts --film <film> --kind stopped --title "The upscale stopped: the balance is empty" --link page:edit` (`--kind info`, `stopped` or `waits`; the link as chat links are written, optional). Say it in the thread too.

## What you may start without asking

What may start without asking is the flow's: its card and its standing rules, "Spending", are the whole of it, and nothing here adds to them. When several units are ready and covered, start them together in one message, and say the count, the size, the cost and the model in one line.
