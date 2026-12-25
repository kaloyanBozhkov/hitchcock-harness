---
tags: [ai-filmmaking, film-flow, film-flow-v3-5]
version: 3.5
status: live
---
# Film Flow v3.5

Film Flow v3.5 is the flow this studio uses. It ships with Hitchcock Harness and needs only Claude and Higgsfield: every paid job goes through the `higgsfield` MCP server, and everything else runs on the user's Mac, free: the app, ffmpeg, the studio's Python, Blender for the previz, Demucs for stems and Whisper for transcripts (both run by `uv`). `./setup.sh` in the app's folder installs or checks them all.

It makes a short AI film, under three minutes: video on the default video model (today Seedance 2.5, [[Flow v3.5 - 13 Services and costs#The default video model]]) built from character video elements, empty location views and grey Blender storyboards, made in Hitchcock Harness, the user's app: cut on its Edit page, finished at 1080p on the same timeline, scored, subtitled and released from its pages. The script is cut into **generations** (`S1`, `S2`…; a scene split off another is `S2.1`): a generation is one video job of 4 to 30 s with a few shots inside, with one prompt and one shots file.

The flow is organised so that the rules are in front of you at the moment they are needed. It has three layers:
1. **The card**, ten rules that hold at every moment. It is always loaded; the app gives it to you at every start and again after every compaction ([[Flow v3.5 - 0 Standing rules#What the app does for you]]).
2. **The task pages**, one per kind of moment. Each is short, holds the rules that moment needs, and is opened at that moment.
3. **The reference notes**, the stage and method notes, for commands, file names and the full steps. A task page, or a stage's row below, sends you to one of them. [[Flow v3.5 - 0 Standing rules]] is the reference note of every stage, opened by the section a card rule, a task page or a stage's row names; it is never read in full.

One rule, one home: each rule is written in one note, and every other note links to it with a one-line pointer. Where a reference note and a task page disagree, the task page and the card hold.

A film is made overnight, over hours of the model's work, not in one sitting. Quality of execution comes before speed of execution. Say so to anyone a film is made with.

## 1. The card

[[Flow v3.5 - Card]]

## 2. The task pages, and the moment each is opened

| Task page | Open it |
|---|---|
| [[Flow v3.5 - Drawer - Retake]] | Before any redo, retake or pick-up, whether the user asked for it or you are about to propose it. Open it with the chest, from the app's folder: `(cd .. && npm run -s chest -- retake --film <film>)` |
| [[Flow v3.5 - Task - Fight or action scene]] | Before planning, writing or redoing a fight, a chase, a run or any action where bodies must stay where they are |
| [[Flow v3.5 - Task - Conversation scene]] | Before writing, briefing or redoing a scene where people talk |
| [[Flow v3.5 - Task - A change before any take]] | When the user changes the script, a prompt or the scene structure (a scene split, merged, moved or cut) before any take of it exists |
| [[Flow v3.5 - Task - About to send paid videos]] | Before any paid video job (a take, a redo, a probe, an element clip, a test, an experiment or a 1080p pass), and just after sending it (steps 6 to 8) |
| [[Flow v3.5 - Task - Takes just landed]] | When a video job has come back |
| [[Flow v3.5 - Task - Putting takes into the cut]] | Before a take, a pick-up or a piece goes into the cut or a shot is swapped, and when a moment or a scene cannot be found in the Takes view |
| [[Flow v3.5 - Task - Writing a brief for a sub-agent]] | Before every Agent call |
| [[Flow v3.5 - Task - Finishing and 1080p]] | Before any finalize, upscale, master or delivery |
| [[Flow v3.5 - Task - Release texts]] | Before writing or changing any title, caption, description, comment, tag list, thumbnail text or contest text |
| [[Flow v3.5 - Task - Just after a compaction]] | As the first thing after a compaction |
| [[Flow v3.5 - Task - A film or a take on Muse Video 2]] | When the user names Muse Video 2 for a film or a take: before you plan, prompt, send, redo or finish anything on it |
| The app's recipe `blender-film.md` (`../recipes/blender-film.md`) | When the brief says `Video: Blender`: before you plan, cast, stage or render anything on it |

The chest is the list of your tools, drawer by drawer, run from the app's folder (one level above the studio): `(cd .. && npm run -s chest)` lists the drawers, and `(cd .. && npm run -s chest -- <drawer> --film <film>)` opens one with its tools and the rules it pulls in from other notes. Open a drawer with the command, not as a file: only the command prints the tools' list and the pulled-in rules. The Retake drawer is the first drawer of film methods; the other stages still use their task pages and rows.

## The stages with no task page

Open the stage's reference note, and keep in front of you the rules of it that are most often broken (from the note's own checks):

| Stage | Open | Most often broken |
|---|---|---|
| Setup and story | [[Flow v3.5 - 1 Setup and story]] | The title is asked, the setup defaults never (step 3). Every version of the story is its own file, settled before any script. A line or a card the user gives stands word for word in every draft (card rule 9). Every generation is timed from its words, 4 to 30 whole seconds (step 24). The lock comes on the Story page, never on a card (step 28). After the lock, both chains start at once ([[Flow v3.5 - 0 Standing rules#After the script locks: work in parallel]]). |
| Characters | [[Flow v3.5 - 2 Characters]] | Every briefed detail checked panel by panel at full resolution. The face at rest in every panel, no expression. Every face at the character's true age, within about five years. The skin fixed before any picture is shown (steps 24 to 30). |
| Voices and video elements | [[Flow v3.5 - 3 Voices and video elements]] | Every recorded take checked by speech-to-text, word for word. The element line cut from the picked preview untouched. The element clip checked from full-size frames: word for word, said once, no stray sound. A character with an element gets only the element as its reference (step 32). |
| Locations and props | [[Flow v3.5 - 4 Locations and props]] | Three gates, each before any view is painted: the pick, the plan shown as a few simple pictures, the dressing (step 5). Every painting measured against its plate before anyone sees it. A new view checked axis first, never fixed by mirroring. Views empty of cast. |
| Previz and storyboards | [[Flow v3.5 - 5 Previz and storyboards]] | The previz checked against the scene text and the location view, shot by shot. Poses checked from a free view, never only through the shot camera. The seam checked at every join. The whole film's previz shown as one entry, checked on the Edit page, no card per scene (step 25). |
| Scene prompts (talk and fights have their own pages) | [[Flow v3.5 - 6 Scene prompts]] | Write what happens; a ban only for what a take of this film did, the standing exceptions kept (step 4). A character with an element gets only the element (step 11). Never edit the assembled prompt by hand: fix the sources, assemble, check to PASS (step 14). A change makes the next version and is shown again (step 18). |
| Sound and music | [[Flow v3.5 - 11 Sound and music]] | Every clip's own sound kept; the music-out sound only over the stretches where the user hears music. The user's music laid untouched. The mix is the user's: never change their levels or fades ([[Flow v3.5 - 0 Standing rules#Sound]]). |
| Subtitles, the final and the debrief | [[Flow v3.5 - 12 Release]] | The subtitles are lines on the cut's subtitle track, made at 1080p when the user says "Create subtitles" (steps 1 to 7). The master is made when the user says the film is finished, and its yes is the film's one yes ([[Flow v3.5 - Task - Finishing and 1080p]], steps 8 to 10, with its one delivery to `assets/final-cuts/`). The user names the final on the Release page; a final over 60 MB gets a smaller file for posting, made by the app, and a final of 60 MB or less goes out as it is (step 10). The debrief asks why the user changed what you proposed (12 Release, The debrief). The texts: [[Flow v3.5 - Task - Release texts]]. |

At every stage: the basics under [[#Always true (the basics)]].

## Before any work

### Session start

1. Check that the session runs in the studio folder: the folder that holds `flow/`, `tools/`, `templates/` and `assets/`. The app starts Alma there. If the folder is wrong, tell the user and wait.
2. Check the local tools: `.venv/bin/python --version`, `ffmpeg -version`, `ffprobe -version` and `uv --version` answer. If one does not, tell the user to run `./setup.sh` in the app's folder (one level above the studio) and wait. The same script installs or checks Blender, and `uv` runs Demucs and Whisper.
3. Check that the `studio-film` skill loaded (`.claude/skills/studio-film/SKILL.md` in the studio), not a skill named plain `film` from another setup. It points here.
4. Check that the `higgsfield` MCP server is present: its tools (`mcp__higgsfield__…`) are in your tool list. Make every Higgsfield call through the `higgsfield` server, never through another Higgsfield connector (such as the claude.ai Higgsfield AI connector, whose tools have other names). If it is missing, tell the user and wait.
5. Before you quote anything, read the user's Higgsfield balance and plan with the `higgsfield` server's `balance` tool.
6. Read the card and this index, and nothing more. Open [[Flow v3.5 - 0 Standing rules]] only by the section a card rule, a task page or a stage's row names. On a first film, also read its section [[Flow v3.5 - 0 Standing rules#A first film]].

### Always true (the basics)

1. Never delete anything without the user's yes on that exact name, and never go past the names confirmed ([[Flow v3.5 - 0 Standing rules#Keeping things]]).
2. Keep every raw generation and recording; every edit is a copy. Scratch goes in `scratch.nosync/` folders inside the studio, never in `/tmp` ([[Flow v3.5 - 0 Standing rules#Keeping things]]).
3. Never print a key or a signed URL; no assistant model name in a note, a film file, a card or a prompt ([[Flow v3.5 - 0 Standing rules#Keeping things]]).
4. Approvals come by ID, on a card, or in the user's own words naming the thing ([[Flow v3.5 - 0 Standing rules#Showing the work and judging]]).
5. Verify before presenting: a checklist of the briefed details, checked at full size, frames pulled by frame index ([[Flow v3.5 - 0 Standing rules#Showing the work and judging]]).
6. Every round of candidates comes with a prediction from `taste.md`, and every pick goes into it ([[Flow v3.5 - 0 Standing rules#Showing the work and judging]]).
7. Every agent runs on Opus (`model: "opus"`), in the background ([[Flow v3.5 - 0 Standing rules#Agents and waiting]]).
8. Make no git commits and never push: the studio is the user's ([[Flow v3.5 - 0 Standing rules#Git and files]]).
9. The first command that reaches a folder macOS protects is warned about and time-limited; a hang means a permission prompt on the Mac: tell the user at once ([[Flow v3.5 - 0 Standing rules#Access prompts on the Mac]]).

### Every stage

1. Read the card.
2. Open the task page of the moment at hand; for a stage with no task page, its row above. Then the reference note the page or the row names, by the section the step needs.
3. Say the stage back to the user in one line. Then follow the steps.
4. At a gate, show the thing on its page in the Hitchcock Harness with a card that asks, say in the thread what is up and on which page (the page as a link), and wait for the user's answer on the card.

## The gates, in the order of a film

Each is written in full in its stage note; what counts as a go: [[Flow v3.5 - 0 Standing rules#Spending]].
1. **Setup and story:** the public title; the user settles the story; the user locks the script on the Story page, which is the go for the first round of every asset.
2. **Locations** (the first card after the lock): the pick; the yes on the plan, shown as a few simple pictures; the yes on the dressing; a prop at the centre of a shot picked among its designs.
3. **Characters:** the face; the look; the sheet by ID; a sheet variant by ID when it is over the small-still limits.
4. **Voices and elements:** the voice, heard on its card; the element's go card per character; each element clip's yes, which is also the go for its 1080p finalize.
5. **Previz and "Go for the video?":** one entry for the whole film, checked on the Edit page, carrying the quote for the first takes; its approval is also the go for the video, the one hard spend gate. A long take keeps its own go card beside it.
6. **Scene prompts:** shown on their cards as information; no gate of their own.
7. **Takes:** none for the first takes; a second take on its own go; the keeper among a scene's several takes; the full-video check on the AI editor's first cut.
8. **Redos:** the go per redo (a redo the user asked for is its own go); the keeper by take ID.
9. **Edit:** the AI editor's first cut laid on the user's yes; the user's cut is theirs; no yes card on a version (checked on the Edit page along the way); the user's word that it is ready for 1080p.
10. **Finish:** the go for the 1080p spend; a go for each fix of a 1080p shot (a standing word covers both).
11. **Sound and music:** the yes on the music-out sound; the pick of each effect; the music version. The mix has no yes card.
12. **Release:** the subtitles laid; the master, made once when the user says the film is finished, and its yes, the film's one yes at the end; every line of copy written or picked by the user; each post made by the user by hand from its Release page.

## 3. The reference notes

The stage notes, in the order of a film:

| | Note |
|---|---|
| 0 | [[Flow v3.5 - 0 Standing rules]] |
| 1 | [[Flow v3.5 - 1 Setup and story]] |
| 2 | [[Flow v3.5 - 2 Characters]] |
| 3 | [[Flow v3.5 - 3 Voices and video elements]] |
| 4 | [[Flow v3.5 - 4 Locations and props]] |
| 5 | [[Flow v3.5 - 5 Previz and storyboards]] |
| 6 | [[Flow v3.5 - 6 Scene prompts]] |
| 7 | [[Flow v3.5 - 7 Takes]] |
| 8 | [[Flow v3.5 - 8 Redos]] |
| 9 | [[Flow v3.5 - 9 Edit]] |
| 10 | [[Flow v3.5 - 10 Finish and 1080p]] |
| 11 | [[Flow v3.5 - 11 Sound and music]] |
| 12 | [[Flow v3.5 - 12 Release]] |
| 13 | [[Flow v3.5 - 13 Services and costs]]: how to call each Higgsfield job and quote its cost; the Mac's tools |

The method notes: [[Flow v3.5 - 6a Prompt engine]], [[Flow v3.5 - 6b Acting]], [[Flow v3.5 - 6c Fight scene]] (with its folder `6c Fight scene references/`), [[Flow v3.5 - 6d Anamorphic look]].

[[Film Flow v3.5 - record]] holds this flow's own record: the user's words behind each change of a rule, the dates and where each rule went. Nothing in it is a rule. Fixes the user wants kept for later are in `flow-fixes.md` at the studio root.

## Where things are

Every path is relative to the studio folder, Alma's working directory.

- **These notes**, in `flow/`, are the only place the rules live. The code lives beside them:
  - `tools/<area>/` holds every script: `film`, `higgsfield`, `stt`, `stills`, `voices`, `previz`, `prompts`, `takes`, `edit`, `finish`, `music`, `stems`, `release`, `review` (voice and word-fix templates only), `lib`, `setup` (`install_local.sh`, run by `./setup.sh`), with `deliver.py` and `disk_report.py` at the top of `tools/`. Run them with `.venv/bin/python`. A reference film's words come from `tools/stt/transcribe.py --audio <the film's file> --words-out <json>`. Every stage note names its scripts by path with the command. A route whose steps are more than one script's command has them in the README of its folder: Whisper transcripts in `tools/stt/README.md`, Demucs stems in `tools/stems/README.md` (both local and free), the score in `tools/music/README.md`, the 1080p finalize and the upscale in `tools/finish/README.md`.
  - The app's own commands the notes name (`scripts/film-status.ts`, `scripts/take-tool.ts`, `npm run chest`, `npm run scene-names`, `npm run join-words`) live in the app's folder, one level above the studio, and run from there: `(cd .. && <command>)`. The app's recipes, `../recipes/`, say how the app reads and shows what you make.
  - `templates/` holds a template for every file you write by hand. `templates/README.md` maps each one to its place in the film folder and the script that reads it. Every stage note names the template its steps start from.
- **The film's files** live in `assets/films/<film>/`. In every command `$FILM` is the full path to the film folder, `$PWD/assets/films/<film>` taken in the studio folder. Each generation has its folder `generations/<G>/` (`S1`, `S2`, `S2.1`…; a pick-up is `generations/FIX-<name>/`), with one folder per take under `takes/take<N>/` that holds the take, its transcript and its checks. Finished films go to `assets/final-cuts/<YYYY-MM-DD> <Public Title>/`. The library of picks across films (faces, voices, characters, locations) is `assets/library/`. `films.txt` at the studio root lists the films the app shows. Layout and IDs: [[Flow v3.5 - 1 Setup and story]].
- **Records**, at the studio root: `taste.md` (every pick the user made, with your prediction), `flow-fixes.md` (fixes the user wants kept for later), `published-links.md` (every post), `film-records/<Public Title>.md` and `film-records/voices.md` (what each released film used), `finished-scripts/<Public Title>.md` (every finished film's script, read for inspiration before a new script). In the film folder: `brief.md` (with the corrections the user gave for that film), `spend.md` (its one header from `templates/spend.md`) and the regeneration log.
- **Corrections** from the user hold for the thread and are written into the film's `brief.md`; a rule of the flow changes only on the user's word that it is for the flow. The procedure: [[Flow v3.5 - 0 Standing rules#Saving corrections]].
