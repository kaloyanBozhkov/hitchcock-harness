---
tags: [ai-filmmaking, film-flow, film-flow-v3-5]
version: 3.5
chest: retake
tool: grey-box
name: Grey box plus a picture
kind: method
does: Feeds the shot back with a flat grey area over what changes, plus a picture of what goes there.
good_for:
  - adding one thing to a shot, keeping the words and their timing
not_for:
  - on Seedance 2.5, keeping the picture itself (it remakes the picture)
  - a close picture of the thing alone (it comes back the wrong size)
  - a hand opening a flap bag in a finished take
needs:
  - the shot as a video with a flat grey area over what changes (a mask), with its own sound
  - a full view of the right state (the shot's own frame with the change in place), upscaled to about 4K
  - the props' pictures
cost: 3 a second on Seedance 2.5 (18 for 6 s, 51 for 17 s); about 1 a second on Muse Video 2
go: As the drawer says; runs as an experiment, plan before and result after (8 Redos, Experiments).
status: tried
experiment: yes
seen_on: Seedance 2.5, three real films (Dec 2026); Muse Video 2, one real film (Dec 2026)
models: [seedance-2.5, muse-video-2]
uses:
  - "Flow v3.5 - 8 Redos#A reference that beats the words"
  - "Flow v3.5 - 8 Redos#Paid stills"
  - "Flow v3.5 - 8 Redos#Land"
---
# Flow v3.5 · Tool · Retake · Grey box plus a picture
Tried a few times, and its full-view way is being tested, so every use runs as an experiment ([[Flow v3.5 - 0 Standing rules#A method still being tested]]). Only step 1's rule is written in the flow; the other steps are how the tests did it, marked so.

## More on when to use it
- On Seedance 2.5 the rest of the shot is recreated closely, not kept pixel for pixel; the words came back at the same timing and the shot's own sound passed through, so the line is kept, the picture is not. Muse Video 2 kept most of the real footage and sound in its one try (13 of 17 s).
- The thing came back twice too big from a close picture of it alone; at the right size from a full-frame still of the shot with the change in place.
- A hand opening a flap bag inside a finished take: both models drew the old fault back (to test again on the next model).
- **To replace or change one object while the rest of the shot stays**: this method on Happy Wan's edit mode, [[Flow v3.5 - Tool - Retake - Object replacement on Happy Wan|Object replacement on Happy Wan]]. The bag, made an open pouch, went into the film that way (Evidence).

## Steps
The rule on the right state, the paid stills and landing are printed below this page. From the rest of [[Flow v3.5 - 8 Redos]] it uses its own `FIX-<name>` folder and name ([[Flow v3.5 - 8 Redos#Wides, reels and the pick-up folder]]), the frames and continuity sheet ([[Flow v3.5 - 8 Redos#Frames and continuity]]), the quote and the gate, the keeper and the place; it skips the boards and step 8. No media-list marker or `check.py` path is written for this tool.
1. **The reference: the full view of the right state.** The rule: a shot that came out with the wrong state of the place gets the full view of the right state as its reference ([[Flow v3.5 - 4 Locations and props]], step 8), never a close picture of the missing thing alone (printed below). For this tool, making that full view first as a full-frame still (the shot's own frame with the change already in place, at the right size, next to what surrounds it) is a finding, not yet a rule. It was a Seedream 5.5 edit of the frame, about 1 credit, approved by the user before the take (a small still: printed below). **Upscale it to about 4K before it is fed, never the 480p frame** (the drawer, Before any tool, 8; [[Flow v3.5 - Task - About to send paid videos]], step 3).
2. **Make the masked source** (as the tests did): the shot with a flat grey area over what changes, frame by frame, and its own sound. Keep the mask as a script and its key list beside the take (`<G>-take<N>-mask.py`, `<G>-take<N>-mask-keys.json`).
3. **Send it** (as the tests did):
   - **on Seedance 2.5**: `mode: omni_reference`, a 480p draft, the masked source as VIDEO REFERENCE 1, the upscaled pictures as image references, the shot's length;
   - **on Muse Video 2** (only when the user names it): `mode: video_edit`, the masked source as the one video, the pictures as images, the edit prompt of [[Flow v3.5 - Tool - Retake - Edit mode|Edit mode]] (On Muse Video 2).
4. **The prompt** (the tests' form, not a rule): recreate the reference video as it is (the same people, framing, camera, movement, words, voices and timing); only the flat grey area is filled in; the grey is a placeholder, never show grey; then what is there, in plain words, with the size and place of the thing; with a full-frame still, say it shows "this same room from this same camera" with that area as it should be.
5. **Record it as an experiment** before sending: its plan, then its result ([[Flow v3.5 - 8 Redos#Experiments]], printed with the drawer). Judge it in the film ([[Flow v3.5 - Drawer - Retake]], After any redo).

## How to check
- No grey left anywhere.
- The thing's size and place against the full-frame still, measured on frames.
- The rest of the shot against the original: faces, hands, framing. The model may reframe it (one try zoomed in about 8 per cent, another out by as much), so check the frame's edges.
- The words and their timing against the original, by transcript and by ear.

## Evidence
- **A grey box over a face** (Seedance 2.5, Dec 2026), with and without the old sound, to change a delivery: both lost to [[Flow v3.5 - Tool - Retake - First and last frame|First and last frame]].
- **Washing on a line** (Seedance 2.5, 6 s, Dec 2026): with only a close picture of the washing it arrived twice too big (18 credits); with the full-frame still it came at the right size on a sagging line (20 credits: two stills at 1 and the draft at 18). Both recreated the rest closely, not pixel for pixel. The verdict was by measurement; nobody listened.
- **A bag at a character's hip** (17 s, Dec 2026): on Seedance 2.5 (51 credits) and on Muse Video 2 (`video_edit`, 17 credits) both filled the box and both drew the same swelling bag back, nearly frame for frame. Seedance remade the whole shot; Muse kept the real footage and sound to about 13 of the 17 s. Nothing went into the film; the user changed the bag instead.
- **Then the bag as an open pouch**: the box over the bag in every frame and over both hands during the reach. Seedance 2.5 (51 credits) gave it clean but recreated the shot; Happy Wan's edit mode (17 credits) kept the footage, and the user picked it for the film: [[Flow v3.5 - Tool - Retake - Object replacement on Happy Wan|Object replacement on Happy Wan]].
- Open: the full-view picture of the room as the reference, waiting for the user's verdict.
- Open: on the next video model, the same source, box, pictures and prompts again; beside it, untried, a box that also covers the hands, a prompt that says what the bag does as it opens, a bag picture with the flap open.
