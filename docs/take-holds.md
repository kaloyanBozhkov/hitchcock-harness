# A take's packing list: `holds`

What a take holds, written by Alma when the take is sent, so the app files its pieces starting from a fact instead of a
guess. Read by the placing engine (`src/server/edit/placeEngineV4.ts`, with `placeEngineV3.ts`) through `readHolds`
in `src/server/edit/takeHolds.ts`.

## When it is written
For any take **not** made shot for shot from its scene's plan: a loose long take, one continuous shot standing for
several planned shots, a take or pick-up that runs over two scenes, a take with a moment the plan does not have. A take
made from the previz, shot for shot, needs none (its picture cuts already show the plan's shots).

## Where
An optional field `holds` of the take's sent record, `<take folder>/<G>-take<N>-sent.json` (written by the studio's
`tools/takes/record_sent.py`; read by the app in `src/server/films/read/sent.ts`, `takeMade.ts`, `takePlan.ts`). The
rest of the sent record is unchanged; readers that do not know `holds` ignore it.

## Shape
A list, in the take's order, one entry per stretch:

| field | type | meaning |
|---|---|---|
| `scene` | string, required | the scene id, `"S2"` |
| `shots` | list of strings | that scene's planned shot ids as in its `<G>-shots.json` (`"3"`, `"7a"`); numbers are read as their digits; empty only with `new` |
| `lines` | list of strings | the words meant to be spoken in the stretch, in order; an optional `"Name: "` prefix is ignored when matching; may be empty |
| `continuous` | `true`, optional | the listed shots are meant as one unbroken shot: divisions inside it are moment marks, never cuts |
| `new` | string, optional | a moment not in the plan (with `shots: []`): what it is |

Unknown fields are ignored. A malformed list (not a list, an entry with no `scene`, `shots` not a list of ids, neither
`shots` nor `new`, a line that is not a string) reads as **no list**, never as part of one.

## Worked example
A loose 30 s take sent from S2's prompt that runs through S7's speech and into S3:

```json
{
  "prompt": { "text": "…" },
  "references": [],
  "holds": [
    { "scene": "S2", "shots": ["3", "4"], "lines": ["Maren: …"], "continuous": true },
    { "scene": "S7", "shots": ["1", "2", "3"], "lines": ["Tobias: …", "…"], "continuous": true },
    { "scene": "S3", "shots": ["1", "2"], "lines": ["…"] },
    { "scene": "S3", "shots": [], "new": "Tobias turns to the window", "lines": [] }
  ]
}
```

Read as: the take opens on S2's shots 3 and 4 in one wide (the look, then Maren's mark), runs on unbroken through S7's
shots 1 to 3, then shows S3's shots 1 and 2 (picture cuts allowed between them), and ends on a moment the plan does not
have.

## What the engine does with it
- The list is the starting fact: its scenes are in play however few of their words are heard; its lines label the
  spoken words no reference take has; silent pieces are kept to its shots; a new moment it names, when its lines are
  heard, is filed as a new moment; a take with no words at all whose pieces are as many as the list's stretches is
  filed stretch by stretch (a stretch of separate shots one piece a shot, an unbroken stretch one piece).
- The words heard and the picture then place the divisions in time (in the pause where the scene's reference take
  changes shot) and confirm or correct the list. Where they disagree the take is **filed by what is heard** and a flag
  names both sides, never silently following either:
  - a stretch the list gives lines for that is not heard: "the take's list has S7 shot 3 with "…", which is not heard";
  - words heard of a shot the list does not name: "heard S3 shot 1 ("…", 19.52 s), which the take's list does not name";
  - stretches heard in another order: "heard S1 shots 1–3 after S2 shots 1–2; the take's list has them the other way round";
  - a picture cut inside a stretch the list calls one unbroken shot: kept (a picture cut is never moved), flagged.
