---
chest: timeline-edit
tool: take-tool
name: The take tool
kind: script
does: Puts a take or a pick-up's take in the cut, or swaps one shot, as the Edit page's Takes view does, in one drop
good_for:
  - A later take of a scene in place of the one in the film
  - A pick-up's take in place of the shot it redoes, or added at a place (--at, --after)
  - "One shot swapped: --shot 4, or exactly in place of a clip the user points at (--in-place-of)"
  - Wrong cut points in a take (--cuts), frames off a shot once it is in (--trim), a processed copy (--copy)
not_for:
  - A scene's first take as it lands (land.py puts it in by itself)
  - A scene still on its boards
  - Hand-written drops to lay a take (never)
needs:
  - The film, the scene and the take (its name as the Takes view says it, or its file)
  - The take cut into shots by the harness (a minute after it lands)
cost: No credits; local, it changes only the cut
go: The user's ask for that change of the cut; the dry run needs none
status: proven
seen_on: Every lay of a later take or pick-up; two takes of one pick-up in a row
---
## Steps
The full rules are in `recipes/edit.md`, "Putting a take in, or swapping a shot: the take tool"; this page only points there. Run from the app's folder (`cd "$HARNESS_APP"`), the script is `scripts/take-tool.ts` (its options are in its first lines).

1. Dry run: `npx tsx scripts/take-tool.ts --film <film> --scene S5 --take "take 3"`. It writes nothing and prints every clip it takes out and puts in, the change in the film's length, the note and the placement check.
2. Read it. When it is what was meant: the same with `--write`. It sends one drop and prints the harness's answer.

## How to check
- Exit 0 done (or nothing to change), 1 refused by the tool, 2 the drop refused by the harness (read `cut/working.json` again, run again), 3 no answer in time.
- Every line of the placement check in the answer is fixed, or told to the user with why it was left, before the lay is called done.

## Evidence
In use for every lay: of the lays that went wrong before, the hand-written ones played a shot twice or left the old one behind (`recipes/edit.md`).
