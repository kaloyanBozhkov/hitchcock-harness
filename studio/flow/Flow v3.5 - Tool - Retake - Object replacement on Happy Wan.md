---
tags: [ai-filmmaking, film-flow, film-flow-v3-5]
version: 3.5
chest: retake
tool: object-grey-overlay
name: Object replacement on Happy Wan
kind: method
does: "Replaces one object in a finished shot: grey box over it, its picture, Happy Wan's edit mode."
good_for:
  - one object to replace, fix or put in, the rest of the shot kept
  - a prop swapped for another, a prop that changes shape
  - keeping the shot's own footage, faces, timing and sound
not_for:
  - a stretch that must be finalized to 1080p (no finalize; Seedance 2.5)
  - Muse Video 2 (its edit mode redrew the whole picture)
needs:
  - the whole shot cut from the take as one file of up to 45 s, with its own sound
  - a flat grey box (RGB 128) over the object in every frame, and over the hands for the frames where they handle it
  - a picture of the new object, made as a prop, and of each thing that goes in or out of it
cost: About 1 a second at 480p (17 for 17 s); on Seedance 2.5, 51 for the same 17 s
go: As the drawer says. Happy Wan is the model for this job without the user naming it (card rule 5); say it, with its cost, in the redo's one line or on the go card the spend rules ask for; no card asks for the model.
status: proven
experiment: no
seen_on: Happy Wan, a real film (Dec 2026; picked by the user, in the cut)
models: [happy_wan]
uses:
  - "Flow v3.5 - 8 Redos#Frames and continuity"
  - "Flow v3.5 - 8 Redos#Paid stills"
  - "Flow v3.5 - 8 Redos#Quote"
  - "Flow v3.5 - 8 Redos#Land"
