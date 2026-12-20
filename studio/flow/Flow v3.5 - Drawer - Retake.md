---
tags: [ai-filmmaking, film-flow, film-flow-v3-5]
version: 3.5
chest_drawer: retake
name: Retake
when: Before any redo, retake or pick-up of a shot or a word, when the user asks for one and before you propose one.
order: 60
default: carry-on
uses:
  - "Flow v3.5 - 0 Standing rules#A redo the user asked for"
  - "Flow v3.5 - 0 Standing rules#The shots after a changed ending"
  - "Flow v3.5 - 0 Standing rules#A method still being tested"
  - "Flow v3.5 - 0 Standing rules#What keeps its own quote and go"
  - "Flow v3.5 - 0 Standing rules#A small job under 20 credits"
  - "Flow v3.5 - 8 Redos#Experiments"
  - "Flow v3.5 - 8 Redos#Checks after landing"
---
# Flow v3.5 · Drawer · Retake

Open this page with the chest, from the app's folder one level above the studio: `(cd .. && npm run -s chest -- retake --film <film>)`, and a tool with `(cd .. && npm run -s chest -- retake <tool id> --film <film>)`. Reading this file alone misses the list of its tools and the rules it pulls in from other notes.

What holds for every retake. The go rules and the experiment rule are printed below.

## The go
- **Asked for by the user**: its own go: one take, and one retry of that same redo if the first fails its check; then ask. Another tool is a new ask. The shots-after rule comes first (both below).
- **A long take asked for**: one take on the ask; two or three at once only on the user's yes to the number (fight page, step 10).
- **You propose it** (a fault you found): its own quote and go card, even under 20 credits, unless a standing word covers it (the small-job rule serves only an ask: below). The card names the tool and why, and the quote; then stop.
- **`experiment: yes`** on a tool marks a method still being tested (its go and its record: below).
- One generation per test; no paid comparison unless the user asks. The rest: card rule 6 and Spending; a tool's `go:` says only what differs.

## Before any tool
1. **The edit first** (Fix in the edit), unless the user asked to retake a named shot.
2. **Start from the film**: frames of the shot and its neighbours by frame index; who stands where at each join.
3. **Choose by the fault** (each tool's "good for"; tie-breaks below). Nothing fits: Carry on, the default for now.
4. **Say which tool and why**: on the go card or in the one line.
5. **Anyone or the camera moves: the previz first**; a camera move alone goes in the prompt (8 Redos, step 1); Carry on, First and last frame and One long take are outside it.
6. **The prompt**: the shot's own block of the last sent prompt, word for word, but for the change; a carry-on's opens its own way. Write what happens, not a ban.
7. **Faces**: only the character's video element, never a face still or a crop; no element, the sheet. Tools that differ say so.
8. **Every fed picture upscaled first**, about 4K, never a 480p frame (About to send paid videos, step 3); each tool that feeds one says so. A fed video is not a picture: Carry on says what holds for its 4 seconds.
9. **Every wardrobe or prop state the shot shows has a reference**; a state no reference shows drops out.
10. Then About to send paid videos, and Takes just landed.

## Tie-breaks
- A delivery, a face, a turn, a physical fault: Carry on; First and last frame allowed beside it.
- To replace or change one object while the rest of the shot stays (an object to fix or put in): method 7 on Happy Wan, Object replacement on Happy Wan; Happy Wan is the model for it without the user naming it (card rule 5), and no card asks for the model. The other ways: Grey box plus a picture, and Edit mode.
- A fight, a chase, a run: One long take. New blocking, a camera that travels, several shots in one reel, a new end pose: Previz pick-up.
- Whole scenes to retake with a new reference (a look from S5 on): New element first, then the scenes. Which tool sends the scenes is not written: until the user decides, say in the one line which way you take. The nearest the sources support: a redo of the whole take (8 Redos, The span, "When the user asks for the whole take") with the look's references in place of the old (8 Redos, step 6; 2 Characters, step 63).
- On a new model each tool is tried again first. On Muse Video 2 (named by the user): its task page first.

## After any redo
- Checks: Takes just landed; the redo checks after landing (below).
- **A retake experiment is judged in the film** (below): until the Experiments page can show it with the cut before and after it, lay the candidate in a version of the cut the user can open, and say so.
- **The keeper**: of a take you remade for a fault you saw, say on its card which of the two is better; the user may still name another (Takes just landed, Picks). The user names the keeper by its take ID ([[Flow v3.5 - 8 Redos#Keeper and place]], step 15).
- Into the cut only on the user's word (8 Redos, step 16); compare its voice with the approved take by ear first (9 Edit, step 6).

## Open
- How a retake starts and ends exactly where the original take did.
- A tool's "Open" or "Not written" point: your judgment, said in the one line or on the card (no card asks), and one line in `findings.md`; a default carry-on writes no experiment record.
