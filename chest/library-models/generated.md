---
chest: library-models
tool: generated
name: From a generated model
kind: method
does: Has a service on fal.ai make the whole figure from words or a picture, in the style, then rigs it, gives it a mouth and a blink, and hands it in for review
good_for:
  - A look with painted colours and detail that simple shapes cannot give
  - A character described in a line, when they are happy to pay for a try
not_for:
  - A height far from the style's own (0.9 m blocky, 1.0 m cute)
  - A cute one in an apron, a skirt or a long coat, or with a big round body
  - Changes to the figure itself later: only pieces can be added
  - Props, and characters with no mouth or not on two legs
needs:
  - A FAL_KEY in the app's settings
  - For a picture, the whole character from the front, arms straight out, on a plain background
cost: Paid a try, about €0.19 from words and €0.28 from a picture; the quote card has the real price
go: Always the user's own press on the price on the model's page, for every try
status: untried
---
## Steps
The recipe is `recipes/model.md`, "A generated start": quote it in the model's bench, let the user press on its price, run it, then send the Modeler.

## How to check
- `model.py check <id>` says `in review`, and `model.json` has `provenance.kind` `generated` with its cost.
- Look at the review sheet yourself: the old painted mouth must not show beside the new one.

## Evidence
Models paid for earlier went through every check on the Mac without a change (`studio/tools/blender/README.md`, "Received"). A generated start from the first quote to the hand-in has not been made yet.
