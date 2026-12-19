---
tags: [ai-filmmaking, film-flow, film-flow-v3-4]
version: 3.4
status: live
---
# 0 · Standing rules

**Purpose.** The rules that hold at every stage. Stage notes link here once and never repeat them.

## Session start

Before any work, run the session-start list in [[Film Flow v3.4#Before any work]]:

- Work in the studio folder (the one that holds `flow/`, `tools/`, `templates/` and `assets/`). Every path in these notes is relative to it.
- Check that `.venv/bin/python`, `ffmpeg`, `ffprobe` and `uv` answer. If one does not, tell the user to run `./setup.sh` in the app's folder (one level above the studio) and wait. The same script installs or checks Blender, and `uv` runs Demucs and Whisper.
- Check that the `higgsfield` MCP server is present (tools named `mcp__higgsfield__…`). Every Higgsfield call goes through it, never through another Higgsfield connector.
- Check that the `studio-film` skill loaded (`.claude/skills/studio-film/SKILL.md`), not a skill named plain `film` from another setup; it reads the index [[Film Flow v3.4]].
- Read the user's Higgsfield balance and plan (the `balance` tool) before you quote anything.

Then read this note in full, then the note of the stage at hand and the method notes it names ([[Flow v3.4 - 6a Prompt engine]], [[Flow v3.4 - 6b Acting]], [[Flow v3.4 - 6c Fight scene]], [[Flow v3.4 - 6d Anamorphic look]]). Say the stage back to the user in one line before doing anything.

## A first film

- When `taste.md` has no rows and `assets/final-cuts/` is empty, this is the person's first film. Guide them: at the start of each stage, say in one or two plain sentences what the stage is, what you will do and what you will need from them.
- Once, at the start of the first stage, point them to `GUIDE.md` in the app's folder (one level above the studio).
- Stop guiding when the person says they know the ropes.

## Spending

- **Quote every paid job** before you submit it, in credits: with `get_cost: true` on a Higgsfield video or audio job, and with `estimate_image_cost`, with the same arguments, on a Higgsfield still (`generate_image` takes no `get_cost`). A job Higgsfield cannot preflight (a saved voice, `voice_change`, the `upscale_video` second route) is quoted from the price on file in [[Flow v3.4 - 13 Services and costs]]. With no price on file, measure first: the first go covers one unit (one saved voice, one voice change, one upscale segment); read `balance` before and after it, write the measured price into note 13, then quote the rest and ask a separate go. Removing music, splitting stems and transcription run on the Mac (Demucs and Whisper): free, no quote and no go.
- **The script lock is the go for the first round of every asset**, whenever its turn comes in its chain: location candidates, faces, clothing on the picked face, the sheet and its details, voices once each character's face is picked, props, the previz. After a location pick and the yes on its plan from above, it also covers the master and every view painted over that location's room, and up to two repaints of each one that fails its measure ([[Flow v3.4 - 4 Locations and props]]). Run these without asking. Say each round's size and cost in one line.
- **Stills are never asked about again.** A further round of faces, clothing or a sheet runs when the user's note asks for it; that note is its go. "Locked" means go on to the next step and keep going.
- If the user said during the script work that a character, voice or location from an earlier film is reused, use that one instead of generating.
- **Never ask the setup defaults:** 9:16; voices from Higgsfield (preset voices, voices made from the face, variants of a preset); video elements 1920x1080, 5 s; 1080p by Seedance 2.5 finalize; a budget of 2,000 credits. The user says at the start if anything differs. The title is still asked ([[Flow v3.4 - 1 Setup and story]]).
- **The one hard gate is before the video.** When every asset and every scene prompt is ready, stop and ask "Go for the video?" with the quote for the first take of every generation. The user reviews every scene, its prompt and the exact assets fed into it in one place before answering; there is no separate yes per prompt. Method: [[Flow v3.4 - 6 Scene prompts]].
- After the go, submit the first take of every generation, `count: 1` each, without asking again ([[Flow v3.4 - 7 Takes]]). Takes for different scenes are all submitted at the same time. Takes for the same scene go one at a time, so the user can check each before another is made.
- **Each of these keeps its own quote and its own go:** a second take (only after the user's notes on the first), a redo, a pick-up, a probe (a set of 4 second probes for one word is one quote and one go: quote the whole set once and make them all on it), a video element, a sheet variant, a skin pass or upscale, any 1080p. The exceptions are a redo or retake the user asked for and agreed to, a small job under 20 credits, a small paid still a pick-up or a scene needs (all three below), and a video element's 1080p finalize: the user's yes on the element's draft clip is its go ([[Flow v3.4 - 3 Voices and video elements]]).
- **A small job under 20 credits needs no go.** A paid job under 20 credits that serves something the user has already asked for (a redo, a fix, a variant, a reference picture) is done without asking. Say in one line what it is and what it cost, and write its row in `spend.md` as always. A paid still a pick-up or a scene needs has its own limits, in the next rule.
  - A go also covers a price that comes out a few credits over its quote: submit it without asking again, and say the real price.
  - A job of 20 credits or more, the go before the video ("Go for the video?") and the film's budget keep their gates as written. A job the user has not asked for, such as a redo you propose yourself, keeps its own quote and go.
- **A small paid still needs no quote and no go.** A paid still that a pick-up or a scene needs (a repainted view, a sheet variant, a prop state, a look's reference picture) is made at once, without a quote card or a go, when it costs up to 5 credits a still and up to 20 credits for all of one pick-up's or one scene's stills together. Above either limit, quote it and wait for the go.
  - Say in one line what was made and what it cost, and write its row in `spend.md` with the user's standing word as the go.
  - Show it on its page as information. It is not held for a yes before the take that uses it, unless it changes something the user picked (a face, a costume); then it waits for the user's yes on its ID.
  - Video generations, upscales and any 1080p keep their quote and go.
- **Sound effects need no quote and no go.** Make a sound effect on Higgsfield (`mirelo_text_to_audio`: crowd sounds, room tone, a laugh carried across a join and the like) whenever the edit calls for one or the user asks, in a few tries, and say afterwards what you made. Log each job in `spend.md` with its credits. This covers sound effects only: music, voices, stills and upscales keep their own rules. The spend that matters is the video generations, and every one keeps its quote and its go, except a small job under 20 credits (above) and a redo or retake the user asked for and agreed to (below).
- **What counts as a go.** A paid generation starts only on a word from the user that names the thing, or, under 20 credits, on the user's ask it serves (above). A sentence that could mean voice work or an edit is not a go for video. The user's explicit ask to retake a named shot is the go for that retake, and a redo the user asked for and agreed to is its own go (below). Before any batch over 50 credits, say the count and the cost back and wait; the first round the script lock covers is the one exception.
- **A redo or retake the user asked for is its own go.** When the user has asked for a redo or a retake of a take (on the Edit page or in the thread) and agreed to it, do not quote it and write no go card. Build it as [[Flow v3.4 - 8 Redos]] says (the frames of the film, the span, the continuity sheet, the previz and boards with their check, the right references, the prompt from the shot's block in the scene's last sent prompt, the pre-submit check and any quality check the prompt needs). Once its previz, boards and prompt have passed their checks with the last round's fixes in, submit it at once: say in one line what is running and what it costs, and write its row in `spend.md` with the user's ask as the go. Land it and check it. Send no other progress messages on the way. Report once, when the take has landed and been checked: what was made, what it cost, what the check found.
  - It covers one take of the shot or shots the user named, and one retry of that same redo when the first take comes back failing its check. After that, ask. A take nobody asked for, a variant beyond the one asked, a new scene, an upscale or 1080p, a paid still over the small-still limits (above), and a redo you propose yourself each keep their own quote and go.
  - A redo that changes how its shot ends asks again when the following shots no longer match: the go card names those shots, and they are redone in the same go ([[Flow v3.4 - 8 Redos]], step 11). This comes before the rule above.
  - If the redo or retake would take the film over its budget, stop and say so instead of sending it.
  - If the filter refuses it, check the prompt and replace its not-safe-for-work words as under Moderation, then send it again. Say in the one report that it was refused and which words were replaced.
- **Feedback is not a go.** Answer a note on a take with analysis and edits of the footage that exists: trims, cuts, re-assembly, audio fixes. When only a new generation would fix it, say what it would change and what it costs, then stop and wait. Treat a request phrased as an edit ("cut the second take") as an edit only.
- **Drafts only.** Generate video at 480p. Run no 1080p, finalize, upscale or extend without the user's say-so for that exact action. A general go never covers resolution, and a test of the finalize path is not pre-approved. The one say-so given ahead: the yes on a video element's draft clip covers that element's finalize.
- **Every Seedance 2.5 job is a 480p draft, always:** `draft: true` and `resolution: 480p` on a take, a redo, a pick-up, a probe, an element clip, a test and an experiment alike ([[Flow v3.4 - 7 Takes]]). "480p" from the user means the 480p draft. A job goes out at 1080p only when the request is explicitly about 1080p. The 1080p pass is the last paid step, in [[Flow v3.4 - 10 Finish and 1080p]]: a keeper draft is finalized as the same take with `draft_job_id`, within 7 days of the draft. A Seedance take made without draft mode can never be finalized, only upscaled.
- **Inputs final before video.** Every input a generation uses (character sheets, video elements, location views, grey boards, prop refs, the prompt) is final and approved before you spend the first video credit on it. Never shoot on an input known to be provisional, however small the open change. A change to a prompt or its references made after the go only to get a first take through (a refusal, a filter, a reference limit) is sent under that go and reported ([[Flow v3.4 - 7 Takes]]).
- Test a new prompt shape or route on one generation, never on a batch.
- **One candidate by default** for every still, edit, voice design, element clip and video: one draft per generation, no batches. Mention an alternative in words; never run it unasked. Run no paid A/B or comparison unless the user asks for one.
- **GPT Image 2.6 makes a still's first version, a view painted over its plate and a view's repaint or relight; every other edit runs on Seedream 5.5.** Both run on Higgsfield `generate_image`: GPT Image 2.6 is `gpt_image_2_6`. A first version is a new image from text, with or without references. A view's repaint or relight is the whole view painted again to a note, or its light changed, the view as Image 1. GPT Image 2.6 shifts a plate's geometry a little, so check every view it paints against its plate; Seedream 5.5 holds the geometry but invents objects, and is a view's fallback ([[Flow v3.4 - 4 Locations and props]]). An edit is any still that starts from an existing picture: a details edit, a fix, clothing on a picked face, a sheet from a picked face and look, a state variant of a locked sheet, a relight of a character or a prop, an outpaint, a prop's later version, the skin pass. GPT Image edits lay small artefacts over the picture that show most on people and objects and add up over repeated edits, and Seedream 5.5 beat GPT Image 2.6 on the face, the clothing and the sheet when the two were compared. Run every edit but a view's repaint or relight on Higgsfield `generate_image` with `seedream_5_5`, the picture to change as Image 1, at the picture's own aspect ratio, `resolution: 2k`; upload a local still first with `upload.py`. The price and the call: [[Flow v3.4 - 13 Services and costs]]. Seedream 5.5 can drift on a face and on the arrangement when several people share a picture, so after every Seedream edit re-check the identity, the counts and every briefed detail against the picture before it.
- Two kinds of work are batches, and only these two:
  - **Face rounds.** A round is twenty faces, run at once. Method: [[Flow v3.4 - 2 Characters]].
  - **Location designs.** Every interior gets creative candidates and the user's pick before the Blender previz. Method: [[Flow v3.4 - 4 Locations and props]].
- **Log every paid job** in `$FILM/spend.md` the moment you submit it, one row under the header of `templates/spend.md` (`tools/film/new_film.py` writes it into a new film): `date | stage | service | job id | units | rate | cost | version or take | purpose | the user's go`. Write the service cell as "Higgsfield · <model> <settings>" (Higgsfield first: the app labels a row by the first service it finds), the billed seconds or images in units, and the rate and the cost in credits, written `<n> cr` (the app adds up a cost cell that ends in `cr`, `credit` or `credits`; a cell with no such word counts as unpriced). How to put credits into dollars for the user's own plan: [[Flow v3.4 - 13 Services and costs]].

## Showing the work and judging

- **The user judges by eye and ear**, on the pages of the Hitchcock Harness, over AI-listener scores and over the numbers. How the app finds what you made, and how a card is written, is in the app's show recipe, `../recipes/show.md` (the app's folder holds the studio).
- Give every asset and every take its stable ID. Show each one where the app shows it: its file in the folder its page reads, and a card with the page it belongs to and the IDs it is about. The newest comes first. Keep every version.
- **Approvals come by ID, on a card.** Count something as approved only when the user's answer names it: a press on its card that asks (a pick, a yes or a go, the card naming the exact asset, take or version), or the user's own words naming it, which you then record on the card. A press on a card is the user's own answer by ID.
- **Every question is a card in "Waiting for you".** In the Hitchcock Harness, write every choice, yes or go you ask of the user as a card that asks, in the same turn as the question.
- **What's next starts with what waits for the user.** The Edit page's What's next tab opens with every card waiting for the user right now, the same list as Waiting for you, each with its question, its cost when it has one, and a way to answer it or go to it. Below that come the film's remaining steps; a step held up by a waiting card says so ("Waits for your yes on 'S1 and S2: the storyboards'"), and the app guesses nothing from the order of the steps. Its count says both: the things waiting for the user and the steps left. So write every card's question and cost so that they read on their own there.
- **The user watches full screen, on the phone too.** The app's player goes full screen on the phone as on the desktop: a landscape film turns sideways, a portrait film stays upright. Where the phone refuses full screen, the page fills the window itself.
- **References in the user's message.** As they write, the user can put a thing into the message at the text cursor, as a small chip with its short name ("S6 · take 1 · shot 3", "00:39:05"), and keep typing around it. A chip is made by Option-clicking (Alt on Windows and Linux) a thing on the page (a clip on the timeline, a take, a storyboard panel, a shot, a scene, a card, a character, a view), by the pick button beside the box (then a tap on the thing; the way on the phone), by Ctrl-M for the playhead's moment on the Edit page, or by typing "@", which opens a short list of what can be referenced, narrowed as they type ("@S6" lists the shots of S6). Hovering on a chip shows what it points at; a click goes to it.
  - Each chip reaches you in its place in the words, as a `<harness-ref …/>` tag with its kind, ids, version and time, frozen when it was put in (the show recipe, "References in the user's words"): the playhead is the moment and the cut version (the clip and the frame under it); a clip on the timeline is that clip, not the playhead; a take, a panel or a card is that item. Read "this one" as the chip beside it.
  - The chips above the message box are everything the user has selected. An inline chip is the one thing that sentence is about.
- **Every pick goes into the library.** The library is the Hitchcock Harness's own: Faces, Voices, Characters and Locations in its sidebar, kept in `assets/library/`. It holds the picks of every film. At every pick, the library is a source beside the new round.
- **A prediction with every round.** Put every round of candidates (faces, clothing, sheets, locations, props, voices, takes) in front of the user with a prediction of the pick, made from the record of earlier picks, `taste.md` at the studio root. Read it before the round; with no picks in it yet, say the prediction is a first guess. Add every pick to it: the candidates, the user's words, the prediction and whether it was right.
- **A landed clip shows first**: its file in its take folder and its card at the top, before the checks. Say in the thread what landed and on which page, the page's name as a link (the show recipe). Run the checks after. The landing routine is in [[Flow v3.4 - 7 Takes]].
- **Verify before presenting.** For every image, frame or take, write a checklist of the briefed details. Check each one in every view and panel: present, on the same side, the same shape, size and material everywhere, and nothing there that should not be (a second window, garbled text).
  - Crop at full resolution. Judge clips at full size, never from a small contact sheet or a downscaled sheet.
  - Pull video frames by frame index, never by `-ss` seeking.
  - Fix the misses before showing, or report them plainly. Say what you checked.

## Keeping things

- **Never delete anything without the user's yes on that exact name.** No exceptions: not a take nobody has seen yet, a version, a voice, an element or a file that looks unused.
- Before calling anything unused, list every delivered film in `assets/final-cuts/`. Map each asset to every film.
- Treat everything listed in `film-records/` (the voices in `voices.md`, the sheets, reference images and element ids in each film's record) and in `assets/library/` as in use.
- Show the exact delete list, get a yes on that list, and never go past the names the user confirmed. A deletion on Higgsfield cannot be undone.
- **Keep raw originals.** Keep every raw generation and recording; make every edit as a copy. Any script that trims, speeds up or processes generated media writes the original somewhere permanent first, never only into a scratch folder. For recordings: [[Flow v3.4 - 3 Voices and video elements]].
- **Keep scratch inside the studio, never in `/tmp`.** A film's scratch (viewing copies, contact sheets, crops, check frames, downloaded voice previews, masks, test renders) goes in `$FILM/scratch.nosync/`, one subfolder per job; the tools' own scratch stays in their `*.nosync` folders (`cut/segs.nosync/`). Scratch that belongs to no film (a kit check) goes in `scratch.nosync/` at the studio root. Every `*.nosync` folder stays out of git. Give every agent this rule in its brief, and point any command that would write to `/tmp` at the scratch folder instead. Clear your own scratch when done; never another session's. Logs and lists a later session needs go in the film folder itself, never in a scratch folder.
- Keep the film's regeneration log, `$FILM/regeneration-log.md`: for every take, what changed, the misses by category, the credits and what to do differently.
- **Never print a key, a signed URL or a session token.** Higgsfield is reached through its MCP server, with no key in the studio. Download results without echoing their URL; `upload.py` keeps upload links out of sight. No key or signed URL goes into chat, a note, a card or a log.
- **No assistant model identifiers** in a note, a film file, a card or a prompt.

## Sound

- **Keep each clip's own generated sound.** In the first cut, trim and order the generations with their own audio. Never swap whole clips or every line for studio takes. Patch a broken word with a targeted fix, and say the reason up front. Method: [[Flow v3.4 - 9 Edit]].
- **Lay the user's music untouched:** full range, full stereo. Set only its level, the dip under speech and the deliberate stops. Levels and scoring: [[Flow v3.4 - 11 Sound and music]].
- When a word could mean the picture or the sound ("lo-fi"), ask, or make the cheap reading first (a low-res video).

## Git and files

- **`$FILM`** in every command and path is the full path to the film folder, set as in [[Flow v3.4 - 1 Setup and story]].
- **Make no git commits** and never push. The studio is the user's: if they keep it in git, they commit when they want.
- Deliver only finished films, every 1080p cut included, to the film's folder in `assets/final-cuts/`. Keep everything else in the film folder. Storage: [[Flow v3.4 - 1 Setup and story]].

## After the script locks: work in parallel

Run two chains at once after the script locks. Fan the jobs out to agents and land each result where the app shows it, as it comes back.

1. **Write the script and lock it** ([[Flow v3.4 - 1 Setup and story]]).
2. **Start both chains together, at the lock.** The lock is the go for the first round of every asset in them (Spending above). The first choice put in front of the user after the lock is the location pick: ask for the location candidates first, and make their card the first thing the app points the user to (Waiting for you, What's next). Every other card follows it.
   - **Chain A, the places**, in this order:
     1. For each location, make candidates for its look and feel, wide, each card saying what its layout commits the scenes to ([[Flow v3.4 - 4 Locations and props]]).
     2. The user picks one picture per location. That is the location's first gate.
     3. Without asking, build the grey 3D room from the picked picture, each element built for what it is in the story (seating, a stage, a door), and fit it to the picture. Render the plan from above from the room, with its legend, and show it on a card that asks for a yes and says what each element of the pick is for. That yes is the location's second gate; paint nothing before it. A layout question that changes how a scene plays goes to the user once, at the pick or on the plan's card, and changes the room before any painting. After the yes, without asking, paint the master and every view over colour renders of the room, measure each against its render and repaint a failing one.
     4. Once the plan has its yes, build the previz in that same room ([[Flow v3.4 - 5 Previz and storyboards]]). Do not wait for the faces, sheets or elements: use grey stand-ins for the people, with heights from the brief; fit the picked faces and clothing in as they are chosen. The QC critic runs on it by itself (Agents below).
   - **Chain B, the people**, beside chain A, each character built in this order: options for the face ([[Flow v3.4 - 2 Characters]]); once the face is picked, the clothing as its own job, apart from the face and the body type; then the voice ([[Flow v3.4 - 3 Voices and video elements]]). Put each round in front of the user after the location card, while the location and previz work goes on. A character's voice is part of that character's own creation, never a job of the lock: make its options only after its face is picked, from a brief written from the face, and put them in front of the user with the face and who the character is on the card. A character reused from the library comes with its voice already picked: no voice round and no voice card for it.
3. **GATE: the taste picks**, in this order: the location first; then, for each character, the face, then the clothing, then the voice. Wait for each pick on its card (approvals above).
4. **Then build on the picks:** the video elements, the boards with the real cast and the scene prompts. Then the one **GATE: "Go for the video?"** (Spending above), then the generations.
5. **A later change to the script** redoes only the parts it touches. Keep everything else that is already done.

The aim is a film a day.

## Agents and waiting

- **Delegated agents run on Opus.** Give every Agent call, and every `agent()` inside a workflow script, judges and verifiers included, `model: "opus"`; none inherits the main thread's model. Say in the launch line that the agents run on Opus. If a task truly needs the stronger model, say so and ask first.
- **In a film thread, Alma is the orchestrator.** Keep the thread open for the user's next ask. Hand every task longer than a few steps to a background agent (`model: "opus"`, `run_in_background: true`) with a tight brief: downloads, landing and checking takes, finalizes and upscales, removing music, placing music and sound, batches of edits, research, image rounds. Answer the user at once with what was started.
  - Keep for yourself only what these rules give to Alma alone: submitting video generations (takes for the same scene one at a time, as [[Flow v3.4 - 7 Takes]] says) and writing the shared records (`review/cards.json`, `taste.md`, cut drops, the `spend.md` rows an agent does not write itself). Do each of these as one quick step from the agent's report; agents never write those records. The one exception: an agent that lands and checks a take runs `land.py` itself, and the take's card that `land.py` writes into `review/cards.json` is its to write.
  - When several asks arrive, give each its own agent at once. Never work through them one after the other.
  - Report each agent's result to the user when it lands.
- **The QC critic runs by itself.** As soon as a generation's previz and boards are made and its free checks have run ([[Flow v3.4 - 5 Previz and storyboards]]), start a quality-control critic agent on them without being asked. It reads the previz data (shots file, start and end states, cameras), the boards and the plates, grades them 1 to 10 and names the exact fix per miss. Apply its fixes yourself without asking and run it again, up to three rounds or until 8.5, then show the user the result. The same critic runs on each scene prompt before the video gate. How a QC report is written: the app's QC recipe, `../recipes/qc-critic.md`. What it checks: [[Flow v3.4 - 5 Previz and storyboards]] and [[Flow v3.4 - 6 Scene prompts]].
- Write an agent's or a model's brief as the intent plus the hard constraints (API limits, fixed lines, paid-for rules). Leave creative judgement to the model.
- **Wait on renders actively.** After a submission, poll with `jobs_wait` until each job is done. Land and check each one as it comes back ([[Flow v3.4 - 7 Takes]]), and report.
- Never end a turn with a scheduled check-in or a "check back later" while the user is around. Use `send_later` only when the user is clearly away.

## Access prompts on the Mac

- The first command that reaches a folder macOS protects (Desktop, Documents, Downloads, an external drive) can raise an "allow access" prompt that only shows on the Mac. Warn the user before you run it. Run such commands with a time limit: `perl -e 'alarm N; exec @ARGV' …` (macOS has no `timeout`).
- A hang or a time-out there means a prompt is waiting. Tell the user at once that access is blocked, probably by a permission prompt on the Mac. Never skip the step quietly.
- The lasting fix: System Settings, Privacy & Security, Files and Folders, for the app that runs Alma.

## Moderation

- Blocked attempts are free. No word is banned from a prompt beforehand.
- **After a refusal, check the prompt for not-safe-for-work words and words that lean that way** (such as "bare" or "weeping"), and replace those. Then send it again.
- If it is still refused, reword the directions: neutral verbs, no touching, only what is in frame, "costume design reference for a film" for a costume. Send a torso or lower-half crop if the full figure trips it. Swear words, armed figures and a body lying flat and still can trip the filter.
- **A child appears only in a scene that is fully safe for work:** nothing violent, no restraints, no threat, fully clothed. When the story puts a young person in a scene with violence, restraint or danger (a captive, a prisoner, a fight), write that person as an adult from the start: a young man or woman in their twenties, who can still be called young in the lines. Check it at the story and the script, and again when the characters and group pictures are briefed, before any picture is generated. The video filter refuses such pictures, and the rule holds regardless of the filter.
- **Never reword a line of dialogue to pass a filter.** Stop and put the choice in front of the user; either fix needs a new go.
  - The one exception is a refusal: when the risky word is inside a spoken line, replace that word in the line, send it again, and tell the user what you changed. The script and the subtitles follow: they show the word that was spoken in the take that is in the film.
- Log every blocked job in `$FILM/spend.md` with cost 0. Tell the user when a frame or a take needed retries.

## The flow's text

- **Rules live only in these notes.** The studio holds code and templates beside them: `tools/` holds every script the notes name, and `templates/` holds a template for every file you write by hand (`templates/README.md` maps each to its place in the film folder and the script that reads it). The `studio-film` skill and the studio's `CLAUDE.md` point to [[Film Flow v3.4]] and hold no rule. Write each rule once, in the note of its stage; other notes link to it.
- Each stage note names its scripts by path with their commands, and the template its steps start from. Change a script that carries a rule together with the rule.
- **Stage notes are instructions.** Imperative, step by step, each one standing alone: purpose, inputs, steps, checks, gates, outputs, tools. They carry no provenance: no dates, quotes, names, version words, history or evidence.
- **The record holds the provenance.** The user's words, the dates, the sessions and the lessons go only into [[Film Flow v3.4 - record]].
- Change these notes only on the user's word. A correction from the user is their word; save it as below. Add, remove or reword nothing otherwise.
- **A fix kept for later goes into `flow-fixes.md`** at the studio root: a fix to the flow the user asks for but wants applied later, a change the flow needs in a script or in the app, and anything the user had to provide by hand that the flow should have known. One row each in its table: the number, the date, the user's words verbatim, what it was about (with the film), the note and step it would change, and whether it is applied. Each row also says where to look, so it can be understood and checked later without the conversation: the film folder, the files by path, the job ids, the card ids and the cut versions, and the session id with the date, the time and words to search for in its transcript (found as under Saving corrections). A row without them gets them before it is taken up. Something the user provided by hand goes in the second table (number, date, what, film). Apply an entry only on the user's word, then mark it applied.
- **A change of route is a new version of the flow** (another video model, another way of building a scene or a film): ask the user before writing one. Corrections and additions go into these notes in place.
- The method notes 6a to 6d are method references. Never edit them by hand; a change to scene direction goes into [[Flow v3.4 - 6 Scene prompts]].

## Saving corrections

Every time the user corrects the work (a rule, a craft note, a question about why you did something), start one background agent that saves the correction, and keep working without waiting for it.

1. **Find the transcript.** It is `~/.claude/projects/<folder>/<session id>.jsonl`, where `<folder>` is the full path of the studio folder with every `/` and `.` turned into `-` (a studio at `/Users/sam/films/studio` writes to `~/.claude/projects/-Users-sam-films-studio/`). The live session's file is the newest `.jsonl` there: `ls -t ~/.claude/projects/<folder>/*.jsonl | head -1`. Check that its last user turn is the correction. The file name is the session id.
2. **Spawn the agent** with the Agent tool, `model: "opus"` and `run_in_background: true`, on the brief below, filled in. Say in one line in the thread that it is running.
3. **Keep working.** Send a further correction to the same agent with `SendMessage` while it runs; never start a second one.
4. **Report** when it finishes, one line per correction: the note and section it went into, and whether it was new, an update or a duplicate.

Where a correction goes:

| About | Note |
|---|---|
| film folder, IDs, storage, story and script | [[Flow v3.4 - 1 Setup and story]] |
| faces, sheets, skin | [[Flow v3.4 - 2 Characters]] |
| voices, recordings, video elements | [[Flow v3.4 - 3 Voices and video elements]] |
| locations, views, props | [[Flow v3.4 - 4 Locations and props]] |
| previz, grey boards, storyboard pages | [[Flow v3.4 - 5 Previz and storyboards]] |
| scene prompts, acting and fight direction | [[Flow v3.4 - 6 Scene prompts]] |
| generating, landing and checking takes | [[Flow v3.4 - 7 Takes]] |
| redos and pick-ups | [[Flow v3.4 - 8 Redos]] |
| the cut | [[Flow v3.4 - 9 Edit]] |
| 1080p, upscale and finalize | [[Flow v3.4 - 10 Finish and 1080p]] |
| sound and music | [[Flow v3.4 - 11 Sound and music]] |
| captions, posting, film records, published links | [[Flow v3.4 - 12 Release]] |
| services, prices, machines, keys | [[Flow v3.4 - 13 Services and costs]] |
| anything that holds at every stage | this note |
| not about filmmaking (another project, a machine or tool note) | nowhere: tell the user instead |

The brief:

```
You are saving the user's corrections from a live Claude Code session into Film Flow v3.4, in
<the studio folder's full path>/flow/.
Edit only the stage notes named below and "Film Flow v3.4 - record.md" in that folder. Never edit the method
notes 6a-6d, tools/, templates/, the app, the film's folder, its prompts or git. A correction that is not about
filmmaking is saved nowhere (no memory folder, no other project): name it in your report, and the main thread tells the user.
Never print an API key or a signed URL; never write the assistant's model name into a note. Use the studio's
.venv/bin/python for scripts.

THE CONVERSATION: transcript <jsonl path> (session <id>, <date>, film <name>, <what was being worked on>).
Read ONLY from the user message beginning "<first words>" to the end. Stream it line by line; transcripts run to
hundreds of MB. The user's turns are message.role == "user" text blocks (not tool_result blocks) and queued mid-turn
messages (attachment.type == "queued_command"); read assistant text only to understand what a correction was about.

THE CORRECTIONS (verify each against the transcript, quote the user verbatim, say what it was about):
1. <the correction as the main thread understood it> - <context> - likely note: <v3.4 note and section>

DUPLICATE CHECK: search every v3.4 note for the same rule first.
Already there: leave the stage note as it is; write only the record entry.
Partly there: rewrite the rule in place so the note states the whole rule once.
New: add it as a step, check, gate, output or tool in the section of the stage note it belongs to.

TWO WRITES PER CORRECTION:
1. The stage note: the clean rule as an instruction to the AI. Imperative, short plain sentences, no em-dashes,
   no provenance (no dates, quotes, names, version words, history or evidence).
2. "Film Flow v3.4 - record": one row of its table: the date of the user's message, their words verbatim, what it was
   about, the session id and transcript path, the film and the evidence (when the correction came from a take), the
   note and section the rule went into, and new / update / duplicate.

The main thread is editing <files> right now; stay off them.
Return the notes changed and one line per correction: new / update / duplicate.
```
