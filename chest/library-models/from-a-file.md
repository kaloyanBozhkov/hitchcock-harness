---
chest: library-models
tool: from-a-file
name: From a file or another library model
kind: method
does: Takes a copy of a character the user has, or of the original of another library model, stands it up in the style, changes what they ask, rigs it, gives it a mouth and a blink, and hands it in for review
good_for:
  - A character they made or bought elsewhere (.glb, .vrm, .fbx, .blend)
  - A sibling of a library model (the same baker with another hat)
not_for:
  - A figure with its arms down, sitting, or made of loose sheets
  - Repainting, another pose, other clothes under the ones it has
  - An animal or a rig with movements of its own
  - A file whose licence nobody can tell
needs:
  - Where the file is from, and its licence when it is not their own
  - Blender open on the Mac only when something is to be changed by hand
cost: No money
go: The user's ask for the character
status: untried
---
## Steps
The recipe is `recipes/model.md`, "A start from a file": `model.py base` makes the copy and its record, then the Modeler goes by "From a received body".

## How to check
- `model.py check <id>` says `in review`, and `model.json` has `provenance.base` with the file and where it is from.
- `model.py credits --film <film>` names the credit a licence asks for once the character is in a film.

## Evidence
Run without a window on the Mac, not yet with a user's own file (`studio/tools/blender/README.md`, "Received").
