---
tags: [ai-filmmaking, film-flow, film-flow-v3-5]
version: 3.5
status: live
---
# Flow v3.5 · Task · Putting takes into the cut

Open this page before a take, a pick-up or a piece goes into the cut or a shot is swapped, and when a moment or a scene cannot be found.

## The card rules this moment needs
Rules 7 and 8 of [[Flow v3.5 - Card]]: takes go in only through the take tool (a scene's first take by `land.py`), every other change of the cut only as a drop.

## How the app cuts a take into pieces (the cutting engine)
- **A piece** is the stretch of a take between two picture cuts. A stretch in which the camera only moves on is one piece.
- **Each piece is filed by what is said and shown in it**, under the scene and planned shots it shows, in any scene. The app reads the words from each take's transcript (or hears them on the Mac when a take has none) and the picture cuts; it asks no outside model. A piece of another scene's take shows in that scene's view, marked "from S2 take 4". One piece over several planned shots shows as parts joined by a dotted edge. A piece the app is not sure of stays where it was, marked "?".
- **Your own records still win:** a take's `under.json`, a pick-up's stands record or its shots file. Where the app disagrees it shows amber: fix the record or the cut. Correct its filing only by your own entry, with the user's words ([[Flow v3.5 - 9 Edit]], step 6a).
- **The engine is switched on per film.** It is on for a film made with the app's New film form: the app turns it on itself. It is off for a film you created from the terminal (`tools/film/new_film.py`), until the user turns it on for it. Switching it on and filing older takes are never yours.
- **On a film whose engine is off**, the take tool goes by each take's own scene folder and its clips' labels, and refuses a take of another scene. When the user wants a piece of another scene's take in the film, tell them what the take holds and where it belongs, and ask on a card whether to turn the cutting engine on for this film; never lay it by a drop of your own.

## Steps
1. **Read the cut and the Takes view first**: which take is in the film there and where its pieces are. `(cd .. && npx tsx scripts/film-status.ts --film <film> --scene S5)` says it for one scene in a screen.
2. **Use the take tool, dry run first**, then `--write` ([[Flow v3.5 - 9 Edit]], step 6a). It lays one clip per piece, so each can be swapped later. Fix each thing its placement check names, or tell the user why you left it.
3. **Label truthfully.** A piece of another scene's take is laid as that take's piece, in the scene it shows: "S3 · shot 2 · from S2 take 4". The take tool does this when you name the scene the piece is filed under and the take with its own scene: `--scene S3 --take "S2 take 4" --shot 2`. The dry run says which `--scene` lays each piece.
4. **A scene or a shot with no clip in the cut goes back at its place in the film's order**: the script's last "Play order:" line, else the cut's order. A shot goes back by its order in its scene. For a scene with no clip, give the take tool `--new-scene`; for a pick-up that is a new beat with nothing of its own in the cut, `--at <timecode>`; for the second of two takes of one pick-up that follow each other, `--after <the first take's last clip>` (the app's edit recipe, `recipes/edit.md`).
5. **Check the words at every join** once the pieces are in: `(cd .. && npm run -s join-words -- --film <film>)` ([[Flow v3.5 - 9 Edit]], step 6a). It lists what will be heard at each join (a word chopped, a line twice or missing, two speeches over each other), with the fixes, and changes nothing. **A line heard twice is always a fault, unless the script itself repeats it.** Fix every fault it finds before you show the cut, or tell the user. The app also says, in the step's words and the drop's answer, any spoken line a lay took out of the film.
6. **Say the change in one line**, with the film time, and where the user can see it, as a link. A clip laid in the cut is one piece as the Takes view knows it; when a scene's only material leaves the cut, say so.

## Scene names
A scene split off another is named S2.1, S2.2, and a new one's folder and files carry that id ([[Flow v3.5 - 6 Scene prompts]], step 2). Say the shown name to the user; in files, drops and commands keep the folder id.
- **A film whose split-off scene already took the next free number:** never rename its folders; give the scene its shown name with `(cd .. && npm run -s scene-names -- --film <film> --set S7=S2.1)` (`--show` lists them, `--clear S7` takes one back). The pages, the cards and the words-at-joins command then show the name.
- **A scene that already has takes when it is split:** on a film whose cutting engine is on, the pieces that now belong to the new scene are filed under it by the engine. Where it is off, tell the user what each take holds and where it belongs, and stop.

## A long take and a carry-on
- **A long take** goes in through the take tool, piece by piece; the clip before it is trimmed to end on the frame its start picture came from.
- **A carry-on** (a retake continued from the last 4 seconds of the shot before) replaces the whole shot, cut to cut; what the video carries beyond the shot is not part of it. Cut and file it as the takes before it were.
- Swapping pieces between two takes of one prompt: [[Flow v3.5 - Tool - Retake - Fix in the edit]], step 4.

## What a take holds
- The list of what a take holds, written when it is sent ([[Flow v3.5 - Task - About to send paid videos]], step 7, with `record_sent.py --holds`; its shape: `docs/take-holds.md` in the app's folder): the app reads it as the first fact when it files the take's pieces, and flags where what is heard disagrees with it. It is new: run `record_sent.py` with `--dry-run` first, and when a take's filing disagrees with its list, tell the user both sides rather than follow either.

Commands, file names and the edit rules in full: [[Flow v3.5 - 9 Edit]].
