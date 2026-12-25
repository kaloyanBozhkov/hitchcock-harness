# The judge's test clips

Twenty-six short clips with a known truth, to find out how far the judge of a finished Blender take can be trusted (#155 J4; `recipes/qc-critic.md`, "A Blender
take"). They cost nothing to make, and none is kept here.

- `clips.py`: how each is made. `scene.py`: the scene script that makes it, with the pipeline a film uses. A fault is put in the way it would come about: a
  hand's target in the belly, the cues on the other one's mouth, the light taken off the characters.
- `answers.json`: what is wrong in each, how bad it is, and its half. The fault list may be changed for the `tuning` half, never for the `kept` one.
- `make.py`: all of them with one command. `judge_score.py`, one folder up: the judge's reports against the answers.

```bash
.venv/bin/python tools/blender/fixtures/judge/make.py --films <folder>                 # --only S1,S2; --draft at 480p
.venv/bin/python tools/blender/fixtures/judge/make.py --films <folder> --owner <folder>   # the twelve the owner marks, shuffled, and their key
.venv/bin/python tools/blender/judge_score.py --films <folder>
```

| Group | How many | Holds when |
|---|---|---|
| `must` | 8: a hand in a belly, the wrong mouth, a dark face, a cut-off head, each cute and blocky | all really bad with the right part, in three looks each |
| `good` | 8, three of them with two characters | none really bad, in three looks each |
| `others` | 6: frozen, sliding feet, a late mouth, a head that melts into the background, a wrong size, flicker | 5 of 6 really bad with the right part |
| `small` | 4: a resting hand cut by the frame, a still last second, a hand before the other one, a low chin | none really bad |

**The folder** has two test films, `cute/` and `blocky/`, each with what the repo doesn't hold: `brief.md` (9:16, `Video: Blender, style <id>`), `blender/cast.json` and
`style.json`, two characters in `cast/` (BRUNO and MIA, OTTO and IDA; C01 and C02), `previz/film.json`, `voices/cast.json`, the lines V01 to V08 in `audio/`
(`lines.json` with their words' times), and `locations/L01-bakery/bakery.png` and `L02-village/village.png`.

**A clip from real use** is one more line in `answers.json`, with `"from": {"film": ..., "scene": "S3", "take": 2}`, and nothing in `clips.py`. **The user's word** on a clip goes
into its line as `"owner": "fine"`, `"small"` or `"really bad"`, and comes before ours.

**What the user saw,** 25 Dec 2026, twelve of the clips one after the other on a phone, with no hint:

- The five good ones: fine. The three with a small thing: fine too, none of it bothered them. So a small thing is listed and never pushed.
- The hand that sinks into the belly: bad at first sight, "hand was entering body".
- The wrong one's mouth, the dark blocky face and the statue: **not noticed at first** ("rest looks fine"), and confirmed as issues once they were named. They stay really bad. But a viewer
  can miss them, so a judge that misses one of these isn't worse than a first look, and one that names it is worth having.
