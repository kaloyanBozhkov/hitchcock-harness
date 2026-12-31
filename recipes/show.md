# Show · the recipe

Alma reads this file whenever she puts something in front of the user, or needs the user to choose, say yes or give a go. It says how the harness finds what she made and how an answer comes back. It holds no film rule: what a round is, how big it is, what gets checked before it is shown and when something counts as approved are in the stage notes, and they win wherever this file seems to differ.

## What the harness shows by itself

The pages are built from the film folder, a moment after a file is written. Nothing has to be registered. Two things are read:

1. **The film's folders.** Each page lists what its folders hold, newest first.
2. **`review/cards.json`**, the film's record of every card you show the user. Every card in it shows in the harness under "Shown to you", on the page it belongs to, a moment after you write the file. Nothing else has to be run or built for a card to show.

The harness lists what it cannot read in the file among the film's warnings: a file that is not JSON (then no card shows), a card type it does not know (`card`, `asset`, `group`, `video`, `videos`, `audio`, `images`, `script`, `lines`, `shotlist`; another is shown as a plain card), an `"at"` that is not a place, an asking card without an id of its own, two asking cards with one id. Write the file whole and valid every time, and look at the page after a change that matters.

## The flow's card

When the live flow folder has a card (a note ending in "- Card.md", from v3.5), the harness puts its text at the end of your standing instructions at every start and gives it to you again right after each compaction of your context, read fresh from the flow folder. It is the flow's own text: follow it as the flow's rules, and open the note itself when you need its links. With no card in the live flow nothing is added.

## Where files go so the pages find them

Use the folders `new_film.py` made and the stage notes name. These are the ones where a wrong folder hides the work:

| Work | Folder (inside the film folder) | Where it shows |
|---|---|---|
| Research notes | `refs/research/*.md`, the first heading is the title | Story |
| Recorded lines and their takes | `audio/lines/`, `audio/takes/`, `voices/lines/` | Sound |
| Re-voiced or cloned words and names | `voices/names/`, `voices/clone*`, `voices/fix*`, `voices/word*` | Sound |
| Table reads | `audio/table-reads/`, `audio/table-read*` | Sound |
| Music takes, plans, seeds | `audio/score/`, `audio/music/` | Sound, and the Music line on Finish |
| Sound effects | `audio/sfx/` | Sound |
| Stems | `audio/stems/`, `audio/clean-voices/`, `cut/stems.nosync/` | Sound |
| A mix or a loudness pass kept as a sound file | `audio/master/` | Sound |
| The film's finished sound | the master the app renders from the cut's tracks (`cut/renders/v<n>-master.mp4`, the edit recipe), not a sound folder | Finish and the Edit page's Renders tab. The Sound step (`page:sound`, reached from Edit's list on the board) is done once a yes on a master card at `sound` is recorded (its title names the master and the version; write such a card only where the flow asks for that yes), or a final is named in `social/release.json`; on older films also a finished film named `final` or a mix in `audio/master/` |
| Raw recordings | `audio/raw/` | Sound, as their own group |
| What a person recorded, as it came | `audio/own/` (written by `own_voice.py`) | Sound, "Own recordings" |
| Any other sound | its own folder under `audio/` | Sound, under the folder's name |
| Cut versions | `cut/v<n>.json` (written by the harness only, from a save or your drop: the edit recipe) and their renders | Edit |
| Other renders of the cut, made outside the app's renders | `cut/*.mp4` | Edit, "Cuts on disk" |
| A title card, a graphic, any piece made for the cut that is not a take | `cut/cards/`, or `edits/<name>/` | Edit, "Title cards and made pieces" |
| 1080p files | `cut/*1080*`, `video/1080/` | Finish |
| Caption files | `subtitles/*.srt`, `social/*.srt` | Finish |
| The finished film | the master the user names as the final on the Release page; the harness records it and its companions in `social/release.json` (`final`, the release recipe) | Release. Older films: a file in `cut/` or `social/` with `final` or `as-posted` in its name, under "Finished films" |
| The release: the final, the facts, each platform's texts and sending | `social/release.json` (the release recipe) | Release and each platform's page |
| Where the film was posted | the film's section in the note the release stage keeps (`studio/published-links.md`), a row per platform | Release, "Posted" |

**A person's own voice for a character** (a Blender film). When the user wants to speak a character themselves, or sends a recording of its lines, no voice round is made and nothing is quoted: mark the character with `tools/voices/pick.py <CID> --own --note "<their words>"`, give them the lines from `tools/voices/record.py --todo`, and file what they attach by its full path with `tools/voices/own_voice.py <path>` (`--lines V05` when only some lines are in it). When it says "OTHER WORDS", show the user both versions and let them choose: change the script, or record the line again. Use `--said` only when they say that it was heard wrong. The rest is in `tools/voices/README.md`, Own recordings.

When the same sound exists as `.wav` and `.mp3` side by side, the page plays the `.mp3`; keep both.

