---
tags: [ai-filmmaking, film-flow, film-flow-v3-5]
version: 3.5
chest: retake
tool: fix-in-edit
name: Fix in the edit
kind: method
does: Answers a note with the footage that exists (a trim, a cut, a re-assembly, a sound fix); no generation.
good_for:
  - a fault that can be cut round
  - a request phrased as an edit ("trim shot 4"), an edit only
  - a pause, one wrong frame at a cut, a held moment too long
  - a wobbling prop (a frozen region), a missing or wrong sound
not_for:
  - what the footage does not hold
needs:
  - the cut as it stands on the Edit page, read right before it is changed
  - the takes already landed for the shot
cost: Free; a sound effect (Higgsfield's `mirelo_text_to_audio`) needs no quote or go
go: None of its own; the note is the ask, and each change of the cut is one drop.
status: proven
experiment: no
seen_on: every film (Seedance 2.5)
models: []
uses:
  - "Flow v3.5 - 0 Standing rules#Feedback is not a go"
  - "Flow v3.5 - 9 Edit#The fix ladder"
---
# Flow v3.5 · Tool · Retake · Fix in the edit
Always tried first, before any new generation.

## More on when to use it
- "Cut the draft", "trim shot 4": a request phrased as an edit is an edit and nothing else.
- A piece of another take of the same prompt, at a cut written in the prompt or at a whip pan (step 4).
- The user's explicit ask to retake a named shot skips this tool.

## Steps
No generation, so none of the build of [[Flow v3.5 - 8 Redos]]. Its home is the fix ladder of [[Flow v3.5 - 9 Edit]], step 5. The rule "Feedback is not a go" and the fix ladder are printed below this page.
1. **Always first.** Answer every note with the footage that exists before any new generation. When only a new generation would fix it, say what it would change and what it costs, then stop ("Feedback is not a go", below).
2. **Locate the note** in the cut as it is now: map the film time through the version's own map to the clip and its source second, and say back which shot it is ([[Flow v3.5 - 9 Edit]], step 5).
3. **Fix it the cheapest way that works, by the fix ladder** ([[Flow v3.5 - 9 Edit]], step 5, its home; printed below):
   - rungs 1 to 3, 5 and 6 are this tool: a trim, a frame-exact trim, a clean sub-range, a frozen region (`.venv/bin/python tools/edit/freeze_region.py`, enabled by frame number), a slice of the clip's own sound or a sound effect;
   - rung 4, a wrong word: [[Flow v3.5 - Tool - Retake - Word fix|Word fix]];
   - rungs 7 and 8, a voice or words that must change: as [[Flow v3.5 - 9 Edit]], step 5 says;
   - rung 9, a performance, a framing, a delivery too slow: propose a redo with another tool of [[Flow v3.5 - Drawer - Retake]], with its cost, and stop.
4. **Swapping pieces between takes.** Two takes of one prompt from one start picture open alike and then drift. A piece of one replaces the same piece of the other only at a cut written in the prompt or at a whip pan, and only when the state there agrees; otherwise take the whole take. Two generations made apart join only when the second starts from a real frame of the first ([[Flow v3.5 - Tool - Retake - Pick-up from a real frame|Real frame]]), or carries on from its last seconds ([[Flow v3.5 - Tool - Retake - Carry on from the last 4 seconds|Carry on]]).
5. **Change the cut only through the app**: one drop per piece of work, a take or a shot only through the take tool ([[Flow v3.5 - Card]], rule 8; the rules: [[Flow v3.5 - Task - Putting takes into the cut]]; the commands: [[Flow v3.5 - 9 Edit]], step 6a). Each round is the next version of the cut, with its note.

## How to check
- The checks of [[Flow v3.5 - 9 Edit#Checks]] on every changed spot, before the version is shown ([[Flow v3.5 - 9 Edit]], step 7).
- A frozen region: look at its check image before cutting it in.
- Before any render, say back what moved, by how many frames, at which film times ([[Flow v3.5 - 9 Edit]], step 9).

## Evidence
- Proven on every film, seen on Seedance 2.5.
- The piece-swap rule (step 4) was seen, not tested on purpose: in an unbroken fight take there was no such point, so its takes were chosen whole.
- Open: none written.
