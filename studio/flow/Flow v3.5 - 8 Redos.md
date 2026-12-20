---
tags: [ai-filmmaking, film-flow, film-flow-v3-5]
version: 3.5
status: live
---
# 8 · Redos

**Purpose.** Make a pick-up or reshoot of the shots the user names, built exactly like a first pass, and land it as a take of its own generation `FIX-<name>`, where the Edit page lists it under its scene to be tried in place.

## Inputs
- The user's redo list from the full-video check ([[Flow v3.5 - 7 Takes]]): the shots by their previz shot labels, and why each needs redoing. Or the user's ask to retake a named shot.
- The approved take of the generation `<G>` that holds those shots: `$FILM/generations/<G>/takes/take<N>/<G>-take<N>-480p.mp4`, with its `stt.json` and `transcript.txt` in the same take folder.
- The prompt that made that take, `$FILM/generations/<G>/prompt/<G>-prompt-vN.txt` (the `version or take` column of `$FILM/spend.md` names its version), and its media lists beside it: `<G>-media-vN.json` and `<G>-take-medias-vN.json`.
- The cut as it stands on the Edit page: the shot the redo replaces and the shots on either side of it and after it, for their frames (steps 3 and 11).
- The generation's previz: the scene script `$FILM/previz/scenes/<G>_<name>.py`, the previz take `$FILM/previz/<G>/<G>-previz-take-N.json`, the storyboard `$FILM/previz/<G>/storyboard/vN/`, the shots file `$FILM/generations/<G>/<G>-shots.json`.
- Every reference that media list names: the empty views per camera, the character elements, the faceless wardrobe references, the props. For a sheet variant, the character's locked sheet `$FILM/cast/<CID>-<name>/pick.png`.
- Standing rules: [[Flow v3.5 - 0 Standing rules]]

## Steps

### The edit first

1. **Try the edit first.** Answer every note with the footage that exists: a trim, a cut, a re-assembly, an audio fix, by the fix ladder in [[Flow v3.5 - 9 Edit]].
   - A request phrased as an edit ("cut the draft", "trim shot 4") is an edit and nothing else.
   - Only when a new generation is the one fix: tell the user what it would change and what it costs, then stop. Never start a generation in reaction to a note or a remark.
   - The user's explicit ask to retake a named shot is not a note: it is the go for that retake. Skip this step and build it (step 13).
   - One figure or object wrong in a shot, or one word that came out wrong: the ways to fix them are tools of [[Flow v3.5 - Drawer - Retake]] (Object replacement on Happy Wan, Edit mode, Word fix).

### The previz for a move

   - **A change after the takes that moves a person or the camera goes through the previz first.** A change asked after the takes that changes how anyone moves or where the camera stands (a new shot, a new angle, a new action, a new order of beats) is built in the previz before any prompt is written (step 4). A camera move alone (a push in, a turn, a sweep from where the shot stands) is asked for in the prompt's CAMERA section from the shot's own frame ([[Flow v3.5 - 6 Scene prompts]], step 3), not built in the previz. A minor change moves nobody and keeps the camera where it is (a word, a sound, a colour, a trim): it goes straight to the prompt or the edit. Continuing from the last 4 seconds ([[Flow v3.5 - Tool - Retake - Carry on from the last 4 seconds]]) and first and last frame ([[Flow v3.5 - Tool - Retake - First and last frame]]) are outside this rule; a try by either that fails goes back through the previz (step 4).
   - When the user says to skip the previz for a change, say so on the redo's card or in its one line; when that try fails, the next try goes back through the previz (step 4).

### The method

   - **The method.** Choose the way of making the new generation from the tools of [[Flow v3.5 - Drawer - Retake]], by what it must do, and say which and why on the redo's card or in its one line. The default for now is continuing from the last 4 seconds ([[Flow v3.5 - Tool - Retake - Carry on from the last 4 seconds]]). Each tool page holds the evidence behind its method.

### The span

