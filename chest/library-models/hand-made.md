---
chest: library-models
tool: hand-made
name: Made by hand in Blender
kind: method
does: Builds a character from shapes and flat colours in the user's open Blender, rigs it, gives it a mouth and a blink, and hands it in for review
good_for:
  - A character described in a line or two, in a style of the studio
  - The user's notes on a model made this way (a rounder belly, a smaller hat)
not_for:
  - Props, and characters with no mouth or not on two legs
  - Painted textures, sculpted detail, a likeness
  - A character taller than the recipe's heights (about 1.2 m)
  - While anyone else, you included, is working in the open Blender
needs:
  - Blender open on the Mac with the MCP add-on started, and the user's own file saved
  - The library's thread, a style id, and a height when the user has one in mind (the recipe has a default for each style)
cost: No money. About 15 to 30 minutes a round on the Mac
go: The user's ask for the character; it builds in their open Blender, so say that it starts
status: untried
---
## Steps
The recipe is `recipes/model.md`. Read "Before you dispatch", then send one background sub-agent named `modeler · <name> · <id>` with that file's path; it does the rest and reports to you.

1. `model.py new` when the model does not exist yet; `model.py next` says whether it has an open round.
2. Save your own work in Blender, dispatch, and leave Blender alone until the report.
3. Show the version's review sheet (`review/`: the turntable, the mouth sheet, the rig sheet), and ask for notes or a yes (the show recipe).

## How to check
- `model.py check <id>` says `in review`, and the version's `notes-v<n>.md` gives each gate's last line with nothing waived.
- Look at the review sheet yourself before you show them.

## Evidence
The recipe's own calls were run without a window in Blender 5.3.1 and passed every gate on both paths, four characters (`studio/tools/blender/README.md`, "By hand"). Not yet made in the open Blender.
