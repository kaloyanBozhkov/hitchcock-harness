# The placing engine: where a take's pieces go

The cut engine (`src/server/edit/cutEngine.ts`) finds a take's picture cuts. The placing engine then files each piece
between two cuts under the scene and planned shot it shows, in any scene of the film, so the Takes view draws it in the
right column. It files by what the take says (its word times, against each scene's reference take and the script's
lines) and what it shows (its pieces' pictures, against the pieces already filed). Nothing is paid for and nothing
leaves the computer. The cut itself is never changed by the engine.

The engine is version 4 (`src/server/edit/placeEngineV4.ts`, built on the parts of versions 2 and 3 in
`placeEngineV2.ts` and `placeEngineV3.ts`, and version 1's evidence in `placeEngine.ts`), behind one seam,
`src/server/edit/placing.ts` `placeTake`.

## On for every film

Every film has the engine on: a take is filed once it is cut, and again when its word times arrive. A film can be
turned off, and on again, with `npm run take-place:switch -- --film <slug> --off` (or `--on`); the setting is kept in
the app's own `harness/place-engine.json`, keyed by the film, never in the film's folder. Turned on again, only the
takes that land from then on are filed by themselves; `npm run take-place:apply -- --film <slug>` files the others
(dry by default: it says where each piece would go and writes nothing; `--write` backs `place.json` up first and
writes; `--undo` puts the newest backup back byte for byte).

## The record

`<film>/harness/place.json`, beside `harness/shots.json`. The app writes it, as a temp file renamed over it, one write
at a time per film (`src/server/edit/placeRecord.ts`).

```jsonc
{
  "schema": 1,
  "takes": {
    "generations/S2/takes/take4/S2-take4-480p.mp4": {        // the take's file under the film folder
      "schema": 1,
      "by": "place engine",                // anything else ("alma", "user") is a hand record
      "engine": "v4",
      "at": "2026-01-01T10:00:00.000Z",
      "take": "generations/S2/takes/take4/S2-take4-480p.mp4",
      "size": 4123456, "mtime": 1765850000000,   // the file it was placed on
      "cuts": [5.25, 16.208333, 20.958333], "seconds": 30.04,   // the picture cuts it was placed on
      "sttAt": 1765850100000,              // its word times' file time; absent: placed without words
      "scene": "S2",                       // the take's own scene
      "window": ["S2", "S3"],              // the scenes the engine could file it in
      "how": "v4",
      "hand": { "kind": "under", "disagree": [{ "k": 2, "says": "The place engine files this piece under … the under.json is kept." }] },
      "holds": 3,                          // stretches of its packing list, when the sent record had one
      "pieces": [
        {
          "k": 2, "from": 5.25, "to": 16.208333,      // the piece between two picture cuts
          "scene": "S3",                   // the scene it is filed in (absent when not placed)
          "places": ["S3:1", "S3:2"],      // planned shots, in order; [] when not placed
          "kind": "span",                  // "one" | "span" (one continuous piece over several shots) | "beat" | "none"
          "other": true,                   // filed in another scene than the take's own
          "confidence": 0.88,
          "unsure": ["S2 shot 3", "S3 shot 1"],       // only when not sure: the two candidates (places is then [])
          "why": "S3 shots 1–2 (belongs to S3, not S2): speaks S3's line …",
          "marks": [{ "t": 10.0, "place": "S3:2" }],  // moment marks: at t (seconds in the take) the part showing `place` begins
          "flags": ["one continuous piece over 2 shots of the plan: moment marks at 10.00 s, not picture cuts"],
          "by": "place engine",
          "feature": "base64…"             // the piece's picture features, for the takes that land after it
        }
      ]
    }
  }
}
```

**Moment marks** are only on a `span`: one mark per planned shot after the first, each the time where that shot's part
begins inside one continuous piece. They are never picture cuts: picture cuts stay in `harness/shots.json` (or a hand
`cuts.json`), and the engine never adds, moves or removes one.

## Who wins

A take's hand record always wins: its `under.json` (not one that only names its own shots in order), a pick-up's
`<G>-stands.json` or a `<G>-shots.json` with as many shots as the take has pieces, or an entry of `place.json` whose `by`
is not the engine's. The engine still writes its record for such a take (not for a hand `place.json` entry), with
`hand.disagree` where it would file a piece elsewhere; the Takes view keeps the hand numbering and shows those pieces'
labels in amber with the sentence in the tooltip.

A take's packing list (`holds` in its sent record, `docs/take-holds.md`) is the engine's first evidence.

## In the Takes view

`src/components/edit/placeView.ts` (pure) turns a take's record into the numbering the Takes view draws: a piece of
another scene carries its scene in its id (`"S3:1"`), so it is drawn in that scene's view labelled "from S2 take 4",
and its own scene's row says "in S3 shot 1", a link to it; the parts of a continuous piece sit under their own shots,
joined by a dotted edge (a solid edge is a change of picture); laid in, a part is a trim of the same take. A piece the
engine is not sure of stays where the take's own order puts it, marked "4?", the two candidates in its tooltip, and is
not laid by its number.

## Checks

`npm run take-place-wire:test` (a made-up two-scene film in the system's temp folder), and the placing cases in
`lay:test` and `drag-take:test`.
