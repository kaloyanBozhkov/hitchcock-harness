---
tags: [ai-filmmaking, film-flow, film-flow-v3-5]
version: 3.5
chest: retake
tool: multi-cut-carry-on
name: Several cuts continued in one go
kind: method
does: Gives the model several videos at once as the thing to continue (two angles of one moment).
good_for:
  - two angles of one moment
not_for:
  - anything that must work (which video it continues is not known)
needs:
  - two or more clips of the moment, within the model's reference-video limits
cost: 3 a second of the new piece as a 480p draft on Seedance 2.5
go: As the drawer says.
status: untried
experiment: yes
seen_on: not yet tried
models: []
uses: []
---
# Flow v3.5 · Tool · Retake · Several cuts continued in one go
One of the carry-on's untried variants. **Not designed yet**: the flow gives only the idea.

## More on when to use it
- Only as an experiment, with its plan written first.

## Steps
Not designed: as [[Flow v3.5 - Tool - Retake - Carry on from the last 4 seconds|Carry on]] is built (a reading, not a design).
1. Any use is an experiment: write its plan first, record it ([[Flow v3.5 - 8 Redos#Experiments]], printed with the drawer), and judge it in the film ([[Flow v3.5 - Drawer - Retake]], After any redo).
2. The flow names it "several videos at once as the thing to continue". Read that way (a reading, not a design), it is sent as [[Flow v3.5 - Tool - Retake - Carry on from the last 4 seconds|Carry on]] is, with more than one `video_references` entry.
3. The limits on reference video: [[Flow v3.5 - 13 Services and costs#The default video model]] (three reference videos, 30 seconds in all).

## How to check
- Which video it continued, and whether the join to each angle holds: the redo checks after landing ([[Flow v3.5 - 8 Redos#Checks]]).
- **If it fails its check**: one retry of this same experiment on the ask ([[Flow v3.5 - 0 Standing rules#A redo the user asked for]]). The default, [[Flow v3.5 - Tool - Retake - Carry on from the last 4 seconds|Carry on]] from one angle, is a new ask: offer it with its cost, do not send it.

## Evidence
- Untried.
- 13 Services also lists new angles from one take: the take as `video_references` with the new camera positions, on the carry-on row ([[Flow v3.5 - 13 Services and costs]], the Higgsfield table). Not tried in the flow.
- Open: which one it continues when there are several.
- Not written: how many seconds of each angle are fed. Say which way you took in one line.
- Open: how many reference videos: one study of long takes says the model takes up to 10; [[Flow v3.5 - 13 Services and costs#The default video model]] and [[Flow v3.5 - 3 Voices and video elements]] say at most three. Check the model's limits before sending.
