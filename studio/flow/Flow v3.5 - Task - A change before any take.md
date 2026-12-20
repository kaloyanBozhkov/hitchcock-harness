---
tags: [ai-filmmaking, film-flow, film-flow-v3-5]
version: 3.5
status: live
---
# Flow v3.5 · Task · A change before any take

Open this page when the user changes the script, a prompt or the scene structure (a scene split, merged, moved or cut) before any take of it exists. Once a take exists, a change to it is a redo: [[Flow v3.5 - Drawer - Retake]].

## The card rules this moment needs
Rules 6, 9 and 10 of [[Flow v3.5 - Card]]: nothing spent without a go; the user's words kept as said; a correction holds for the thread.

## Steps
1. **Redo only what the change touches**, and keep everything else that is done ([[Flow v3.5 - 0 Standing rules#After the script locks: work in parallel]], point 5).
2. **A thing the user takes out is deleted, not banned.** Delete its words from the scene file or the spec; add no sentence that forbids it. The standing exceptions, the "no" and "never" lines the method itself needs, stay ([[Flow v3.5 - 6 Scene prompts]], step 4). When the thing is also painted into a reference picture or a view, remake that picture without it, because a picture beats the words ([[Flow v3.5 - 4 Locations and props]], step 7; [[Flow v3.5 - 6 Scene prompts]], the manual read's last check).
3. **Never edit the assembled prompt by hand.** Change the sources (the scene file, the spec, `prompt-common.md`, the shots file, the media list), assemble the next version, run the check to PASS, then the manual read and the QC critic again ([[Flow v3.5 - 6 Scene prompts]], steps 13 to 16).
4. **The changed prompt is shown again** on its card before anything is sent, as the next version ([[Flow v3.5 - 6 Scene prompts]], step 18). The one exception, a change made after the go only to get a first take through: [[Flow v3.5 - 7 Takes]], step 6.
5. **A change that moves anyone or the camera** needs boards that show it: the previz and the panels are made again before the prompt is reassembled ([[Flow v3.5 - 6 Scene prompts]], step 4).
6. **A scene split off another** (S2.1): [[Flow v3.5 - 6 Scene prompts]], step 2, the rule's home: 1. its name and folder; 2. its files divided; 3. its previz and boards per scene; 4. its heading in the script; 5. the "Play order:" sentence in `script.md`. Say the shown name to the user. A scene that already has takes: [[Flow v3.5 - Task - Putting takes into the cut#Scene names]].
7. **A line changed after the lock** is changed in every live copy: the scene file and the prompt, `social/script.json`, every card that quotes it and the film's script in `finished-scripts/` when it is there; the script's header keeps the old wording. Then search the film's live files for the old words ([[Flow v3.5 - 1 Setup and story]], step 29 and Checks).
8. **The user's words go in word for word**: a line, a name, a stage direction (card rule 9).
9. **Say the change in one line**, with where the user can see it, as a link. Make no git commit ([[Flow v3.5 - 0 Standing rules#Git and files]]).

## The gate
Card rule 6. A change made after the previz approval is shown on its card before it is sent (step 4).

Prompt rules in full: [[Flow v3.5 - 6 Scene prompts]]. The script: [[Flow v3.5 - 1 Setup and story]].
