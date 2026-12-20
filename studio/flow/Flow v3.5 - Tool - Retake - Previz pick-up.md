---
tags: [ai-filmmaking, film-flow, film-flow-v3-5]
version: 3.5
chest: retake
tool: previz-pickup
name: Previz pick-up
kind: method
does: "Remakes one or more shots from a remade previz: new grey boards, then each shot's prompt block rewritten."
good_for:
  - a change of blocking or camera that needs a plan
  - several shots as one pick-up reel
  - a wide that failed in its generation (alone, with the plain set)
  - ending on a new pose (the boards give the pose)
not_for:
  - a camera move alone (it goes in the prompt's CAMERA section)
  - slow fights; joins between clips (weak at both)
needs:
  - the generation's previz (scene script, previz take, storyboard, shots file)
  - the approved take, its prompt and media lists, and the frames of the cut around the shot
  - every reference the media list names
cost: 3 a second as a 480p draft on Seedance 2.5, plus stills (small ones need no go)
go: As the drawer says; stills above the small-still limits are quoted first.
status: proven
experiment: no
seen_on: Seedance 2.5, every film made the previz way (Dec 2026)
models: [seedance-2.5]
uses:
  - "Flow v3.5 - 8 Redos#The previz for a move"
  - "Flow v3.5 - 8 Redos#Boards"
  - "Flow v3.5 - 8 Redos#The variant scene script"
  - "Flow v3.5 - 8 Redos#Prompt"
---
# Flow v3.5 · Tool · Retake · Previz pick-up
The way for any change after the takes that moves anyone or the camera.

## More on when to use it
- A change of blocking or camera: a new shot, a new angle, a new action, a new order of beats (someone enters from the other side).
- A camera move alone is only a push in, a turn, a sweep from where the shot stands; it goes in the prompt's CAMERA section. A camera that travels with someone (it follows a walk across the room) does not stay where the shot stands, so it is not a camera move alone: the previz first (the rule, printed below).
- A new pose: the boards alone give it; the frame of the shot goes in with the person painted out ([[Flow v3.5 - 8 Redos#Frames of the film]]). An end picture of a new pose is untried.
- For action the long take replaced it; a fight made the previz way stays only as a marked fallback ([[Flow v3.5 - 6c Fight scene]]).

## Steps
The whole build of [[Flow v3.5 - 8 Redos]], in order; step 8 only for a failed wide.
1. **The previz first, then the boards, then the prompt**: the sections that make this tool what it is are printed below this page (the previz for a move, the boards and their storyboard check, the variant scene script `FIX-<name>.py`, the prompt from each shot's own block).
2. **The span** ([[Flow v3.5 - 8 Redos#The span]], [[Flow v3.5 - 8 Redos#Wides, reels and the pick-up folder]]): the whole shot, cut to cut; notes on several shots get one pick-up reel; a failed wide is redone alone, 6 to 8 s, spliced at the hard cut; into a close-up of the same person or object, the whole take is the surest span.
3. **The references**: the paid stills it needs (a sheet variant, a repainted view, a prop state) made at once under the small-still limits, quoted above them ([[Flow v3.5 - 8 Redos#Paid stills]]); a failed wide gets the plain set ([[Flow v3.5 - 8 Redos#A failed wide]]). Every fed picture upscaled first (the drawer, Before any tool).
4. **A move added or dropped, a new layout**: how each is named and when a card asks are in the Prompt and Boards sections printed below. Not written: whether the user's ask that itself names the move is the word for that layout change; say which way you took in one line.

## How to check
- The checks of [[Flow v3.5 - 8 Redos#Checks]], above all the previz for a move (new boards that passed the storyboard check before the prompt) and the lock frame pair into a close-up.
- `check.py` ends with PASS on the version you quote ([[Flow v3.5 - 8 Redos#The pre-submit check]]).

## Evidence
- Proven on every film made the previz way, seen on Seedance 2.5; weak at slow fights and at the joins between clips.
- A previz skipped for a move once had to be asked for by the user: since then a skipped previz is said, and a failed try goes back to it.
- Open: none written.