---
# Flow v3.5 · Tool · Retake · Object replacement on Happy Wan
The grey box plus a picture, sent to Happy Wan's edit mode: the way to replace or change one object inside a finished shot. The model's facts and price: [[Flow v3.5 - 13 Services and costs#Happy Wan]]. The frames and continuity sheet, the paid stills, the quote and landing are printed below this page.

## More on when to use it
- **One object replaced or changed inside a finished shot** (a prop swapped for another, a prop that changes shape): the grey box on Happy Wan's edit mode. Send the shot with a grey box over the object in every frame, and over the hands while they handle it, plus a picture of the new object. It keeps the shot's footage, faces, timing and sound and redraws only the grey. Check for dropped frames and a softer object; it is 480p and has no finalize. Seedance 2.5 does it well too, but recreates the shot instead of keeping it and costs three times as much: offer it when the 1080p finalize matters. Not Muse Video 2. Seen once.
- The other ways to change a thing in a shot: [[Flow v3.5 - Tool - Retake - Grey box plus a picture|Grey box plus a picture]] (adding one thing, on Seedance 2.5; an experiment) and [[Flow v3.5 - Tool - Retake - Edit mode|Edit mode]] (one small change in words; an experiment).
- Higgsfield also lists a route of its own, Genjutsu "Replace an object in a take" (`generate_video` route `hf_mult_replace_object`, [[Flow v3.5 - 13 Services and costs]], the Higgsfield table). It has not been used in the flow, so it has not been compared with this one.

## Steps
One object replaced or changed inside a finished shot. To swap a prop for another, or fix a prop that changes shape, in a shot that is otherwise right, keep the shot's own footage and redraw only the object:
1. **The source.** Cut the whole shot from the take as one file of up to 45 s, with its own sound. Lay a flat grey box (RGB 128) over the object in every frame, and over the hands as well for the frames where they handle it. A box over the object during the action only, with a picture of the old object, got the old fault drawn back; with no box the object was not changed at all (seen on Muse Video 2 and Seedance 2.5).
   - How the box was made the one time (the record of the job, not a rule): a mask script beside the take (`<G>-take<N>-mask.py`) with its key list (`<G>-take<N>-mask-keys.json`). Hard-edged rectangles of grey 128, nothing softened, one track for the object (every frame) and one for both hands and forearms (the frames of the reach); keys set by hand every 12 frames or closer (every 2 to 4 in the reach), straight lines between keys; checked every 6th frame (every 4th in the reach, and every frame of the hand-over) on contact sheets; the stretch's own sound written with it. Masked parts made separately are joined into one file before sending.
2. **The pictures.** A picture of the new object, made as a prop ([[Flow v3.5 - 4 Locations and props]]), and a picture of each thing that goes in or out of it (a cup taken out of a bag).
3. **The job.** `generate_video` with `model: happy_wan`, `mode: video_edit`, the boxed shot as the one `video_references` entry, the pictures as `image_references`, `duration` the shot's length in whole seconds, `resolution: 480p`, `generate_audio: true`, `count: 1`, `aspect_ratio` the film's ratio, `folder_id` from `$FILM/higgsfield.json`. The model's facts and price: [[Flow v3.5 - 13 Services and costs#Happy Wan]]. Happy Wan is the model for this job without the user naming it ([[Flow v3.5 - Card]], rule 5): say it, with its cost, in the redo's one line or on the go card the spend rules ask for; no card asks for the model.
4. **The prompt** is the edit's own, not the approved take's prompt (so the prompt diff and `check.py` of [[Flow v3.5 - 8 Redos]] do not apply; check it by hand against the continuity sheet): "Edit the video. The flat grey area in the video is a placeholder: it marks <the object and where it is> and, <when>, the space where <the hands> are at it. Replace the grey in every frame with <the object>, and with <the hands and what they hold> where they are there. <The object> is the one in the first reference image: <what it is>, the same size and shape in every frame. <What the hands do with it, in order, naming each picture.> Everything outside the grey stays exactly as it is in the video: <the people, their faces, the place, the light, the framing, the camera movement, the timing of every action, and the spoken lines in the same voices>. One continuous shot. Keep the video's original sound. No music."
5. **What it kept** (seen once, on Happy Wan): the shot's own footage, faces, timing and sound to within a frame, the new object drawn from its picture inside the grey, no grey left, in about 10 minutes for 17 s.
6. **1080p.** It has no finalize: the 480p take reaches 1080p only by Higgsfield's upscale ([[Flow v3.5 - Task - Finishing and 1080p]], a take that cannot be finalized), so the stretch may look softer than the rest of its scene.
7. **The alternative: Seedance 2.5** (`omni_reference`, the same boxed shot as its video reference, the same pictures, the prompt asking it to recreate the video and fill only the grey). It also did it well, the new object and the action clean and the shot in one piece, but it recreates the shot rather than keeping the footage (the faces close but softer, a faint shimmer about once a second), and at 480p draft it costs three times as much (51 credits against 17 for the same 17 s) (seen once, on Seedance 2.5). Its one advantage: the draft can be finalized to 1080p as the same take. Happy Wan is the first choice; offer Seedance 2.5 when that finalize matters more than the cost and the kept footage.
8. **Not Muse Video 2.** Its edit mode redrew the whole picture, put in a stretch of its own, smeared the object as it moved and remade a spoken line (seen on Muse Video 2).
9. **The steps of [[Flow v3.5 - 8 Redos]] it uses:** the edit first, the span (the whole shot), the frames of the film and the continuity sheet, the paid stills for the pictures, the uploads, the media list, the quote and the set-up card, then the gate, landing, the keeper and the place. It skips the boards, the variant scene script, the reference set and the prompt steps: its job and its prompt are written as above. It is seen once, and it is the way, not an experiment.

## How to check
- **Check after landing**, frame by frame against the source: dropped frames (two single frames were dropped in 17 s, and the picture ran one frame early after the first); the new object's sharpness and contrast against the footage round it (it came out a little softer); no grey left; every line word for word at its time; the frame count against the span it replaces.
- Then the redo checks after landing ([[Flow v3.5 - 8 Redos#Checks after landing]], printed with the drawer).

## Evidence
- **A bag at a character's hip, 17 s** (Dec 2026): a flap bag swelled to about twice its size as his hand opened it; the bag was made a pouch open at the top and replaced in the first 16.8 s.
- **Happy Wan** (`happy_wan`, `video_edit`, 480p, 9:16, 17 s, `generate_audio: true`): one video (the boxed source) and pictures of the open-topped bag and of the cup taken out of it; the prompt above, opening "Edit the video. The flat grey area in the video is a placeholder: it marks the leather pouch, hanging on its strap at his left hip between the two men, …" and ending "One continuous shot. Keep the video's original sound. No music." 17 credits, about 10 minutes. Checked frame by frame: the footage kept (the same faces and the timing to within a frame), the pouch in every frame, a sharp reach, no grey, the source's sound with both lines word for word; two single frames dropped, the pouch a little softer, 480p. The user picked it on its card and it went into the cut in place of the old take's clips. (A crop of one repainted frame sent beside it is left out of the steps' pictures: 8 Redos' reference check allows no frame of a take as a picture but the ones it names.)
- **Seedance 2.5**, the same source and pictures (`omni_reference`, 480p draft, 51 credits): clean, but a recreation, faces softer, a faint shimmer about once a second; can be finalized to 1080p (about 270 credits for 17 s).
- **Muse Video 2**, four tries (`video_edit`, 13 to 17 credits each): the picture redrawn, a stretch of its own put in, the cup smeared, a line remade; without a box nothing changed.
- The user's verdict: Happy Wan for any change of one object in a shot; Seedance 2.5 good too but too expensive for it; not Muse Video 2.