2. **Define the span.**
   - Default: the whole shot, cut to cut, a carry-on ([[Flow v3.5 - Tool - Retake - Carry on from the last 4 seconds]]) included. Find the shot's cut points in the approved take: `cuts.py` gives the take's own cuts in seconds and frames, and the take folder's `transcript.txt` gives the words with their times. Regenerate the full span, with a second or two of room if the new pacing is slower. Never regenerate a slice of a longer shot to splice back into it: a fragment adds a splice inside one performance and caps how far the pacing can change.
   - When the user asks for the whole take: the whole continuous stretch of the character's performance, every shot of it in one generation with the cuts inside.
   - When the redone shot cuts into a close-up of the same person or object: the whole take (the wider shot and the close-up in one generation) is the surest span. Offer it in the quote. When the user keeps the redo to the wider shot, the lock comes from the boards (step 4).
   - The default video model takes 4 to 30 seconds, in whole seconds ([[Flow v3.5 - 13 Services and costs#The default video model]]). A redo shorter than 4 s is done together with the scene before it or the one after it, whichever is shortest and makes the most sense. Never pad it with held time before or after, so the characters do not talk strangely or leave long pauses.

### Wides, reels and the pick-up folder

   - A wide that fails in its generation: redo it alone, 6 to 8 s, spliced at the hard cut, with the plain set of step 8.
   - Notes on several shots get one pick-up reel: one generation holding only the shots that change, written like a scene prompt. The shots that do not change stay from the take, cut in between at the take's own shot changes.
   - Each redo is a generation of its own, named `FIX-<name>` for what it fixes and the generation it comes from (such as `FIX-door-S4`), in its own folder `$FILM/generations/FIX-<name>/`. Separate generations meet only at hard cuts.
   - The app reads the scene from the scene number in the name. A pick-up may carry its own lowercase letter right after the scene number (`FIX-S6b`, a second pick-up of S6), and the app still files it under S6. Never a capital letter there: `S6B` reads as another scene.
   - Write the span down as the shot labels it covers (`4`, `5`): the previz shot labels.

### Frames and continuity

3. **Start from the film, then write the continuity sheet.** A redo starts from the film as it stands, not only from the plan.
   - Before anything is built, pull frames of the shot the redo replaces and of the shots on either side of it, as they stand in the cut, by frame index (the ffmpeg line under Tools), into `$FILM/generations/FIX-<name>/refs/`.
   - Then write the continuity sheet from those frames and the pieces in play, in `$FILM/generations/FIX-<name>/FIX-<name>-continuity.md`, in words:
   - who stands where in each redone shot, from the previz marks;
   - what is in frame and what must not be (props, people);
   - what the last frame of the shot before the span shows and what the first frame of the shot after it needs;
   - the costume sides (which side a pin, a strap or a scabbard sits on);
   - the sun: its side and height.
   The boards, the references and the prompt follow the sheet.

### Boards

4. **Re-render the boards for the new action**, in the pick-up's own folders, never in the parent generation's. The previz is the source of the camera, the blocking and the screen direction.
   - A carry-on ([[Flow v3.5 - Tool - Retake - Carry on from the last 4 seconds]]) and a long take need no boards: go to [[Flow v3.5 - Tool - Retake - Carry on from the last 4 seconds]] or [[Flow v3.5 - Task - Fight or action scene]].
   - Stage the boards to the frames of step 3: the pose, the camera height and the framing of the film as it stands, except what the redo changes.
   - For a change that moves anyone or the camera (step 1): take the scene's existing previz, remake the parts that move, render new boards, and run the storyboard check and its fixes (the QC critic, up to three rounds or until 8.5, the last round's fixes applied: [[Flow v3.5 - 5 Previz and storyboards]]). Write no prompt before the boards have passed it (step 10).

### The variant scene script

   - Copy the scene script to `$FILM/previz/scenes/FIX-<name>.py`. Change its `setup('<G>', …)` to `setup('FIX-<name>', …)`, so it writes under `$FILM/previz/FIX-<name>/` and `$FILM/generations/FIX-<name>/`. Change only the redone action.
   - List the panels in its `run(panels=[(shot id, t, caption), …])`: one plain panel per beat of the redone shots, no others.
   - Render them grey through each shot's own camera (`blender_run.py` with `--grey --panels --version vN`). They land in `$FILM/previz/FIX-<name>/storyboard/vN/panels/` with `panels.json` and `board.json`, and the run writes the pick-up's shots file `$FILM/generations/FIX-<name>/FIX-<name>-shots.json` with each shot's `in_frame` list.
   - Lay them out on storyboard pages with `storyboard.py`, as a new storyboard version. The boards carry the lighting, the placement and the camera. The previz kit's rules hold: [[Flow v3.5 - 5 Previz and storyboards]].
   - Into a close-up: the panel before the cut shows the pose the close-up opens on (head position, eyeline, hands), and the panel after the cut opens on the same pose.
   - A redo that changes the scene's shots or their times, rather than remaking the same shots, makes the scene's next layout ([[Flow v3.5 - 5 Previz and storyboards]], step 13). Say so on the redo's set-up card, and its take records that layout when it is submitted ([[Flow v3.5 - 7 Takes]], step 8).

### References

5. **Build the reference set exactly as a first pass, and nothing else.** Start from the approved take's media list and keep only what the redone shots use:
   - one empty view per camera: the painted background for each shot's camera, empty of people. A wide reuses the view from its own camera made in the first pass.
   - the re-rendered storyboard pages of the redone shots.
   - each character as their video element, which carries the face, the costume and the voice, plus faceless wardrobe references. No still image of the face at all.
   - the props the shots show.
   - for a redo whose camera turns or travels through the place, the location's bird's-eye view, described as [[Flow v3.5 - 6 Scene prompts]], step 11 says.

### Frames of the film

   - **Frames of the film carry the room, the light and the pose.** For a redo that keeps the pose, the first frame of the shot it replaces (cleaned of the fault if need be) is the `start_image`. When the pose changes, never feed the frame whole, because the model copies the pose in it: paint the person out of the frame (a Seedream 5.5 edit, the edit route of [[Flow v3.5 - 0 Standing rules]]), and that empty picture, with the film's own wall, furniture, props and light, is the redo's background view; the boards alone give the new pose. `end_image` stays empty, except in the first-and-last-frame method ([[Flow v3.5 - Tool - Retake - First and last frame]]). Every frame fed to the model is upscaled first, to about 4K ([[Flow v3.5 - Task - About to send paid videos]], step 3). A redo that follows moving footage and changes the pose may instead start from the last frame of the clip before it as its `start_image` ([[Flow v3.5 - Tool - Retake - Pick-up from a real frame]]).
   - Apart from those frames, the references are only the previz panels of the redone shots, the empty location views, the sheets and the prop pictures. Never any other frame of a take or of any video, and never a photoreal picture of the cast staged in the scene, in any reference set.

### A reference that beats the words

   - **A redo with words that failed to change a feature:** look first at the pictures fed in. A reference that shows the old feature wins over the words. Remake that reference with the change ([[Flow v3.5 - 4 Locations and props]], step 7) before the next take.
   - **A shot that came out with the wrong state of the place** (a thing missing that should be there by then): its reference is the full view of the right state ([[Flow v3.5 - 4 Locations and props]], step 8), never a close picture of the missing thing alone, which comes back at the wrong size.

### Sheet variants

6. **Make a sheet variant for every wardrobe or prop state the redo must show** (a sword drawn, a sheath empty, a coat torn). A state no reference shows drops out of the take. The edit method is in [[Flow v3.5 - 2 Characters]]. A change of look the story makes is a look of the character with its own references ([[Flow v3.5 - 2 Characters]], the looks): give the redo that look's references.
   - A Seedream 5.5 edit of the character's own sheet on its studio background (`seedream_5_5` on Higgsfield, the sheet as Image 1; the edit route: [[Flow v3.5 - 0 Standing rules]]), with the state changed and nothing else.
   - Crop it to the body, below the face, so the face comes only from the element. Keep the face only when the change is about the face itself, which is rare.
   - Crop to the part of the body the shot frames: a full-length view can pull the framing wide.
   - Save it and its crops in `$FILM/generations/FIX-<name>/refs/`.

### Paid stills

7. **The paid stills of the redo: a gate only above the small-still limits.** A sheet variant, a repainted view or a prop state the redo needs, up to 5 credits a still and up to 20 credits for all of this redo's stills together, is made at once without a quote or a go ([[Flow v3.5 - 0 Standing rules#Spending]]): say it in one line with its cost, write its `spend.md` row with the user's standing word as the go, and show it on the redo's page as information. It waits for a yes only when it changes something the user picked (a face, a costume).
   - **GATE:** above either limit, quote it in credits from [[Flow v3.5 - 13 Services and costs]] on a card that asks for the go, and wait for the go, unless a standing word covers it ([[Flow v3.5 - 0 Standing rules#Spending]]). Then show it with its ID on a card that asks for the yes, and wait for the user's yes on that ID ([[Flow v3.5 - 0 Standing rules#Showing the work and judging]]). The redo's quote, or for a redo the user asked for its submission, comes only after every such still has its yes.

### A failed wide

8. **A failed wide gets the plain set.** The photoreal view from the shot's own camera, plain, with the sentence that it shows the set empty and who stands where in this shot; the board page or pages of this shot only, one plain panel per beat; the elements; the location views and props the shot shows. No annotations. Never a Blender panel on its own at full size.

### Media list

9. **Write the media list** `$FILM/generations/FIX-<name>/prompt/FIX-<name>-media-vM.json` by hand, in the shape of `templates/generation/media.json`, from the set of steps 5 to 8.
   - Number the references per kind in media order, the storyboard pages after the other images. An `end_image` role only in the first-and-last-frame method ([[Flow v3.5 - Tool - Retake - First and last frame]]); a `start_image` role only for a frame steps 1 and 5 allow. The markers that declare them (`"redo"`, `"film_frame"`, `"method": "first_last_frame"`): [[Flow v3.5 - 6 Scene prompts#A media list written by hand]]. `check.py` STOP 10 refuses any other frame of the film.
   - `storyboard`: the pick-up's storyboard folder, `previz/FIX-<name>/storyboard/vN`.
   - `previz_take`: the parent's `previz/<G>/<G>-previz-take-N.json`, with `"span": ["4","5"]` holding the redone shots' labels. The check then takes the shots, the lines and the length from those shots alone, and accepts a generation from the span's length rounded down to two seconds over it.
   - When the new action needs more time than that: render the variant as a previz take as well (`blender_run.py` with no mode flag) and name its `previz/FIX-<name>/FIX-<name>-previz-take-N.json`, with the same `"span"` when it holds more shots than the redo.
   - `settings.duration`: the redo's length, set from the lines: the real length of every line in the redo at the character's pace, by the duration rule in [[Flow v3.5 - 6 Scene prompts]], in whole seconds.

### Prompt

10. **Write the prompt from the approved take's prompt.** Copy that file to `$FILM/generations/FIX-<name>/prompt/FIX-<name>-prompt-vM.txt` as the pick-up's next version and cut it to the redone shots. Never overwrite a version. For a change that moves anyone or the camera, write it only from boards that passed their check (step 4).
    - **Each redone shot starts from its own block in the scene's last sent prompt, copied word for word:** its size, placement, lens, who is in shot, every move and where the eyes go. Rewrite only what the user asked to change, and the acting and audio lines that follow from it.
    - Name any move the redo adds or drops against the original shot on the go card, as a change to the layout. When the redo goes without a card (step 13), say it in the one line before submitting; if it changes the layout, ask on a card and wait. Without the user's word the layout does not change.
    - Keep every action and acting line word for word.

### Prompt details

- Keep the storyboard's own shot numbers (`SHOT 4`, `SHOT 5`), also in a reel. Never renumber the shots.
- Trim the scene context, references, location, lighting, audio and constraints to the redone shots. The pick-up's prompt keeps to the size rule of [[Flow v3.5 - 6 Scene prompts]].
- Renumber the reference lines to the pick-up's media list: each `[TAG]` line under ACTIVE REFERENCES names its kind and number in media order, and the pages' line reads `IMAGE REFERENCES a TO b` with its "Position only" sentence.
- Write the fix as plain clauses that name exactly what changes. Mark nothing inside the prompt: no tag such as NEW, no old wording in brackets, no note to yourself, so the model reads only the scene and the check passes. The diff against the approved take's prompt is the record of the fix.
- Drop only what the prompt rules of [[Flow v3.5 - 6 Scene prompts]] forbid, such as per-second timings. The shape stays: shot order, who says what, the expression beats in order, the total duration as in the media list.
- Describe the first frame in words from the first panel (and, for a redo that keeps the pose, as its start image shows it).
- Into a close-up: name the locked pose on both sides of the cut (head position, eyeline, hands). In a whole take, write the lock across the cut inside the prompt.
- A prop that moves: say where it sits in frame after the move ("the handle at waist height, the whole blade in frame") and that a rigid prop is "one rigid piece in every frame".
- Never write a prompt from scratch, and never patch the pick-up's own prompt take after take. A further take starts again from the approved take's prompt, as the next version.
- Save the diff beside the prompt as `FIX-<name>-prompt-vM.diff`.
- Write the set-up card, as the app's show recipe says, on the page of the scene the pick-up belongs to: which lines stay word for word and what the fix clauses say.

### The pre-submit check

11. **Run the pre-submit check** (`check.py $FILM FIX-<name> --version vM`) and the checks below. It reads the pick-up's folder: the prompt and media list in `prompt/`, the span, `FIX-<name>-shots.json` (the parent's shots file when the pick-up has none) and the take medias. A pick-up has no prompt spec, so the spec-section check is skipped. Fix every STOP before the quote; `--explain` says what each STOP means.

### The shots after

- **The shots after.** Before the redo is sent, write down what it changes about how the shot ends (where a prop is, who holds what, a pose), and look at the next shots of the scene as they stand in the cut. Name every following shot that no longer matches on the redo's go card, and redo those shots in the same go, staged to the redo's new ending. A redo that would otherwise go without a card (step 13) asks again when it brings other shots with it, with those shots named on its go card.

### Quote

12. **Quote the whole span**, never the fragment, as in [[Flow v3.5 - 7 Takes]]: upload the new files (the pages, the variants) with `upload.py`, write the medias list to `prompt/FIX-<name>-take-medias-vM.json`, preflight the cost. Put on the set-up card: the span (which shots, cut to cut, how many seconds), the reference list, the prompt diff, the set-up text and the cost. Make it a card that asks for the go, the pick-up's name in its `for` and the cost as its quote, and say in the thread that it is up and on which page.
    - A redo or retake the user asked for: do the uploads, the medias list, the preflight and the set-up card the same way, but write no card that asks. Go straight to step 14, saying in one line what runs and its cost (step 13).

### Gate

13. **GATE:** the user's go for this redo, by its pick-up name: a press on its go card, the user's own words naming it, or another word that counts ("What counts as a go", [[Flow v3.5 - 0 Standing rules#Spending]]). Wait for it. A note or a remark is not a go, and a sentence that could mean voice work or an edit is not a go for video.
    - **A redo or retake the user asked for is its own go**: no go card, submitted at once (step 14) once the steps of its method have passed their checks, what it covers (one take and one retry, then ask unless a standing word covers it), the shots after, the budget and a refusal: the rule's one home is [[Flow v3.5 - 0 Standing rules#Spending]]. Its row still goes into `spend.md`, with the user's ask in the go column.
    - Before any batch over 50 credits: [[Flow v3.5 - Task - About to send paid videos]], step 4.

### Land

14. **Generate and land** as in [[Flow v3.5 - 7 Takes]]: one generation, `count: 1`, `end_image` set only in the first-and-last-frame method ([[Flow v3.5 - Tool - Retake - First and last frame]]), `start_image` set only to a frame steps 1 and 5 and that method allow.
    - A 480p draft like every job on the default video model ("Drafts only", [[Flow v3.5 - 0 Standing rules#Spending]]).
    - Land it with `land.py --kind pickup --id FIX-<name>`: the clip goes to `$FILM/generations/FIX-<name>/takes/take<N>/FIX-<name>-take<N>-480p.mp4` with `FIX-<name>-take<N>.jobid` beside it, and its card goes on its scene's page as [[Flow v3.5 - 7 Takes]], step 10 says. It has landed when its file is in that take folder and plays in the Hitchcock Harness: on its scene's page, and cut into its shots on the Edit page's Takes view, listed under its scene ([[Flow v3.5 - 7 Takes]], step 10). Say in the thread what landed and on which page.
    - **Where the pick-up stands.** Give `land.py` the places of its scene each of the pick-up's shots stands for, from the span of step 2: one `--stands-for` per shot the pick-up was asked for, in order, each the scene's shot ids it replaces (`--stands-for 4` for one place, `--stands-for 5,6` for one shot that replaces two). It writes the pick-up's stands record, `generations/FIX-<name>/FIX-<name>-stands.json`, once, beside its `takes/`. The Takes view, the Shots page and Shot details read it to put each shot of the pick-up under the place it stands for before it is in the cut. Write it by hand, in the shape of `templates/generation/stands.json`, for what `--stands-for` cannot say: an insert into part of a place (`inside`), a shot that cuts back to the scene's take, a take that came out cut differently from the others (`takes`), a shot that stands in another scene than the record's (`"scene"` on that shot, for a pick-up over two scenes). A pick-up made as one take of several shots has one entry per shot, never one entry listing all its places. Never write place ids into the pick-up's shots file to say where it stands. Where the cut has the pick-up already, the cut wins; a record the cut disagrees with shows in amber on those pages, so fix the record, or the cut, when you see one (the app's edit recipe, "The film in shots").
    - Then the same checks and the same human checks as a generation's take. Add the redo checks after landing (below).

### Keeper and place

15. **GATE:** the user names the keeper by its take ID (`FIX-<name>-take<N>`): a card that asks, a pick among the pick-up's takes. Propose any fix and wait. A further take comes only after the user's notes, built the same way, unless a standing word covers it ([[Flow v3.5 - 0 Standing rules#Spending]]).
16. **Place it in the edit on the user's word** ([[Flow v3.5 - 9 Edit]]). Report how many frames longer or shorter the pick-up runs than the span it replaces: everything after it moves.
    - The span is replaced on the Edit page: the user tries the pick-up's shots in place from the Takes view, or you lay it with the take tool on the user's word (`--shot`, `--in-place-of`; [[Flow v3.5 - 9 Edit]], step 6a): the shots of the span replaced by the pick-up's (from a pick-up made with a neighbour, only the shot needed) and everything after moved by the difference. The note of the change names the pick-up and the span.
    - A variation the user asks for from the Takes view (a shot or a take right-clicked there) is made and recorded as the app's edit recipe says, in its own folder beside the source take, with its `variation.json`. When only some of its shots change, name them there (`"shots"`), so the view marks those and shows the rest as the same as the source take. A variation is never put in the film by you.

### Experiments

17. **Experiments.** An experiment is a take or a redo made on purpose to learn how the tools behave. For example: the same request sent again byte for byte on the same model, to tell a bad prompt from a bad draw. Record every one on the app's Experiments page, as `assets/experiments/<YYYY-MM-DD>-<name>/experiment.json` in the studio, beside `assets/films/` (the app's show recipe, "Experiments", gives its shape).
    - Before sending, write its plan: the question it answers, with what is held the same (the format has no field of its own for it), what changes in each way, and the cost.
    - After it lands, add the result, and the user's verdict once given.
    - It keeps the same spend gates as any redo (steps 12 and 13) and card rule 2 on which takes go together ([[Flow v3.5 - Card]]). Its row in `spend.md` names it as an experiment.
    - A retake experiment is judged in the film: shown with the cut before it and the cut after it ([[Flow v3.5 - Drawer - Retake]], After any redo).
    - The experiments are read again in the post-analysis when the final is made ([[Flow v3.5 - 12 Release]], step 43).

## The methods
Each way of making a redo is a tool page of [[Flow v3.5 - Drawer - Retake]], which says how to choose: Fix in the edit, Carry on from the last 4 seconds, One long take, Pick-up from a real frame, Previz pick-up, First and last frame, Grey box plus a picture, Object replacement on Happy Wan (one object replaced or changed on Happy Wan), New reference video for a person, Edit mode, Several cuts continued in one go, and Word fix.

## Checks

### Checks of the span and the frames

- **The span.** The redo starts at or before the shot's first cut point and ends at or after its last, with room for slower pacing; it is never a slice of a longer shot; it runs 4 to 30 whole seconds; it holds no padded time; a short shot rides with its neighbour.
- **The lock frame pair.** Before the go: the board panel before the cut and the one after it show the same pose (head position, eyeline, hands). After landing: the last frame before the cut against the first frame after it, pulled by frame index into the take folder, judged at full size.
- **The film first.** Frames of the shot replaced and of the shots on either side, pulled from the cut before the boards; the boards staged to them; the continuity sheet written from them.
- **The continuity sheet.** Written before the boards; the boards, the references and the prompt agree with it.
- **The previz for a move.** A change after the takes that moves anyone or the camera has a remade previz and new boards that passed the storyboard check before its prompt was written; a camera move alone has none.

### Checks of the references

- **The references.** No face still (no sheet head view, no face crop, no frame with a face), except a frame used as `start_image` as steps 1 and 5 allow. No other frame of a take or of any video; a frame with the person painted out serves only as the background view of a redo whose pose changes. No photoreal picture of the cast in the scene. No `end_image` in the media list or the take medias but in the first-and-last-frame method, and no `start_image` but a frame steps 1 and 5 and the first-and-last-frame method ([[Flow v3.5 - Tool - Retake - First and last frame]]) allow. Every frame fed in was upscaled first. Every wardrobe and prop state the footage around the redo shows has a reference, each variant with the user's yes by ID. Only what the redone shots use. One empty view per camera. No Blender panel alone at full size. Every board from `previz/FIX-<name>/`.

### Checks of the prompt

- **The prompt diff.** `diff -u` the approved take's prompt against the redo's. Every removed line belongs to a shot not redone, is a per-second timing, or is a reference line renumbered. Every added line is a fix clause, the first-frame sentence or a renumbered reference line. Every action and acting line is word for word. Each redone shot's block is word for word that of the scene's last sent prompt but for what the user asked to change, and any move added or dropped is named. No marker of the fix inside the prompt.
- **The shots after.** What the redo changes about how its shot ends, checked against the next shots in the cut; every shot that no longer matches named on the go card and redone in the same go.
- **The pre-submit check.** `check.py` ends with PASS for the version you quote (a carry-on: as [[Flow v3.5 - Tool - Retake - Carry on from the last 4 seconds]] says; a long take: [[Flow v3.5 - 6 Scene prompts#A media list written by hand]]).

### Checks after landing

- **After landing.** The framing and the light against the footage on either side of the cut; every character who is also in that footage looks to be in the same place and posture across the cut ([[Flow v3.5 - 7 Takes]], the seam); every prop that moves, in frame and in one piece; every line once, in order; the tail after the last word ([[Flow v3.5 - 7 Takes]]).

## Outputs
- `$FILM/generations/FIX-<name>/`: the pick-up's own generation folder.
  - `prompt/`: each version's `FIX-<name>-prompt-vM.txt`, `FIX-<name>-prompt-vM.diff`, `FIX-<name>-media-vM.json` and `FIX-<name>-take-medias-vM.json`, never overwritten.
  - `FIX-<name>-continuity.md`: the continuity sheet.
  - `FIX-<name>-shots.json`: the redone shots with their `in_frame` lists, written by the variant.
  - `refs/`: the frames of the film pulled at step 3, the start image or the painted-out background view of step 5, the sheet variants and their crops.
  - `FIX-<name>-stands.json`: the stands record, the places of the scene each of the pick-up's shots stands for, written once at landing.
  - `takes/take<N>/`: one folder per take with `FIX-<name>-take<N>-480p.mp4`, `FIX-<name>-take<N>.jobid`, `stt.json`, `transcript.txt`, the checks and the lock frames.
- `$FILM/previz/scenes/FIX-<name>.py`: the variant scene script. `$FILM/previz/FIX-<name>/storyboard/vN/`: the re-rendered panels, `panels.json`, `board.json` and the pages.
- In the Hitchcock Harness: the set-up card and each sheet variant before the go (for a redo or retake the user asked for, the set-up card before submitting, with no card that asks; a small paid still shown as information), then the take's card with the findings after landing; the take on the Edit page's Takes view, under its scene.
- Once the user's word places it: the change of the cut that puts it in, one step in the cut's history.
- `assets/experiments/<YYYY-MM-DD>-<name>/experiment.json`: one folder per experiment (step 17), shown on the app's Experiments page.
- `$FILM/spend.md`: one row per paid job (the redo, each sheet variant edit, a blocked job at 0) under the header of `templates/spend.md`, the user's go in its column.
- The report to the user: the frame difference against the span it replaces. For a redo or retake the user asked for, the one line with what runs and its cost as it is submitted, then one report when the take has landed and been checked: what was made, what it cost, what the check found.

## Tools
Run every command from the studio folder (your working directory).

| Script | Command | Does |
|---|---|---|
| `tools/edit/cuts.py` | `.venv/bin/python tools/edit/cuts.py $FILM/generations/<G>/takes/take<N>/<G>-take<N>-480p.mp4` | The take's length, frame count and own cuts (scene score above 0.18), in seconds and as the frame number of each new shot's first frame: the cut points of the span. |
| `tools/stt/transcribe.py` | `.venv/bin/python tools/stt/transcribe.py $FILM $FILM/generations/<G>/takes/take<N>` | The take's words with times, `stt.json` and `transcript.txt` in its take folder, from Whisper on the Mac, free ([[Flow v3.5 - 7 Takes]], step 12; `tools/stt/README.md`). A cached `stt.json` is reused. |
| `tools/previz/blender_run.py` | `.venv/bin/python tools/previz/blender_run.py $FILM/previz/scenes/FIX-<name>.py -- --film $FILM --grey --res 540 --samples 16 --panels --version vN` | Renders the variant's panels, grey, through each shot's own camera into `$FILM/previz/FIX-<name>/storyboard/vN/panels/`, with `panels.json`, `board.json` and `$FILM/generations/FIX-<name>/FIX-<name>-shots.json`. `--check` renders three frames per cut instead; no mode flag renders the variant as a previz take. |
| `tools/previz/storyboard.py` | `.venv/bin/python tools/previz/storyboard.py $FILM/previz/FIX-<name>/storyboard/vN` | Lays the panels out on storyboard pages, three a page, at the film's ratio. |
| Higgsfield `seedream_5_5` | `generate_image` through the `higgsfield` MCP server: the sheet `$FILM/cast/<CID>-<name>/pick.png` as Image 1 (uploaded first with `upload.py`), `aspect_ratio: 16:9`, `resolution: 2k`, `folder_id` the pick-up's folder of `$FILM/higgsfield.json`; save the result as `$FILM/generations/FIX-<name>/refs/<variant>.png` | The sheet variant, a Seedream 5.5 edit; its job id goes into the `spend.md` row. |
| `diff` | `diff -u $FILM/generations/<G>/prompt/<G>-prompt-vN.txt $FILM/generations/FIX-<name>/prompt/FIX-<name>-prompt-vM.txt > $FILM/generations/FIX-<name>/prompt/FIX-<name>-prompt-vM.diff` | The prompt diff against the approved take's prompt, kept as the record of the fix. |
| `tools/prompts/check.py` | `.venv/bin/python tools/prompts/check.py $FILM FIX-<name> --version vM [--explain]` | The pre-submit check on the pick-up's folder and span: STOP lines and exit 1 on any failure, PASS when there is none. `--explain` adds what each STOP means; alone it lists them all. |
| `tools/higgsfield/upload.py` | `.venv/bin/python tools/higgsfield/upload.py plan $FILM <files…>`, then `put $FILM --response <saved media_upload json>`, then `ids <files…> --out $FILM/generations/FIX-<name>/prompt/FIX-<name>-take-medias-vM.json` | Uploads the new files once, never printing a signed link, and writes the medias list in the prompt's order ([[Flow v3.5 - 7 Takes]]). |
| `tools/film/land.py` | `.venv/bin/python tools/film/land.py $FILM --kind pickup --id FIX-<name> --take N --url-file <file with the result URL on line 1> --job <job id> --title "<card title>" --section "<section heading>" [--credits N] --stands-for <ids> [--stands-for <ids> …]` | Lands the pick-up in `generations/FIX-<name>/takes/take<N>/` under its unique names, puts its card on its scene's page ([[Flow v3.5 - 7 Takes]], step 10) and writes its stands record. |
| `ffmpeg` | `ffmpeg -v error -y -i <clip>.mp4 -vf "select=eq(n\,<frame>)" -fps_mode passthrough -frames:v 1 $FILM/generations/FIX-<name>/takes/take<N>/lock-<frame>.png` | One frame by frame index, never by seeking: the lock frame pair, and the frames of the film a redo starts from (step 3, into `refs/`; the clip is the take the cut plays at that place, the frame its index in that take). |