Only files show. A result that is a link (a music take that lives on the maker's site) has to be downloaded into its folder first; until it is, a card about it needs an `options` list (below) for the user to pick from.

## Naming a page in the chat

When you tell the user that something is on a page, make the page's name a link, so one click takes them there in the same window. Write it as a Markdown link whose target starts with `page:`:

| Where | Write |
|---|---|
| The board | `[the board](page:main)` |
| Story | `[the Story page](page:story)` |
| Locations and views | `[the Locations page](page:locations)` |
| Shots, Previz and storyboards | `[the Previz step](page:previz)`, `[Shots](page:shots)` |
| The picks waiting for the user | `[Your picks](page:picks)` |
| All characters, one character | `[the Character page](page:character)`, `[C02 Tobias](page:character/C02)` |
| Voices, character elements | `[Voices](page:voices)`, `[Character elements](page:elements)` |
| All scenes, one scene | `[the Scenes page](page:scenes)`, `[S3](page:scenes/S3)` |
| The first takes: every scene's prompt, its references and the quote | `[the Go page](page:go)` |
| Edit, Finish, Sound, Release | `[the Edit page](page:edit)`, `page:finish`, `page:sound`, `page:release` |
| One platform's page on Release (its id in social/release.json) | `[TikTok](page:release/tiktok)`, `[YouTube Shorts](page:release/youtube-shorts)` |

A clip made on a scene that is not one of its takes (a test take, a trial) shows on that scene's page in the open, under the takes, as "Test takes": give its card `"at": "scenes"` and `"for": "<the scene>"`, keep its file outside `generations/`, and link it as `[the test takes](page:scenes/S2#tests)`. A web address written out in full is a link too and opens in a new tab.

After the takes, a decision about something on the cut is made on the Edit page, in the cut: link the place, not only the page. The page opens with the playhead a second before it; nothing plays until the user presses play, and nothing is saved until they keep it:

| What to decide | Link (in chat or a card's words) |
|---|---|
| One clip of the cut (an effect, a title card, a shot) | `[the laugh in the cut](page:edit?clip=s-laugh2)`: that clip selected and brought into view; the id as `cut/working.json` has it (`A4:s-laugh2` names its track too) |
| A moment | `[00:01:12](page:edit?t=72.0)` (seconds) or `page:edit?at=1732` (frames) |
| A take, tried in its shot's place | `[take 3 in the cut](page:edit?take=FIX-S4-knock-take3&shot=S4:7a)`: shown in place and not in the film, as a shot selected in the Takes view; the user keeps it with "Use in the film" or drops it with "Back to the film". `take` is the take's file (its path from the film folder, or its end), `FIX-S4-knock-take3` or `S4 take 2`; `shot` (`S4:7`, `S4:7a`) when the take has several shots and only one is meant (without it, every shot of the take goes in) |
| A sound's try, heard in its place | `[try 4 in the cut](page:edit?sound=crowd-laugh-long&try=4)`: the sound's clip selected (its folder under `audio/sfx/`) and that try in its place; Enter uses it, Esc goes back, ↑ ↓ steps through the other tries |

A card about one of these says so with `"cut"`, and shows the button "See it in the cut" (a sound: "Hear it in the cut") that opens the same place: `"cut": {"clip": "s-laugh2"}`, `{"take": "generations/FIX-S4-oar/takes/take3/FIX-S4-oar-take3-480p.mp4", "shot": "S4:7a"}`, `{"sound": "crowd-laugh-long", "try": 4}`, `{"t": 72.0}`. A sound pick card (`"sfx"`) and a pick among takes of a scene that is in the cut get their buttons without it. What the page cannot find (a clip not in the cut, a sound not on the timeline yet) leaves the page as it is and its toolbar says what was not found. A take that lands for a shot already in the cut is shown by itself: its clip on the timeline gets a quiet "1 new take" mark, which puts it in place the same way. A later take of a scene that is looked at but not in the film (and not turned down on the New takes page) keeps showing: each clip of the older take gets a dashed line along its foot (with a small "newer take" ring on a wide clip), and the Inspector's "Newer take" row says "S3 · take 2 · 9 Dec, not in the film" with "Try in place"; point the user there when they ask whether a redo exists.

Link the most exact page: a scene's own page for a take, a character's own page for a face. One link per thing named is enough. A plain "the Story page" is linked by the harness anyway; a card's title is not, so name the page the card is on and link that. A link to a web address opens in a new tab; never link a file path.

## What the Scenes page reads about a take

The Scenes page shows every scene on one page: its best take, where the scene stands, and why, in one sentence. It reads that from the take's own `findings.md` (in `generations/<G>/takes/take<N>/`), so no card is needed for it.

- **Best: say it on one line.** A line `Verdict: redo — <what to do, as an instruction>`, `Verdict: usable — <with what trim or as which parts>` or `Verdict: good — <what holds>` anywhere in `findings.md` is read as written. Write the sentence as what happens next ("Redo the second half; keep shot 1"), short enough to read at a glance.
- **Without that line** the page reads the first sentences after "Take N, … credits.": "This take needs a redo: …" is a redo, "Usable …" is usable, a note that opens on "What holds:" is good. A redo whose sentence says a part can be kept shows as a partial redo.
- A take with only a clip and no `findings.md` shows as "Landed, not checked yet"; a take with `blocked.txt` or `failed.txt` and no clip shows as blocked or failed.

## What was sent to the model for a take

A take's place on its scene's page shows what went to the model for it, read from `<G>-take<N>-sent.json` in the take's folder (a pick-up's `FIX-<name>-take<N>-sent.json`): the model and its settings in one line, every reference in the order sent with its number as the prompt names it ("Image 1"), each shown as itself, and the prompt as sent. It shows for a take still being made too. A take without that file says that there is no record. Write the file only with the studio's `tools/takes/record_sent.py`, never by hand; the harness writes nothing there. When the user asks what was sent, link the take: `[S3 take 2](page:scenes/S3?take=take2)`.

A scene's page and the Edit page's Takes view show the painted view behind each shot: a small picture with the view's name under the shot's place, and a click opens it large. The harness reads it from the scene's newest prompt that has a media list: the `[TAG]` in the shot's Placement line (else the first in the shot's block, or an `IMAGE REFERENCE <n>`) that is a `VIEW` line, or an image marked `"view": true`, in that version's `<G>-media-v<n>.json`. A shot that names no view shows nothing. To change what shows, change the prompt and its media list; the harness writes nothing there.

## Changing a card: the card command

Add, reword, answer or close one card with a command in the harness's folder ($HARNESS_APP), not with a script of your own that rewrites `review/cards.json`. It checks the change with the parser the pages use and refuses, writing nothing, what would not show as meant (a bad id, an unknown type or place, an asking card without an id, a duplicate id, a file outside the film folder or not there, an option the card does not have). It prints one line: the card's id and what changed. `--dry-run` checks and writes nothing.

```sh
cd "$HARNESS_APP"
npx tsx scripts/card.ts add    --film <film> --section "<heading>" --card '<the card as JSON>'   # or --card-file <file>
npx tsx scripts/card.ts text   --film <film> --id <card> --title "…" --sub "…" --text "…"          # any of the three
npx tsx scripts/card.ts answer --film <film> --id <card> --option take2 --note "<their words>"     # no --option: the button the user pressed
npx tsx scripts/card.ts close  --film <film> --id <card> --note "settled in the chat: …"          # or --replaced-by <new id>, or --removed
```

`add` puts the card at the top of the section with that heading (a new section at the top when none has it) and sets `updated` to now if the card has none. `text` sets `updated` to now and takes off the card's own `progress`, so it waits for the user again. `answer` and `close` write `"answer"` in the shapes this file gives below.

## A card the user talks about instead of answering

When the user writes to you about a card that asks (its chip rides along with their message) and does not press one of its buttons, the harness puts the card "In progress": it leaves "Waiting for you", its options are greyed and locked, and it says that none of them was used. The user sees that the question is being worked on. What is yours:

- **When the work on it ends, close the card or ask again, the same turn.** Settled in the chat: set its `"answer"` (`true`, or `{"note": "settled in the chat: <what was decided>", "at": "<now, ISO>"}`), so it leaves the page. Still a question, perhaps a changed one: rewrite the card with a new `"updated"`, and it comes back to "Waiting for you" with its buttons live.
- **You can say it yourself.** `"progress": "one line of what is being done"` on a card that asks puts it in progress with that line; take the key off when you ask again.
- **Never leave a card waiting whose question is no longer open.** A card overtaken by events, answered in words, or replaced by a newer card gets its `"answer"` with a note saying which. "Waiting for you" must hold only what really waits for the user.

## Cards the user's edit probably settled

The harness never answers or closes a card itself. When the user puts a take into the film on the timeline (or takes it out) and an open card offers that take as one of its files, the harness marks the card "Probably settled": it keeps its buttons, moves under "Probably settled by your edits" and stops counting as waiting. You are told once, with the user's next message, in a line like "The user put FIX-S6-horn take 2 in the film at 23:10; the card ASK-S6-shout-pick offers it and still asks. If that settles it, close the card with a note; if not, leave it." Check the card against the cut. If the edit answers it, set its `"answer"` to the option that matches, or to `{"note": "settled in the edit: <what the user did>", "at": "<now, ISO>"}`. If the card still asks something the edit did not answer (a fix in the sound, a retake), leave it, or rewrite it with a new `"updated"` so it asks only what is still open. The harness can only see this for a card that gives each take as a file (`items` with `"file"`, or options with a file). A card whose options are words only, such as "edited-take1" or "good-enough", is never marked, so give the takes a card is about as files.

## A card that says where it belongs

Older cards are placed by their section and title words, which is a guess. A card you write now says it. Add these to any card; all are optional:

- `"at"`: the page it belongs to. One of `story`, `loc`, `views`, `previz`, `faces`, `clothing`, `sheet`, `voices`, `elements`, `scenes`, `edit`, `finish`, `sound`, `release`. Any other word is reported as a warning and the card falls back to the guess.
- `"for"`: the ID, or the list of IDs, it is about (`"C01"`, `["S2", "S3"]`, `"FIX-S3-grin"`). The card then also shows on that character, location or scene. A pick-up that covers two scenes lists both.
- `"updated"`: when you wrote or last changed the card, ISO (`"2026-11-11T14:05:00Z"`). The pages list cards newest first by it; a card without one sinks to the end.

## A card that asks

When you need the user to choose among options, say yes to what is shown, or give a go for a paid job, write one card that asks. The harness then shows it at the top of its page with buttons, lights its step on the board as "waits for you", and counts it at the gate.

```json
{
  "type": "videos", "id": "ASK-S3-grin-take", "title": "S3 grin: which take",
  "at": "scenes", "for": "S3", "updated": "2026-11-11T14:05:00Z",
  "ask": "pick", "prediction": "take2",
  "items": [
    {"id": "take1", "label": "Take 1", "file": "generations/FIX-S3-grin/takes/take1/FIX-S3-grin-take1-480p.mp4"},
    {"id": "take2", "label": "Take 2", "file": "generations/FIX-S3-grin/takes/take2/FIX-S3-grin-take2-480p.mp4"}
  ]
}
```

- `"ask"` is `"pick"` (one of several), `"yes"` (approve what the card shows) or `"go"` (a paid job; put the quote in `"cost"`, as you would say it: `"cost": "12 credits at 480p draft"`). Which paid jobs get one and which run without a go card is the flow's alone (its card and the standing rules note, "Spending"). Nothing else asks: the harness reads no question out of a card's words.
- **A `yes` or a `go` is for one named thing.** Its `"for"` names the exact asset, take or version it covers (`"C01"`, `"S4"`, `"FIX-S3-sigh"`), and its title says the version (`"C01 sheet v2: approve"`), because the button press counts as the user's yes naming that thing. One go covers what its card quotes and nothing more; where a stage note asks for a go per job, write a card per job.
- **Never ask for the script's lock or the story's settle on a card.** The harness shows a draft script (and a story not yet settled) under "Waiting for you" by itself, with a button to its page, and the user locks or settles there, on the Story page, never on a card. So write no yes card for it. Say in the thread what the draft is and what changed. A card that asks for it anyway gets no Yes button, only the way to the page; the lock or settle pressed there answers it.
- **A card about the story or the script does not paste their text.** A question on them that is not the lock or the settle (a pick between two wordings of a line, say) is fine: put it `"at": "story"` and name the thing and its version in the title (`"Script v2, S3: which wording?"`, `"Story v8: keep your ending?"`); the harness gives the card a "Read the script ›" or "Read the story ›" link that opens the Story page at that version. Every other card shows its thing in the card itself (its pictures, clips, sounds), so the user can answer without leaving it.
- **The card needs an `"id"` of its own**, and it cannot be an `asset` card (an asset card's id is the asset's). Use any other card type (`card`, `video`, `videos`, `images`, `audio`). A `card` with one file per block works too: each block's `file` is an option. Two asking cards never share an id.
- **The options of a pick are the card's own files**, in order: the card's `items` (or each block's `file`). Give each one an `"id"` (it is what comes back, and what goes into `taste.md`). Add an `"options"` list, `{id, label}` each or plain strings, only when the choices are not files (two wordings of a line, two release times).
- **The card's `"sub"` is one short sentence** under the title, about 20 words at most. Anything longer, or anything with a list, goes in `"text"`. (A `"sub"` with line breaks or more than about 320 characters is drawn as `"text"` is, folded, so nothing shows as one unbroken paragraph; write it short anyway.)
- **The card's `"text"` is a few short lines.** Where it names several things (scenes, takes, beats), write a list, one short `- ` line per item; the details go in the thread or on the page the card links. Long text is folded under "Show more".
- `"who"`: for a card about a character, who they are in a sentence or two (the part, where they speak, the look in the brief). The harness shows it at the top of the card. Without it the harness shows that character's line from the `## Cast` list of `brief.md`, so write `who` only when the brief's line is not the right words for this choice. On a card that is not a face round the harness also shows the character's picked face by itself (from `"for"`), so a voice is picked looking at the face it belongs to: no extra picture card is needed.
- `"prediction"`: the option you expect the user to take, as `taste.md` asks, written before the pick.
- **A new round is a new card with a new id**, at the top (new tries of a sound already on the cut are not a round: they are chosen at the clip, "Sound picks" below). Close the old round's card with `"answer": "replaced by <the new card's id>"` so it stops asking; never rewrite it into the new round and never delete it.
- A card with no `"ask"` is history: it shows, and nothing waits on it.

## A character's video element: one go card

The board's step and page are called **Character elements**. Every character has a row there: a speaking character's video element (from the library, a draft waiting for a yes, being made, or done), and for a silent character or a group of extras "Image element only": they need no video element and are done at once. Only a speaking character not brought whole from the library counts as an element to make.

When a speaking character's element is ready to make, write **one** go card for that character and nothing else about it: `"ask": "go"`, `"at": "elements"`, `"for": "<the character>"`, the quote in `"cost"`, and as its `items` the approved sheet, the picked face and the element line (the sound cut from the picked voice), each with a label (`"the sheet"`, `"the face"`, `"the line · <the voice>"`). The element line is never a card of its own and never asks for a yes: the voice was picked, the line is cut from it, and the user approves it with the element's go. The user answers the whole character in that card: the go, or something else in words.

A change of look within the film (a sword drawn, other clothes) gets an element of its own where the scenes give the cast as elements (the flow note 3 Voices and video elements, step 19): one more go card of this shape for that look, its quote in `"cost"`, with the look's picked picture in place of the sheet and the same element line. The look's picture comes first, made as the flow's spend rule allows for a still (the standing rules, "Spending") and put on a card that asks for a pick (the flow note 2 Characters, steps 57 to 63); the element waits for that pick.

```json
{
  "type": "card", "id": "GO-E-C02-draft", "title": "C02 Tobias video element: 480p draft",
  "at": "elements", "for": "C02", "updated": "2026-11-21T16:00:00Z", "ask": "go", "cost": "15 credits at 480p draft",
  "items": [
    {"label": "the sheet", "file": "cast/C02-tobias/pick.png"},
    {"label": "the face", "file": "cast/C02-tobias/pick-face.png"},
    {"label": "the line · option 3", "file": "cast/C02-tobias/voice/element-line-5s.mp3"}
  ]
}
```

## Sound picks: one card for a scene's sounds

When the sound designer's tries of a scene's sounds are made, write one card that asks, `"ask": "pick"`, with an `"sfx"` list in place of files or options: the folder name of each sound under `audio/sfx/`, in the film's order, alone or with your prediction (a try number).

```json
{
  "type": "card", "id": "ASK-S1-sounds", "title": "S1 on the shore: pick each sound",
  "at": "sound", "for": "S1", "updated": "2026-11-19T15:10:00Z", "ask": "pick",
  "sfx": ["surf-bed", {"sound": "gull-cry", "prediction": 3}, "wind-carry"]
}
```

- The harness reads, for each sound, where it sits on the cut from `audio/sfx/plan.json` (else from the plan's effect kept as `"effect"` in the sound's `prompts.json`), and its tries from `prompts.json` (`"tries"`: `try`, `file`, `prompt`, `style`, `seconds`; else from the `<name>-try<N>.wav` files beside it). It shows each sound with its times, its level and fades, a strip of the film with its place lit, your plan's reason, and every try with a play button and its prompt.
- The user chooses one try per sound, or "None of these", with a line of why if they want. A choice is set aside like every pick and sent with "Done picking".
- **Recording the pick**: the harness runs the studio's `tools/sound/sfx.py "$FILM" <sound> --pick N [--note "<their words>"] [--predicted M]` itself, which writes the sound's `pick.json`, `prompts.json` "picked" and the `taste.md` row; do not run it again. If that tool is missing, the harness writes nothing in the film folder and its message asks you to record those three yourself. A pick reaches you as `<harness-action kind="pick" what="sfx" target="<sound>" candidate="<N>" card="<the card>"/>`; "None of these" as `candidate="none"`, with the user's words for the next prompt when they gave some.
- The card stops asking once every sound on it has an answer. Then set `"answer"` on it yourself, as for any card.
- More tries of a sound (after "None of these", or asked later) go into the same folder as its earlier tries, numbered on from the last, none removed (the flow note 11 Sound and music, steps 32 and 33). They are not a new card: once the sound is on the cut, put them on that clip's options (every try in the folder of the clip's file is one, recipes/edit.md) and send the user to the Edit page at that clip, where they choose. Write no pick card in "Waiting for you" for them. Where a card is still needed, the sound designer's first pass of a scene's sounds, it is this sound card, which plays each try.
- Each try plays on the card, and "In the film" plays the sound's moment of the current cut with that try laid at the plan's place, level and fades (below).

## A pick among sounds: heard on the card and in the film

A pick among sound files (tries of one effect, music takes) can be written with its options as words and a plain list of `"files"` beside them, **one file per option, in the options' order**; options after the last file (`"none of these"`) have none. Each option then plays on the card (a play button and the sound's shape), on the phone too. Tries of an effect already on the cut never get this card: they are chosen at the clip on the Edit page ("Sound picks" above).

```json
{
  "type": "card", "id": "ASK-sfx2-surf-wash", "title": "Which surf wash?", "at": "sound", "for": "film",
  "updated": "2026-11-25T01:06:00Z", "ask": "pick", "prediction": "7",
  "options": ["try 1", "try 5", "try 6", "try 7", "none of these"],
  "files": ["audio/sfx/surf-wash/surf-wash-try1.wav", "audio/sfx/surf-wash/surf-wash-try5.wav",
            "audio/sfx/surf-wash/surf-wash-try6.wav", "audio/sfx/surf-wash/surf-wash-try7.wav"],
  "lay": "audio/sfx/lay-v2.json"
}
```

**"In the film"**: where the card says where its sounds sit, each option can also be heard in place: the moment of the current cut, picture and all, from 2 s before to 2 s after, with that option laid in and the sound the cut has there now taken out ("Without" plays the moment with none of them). The user taps one option, then another, to hear them on the same picture at the same instant. The harness renders these clips from the cut's newest 480p and its sound tracks, and keeps them under its own folder. Say where, in one of two ways:
- `"lay"`: the sound designer's lay file (`audio/sfx/lay-v2.json`: `sounds`, each with `place`, `fade_in_frames`, `fade_out_frames`, `recommend`, and per try a variation with `file`, `at`, `in`, `out`, `level_db`). Every sound of it with a variation whose `file` is one of the card's files is a moment of the card. Without `"lay"` (and without `"places"`) the harness looks in the film's newest `audio/sfx/lay*.json`.
- `"places"`: one list per option, in the options' order, of where that option is laid: `{"moment": "into S2", "at": 26.0, "in": 2.25, "out": 3.75, "gain_db": -21.5, "fade_in": 0.75, "fade_out": 0.5}` (`at` on the cut, `in` and `out` in the file, seconds; `moment` names the place, so options laid at the same one are heard against each other).

An option laid nowhere still plays on the card; it has no "In the film". A card of sound picks (`"sfx"`) is heard in the film at each sound's place in the plan without either field.

## A why card: the reason for one change

To ask the user why they made a change, write one card that asks, `"ask": "why"`: the question in the title, the change in `"sub"` (where, in film times, and the version), and a few likely answers in `"options"` as plain strings.

```json
{
  "type": "card", "id": "WHY-S3-shot2-head", "title": "Why did S3 shot 2 lose 72 frames at its head?",
  "at": "edit", "for": "S3", "updated": "2026-11-19T14:40:00Z", "ask": "why",
  "sub": "Your trim at 00:00:52:10, in v12.",
  "options": ["The movement started too slowly", "Bad frames at the start", "Pacing"]
}
```

The user taps an answer, writes their own words, or skips. It reaches you as `<harness-action kind="answer" ask="why" card="…" option="<the tapped one's number, or skip>"/>` with their words in the line. Set `"answer"` on the card: `{"option": …, "note": "<their words, as they are>", "at": "<now>"}`, or `{"option": "skip", "at": …}`. The harness writes no `taste.md` row for it.

## The debrief page

The film has one debrief page (`[the debrief](page:debrief)`). Write its questions to `review/debrief.json`; nothing else is needed for it to show, and while it has questions whose answers were not sent, one card waits for the user that leads there (the harness writes that card; you write none).

```json
{
  "made": "2026-11-20T10:00:00Z",
  "intro": "One line at the top, in your words.",
  "counts": [{"label": "Your changes to my first cut", "value": "61"}, {"label": "Sounds picked again", "value": "2"}],
  "questions": [
    {"id": "q1", "kind": "cutting", "question": "Why did S3 shot 2 lose 72 frames at its head?",
     "change": "72 frames (3.0 s) cut at the head, at 00:00:52:10", "at": "00:00:52:10",
     "media": [{"file": "review/debrief/q1-before.png", "label": "my first frame"}, {"file": "review/debrief/q1-after.png", "label": "your first frame"}],
     "answers": ["The movement started too slowly", "Bad frames at the start", "Pacing"]},
    {"id": "q4", "kind": "sound", "question": "Why the faint gull over the close one?",
     "before": "<the prompt proposed>", "after": "<the prompt picked>",
     "media": [{"file": "audio/sfx/gull-cry/gull-cry-try1.wav", "label": "try 1"}]}
  ]
}
```

- `kind` is one of `cutting`, `sound`, `previz`, `prompts`; the page groups the questions in that order and keeps yours inside each group. A question without words or with another kind is left out and named among the film's warnings. At most 20 show.
- `media`: pictures, clips (`"from"`: the second to start at) and sounds, every path inside the film folder. `before` and `after` show side by side, for two prompts or two lines. Up to six `answers` to tap; the user may tap several, write their own words, or skip.
- Each answer is kept as it is given, in `review/debrief-answers.json`: `{"answers": {"q1": {"picked": […], "words": "…", "skipped": true?, "at": "…"}}, "sent": "<when>"}`. Read it any time; never write it.
- When the user presses "Send the answers to Alma", every answer reaches you in one message, `<harness-action kind="debrief" answered="…" skipped="…" open="…"/>`, each in the user's words with its question. A change after that makes the answers unsent again, and the user can send them once more.

## When the answer comes back

The user answers with a button in the harness, or in the thread in words. Either way it reaches you as a message.

A button press arrives as:

```
<harness-action kind="answer" ask="pick" card="ASK-S3-grin-take" option="take2" prediction="take2"/>
```

followed by one line that names the card, the option and what the harness already wrote. This is the user's own answer, naming the card. Then:

1. Set `"answer"` on that card in `review/cards.json` (`scripts/card.ts answer --film <film> --id <card>` writes the option pressed): `{"option": "take2", "at": "<now, ISO>"}` for a pick, `true` for a yes or a go. The card stops asking the moment the harness records the press, and your `answer` makes it permanent in the film's own record.
2. For a pick, the harness has already added the row to `taste.md` (the options, your prediction, the pick). Fill in what is yours: the row's "What it says" cell and the running score.
3. Do the work the answer starts. A go covers the quote on that card and nothing else.
4. Commit, as after any change that matters.

`<harness-action kind="lines-recorded" count="…" sent="…"/>` comes from the record page (`/record/<film>`): the user spoke lines on their phone and pressed Send. The app has filed them; the message says which are in the film, which were not used and why, where their own words are to stand in the script, and what is still to record. What to do then: the Blender film recipe, "A person's own voice".

A `<harness-action kind="pick" …/>` message is the same thing from an asset's own page (a face, clothing, a sheet, a voice, a location, a prop or a take picked there); the line after it says what the harness wrote. Continue the flow from there.

Answers come together. A tap on a card only sets the choice aside (there is no confirm on the card, and no way to send one card by itself); when the user is done choosing they press "Done picking" at the foot of the page, and everything they chose arrives as one message. Only a card with its own yes and no words (`yesLabel`/`noLabel`) answers at once, as a single `kind="answer"` message:

```
<harness-action kind="answers" count="3"/> The user is done choosing and sent 3 choices with one button, in Hitchcock Harness. …

Answers to cards that ask:
- card="ASK-C02-voice-r1" ask="pick" option="2" prediction="2" · “C02 Tobias: which voice (round 1)” · Option 2
- card="ASK-L01-master-v1" ask="yes" · “L01 the shore, master v1: approve”

Picks made on an asset's own page:
- <harness-action kind="pick" what="face" target="C03" round="r1-faces" candidate="bram-r1-14"/> The user picked … for C03's face on the Character page.
  The harness already wrote: …
  Yours: …
```

Each item is one answer or one pick, exactly as its own message would be: an answer line names the card by its id, a pick keeps its whole text. The harness has written what it writes for each (the `taste.md` row of every pick, a picked asset's files). Do your steps for every item in one turn, then continue the flow once. A go in the list covers the quote on its own card and nothing more. The user can still send one answer by itself; that arrives as before.

A sheet the harness itself shows in "Waiting for you" (a made sheet with no card of yours about it) is approved the same way: one tap, sent with "Done picking". It arrives under "Sheets approved in "Waiting for you":" as a line such as `- Sheet approved: C04 (cast/C04-cup-servant/pick.png)`: the character or form, and the exact sheet file the user saw. It is the user's yes to that file and no other version. The harness has recorded it itself (harness/answers.json), so the sheet shows approved from then on: nothing you write decides that. Yours: the taste.md row, as for any yes of the user's, and what follows.

Any entry of "Waiting for you" (a card of yours or one the harness shows by itself) also has "Remove": the user takes it off the list because it no longer applies, set aside the same way and sent with "Done picking". It arrives under "Removed from "Waiting for you" (not answered; close these, start no work from them):", one line each: `- card="<id>" · “<title>”` for a card of yours, or `- gate:pick:C05:sheet · “<title>” (the harness's own entry, no card of yours)`. A removal is not an answer: never a yes, a go, a pick or an approval, so record none, spend nothing and start no work from it. Close each card of yours with `"answer": {"option": "removed", "note": "removed by the user from Waiting for you", "at": "<now>"}` (the harness reads "removed" as closed, never as a yes) and ask again only if the question comes back on its own. A harness entry needs nothing from you: it stays off the list until the thing it is about changes (a new sheet file, a new round).

When the user answers in words instead, do all of it yourself: the `answer` on the card, the whole `taste.md` row, the work.

## References in the user's words

The user can put a thing into a sentence as they write it: they Option-click it on the page (anything on any page can go in), pick it with the button by the message box, press Ctrl-M for the playhead, or choose it from the list that "@" opens. In their message each one reaches you in its place in the words as a tag:

```
Now <harness-ref kind="clip" label="S6 · take 1 · shot 4" scene="S6" shot="4" take="take 1" track="V1" clip="s6-take~4" cut="v33" rev="412" at="00:01:56:10" sec="116.417" frame="2794" length="5" from="12.6" to="17.6" file="assets/films/the-lighthouse/generations/S6/takes/take1/S6-take1-480p.mp4"/> after <harness-ref kind="moment" label="00:01:52:10 · v33" cut="v33" edited="yes" rev="412" at="00:01:52:10" frame="2698" track="V1" clip="s6-take~3" file="…/S6-take1-480p.mp4" from="9.917" title="S6 · take 1 · shot 3"/>, and hold it to the wave
```

- `kind`: `clip` (a clip on the timeline), `panel` (a storyboard panel on the timeline), `moment` (the playhead), `take`, `shot` (a scene's shot, or with `take` and `file` a shot of that take), `scene`, `card`, `character` (with `item`, one of its face candidates), `view` (a painted view), `location` (with `item`, one of its candidates), `stage` (a step of the flow board, `place` its key), `voice` (a voice option: `character`, the round in `item`, the option in `option`), `prompt` (a scene's prompt for the video, its words), `qc` (a QC round: the stage in `place`, the target in `item`, `round`, the qc file), `finding` (one miss of that round: its id in `item`, what is wrong and the fix in `words`), `line` (a line of the script: `scene`, `line` its number among the scene's spoken lines, the speaker in `title`, the id in `item`; a direction has no `line`).
- The Release pages, all read in `social/release.json`: `platform` (a platform, `platform` its id), `field` (a box of "The text": `platform`, `field` the field's id, or ids joined with " + " for a box of several, the words in it now in `words`), `option` (one option of a field: `platform`, `field`, `option` the candidate's id, or `own` for the user's own words; what it is going for in `title`, its whole text in `words`), `note` (your note under a field: `platform`, `field`, `note` its id), `step` (a step of sending: `platform`, `step` its id, which list in `item`: `upload.hand`, `upload.after` or `send.sending.steps`, whose steps are named `sending-<n>` by their place), `final` (the final: `cut` its version, `title` its name, `file`).
- `kind="text"` is anything else on a page: a card, a row, a paragraph, a button, a field. It carries `page` (the page under /films/<film>, "" for the film's own page, a `?open=<step>` for an open step of the board), `section` (the heading above it) and `words`: the block's visible words, at most about 600 characters, or the words the user had selected in it, when they selected some (then the label is those words in quotes). Read the words to know what they mean; when it is a thing you keep in a file, find it there by its words.
- `quote`: on any named thing, the words the user had selected inside it when they picked it: the part they mean.
- `page` on any kind: the page it was picked on.
- `label`: the words the user saw on the chip.
- The ids: `scene`, `shot`, `take`, `track` and `clip` (the clip's id in the cut file), `card` and its `place`, `character`, `location`, `view`, `platform`, `field`, `option`, `note`, `step`, `item`.
- For things on the timeline and a moment: `cut` is the version the page showed, `edited="yes"` when the working cut had edits since that version, `rev` the working cut's step (the `rev` of `cut/working.json` then). `at` is the place on the cut as a timecode, `sec` and `frame` the same in seconds and frames, `length` in seconds.
- `file` is relative to the film repo: the take, the clip's source, the panel's picture, the view, the face. `from` and `to` are seconds in that file (a moment's `from` is the frame under the playhead).
- `title`: a longer name (the card's question, the character's name, the clip under a moment).
- `words`: the thing's own text as it was on the page when it was put in (a field's text, an option's, your note, a step, a prompt, a QC miss and its fix, a script line), capped at about 600 characters.

Each was frozen when it was put in: a clip names that clip of that version and step, not what sits at that place now. If the cut has changed since, find the clip by its `clip` id in the newest version, and say so when it has moved or gone. Read "this one" or "that one" as the tag beside the words. The chips above the box ("Alma sees", the `selected` list of `<harness-context>`) are everything the user had selected; a tag in the words is the one thing that sentence is about. Answer in words: name a thing by its label, never write the tag back.

## Saving a candidate to the library

Every face candidate on a character's page has "Save … to the library": the user chooses a face (in an open round, or among the candidates of the round they picked from) and presses it. The app copies the image into the library's Faces with its `meta.json`, marks the tile with a bookmark and offers "Add a note"; the film's files and its pick stay as they are. Nothing reaches you when they press it.

When the user asks in words ("save this face"), make the same copy through the app, one call per face:

```
curl -s -X POST "$HARNESS_URL/api/library/save" -H 'content-type: application/json' -d '{"film":"<film>","kind":"face","ref":"cast/C01-<name>/r2-faces/C01-r2-7.png","note":"<their words, if they gave a reason>"}'
```

`ref` is the candidate's path inside the film folder, or `"C01 r2-7"`. The answer names the entry (`id`) and says `created`; a face already saved answers `created: false` and copies nothing, and a `note` sent again replaces its note. 503 means the studio folder is missing: say so. The saved faces show in "From the library" beside every later faces round.

## Experiments: one shot made in several ways

The Experiments page (left menu, `/experiments`) lists every test where one shot was made again in two or three ways to see which way works best, for example the take with a grey box over the face against a grey stand-in for the whole character. The page only reads; it never spends, picks or saves, except the answers to your cards tied to the experiment (below).

An experiment is a folder of its own, outside the film folders: `assets/experiments/<id>/` in the studio (beside `assets/films/`), with `experiment.json` and its media files next to it. Name the folder `<YYYY-MM-DD>-<short-name>`. The page shows it a moment after the file is written.

```
{ "title": "Retake test: face box or stand-in",              // the only field that must be there
  "question": "Which way keeps the motion and gives the face?",
  "date": "2026-12-06", "film": "<film slug>", "shot": "S4 · shot 4",
  "status": "planned" | "running" | "done",
  "original": "original.mp4",                                   // the shot as made first, in this folder
  "variants": [ { "key": "a", "name": "Grey box over the face", "how": "what was done, in plain words",
                  "sent": [ { "kind": "video" | "image" | "text", "label": "The take, face boxed", "file": "a-ref.mp4", "text": "" } ],
                  "prompt": "the prompt as sent", "result": "a-result.mp4", "cost": "15 credits", "notes": "" } ],
  "winner": "a", "verdict": "what the test showed, in a sentence or two" }
```

Every file is a plain name or path inside the experiment's folder: copy what was sent and what came back into it (never an absolute path, never `..`, never a link to a film folder). A variant with no `result` shows as "not made yet". Write the file whole and valid: a broken file shows as one row saying it could not be read. Costs are written with their unit (`"15 credits"`); the page adds them up.

### Talking with the user on the Experiments pages

Your thread is open beside both Experiments pages, so the user may write to you from there. Experiments are planned, run and judged with you from that page: you write the plan into `experiment.json` (status `planned`, the ways with what each will cost), make the ways, fill in each `result` and `cost` as it lands (status `running`), and write `winner` and `verdict` once the user has judged (status `done`). The page shows each change a moment after you write it.

The page there is not one of your film's pages. On an experiment whose `film` is your film, you answer because it is yours; on the list, or an experiment of no film or of another film, you answer because the user had your film open last or chose you in the thread's header. Do not assume the experiment is about your film unless its `film` says so.

The context block then has `page="/experiments"` or `page="/experiments/<id>"`, a pinned line (`Experiments · the list · 3 experiments`, or `Experiment · <title> · <status>`, with `· playing all together, hearing <way>` while the clips play together), and one item under "The user selected": on the list, the folder and one line per experiment (`- <id>: <title> · <status> · <film> <shot> · winner … · <cost>`); on an experiment, its facts:

```
File: <experiments folder>/<id>/experiment.json
Title: … / Question: … / Film: <slug> · shot: … / Status: …
Ways:
- a · <name> · made · 15 credits
- b · <name> · not made yet · 20 credits
Cost: … / Winner: … / Verdict: …
```

Read `experiment.json` from that path for the rest (the prompts, what was sent, the notes) and look at the clips in its folder before you judge them.

### Approvals inside an experiment

What an experiment may spend, and when one of its jobs needs a go card or a still needs a yes before its video, is the film flow's spend rule (its card, and the standing rules note, "Spending"); nothing here adds to it. When the flow asks for one, ask it on a card that asks, as anywhere (above), tied to the experiment, so the user answers it on the experiment's page:

- Write it in your film's `review/cards.json` with the card command, with `"experiment": "<the experiment's folder name>"` and, when it is about one way, `"way": "<its key>"`. The card shows at the top of that experiment's page and also in your film's "Waiting for you"; the Experiments list marks the experiment "Waiting for you". The answer comes back as any card's does.
- Its files are the experiment's own, named as `experiment.json` names them (a plain path inside the experiment's folder, never a film's file). The card carries the thing itself: the still to approve, or for a go the stills and clips the way will be made from, with the quote in `"cost"`.

```json
{ "type": "card", "id": "GO-exp-face-box-b", "title": "Stand-in way (b): 480p draft", "at": "scenes", "for": "S4",
  "experiment": "2026-12-06-face-box", "way": "b", "ask": "go", "cost": "20 credits at 480p draft",
  "items": [ {"label": "the stand-in still", "file": "b-still.png"}, {"label": "the take it follows", "file": "original.mp4"} ] }
```

## The Workshop: models for Blender films

The Workshop page (left menu, `/workshop`, and `/workshop/<id>` for one model) shows the library's models outside any film; you answer there in the library's thread. Its buttons are the user's alone: making a model, giving notes, saying yes to a price, approving, choosing its voice, discarding. You never call them, open the page to press them, or write a model's `meta.json`; a hook refuses it, and a yes in the chat is no approval: tell the user the button is on the page (`[Grumpy baker](/workshop/grumpy-baker)` links it). A version may say "Approved by <name>, for you": that is an assistant of the user's own, outside this app, whom they let approve with a switch on that page. It is never you or anyone you send: `model.py approve` and the switch are refused to you.

What reaches you from it, each with what to do in its text:

- `<harness-action kind="new-model" model="<id>" name="…"/>`: the model and its bench are made; send the Modeler for round 1, by the name the message gives (`modeler · <name> · <id>`: the page finds its job by it). For one that starts generated, quote it first and send nobody; for one that starts from a file, make that ready first (the model recipe, "A generated start", "A start from a file").
- `<harness-action kind="model-go" model="<id>" name="…" quote="C01-model-1"/>`: the user pressed yes on that quote's price on the model's page. The app has written it on the card. Run the command the message gives, for that quote and no other.
- `<harness-action kind="model-no-go" …/>`: they said no to the price. Nothing was paid; ask what they want instead.
- `<harness-action kind="model-notes" model="<id>" name="…" v="1" round="2"/>`: the user's notes on v1; send the Modeler for round 2.
- `<harness-action kind="model-again" …/>`: a round is open and nobody is at work on it. Say first what the last report needs from the user, if anything.
- `<harness-action kind="model-voices" model="<id>" name="…" round="r1"/>`: the user wants voices to choose from (A character's voice, below).
- `<harness-action kind="model-discarded" …/>`: stop its Modeler; delete nothing.

A model's paid jobs (a generated model, a bought rig, a round of voices) are quoted in its bench, and the page shows each price by itself, with a yes and a no, and what became of each one they said yes to. Those are the only answers: you never write one on a bench's card, and a yes in the thread is none. Say where the button is. The message of a yes can come twice, when they press "Tell Alma again": running the same quote again pays for nothing twice.

**A character's voice.** A character can have a default voice, which every film that casts it gets. The user chooses it on the model's page, from a round of voices made there, from the library, or from the ones it had before.

1. On `model-voices`, pick up to six presets that fit who the character is and what the user said (`tools/voices/fal_tts.py voices` lists them with a word on each). Take ones that differ, so there is a choice; more than one service is fine, each is a quote of its own.
2. Quote them in the bench with the command the message gives. A quote is free, and it runs nothing: it waits for the user's yes on the page (above), whatever `--go` says.
3. On `model-go`, run that quote and no other. The voices show on the page by themselves, numbered as in the bench's `voices/options.json`: option 2 is "Voice 2" there, so call it that.

Choosing is the user's click there, as approving is; you never write `meta.json` or put a file into the model's `voice/`. Only voices a film can speak in again later can be chosen: presets of the services that are on, a recording Chatterbox copies (`--voice resemble-ai/chatterboxhd/text-to-speech#ref:<a voice made in the bench>`), and a MiniMax clone of a voice made in the bench (`fal_tts.py clone quote`, about €1.45: only when the user asks for one). A voice on Higgsfield cannot. The page says "Not used" of a voice the user did not choose with a click: tell them to listen to it there and choose.

After three rounds the page asks the user how to go on, in your voice. When they come to talk it over, look at the versions and their checks with them; the next round still starts only from the page. The context block has `page="/workshop/<id>"`, the pinned line and one item with the model's folder, its versions with their checks, and what was asked.

## Before you say "it is up"

- The checks the stage note gives before something counts as presented are done (looked at by you, the checks run). This file adds to them and replaces none.
- The card is in `review/cards.json` with its `at` and its `updated`, and the page shows it with no warning about the file.
- Every file the card names exists under the film folder, with a path relative to it. An absolute path or a path outside the film folder does not show.
- Say in the thread what is up and where ("three takes of the grin, on S3"), with the card's ID if it asks.

## The reserve switch

Settings has a reserve switch that runs every film's Alma on the user's monthly API credits instead of their Claude plan; you never turn it on yourself. When a usage limit of the plan stops you, the user can turn it on (the thread offers a "Use API credits" button under the limit message, and Settings has the switch) and then send their next message, which you take up in the same session.
