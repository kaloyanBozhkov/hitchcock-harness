---
tags: [ai-filmmaking, film-flow, film-flow-v3-5]
version: 3.5
chest: retake
tool: long-take
name: One long take
kind: method
does: Remakes a stretch of action as one generation of up to 30 s from a start picture, in numbered passages.
good_for:
  - a fight, a chase, a run
  - any action where bodies must stay in place from moment to moment
not_for:
  - anything but action (an experiment only)
needs:
  - a start picture that is the real state (a frame of the clip this take follows in the cut, by frame index, else a painted picture of the opening state), checked against `$FILM/continuity.md` and upscaled
  - still character sheets, and a character's video element only when he speaks
  - the views of the place
cost: 3 a second as a 480p draft (84 for 28 s, 90 for 30 s); each extra take as much again
go: Asked for as a redo, the ask is its go for one take; two or three at once only on the user's yes to that number.
status: proven
experiment: no
seen_on: Seedance 2.5, a real film's fight (Dec 2026)
models: [seedance-2.5]
uses:
  - "Flow v3.5 - Task - Fight or action scene#The take, its start picture and its references"
  - "Flow v3.5 - Task - Fight or action scene#Writing the passages"
  - "Flow v3.5 - Task - Fight or action scene#Check, send and cut"
  - "Flow v3.5 - Task - Fight or action scene#The gate"
  - "Flow v3.5 - Task - Putting takes into the cut#A long take and a carry-on"
---
# Flow v3.5 · Tool · Retake · One long take
The normal way for action. Its steps have one home, [[Flow v3.5 - Task - Fight or action scene]]; they are printed below this page, with its gate and how it goes into the cut.

## More on when to use it
- Dialogue, several set-ups, an ending as one long take: experiments only, not a way of the flow.
- A fight with a weapon is new ground: say so on its go card or in the one line (the fight page).
- A prop that vanishes in a fight: check its state has a reference first ([[Flow v3.5 - Drawer - Retake]], Before any tool), and name it in every passage it is in.

## The go, as a redo
- **A long take the user asked for as a redo** is its own go for one take (and one retry), like any redo (the drawer, The go): no go card, the method and its cost said in one line.
- **Two or three takes of one prompt at once** go only on the user's yes to that number (the fight page; [[Flow v3.5 - Card]], rule 2).
- **The gate's go card** (printed below) is the first long take's, beside the one previz approval, since the previz review shows no storyboard of it ([[Flow v3.5 - 0 Standing rules#Spending]]). A long take you propose keeps its own quote and go card (the drawer).

## Steps
The fight page's steps take the place of most of the build. From [[Flow v3.5 - 8 Redos]]: no boards; its span is the stretch of story it holds; its media list by hand with `"long_take": true` ([[Flow v3.5 - 6 Scene prompts#A media list written by hand]]).
1. **Follow the fight page's steps** (printed below): the start picture by frame index, checked against `continuity.md` and upscaled to about 4K; still sheets and the element only for who speaks (the one fight exception to "the element only": [[Flow v3.5 - 3 Voices and video elements]]); the passages in the written order; the manual read and the QC critic.
2. **Notes on the earlier take** become edits to the passages concerned, then the next take of the same prompt.
3. **In the cut**: piece by piece through the take tool; the clip before it is trimmed to end on the frame its start picture came from (printed below).
4. **Not written**: which other build steps of 8 Redos a long take made as a redo uses (its own `FIX-<name>` folder, landing with `--kind pickup`). Say which way you took in one line.

## How to check
- Before sending: the manual read and the QC critic, up to three rounds or until 8.5 (the fight page).
- `check.py` has no long-take path yet: it stops on STOP 0 without a previz take, and fails on a hand-made media list of a long take. Run `check.py` for STOP 10 and the reference checks, and say on the go card or in the one line that STOP 0 cannot pass ([[Flow v3.5 - 6 Scene prompts#A media list written by hand]]).
- After landing: the redo checks ([[Flow v3.5 - 8 Redos#Checks after landing]]) and the seam against the clip before ([[Flow v3.5 - 7 Takes]], the seam).

## Evidence
- A real film's fight (Seedance 2.5, Dec 2026): the whole fight as one 30 s take (90 credits; three takes to choose from, 270); the ending as one 30 s take; the unbroken shot, joined by whip pans, chosen over three other joins. Still frames could not rank fight takes: they were judged played.
- Open: the fight page's "To be tested first" list.
