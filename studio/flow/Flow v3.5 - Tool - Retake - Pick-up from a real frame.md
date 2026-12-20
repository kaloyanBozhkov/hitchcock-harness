---
tags: [ai-filmmaking, film-flow, film-flow-v3-5]
version: 3.5
chest: retake
tool: real-frame
name: Pick-up from a real frame
kind: method
does: "Remakes one shot from a real frame as its start picture: its first frame or the last frame of the clip before."
good_for:
  - one new shot from its own first frame (pose kept)
  - one new shot from the last frame of the clip before
not_for:
  - carrying motion over the cut (it does not)
  - a changed pose from the frame fed whole (8 Redos, Frames of the film)
needs:
  - the frame, pulled from the cut by frame index and upscaled to about 4K
  - the build's reference set (8 Redos, References) and the approved take's prompt and media lists
cost: 3 a second as a 480p draft on Seedance 2.5 (15 for 5 s), plus any small stills
go: As the drawer says.
status: proven
experiment: no
seen_on: Seedance 2.5, a real film (Dec 2026)
models: [seedance-2.5]
uses:
  - "Flow v3.5 - 8 Redos#Frames and continuity"
  - "Flow v3.5 - 8 Redos#Frames of the film"
  - "Flow v3.5 - 8 Redos#Prompt"
  - "Flow v3.5 - 8 Redos#The shots after"
  - "Flow v3.5 - 8 Redos#The previz for a move"
---
# Flow v3.5 · Tool · Retake · Pick-up from a real frame
One shot from its own first frame or the last frame before it; cheaper to aim, but motion does not carry over the cut.

## More on when to use it
- A single new shot that does not follow moving footage.
- A changed pose is not this tool's case: the frame is never fed whole when the pose changes (the rule, "Frames of the film", is printed below); the boards give the new pose ([[Flow v3.5 - Tool - Retake - Previz pick-up|Previz pick-up]]). A redo that follows moving footage and changes the pose may instead start from the last frame of the clip before it (the same rule).
- When anyone moves or the camera travels, the previz comes first (printed below).

## Steps
The whole build of [[Flow v3.5 - 8 Redos]], in order; the sections that decide this tool are printed below this page (frames and continuity, frames of the film, the prompt, the shots after, the previz for a move). The boards only when anyone moves or the camera stands elsewhere; step 8 only for a failed wide.
1. **Choose the frame** (the rule's home: [[Flow v3.5 - 8 Redos#Frames of the film]], printed below):
   - **pose kept**: the first frame of the shot it replaces, cleaned of the fault if need be, is the `start_image`;
   - **from the clip before**: the last frame of the clip before it as the `start_image`.
2. **Upscale every frame first**, to about 4K, before it is fed ([[Flow v3.5 - Task - About to send paid videos]], step 3).
3. **The media list markers** (their one home: [[Flow v3.5 - 6 Scene prompts#A media list written by hand]]):
   - pose kept: `"redo": {"replaces": "<shot label>", "pose": "kept"}` with the frame as the one `start_image` (`"film_frame": "start"`);
   - from the clip before: one `start_image` with `"film_frame": "before"`, its file in the pick-up's own `refs/`, pulled from the cut by frame index;
   - no `end_image`.
4. **Views**: use the shot's existing views; a camera that has none gets one made from the pick-up's own scene script ([[Flow v3.5 - 4 Locations and props]]).
5. **The prompt** starts from the shot's own block (printed below) and describes the first frame in words from the first panel.

## How to check
- The redo checks of [[Flow v3.5 - 8 Redos#Checks]] (above all [[Flow v3.5 - 8 Redos#Checks of the references]]): the references (no face still but the frame used as `start_image`; every frame upscaled), the prompt diff, the shots after, and after landing the framing and the light on either side of the cut.

## Evidence
- One-shot pick-ups from a shot's own first frame on a real film (Seedance 2.5, Dec 2026): 15 credits for 5 s. Cheaper to aim, but motion does not carry over the cut.
- In a one-word reply test the moment remade from its own first frame lost to [[Flow v3.5 - Tool - Retake - Carry on from the last 4 seconds|Carry on]].
- Two scenes made apart do not agree at the join unless the second starts from a real frame of the first.
- Not written: how the `"before"` marker goes with the `"redo"` marker's `"pose"` in a pick-up. Say which way you took in one line.
- Not written: whether a wide that failed in its performance (not in its generation) counts as "a failed wide" (the Previz pick-up's case); a single shot that does not follow moving footage is this tool's.
