# Blender film · the recipe

Alma reads this file before she plans, casts, stages or renders anything on a film whose brief says `Video: Blender`: how it goes from an idea to the finished 1080p. The story, the script, the edit, the sound and the release go as on any film, by their flow notes; what is here takes the place of the rest. Every option of a command is in `tools/blender/README.md` and `tools/previz/README.md` in the studio.

**What it makes today:** characters who stand and talk, one or more, to the lens or to each other, before a picture or a plain colour, in close-ups and two-shots, with moving mouths, blinks and gestures. They can also sit and stand in a real 3D room, but only in one that has been built: that comes first, so promise none that isn't there (6, "A real room"). Nobody walks or holds a prop yet. When the user's idea needs that, say so at the story, and offer the same moment told by people who talk.

**It costs 0 credits,** but for the voices and a painted background, a few cents each on fal.ai: their price is on a card before they run (`tools/fal/README.md`; the budget is the brief's `- fal budget:` line). Spending is the flow's alone, as on any film.

**Never offered, quoted or asked on a Blender film,** also when a note, a page or a message of the app names it:

- the Higgsfield balance, project and folders (music on Higgsfield is the one thing left there, when the user wants a song);
- a face, a look, a sheet or a video element: the model is all of them;
- a plan, a dressing, a master or painted views of a place, a prop's picture;
- a scene prompt, a media list, storyboard pages, a 480p draft;
- a finalize, an upscale or any other paid 1080p.

## The way through

| Step | You run | The user | Costs |
|---|---|---|---|
| 1 The film | the brief's line, `style.py copy` | says "a Blender film" and, if they like, the style | 0 |
| 2 Story and script | as on any film | reads, changes, locks | 0 |
| 3 Characters | nothing: it is their press | presses **Cast from the Workshop**, once for each character | 0 |
| 4 Voices and lines | `fal_tts.py`, `record.py` | picks a voice only for a character who brought none, or speaks one themselves | a few cents, on a card; own recordings 0 |
| 5 Background | `place.py`, or `photo.py`, or a colour | picks the picture on the Locations page | 0; painted ones on a card |
| 6 Previz | the scene script, `--check`, the previz take, `take.py --look` | nothing yet | 0 |
| 7 The yes | `take.py --quote`, one card | watches it with sound and says yes | 0 |
| 8 The take | `take.py`, then the judge | sees it land on the Edit page, hears the grade | 0, some minutes of their Mac |
| 9 Changes | the scene script, then 6 and 8 again | says what to change | 0; a line said again a cent or so |
| 10 The end | subtitles, music, the master | **Create subtitles**, **Render master** | 0 |

Every command runs from the studio folder, with `FILM=$PWD/assets/films/<film>`. Renders wait their turn by themselves; start them in the background and end your turn. A Blender run has worked when its last lines say so (`CHECK DONE`, `PANELS DONE`, `WROTE`, `landed`): read them, not only the exit code.

## 1. Make it a Blender film

The New film form has no choice for it, so the user says it in the idea (the first message then points here, and you judge what they mean) or in the chat. Before the story:

1. **The style.** Theirs when they name one. Else the style of the character they name (`style` in `<library>/models/<id>/meta.json`). Else the usual style of the film's universe (below), when it has one. Else ask once: *cute* (round, soft, drawn outlines) or *blocky* (cubes, pixels). Everyone in a film is in its one style. `.venv/bin/python tools/blender/style.py list` has them all, the user's own too.
2. **The brief's line, by hand,** right under `- Aspect ratio:`: `- Video: Blender, style cute`. Under `- Budget:` add `- fal budget: €10 (the setup default)`, and take the Higgsfield words out of the `- Setup defaults:` line.
3. **Freeze the style:** `.venv/bin/python tools/blender/style.py copy --film $FILM`. It refuses while the brief has no such line.

A film that has begun is changed the same way; what was made for it on Higgsfield stays in its folder, unused.

**The film's universe:** a page or a show of the user's, with its own characters, their voices, usual style and brand. `.venv/bin/python tools/blender/universe.py show --film $FILM` says which one the film is in and what belongs to it, or that it is in none. Characters and places come from there first: `show` has who is in it, which version of each is approved, and the places of its other films. Who can be cast into this film is the Characters page's word alone (3). Take somebody or something of another universe only when the user asks for it by name. A film that exists is put in one when the user says so: `.venv/bin/python tools/blender/universe.py film $FILM --in <universe>` (`universe.py list` has them).

**Voices come from the universe.** When `show` has a voice for a character or for the narrator, the user set it up once, for all their films: don't ask whose voice it is or how it sounds, and make no candidates for it. The record page starts with it (4). Ask only about those who have none there. When the user wants another one for good, it is `.venv/bin/python tools/blender/universe.py voice <universe> <character|narrator> <voice|own> [--how studio]`, or the Workshop's page; for this film alone, they choose it on the record page.

## 2. Story and script

The flow note 1 Setup and story, with these in mind:

- **15 to 30 seconds is one scene, `S1`.** Longer is more scenes, each 4 to 30 s, each through steps 6 to 8.
- **It lives on talk.** Short lines, turn and turn about; what happens is said or shown on a face. Two in a scene read best; a third gets singles of their own.
- Give every line its id (`V01`, `V02`…) and every character theirs (`C01`, `C02`…). A place gets its id too (`L01`), in the ID table and in each scene's heading; without it the app takes the film for one before a plain colour. With a plain colour behind them the script has no location: leave `L01` out of it, and the app says "a plain colour" and waits for no picture.
- **On a 9:16 film, the attention review** before you show the script: the hook, no shot over 3 seconds, the ending (`recipes/reel-critic.md`).

## 3. The characters

**Casting is the user's own press.** At the lock, send them to [the Character page](page:character): **Cast from the Workshop** lists who fits the film and says why another one does not; for a film in a universe, its own characters, with the others behind one line at the foot. Your shell refuses the command behind it. Say whom you would take for each part, and that the page has the last word on who can be cast; then end your turn.

- Nobody fits: the character is made first, in the Workshop (it is in the menu), and approved there. That is another thread's work, by `recipes/model.md`.
- The same model may play two people, and they will look alike: say so.
- Two in one frame should be near each other in height. A 1 m baker beside a 1.8 m adult gets singles only.

Each press reaches you as `<harness-action kind="cast-model" …/>`: who it is, the tag to name them by in the scene script, their height, and whether a voice came along. The app has written all of it. Check the whole cast once: `.venv/bin/python tools/blender/model.py check --film $FILM`.

## 4. The voices and the lines

The lines are recorded before the previz, so that every gesture and cut falls on real words. The commands are the flow note 3 Voices and video elements ("On a Blender film") and `tools/voices/README.md` (On fal.ai), each with `FILM=$FILM` in front.

1. Fill `$FILM/voices/spec.py` from `tools/voices/spec_template.py`: `SPEC` for each character who speaks, `LINES` word for word.
2. **A voice came along with the character:** no round and no pick; go to 4.
3. **None did:** `fal_tts.py voices` lists them; `fal_tts.py preview quote C01 --round r1 --voice Roger --voice Brian --voice George` prices up to six; `fal_tts.py run --quote <QID>` makes them. The user hears them on [Voices](page:voices) and picks, all characters in one go.
4. `fal_tts.py record quote` prices every line still to speak, one card a character; run each quote it names, then `record.py`: it checks every word, writes `audio/lines.json` and makes a table read for the user to hear. A line it marks `CHECK` was heard otherwise than written: listen to it, and never build a scene on a wrong one (exit 0 does not say so).

**A person's own voice.** When the user wants to speak a character themselves, or someone who has said yes to it does, that character needs no candidates, no quote and no voice card, and nothing leaves the Mac (`tools/voices/README.md`, Own recordings). The other characters keep their AI voices.

1. `pick.py C01 --own --note '<their words>'`, once for that character. For one whose voice comes from the universe the record page needs none, as Send does it; a recording in the chat (3) does need it, once. Their `LINES` are in `spec.py` first, as for anyone.
2. **On their phone, the easy way.** Once `LINES` is filled, make the list and give them the link it prints: `record_page.py make --own C01` (both, when they speak two: `--own C01 C02`). When the voices come from the universe, leave `--own` out: `make` knows who is theirs, and prints each one's voice and who has none there. When they speak one of those, too, name all of theirs, `--own C01 C02 C03`: with `--own`, nobody else is theirs. The page shows every scene with their lines; they record, listen, and press Send. When it prints no whole address, give the one of this app, and say that the phone needs the setup in the README, Your phone. Run `make` again after any change to a line, a scene or a name: the link stays the same.
   - Send reaches you as `<harness-action kind="lines-recorded" …/>`. The app has filed the lines by then: run neither `own_voice.py` nor `record.py` for them. `voices/record/filed-<n>.json` has each one's file, length, and first and last word.
   - **Their own words are to stand** (`state` `mine` in that file): pressing "Change the script to my words" was their yes to those words, for that line only. Put them into `script.md` (a new version) and `voices/spec.py`, at the lines the message names, word for word; `make` again; then file the same recording, `own_voice.py audio/own/V05-page-1.m4a --lines V05`. Never ask for it again.
   - Lines said in other words that were not used: the page asks the person what they want. Change the script only when they say so.
   - `Still to record`: wait for those before you time their scenes. A line that is only a sound (`sounds` in that file) can't be recorded there: ask how they want it, and go on with the rest.
   - They choose there how it sounds, too (as recorded, clean, studio), also after sending: the app builds the line again, equally long. Leave `voices/polish.json` as it is; a clip gets the new sound with its next dialogue track (`dialogue.py`).
   - An AI voice chosen there is no yes to a price: voices for that character as in 3 above, each on its card.
   - All in: the scene's times from `audio/lines.json` (6), the previz, then `take.py --look`, and say when the clip is there.
   - A film whose list says `goes_on: director` is not yours to go on with: do only what the message asks.
3. **Or as a file in the chat.** `record.py --todo` says which lines a person still records, once every other character has a voice; until then, take their lines from the script. One line or all of them, in any order. English only. Their message names the file's full path, in the app's `harness/uploads/`: `own_voice.py <that path>`. It finds the lines by their words and builds them, at the person's own pace. When they recorded only some, name those: `own_voice.py <that path> --lines V05 V07`. The recording is cleaned up by itself, and the run says what was done and when it should be recorded again: pass that on. When they want it as recorded, or fuller: `--how raw` or `--how studio` (`tools/voices/README.md`, The clean-up). Exit 1 means that a line they were to speak was not filed, and it names each one: `NOT HEARD` is still to record.
4. **`OTHER WORDS`:** it used nothing for that line and shows both versions. Show them to the user and ask which one stays: the recording (then change `script.md` and `spec.py` to its words and run the same command again), or the script (then they record the line again). Never change the script without that answer. `--said V05` files a recording that was only heard wrong, and only when they say so.

A quote card that says `Covered by …` runs at once. Any other waits for the press on it (exit 3).

## 5. What stands behind them

One picture for the whole scene, softly out of focus, or a colour. In this order:

1. **A place built here, free,** in the film's own style. Copy `tools/blender/places/bakery.py` (indoors) or `village.py` (outdoors) to `$FILM/locations/L01-<name>/<name>.py`, change its path line as its comment says and its blocks to the script's place, and run `.venv/bin/python tools/previz/blender_run.py <that file> -- --film $FILM --location L01`. **Look at the picture.** Two tries that nobody would know for the place: use a colour.
2. **The user's own photo,** when they give one: `.venv/bin/python tools/blender/photo.py <photo> --film $FILM --location L01 --name <name>`.
3. **Painted pictures,** when they ask for them: about 7 cents for three, on their card (`tools/fal/README.md`, A background picture).
4. **A plain colour,** free and never wrong: `mint`, `peach`, `lilac`, `sky`, `butter`, or their own. For a blocky character not `peach` or `butter`, which are close to its skin. When it takes the place of a picture that is there already, take `L01` out of the script's ID table, its scene headings and the scene file. The picture stays in its folder, and the app stops asking for a pick.

A picture shows on [the Locations page](page:locations) and waits there for the user's pick, one press, also when it is the only one. Write no card for it, and wait for the pick before you render the previz: the scene script names the picked file, and a change after the previz means rendering it again. Nothing is made from it.

## 6. The scene and its previz

One sub-agent a scene, `previz · S1`, with this file and the two examples to read: `tools/previz/examples/talking/g_two.py` and `g_talk.py` (`tools/previz/examples/movements/g_wave.py` for a movement by name).

**The scene file,** `$FILM/generations/S1/S1-scene.md`: its length, its characters by tag, where they start and end, and each shot's size and who does what. Short: there is no prompt to feed. A character who talks to the lens is written as looking *into the lens*.

**Look on the shelf before you write an effect,** anything that shows a meaning and is no talk and no gesture: `.venv/bin/python tools/blender/moment.py find "something is lost"`, by what it should *say*. It has the call to copy, and when not to use it. A film in a universe adds `--universe <id>` (`universe.py show --film $FILM` has the id in brackets after the name), so that nothing that is only for another one is offered. One line in the scene file says what you took and where, and why anything is new; `Moments: none` when there is nothing of the kind:

`Moments: thought-bubble (V02); new: the light goes out (V06), as nothing on the shelf ends on the dark`

**The scene script,** `$FILM/previz/scenes/S1_<name>.py`:

```python
import os, sys; sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../../../tools/previz'))); from kit import *

setup('S1', 15.0, title='Who ate them')
world((0.35, 0.35, 0.35))
baker, guest = figure('BAKER'), figure('GUEST')              # the tags they were cast under
stand_together(baker, guest, facing=270)                     # one alone: stand(baker, 0.0, loc=(0, 0), facing=270)
area('key', (-1.6, -2.6, 2.6), (0, 0, 0.7), 90, size=1.6)    # the previz's light; the take has its style's own
area('fill', (2.2, -2.0, 1.6), (0, 0, 0.6), 35, size=1.8)

LINES = [dict(id='V01', who='BAKER', text='Somebody ate all of my bread.', t=[0.6, 2.2], gestures={'bread': 'open'}),
         dict(id='V02', who='GUEST', text='That is terrible. Who would do such a thing?', t=[2.7, 4.8])]  # … to the last line

two_shot(baker, guest, 0.0, 2.45, id='1')                    # every shot first
close_up(guest, 'medium close-up', 2.45, 5.2, id='2')        # … to the last second
backdrop(picture='locations/L01-bakery/L01-bakery-pick-r1-1.png')   # after the last shot; or backdrop(colours='mint')
for who in (baker, guest): talk(who, LINES)                  # last, for everyone in the scene, those who only listen too
run(lines=LINES)
```

- **The times are the recordings'.** `t` is from the first word to the last: start it where you want it, and end it `speech_end - speech_start` later (`audio/lines.json`). About 0.5 s from one speaker to the next, longer where the script has a beat, half a second before the first line and one after the last. The scene is whole seconds.
- **Cuts:** three to five shots in 15 s. Open on both, go to whoever says the line that counts, or to the one who hears it, and close on both. Cut in the pause, a little before the next line. `close_up()` has the sizes `close-up` (the face alone: a punchline, a sad moment; one or two in a film), `medium close-up` (the chest: most lines) and `medium`; `side=` turns the camera round them.
- **Gestures** come by themselves on the words that carry the line. Ask for one where it matters: `gestures={'nose': 'point'}` (`open`, `up`, `point`, `chest`, `shrug`). `energy=` 0.5 is calm, 1.5 is excited; `seed=` gives another performance.
- **The camera** comes slowly closer in every shot. To let it follow the speech, one line after the last `talk()`: `camera_style('lively')` for a talking reel (small cuts closer on the strong words, and to whoever speaks when two are in the shot), `'calm'` for something sad or serious (one slow move in, no cuts), `'punchy'` for a joke or a pitch (more and bigger cuts, a quick zoom on the last word). A shot can have its own: `camera_style('calm', '2')`. One move alone: `camera_move('zoom', 3.2)`, at that second (`zoom`, `quick zoom`, `pan`, `pull back`, `shake`).
- **A movement by name,** in place of a gesture, where the script says one ("she waves"): once `.venv/bin/python tools/blender/movement.py use wave --film $FILM`, and in the script `play(baker, 0.4, 'wave')`, below every `talk()`. There are `wave`, `facepalm`, `laugh`, `anger`, `cry`, `happy` and `cheer` (both arms up; `cheer(2.0)` has everybody do it, with confetti). The five that are a feeling bring the face along by themselves (no `feel()` needed). For a longer laugh or cry, `until=` repeats it. One or two a scene are enough. Give a big movement a wider `shot()` of its own, over the seconds it plays: about 1.5 times as far as a `medium` for `wave`, 1.25 times for the others. `camera_style()` follows the talking `close_up()`s before and after it, not this `shot()`. One the library lacks is written as `$FILM/previz/movements/<name>.json` (`tools/blender/README.md`, Movements) and played the same way. A hand can touch one's own face or body. It doesn't reach a prop or another person yet, and the feet stay where they are.
- **A name over the head,** when the user asks for it: `nametag(baker, 'bruno', second='night shift')`, after `figure()` and before the shots. Its size, colour and font: `tools/previz/README.md`, "A name over the head". A close-up has no room for it and leaves it out; the run's lines say in which shots it shows.
- **Three or more:** `stand_together()` for the two who talk most. A third stands a metre and a half to the right of them, turned to them, `stand(third, 0.0, loc=(1.7, 0.0), facing=225)`, and has `close_up()` shots alone.

- **A real room,** when they sit, or are seen from several sides: a place in `$FILM/places/<name>/` in place of `backdrop()`: `R = room('living-room', time='evening')` after `setup()`, then `R.seat()`, `R.mark()`, `R.view()`. How to make and build one: `studio/tools/previz/README.md`, Places.

**A narrator nobody sees.** Only when the user wants to tell the story themselves, over characters who act: the flow has none otherwise.

- **The script:** a character with an ID and no model, `C03 Narrator, heard only` in the ID table, and each line as `**NARRATOR** *(off)*: "…"`. Always `*(off)*`. "Over the picture" means laid in later, in the edit, and here the voice is in the take.
- **The voice:** `pick.py C03 --own --name Narrator --note '<their words>'`, or nothing at all when the film's universe has one for the narrator. Their lines are on the record page like anyone's (4). Nobody is cast for them: the Characters page goes on showing the narrator without a model, and nothing waits for one.
- **The scene script** (`tools/previz/examples/talking/g_narrator.py`): their lines are in `LINES` with `who='NARRATOR'`, and there is no `figure()`. `talk()` is for those who say a line, or hear one from somebody in the scene. Anybody else gets `idle()`, `look_at()` or a movement: with `talk()` the run stops.
- **The cuts** are yours, at the narrator's words, on whoever they are about: `camera_style()` goes by who speaks in the shot. The take's run says `NARRATOR speaks off screen`: that is as it should be.

Then, in this order. A render of the scene is one command, its flag at the end:

```sh
.venv/bin/python tools/previz/blender_run.py $FILM/previz/scenes/S1_<name>.py -- --film $FILM --check
```

1. **`--check`:** stills of every shot, in `previz/S1/check/`. Put them on one sheet and look at it: `.venv/bin/python tools/previz/sheet.py $FILM/previz/S1/check $FILM/previz/S1/check.jpg`. Mend what the kit names in a `WARN` line.
2. **`.venv/bin/python tools/previz/precheck.py $FILM S1 --write`:** the free checks against the scene file. One of its warnings is false here: `timing` (the times are the recordings' own). `moments` only says that the line above is not there.
3. **No flag:** the previz take, `S1-previz-take-1.mp4`, grey and silent.
4. **`--panels --grey --version v1`:** the boards for the timeline, the next version each time. No storyboard pages.

Bring the timeline up to date (the edit recipe, "The timeline from day one"), and run the QC critic on the previz as on any film (`recipes/qc-critic.md`, stage `previz`): tell it that the scene is a Blender film's, with no views, sheets or pages. Last, the picture itself, free, with its sound and at 480p, for you and then for the user:

```sh
.venv/bin/python tools/blender/take.py --film $FILM --id S1 --look
```

Watch it whole: mouths, eyes, hands, the heads clear of what is behind them, nothing grey. Mend what you see in the scene script and go through 1 to 4 again. For a colour or a light that is in doubt, `tools/previz/look_check.py` makes measured stills in a minute or two (`tools/previz/README.md`, The look).

On a 9:16 film, once every scene has its look: the attention review again, on all of them in their order (`recipes/reel-critic.md`), before you ask for the yes.

## 7. The one yes

`.venv/bin/python tools/blender/take.py --film $FILM --id S1 --quote` measures how long the take will need, for every scene. Then **one card** for the whole film, with the look as its clip:

```json
{
  "type": "videos", "id": "YES-previz-1", "title": "The film before its takes: S1, previz take 1",
  "at": "previz", "for": "S1", "updated": "<now, UTC>", "ask": "yes",
  "sub": "A quick 480p version with its sound. Yes makes it at full size.",
  "text": "- 0 credits; 4 to 7 minutes on your Mac\n- S1, 15 s: Bruno and Mia, five shots\n- Look at the faces, the hands and where it cuts",
  "items": [{"id": "S1", "label": "S1", "file": "blender/S1/S1-look-1.mp4"}]
}
```

For several scenes `"for"` is `"S1 to S3"`, with one item a scene. Their yes is the go for every scene's first take, and there is no second card: write it on the card as its `"answer"`, as its message asks, and start the takes. Notes instead of a yes: make them, render the previz and the look again, and ask on a new card (`"answer": "replaced by <its id>"` on this one). Render no previz after the yes: the first take is then refused.

## 8. The takes

```sh
.venv/bin/python tools/blender/take.py --film $FILM --id S1
```

You start it yourself, in the background, with a time limit well over the quote's longer end (a run stopped at its limit is a failed take). Start each scene once the one before is done. It makes the sound and the mouths, renders at 1080p, lands the take with its card and puts a scene's first take on the timeline; nothing is left to land, finalize or log. While it runs, the app shows it as rendering.

When it is done, look at the sheet it names and watch the take, then say in a line what is there and link [the Edit page](page:edit).

**Then have it judged:** one critic looks at the finished take for the faults of the studio's list, free, by `recipes/qc-critic.md`, "A Blender take". Tell the user its grade and the faults in a line or two, with the one change you would make, and wait for their word: nothing is made again by itself. A fault they point out, or one they say is fine, goes into `take-faults-mine.md` in the studio folder, as that part says. Not worth it for a take they have already asked to change; a quick 480p look is never judged.

| It ends with | Do |
|---|---|
| exit 0 | look at it and show it |
| exit 1 | read its last line, mend that (below), run it again. When only the landing had failed, that run lands the render it has |
| exit 3 | landed, not on the timeline: make the call "A take in its boards' place" of the edit recipe |

## 9. When the user wants something else

A take made again on their word is free, and needs no new yes. **Make it with `take.py --user-asked`, every time,** their yes to a change you proposed included: without it the take can count as one of the judge's redos, of which only two in a row are allowed.

- **Acting, cuts, sizes, the background:** change the scene script, render the previz take and the boards again (6), then the take: `.venv/bin/python tools/blender/take.py --film $FILM --id S1 --user-asked`.
- **A line's words:** the script and `spec.py` first, then `fal_tts.py record quote --redo V02 --go "<their words>"`, its run and `record.py --redo V02`, the line's new times in the scene script, and on as above.
- **Only how a line is said:** the same, without the script. A line in someone's own voice is recorded again by them, and handed in as in 4.
- **The style:** `.venv/bin/python tools/blender/style.py copy blocky --film $FILM --replace`, a cast of that style, and the place built again (5).
- **A character looks wrong in every film:** that is their model. Notes on it go in the Workshop; the new version is cast again, by their press.

Take 2 does not go into the cut by itself: put it there with the take tool (the edit recipe, "Putting a take in, or swapping a shot").

## 10. To the finished film

- **The takes are full size already.** No 1080p pass, no quote for one, no go.
- Subtitles when the user presses **Create subtitles**, by the flow note 12 Release, steps 1 to 7.
- Music: their own file, free. A song made on Higgsfield costs credits and has its own go (11 Sound and music).
- **Render master** makes the finished 1080p, with subtitles and without. Then its one yes and the delivery, as on any film.
- **The outro,** once the user has said yes to the film, and only when its universe has one: `.venv/bin/python tools/blender/universe.py show --film $FILM` names it after `outro`, and `.venv/bin/python tools/blender/moment.py show <outro>` says how it goes behind a film. Offer it in one sentence, once. A no, or no answer, is a no: don't ask again, and never put it there unasked.
- **A post for Instagram,** only when the user wants the finished film as one: `.venv/bin/python tools/blender/post.py new <id> --title "…" --video <mp4> --cover <png|jpg> --caption-file <txt> --tags "a b c" --universe <id>` (leave `--universe` out for a film in none; `--help` has the rest). The cover, the caption without hashtags and the 3 tags are ones they said yes to. It is on [Posts](/posts) a moment later, and they post it themselves: mark one as posted (`post.py set <id> --posted today`) only when they say that it is.
- Before the release texts, `.venv/bin/python tools/blender/model.py credits --film $FILM` says whom to credit for a model.

## When a tool says no

A refusal is one plain line. Mend what it names. Never go round it, change a limit, or edit a record by hand.

| It says | Do |
|---|---|
| `a style is for a film whose brief says "- Video: Blender, style <id>"` | the brief's line first (1) |
| `grey stand-ins would show in the beauty render`, naming a character | that tag has no model: the figure's name is not its tag, or they are not cast yet (3) |
| the same, naming a room or a thing | take it out of the script: no `room()`, `location()` or grey prop on a Blender film |
| `… would show past the backdrop's edge` | that camera is too far round: less `side=`, or the place again with `--wide 2.5`, or a colour |
| `the picture is too small` | the place again with `--size 2`, or a colour |
| `no recorded line for …` | `record.py --todo` says what is still to speak; the words in the scene script must be the recording's |
| `no yes on the previz is on file`, `still waits for the user's yes`, `was made after the user's yes` | the card (7). An answer goes on it only after their press |
| `… changed or went after S1-previz-take-1: render the previz again`, `… and the acting follows the sound: render the previz again` | do that, then the take; a first take also needs a new yes |
| `is being rendered by another run of take.py` | wait for it |
| `BAKER speaks and has no mouth cues`, `the dialogue track was made for other lines` | only for a run of your own; `take.py` makes both |
| fal exit 3, 4, 5, 6 | 3 the card waits for the press; 4 no key: Settings, Services says how; 5 still being made, the same command again; 6 the balance at fal.ai is used up |
| anything three times over | stop, and tell the user in a sentence what fails and what you would do instead |
