---
tags: [ai-filmmaking, film-flow, film-flow-v3-5]
version: 3.5
chest: retake
tool: new-element
name: New reference video for a person
kind: method
does: "Gives a person a changed look: a picture from the sheet, picked by the user, then its own video element."
good_for:
  - a detail of a person changes (an earring off, a wound, a jacket off)
  - a look that starts mid-film (the scenes before keep the old element)
not_for:
  - a state one redo needs that no later scene keeps (a sheet variant)
  - a film on Muse Video 2 (no element there; the look's picture only)
needs:
  - the character's locked sheet, `cast/<CID>-<name>/pick.png`
  - the look's picture, picked by the user
  - the character's element line, for the new element's clip
cost: About 3.5 for the look's picture, 15 for the element draft, 80 to finalize; then the redo
go: The look's picture by the small-still rule, held for the user's pick; the element on its own go card.
status: tried
experiment: no
seen_on: Seedance 2.5, one real film (an earring taken off)
models: [seedance-2.5]
uses:
  - "Flow v3.5 - 2 Characters#Looks (a change of look within the film)"
---
# Flow v3.5 · Tool · Retake · New reference video for a person
A change of look becomes a look of the character, with its own ID and folder (`C01a-…`) and its own references; the scenes are then redone with them (step 5). The looks' steps of [[Flow v3.5 - 2 Characters]] are printed below this page.

## More on when to use it
- A look: a sword drawn or put down, a helmet or hat off, an earring taken off, lipstick wiped, a jacket off, wet or torn clothes, a wound, hair let down (printed below).
- A state one redo needs and no later scene keeps (a sheath empty, a coat torn) is a faceless sheet variant ([[Flow v3.5 - 8 Redos#Sheet variants]]). "A sword drawn" is listed both ways in [[Flow v3.5 - 2 Characters]]: as a sheet variant and as a look.
- The look gets its own element only where the scenes give the cast as video elements; on Muse Video 2 the look's picture is its reference.

## Steps
None of the build of [[Flow v3.5 - 8 Redos]] for the look itself; the redo of each shot then uses the build its own tool uses.
1. **The look's picture**: one Seedream 5.5 edit of the locked sheet, the change made and nothing else, the face exactly the same; checked against the face pick; shown on a card that asks for a pick, with your prediction from `taste.md` (printed below).
2. **Its own video element**, only where the scenes give the cast as video elements: made from the picked picture, quoted and asked for on its own go card (printed below; [[Flow v3.5 - 3 Voices and video elements]]: the draft clip, its yes, the finalize, `elements.json`).
3. **A look's element stands beside the old one, not in its place.** From the look's first scene on, every scene gets the look's references, never the old look's; the scenes before it keep the old element (printed below). Write the look into the character's `## Cast` entry in `brief.md`: what changes, its first scene and every scene it is in.
4. **A change to the character itself** asked after the lock (not a look) is a new version on the same card: register it as the next `-v<n>`, move the old element under `replaces` in `elements.json` with why it was retired, and list to the user everything already made from the old version as needing a redo ([[Flow v3.5 - 2 Characters#Lock]]).
5. **Then redo the scenes** from the look's first scene on, with the look's references in place of the old ones. Which tool sends them is not written: until the user decides, say in the one line which way you take. The nearest the rules support: a redo of the whole take ([[Flow v3.5 - 8 Redos#The span]], "When the user asks for the whole take"), given the look's references ([[Flow v3.5 - 8 Redos#Sheet variants]]: "give the redo that look's references").

## How to check
- The look: the face identical to the face pick; only the change made; every other briefed detail as on the sheet ([[Flow v3.5 - 2 Characters#Checks]]).
- The element clip: the checks of [[Flow v3.5 - 3 Voices and video elements#Checks]].
- The scenes before the look's first scene still carry the old element; the scenes from it on, only the new one.

## Evidence
- Done once, an earring taken off, seen on Seedance 2.5; no date, files or record are written in the flow.
- Its weakness: an element to pay for and to finalize.
- Open: whether one use makes it proven.
- Open: whether "a sword drawn" is a look or a sheet variant.
